package main

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"mime"
	"net/http"
	"os"
	"os/exec"
	"path"
	"strconv"
	"strings"

	"github.com/migadu/go-webdav"
	"golang.org/x/sys/unix"
)

const stagingPrefix = ".holdings-dav-inflight-"
const privateStageName = stagingPrefix + "private"

type mountedFS struct {
	root             int
	prefix           string
	exactNames       bool
	stageFingerprint *[sha256.Size]byte
	mount            mountedIdentity
}

type davEntry struct {
	fd   *os.File
	info os.FileInfo
}

func (f mountedFS) relative(name string) (string, error) {
	clean := path.Clean(name)
	if clean != name && clean+"/" != name {
		return "", webdav.NewHTTPError(http.StatusForbidden, os.ErrPermission)
	}
	if clean == f.prefix || (f.prefix == "" && clean == "/") {
		return ".", nil
	}
	relative, ok := strings.CutPrefix(clean, f.prefix+"/")
	if !ok || relative == "" {
		return "", webdav.NewHTTPError(http.StatusForbidden, os.ErrPermission)
	}
	for _, component := range strings.Split(relative, "/") {
		if strings.HasPrefix(strings.ToLower(component), stagingPrefix) ||
			strings.ContainsAny(component, "\\\x00") ||
			(f.exactNames && (strings.Contains(component, ":") || strings.TrimRight(component, ". ") != component)) {
			return "", webdav.NewHTTPError(http.StatusForbidden, os.ErrPermission)
		}
	}
	return relative, nil
}

func davError(err error) error {
	if err == nil {
		return nil
	}
	switch {
	case errors.Is(err, unix.EXDEV), errors.Is(err, unix.ELOOP),
		errors.Is(err, os.ErrPermission):
		return webdav.NewHTTPError(http.StatusForbidden, os.ErrPermission)
	case errors.Is(err, os.ErrNotExist), errors.Is(err, unix.ENOTDIR):
		return webdav.NewHTTPError(http.StatusNotFound, os.ErrNotExist)
	case errors.Is(err, os.ErrExist):
		return webdav.NewHTTPError(http.StatusPreconditionFailed, os.ErrExist)
	case errors.Is(err, unix.ENOSPC), errors.Is(err, unix.EDQUOT):
		return webdav.NewHTTPError(http.StatusInsufficientStorage, err)
	default:
		return err
	}
}

func pinnedOpen(directory int, name string, flags uint64, mode uint64) (*os.File, error) {
	options := &unix.OpenHow{
		Flags:   flags | unix.O_CLOEXEC | unix.O_NOFOLLOW,
		Mode:    mode,
		Resolve: unix.RESOLVE_BENEATH | unix.RESOLVE_NO_XDEV | unix.RESOLVE_NO_SYMLINKS | unix.RESOLVE_NO_MAGICLINKS,
	}
	fd, err := unix.Openat2(directory, name, options)
	if err != nil {
		return nil, err
	}
	return os.NewFile(uintptr(fd), "holdings"), nil
}

func readPinned(entry davEntry) (*os.File, error) {
	if !entry.info.IsDir() && !entry.info.Mode().IsRegular() {
		return nil, os.ErrPermission
	}
	return os.Open(fmt.Sprintf("/proc/self/fd/%d", entry.fd.Fd()))
}

func pinnedEntry(directory int, name string) (davEntry, error) {
	anchor, err := pinnedOpen(directory, name, unix.O_PATH, 0)
	if err != nil {
		return davEntry{}, err
	}
	info, err := anchor.Stat()
	if err == nil && !info.IsDir() && !info.Mode().IsRegular() {
		err = os.ErrPermission
	}
	if err != nil {
		anchor.Close()
		return davEntry{}, err
	}
	// O_PATH alone is not a Landlock READ_FILE/READ_DIR access. Open the
	// verified inode for reading before returning its metadata or handle.
	reader, err := readPinned(davEntry{anchor, info})
	anchor.Close()
	if err != nil {
		return davEntry{}, err
	}
	return davEntry{reader, info}, nil
}

// Windows SMB may resolve aliases (case, abbreviated names) for a supplied
// name. Exact directory-entry spelling keeps DAV locks and file authority
// keyed to the same resource. A missing name is not assumed to be an alias.
func exactName(directory *os.File, name string) error {
	entries, err := os.Open(fmt.Sprintf("/proc/self/fd/%d", directory.Fd()))
	if err != nil {
		return err
	}
	defer entries.Close()
	for {
		batch, err := entries.ReadDir(128)
		for _, entry := range batch {
			if entry.Name() == name {
				return nil
			}
		}
		if err != nil {
			if errors.Is(err, io.EOF) {
				return os.ErrNotExist
			}
			return err
		}
	}
}

func (f mountedFS) directory(relative string) (*os.File, error) {
	if !f.exactNames || relative == "." {
		return pinnedOpen(f.root, relative, unix.O_PATH|unix.O_DIRECTORY, 0)
	}
	current, err := pinnedOpen(f.root, ".", unix.O_PATH|unix.O_DIRECTORY, 0)
	if err != nil {
		return nil, err
	}
	for _, name := range strings.Split(relative, "/") {
		if err = exactName(current, name); err != nil {
			current.Close()
			return nil, err
		}
		next, err := pinnedOpen(int(current.Fd()), name, unix.O_PATH|unix.O_DIRECTORY, 0)
		current.Close()
		if err != nil {
			return nil, err
		}
		current = next
	}
	return current, nil
}

func (f mountedFS) resource(relative string) (davEntry, error) {
	if relative == "." {
		return pinnedEntry(f.root, ".")
	}
	parent, err := f.directory(path.Dir(relative))
	if err != nil {
		return davEntry{}, err
	}
	defer parent.Close()
	leaf := path.Base(relative)
	if f.exactNames {
		if err := exactName(parent, leaf); err != nil {
			return davEntry{}, err
		}
	}
	return pinnedEntry(int(parent.Fd()), leaf)
}

func fileInfo(name string, info os.FileInfo) webdav.FileInfo {
	return webdav.FileInfo{
		Path: name, Size: info.Size(), ModTime: info.ModTime(),
		IsDir: info.IsDir(), MIMEType: mime.TypeByExtension(path.Ext(name)),
		ETag: fmt.Sprintf("W/\"%x-%x\"", info.ModTime().UnixNano(), info.Size()),
	}
}

func (f mountedFS) Open(ctx context.Context, name string) (io.ReadCloser, error) {
	relative, err := f.relative(name)
	if err != nil {
		return nil, err
	}
	entry, err := f.resource(relative)
	if err != nil {
		return nil, davError(err)
	}
	defer entry.fd.Close()
	file, err := readPinned(entry)
	return file, davError(err)
}

func (f mountedFS) Stat(ctx context.Context, name string) (*webdav.FileInfo, error) {
	relative, err := f.relative(name)
	if err != nil {
		return nil, err
	}
	entry, err := f.resource(relative)
	if err != nil {
		return nil, davError(err)
	}
	defer entry.fd.Close()
	info := fileInfo(name, entry.info)
	return &info, nil
}

func (f mountedFS) ReadDir(ctx context.Context, name string, recursive bool) ([]webdav.FileInfo, error) {
	relative, err := f.relative(name)
	if err != nil {
		return nil, err
	}
	entry, err := f.resource(relative)
	if err != nil {
		return nil, davError(err)
	}
	defer entry.fd.Close()
	files := []webdav.FileInfo{}
	err = listEntries(ctx, entry, name, recursive, &files)
	return files, davError(err)
}

func listEntries(ctx context.Context, from davEntry, name string, recursive bool, files *[]webdav.FileInfo) error {
	reader, err := readPinned(from)
	if err != nil {
		return err
	}
	defer reader.Close()
	for {
		if err := ctx.Err(); err != nil {
			return err
		}
		entries, readErr := reader.ReadDir(64)
		for _, item := range entries {
			leaf := item.Name()
			if strings.HasPrefix(strings.ToLower(leaf), stagingPrefix) {
				continue
			}
			entry, err := pinnedEntry(int(from.fd.Fd()), leaf)
			if errors.Is(err, os.ErrNotExist) || errors.Is(err, os.ErrPermission) ||
				errors.Is(err, unix.EXDEV) || errors.Is(err, unix.ELOOP) {
				continue
			}
			if err != nil {
				return err
			}
			child := path.Join(name, leaf)
			*files = append(*files, fileInfo(child, entry.info))
			if entry.info.IsDir() && recursive {
				err = listEntries(ctx, entry, child, true, files)
			}
			entry.fd.Close()
			if err != nil {
				return err
			}
		}
		if errors.Is(readErr, io.EOF) {
			return nil
		}
		if readErr != nil {
			return readErr
		}
	}
}

func (f mountedFS) mutableParent(name string) (*os.File, string, error) {
	relative, err := f.relative(name)
	if err != nil {
		return nil, "", err
	}
	if relative == "." {
		return nil, "", webdav.NewHTTPError(http.StatusForbidden, os.ErrPermission)
	}
	parent, err := f.directory(path.Dir(relative))
	return parent, path.Base(relative), davError(err)
}

func randomStage() (string, error) {
	var nonce [16]byte
	if _, err := rand.Read(nonce[:]); err != nil {
		return "", err
	}
	return stagingPrefix + hex.EncodeToString(nonce[:]), nil
}

func stage(parent *os.File) (*os.File, string, error) {
	name, err := randomStage()
	if err != nil {
		return nil, "", err
	}
	if err = unix.Mkdirat(int(parent.Fd()), name, 0700); err != nil {
		return nil, "", err
	}
	directory, err := pinnedOpen(int(parent.Fd()), name, unix.O_PATH|unix.O_DIRECTORY, 0)
	if err != nil {
		_ = unix.Unlinkat(int(parent.Fd()), name, unix.AT_REMOVEDIR)
	}
	return directory, name, err
}

func (f mountedFS) stagingRoot() (*os.File, error) {
	if !f.exactNames {
		if err := unix.Mkdirat(f.root, privateStageName, 0700); err != nil && !errors.Is(err, os.ErrExist) {
			return nil, err
		}
	}
	directory, err := pinnedOpen(f.root, privateStageName, unix.O_RDONLY|unix.O_DIRECTORY, 0)
	if err != nil {
		return nil, err
	}
	var info unix.Stat_t
	if err = unix.Fstat(int(directory.Fd()), &info); err != nil || info.Uid != uint32(os.Geteuid()) || info.Mode&0777 != 0700 {
		directory.Close()
		if err == nil {
			err = os.ErrPermission
		}
		return nil, err
	}
	if f.exactNames {
		descriptor, err := readXattr(int(directory.Fd()), "system.smb3_ntsd")
		if err != nil || len(descriptor) < 20 || binary.LittleEndian.Uint16(descriptor[2:4])&0x1000 == 0 ||
			f.stageFingerprint == nil || sha256.Sum256(descriptor) != *f.stageFingerprint {
			directory.Close()
			return nil, os.ErrPermission
		}
	}
	return directory, nil
}

func (f mountedFS) Create(ctx context.Context, name string, body io.ReadCloser, opts *webdav.CreateOptions) (*webdav.FileInfo, bool, error) {
	parent, leaf, err := f.mutableParent(name)
	if err != nil {
		return nil, false, err
	}
	defer parent.Close()
	if opts.IfMatch.IsSet() || (opts.IfNoneMatch.IsSet() && !opts.IfNoneMatch.IsWildcard()) {
		return nil, false, webdav.NewHTTPError(http.StatusPreconditionFailed, os.ErrPermission)
	}
	flags := uint(0)
	created := false
	mode := uint64(0644)
	existing, err := pinnedEntry(int(parent.Fd()), leaf)
	if err == nil {
		defer existing.fd.Close()
		if opts.IfNoneMatch.IsWildcard() {
			return nil, false, webdav.NewHTTPError(http.StatusPreconditionFailed, os.ErrExist)
		}
		if existing.info.IsDir() {
			return nil, false, webdav.NewHTTPError(http.StatusConflict, os.ErrExist)
		}
		if f.exactNames {
			if err := exactName(parent, leaf); err != nil {
				return nil, false, davError(err)
			}
		}
		if err := unix.Faccessat2(int(existing.fd.Fd()), "", unix.W_OK, unix.AT_EACCESS|unix.AT_EMPTY_PATH); err != nil {
			return nil, false, davError(err)
		}
		mode = uint64(existing.info.Mode().Perm())
	} else if errors.Is(err, os.ErrNotExist) {
		created = true
		flags = unix.RENAME_NOREPLACE
	} else {
		return nil, false, davError(err)
	}
	if opts.IfNoneMatch.IsWildcard() {
		flags = unix.RENAME_NOREPLACE
	}
	staging, err := f.stagingRoot()
	if err != nil {
		return nil, false, davError(err)
	}
	defer staging.Close()
	temporary, temporaryName, err := stage(staging)
	if err != nil {
		return nil, false, davError(err)
	}
	defer cleanupStage(staging, temporary, temporaryName)
	file, err := pinnedOpen(int(temporary.Fd()), "payload", unix.O_WRONLY|unix.O_CREAT|unix.O_EXCL, mode)
	if err != nil {
		return nil, false, davError(err)
	}
	info, err := finishStageFile(file, body, func() error {
		if created || f.exactNames {
			return nil
		}
		return preserveReplacementMetadata(existing.fd, file, f.exactNames)
	})
	if err != nil {
		return nil, false, davError(err)
	}
	if err := ctx.Err(); err != nil {
		return nil, false, err
	}
	if !created {
		current, err := pinnedEntry(int(parent.Fd()), leaf)
		if err != nil {
			return nil, false, davError(err)
		}
		same := os.SameFile(existing.info, current.info)
		current.fd.Close()
		if !same {
			return nil, false, webdav.NewHTTPError(http.StatusPreconditionFailed, os.ErrPermission)
		}
	}
	if f.exactNames {
		relative, err := f.relative(name)
		if err != nil {
			return nil, false, err
		}
		payload, err := pinnedOpen(int(temporary.Fd()), "payload", unix.O_RDONLY, 0)
		if err != nil {
			return nil, false, davError(err)
		}
		defer payload.Close()
		args := []string{"create", relative}
		if !created {
			var native unix.Stat_t
			if err := unix.Fstat(int(existing.fd.Fd()), &native); err != nil || native.Ino == 0 {
				return nil, false, webdav.NewHTTPError(http.StatusConflict, errors.New("Desktop target identity unavailable"))
			}
			args = []string{"edit", strconv.FormatUint(native.Ino, 10), relative}
		}
		if err := f.runDesktopSMB(ctx, payload, args...); err != nil {
			return nil, false, err
		}
		verified, err := f.Stat(ctx, name)
		if err != nil {
			return nil, false, webdav.NewHTTPError(http.StatusBadGateway, errors.New("Desktop SMB write was acknowledged but readback failed"))
		}
		return verified, created, nil
	}
	if err := unix.Renameat2(int(temporary.Fd()), "payload", int(parent.Fd()), leaf, flags); err != nil {
		return nil, false, davError(err)
	}
	metadata := fileInfo(name, info)
	return &metadata, created, nil
}

func (f mountedFS) runDesktopSMB(ctx context.Context, source *os.File, args ...string) error {
	stage, err := f.stagingRoot()
	if err != nil {
		return davError(err)
	}
	defer stage.Close()
	args = append([]string{"/app/desktop_smb_put.py"}, args...)
	cmd := exec.CommandContext(ctx, "/usr/local/bin/python3.12", args...)
	cmd.ExtraFiles = []*os.File{stage}
	cmd.Env = []string{
		"PYTHONDONTWRITEBYTECODE=1",
		"HOLDINGS_DESKTOP_SMB_PROFILE=" + os.Getenv("HOLDINGS_DESKTOP_SMB_PROFILE"),
		"HOLDINGS_DESKTOP_VERIFIED_SOURCE=" + f.mount.smbSource,
		"HOLDINGS_DESKTOP_VERIFIED_USER=" + f.mount.smbUser,
		"HOLDINGS_DESKTOP_VERIFIED_DOMAIN=" + f.mount.smbDomain,
	}
	if source != nil {
		cmd.Stdin = source
	}
	if err := cmd.Run(); err != nil {
		var exit *exec.ExitError
		if errors.As(err, &exit) && exit.ExitCode() == 25 {
			return webdav.NewHTTPError(http.StatusConflict, errors.New("Desktop SMB write was rejected before publication"))
		}
		return webdav.NewHTTPError(http.StatusBadGateway, errors.New("Desktop SMB write outcome is uncertain; refresh before retrying"))
	}
	return nil
}

func (f mountedFS) Mkdir(ctx context.Context, name string) error {
	parent, leaf, err := f.mutableParent(name)
	if err != nil {
		return err
	}
	defer parent.Close()
	return davError(unix.Mkdirat(int(parent.Fd()), leaf, 0755))
}

func (f mountedFS) RemoveAll(ctx context.Context, name string, opts *webdav.RemoveAllOptions) error {
	parent, leaf, err := f.mutableParent(name)
	if err != nil {
		return err
	}
	defer parent.Close()
	if opts.IfMatch.IsSet() || opts.IfNoneMatch.IsSet() {
		return webdav.NewHTTPError(http.StatusPreconditionFailed, os.ErrPermission)
	}
	if f.exactNames {
		if err := exactName(parent, leaf); err != nil {
			return davError(err)
		}
	}
	return deleteEntry(ctx, parent, leaf, name)
}

func deleteEntry(ctx context.Context, parent *os.File, leaf, href string) error {
	report := func(err error) error {
		if err == nil || href == "" {
			return err
		}
		return webdav.NewHrefError(href, davError(err))
	}
	if err := ctx.Err(); err != nil {
		return report(err)
	}
	entry, err := pinnedEntry(int(parent.Fd()), leaf)
	if err != nil {
		return report(err)
	}
	defer entry.fd.Close()
	flags := 0
	if entry.info.IsDir() {
		reader, err := readPinned(entry)
		if err != nil {
			return report(err)
		}
		defer reader.Close()
		var failures error
		for {
			children, readErr := reader.ReadDir(64)
			for _, child := range children {
				childHref := ""
				if href != "" {
					childHref = path.Join(href, child.Name())
				}
				failures = errors.Join(failures, deleteEntry(ctx, entry.fd, child.Name(), childHref))
			}
			if err := ctx.Err(); err != nil {
				return errors.Join(failures, report(err))
			}
			if errors.Is(readErr, io.EOF) {
				break
			}
			if readErr != nil {
				return errors.Join(failures, report(readErr))
			}
		}
		// DAV DELETE may partially succeed. Leave the collection in place
		// and report each failed descendant without claiming atomicity.
		if failures != nil {
			return failures
		}
		flags = unix.AT_REMOVEDIR
	}
	return report(unix.Unlinkat(int(parent.Fd()), leaf, flags))
}

func cleanupStage(parent, directory *os.File, name string) {
	defer directory.Close()
	// Only remove this request's generated staging tree.
	_ = deleteEntry(context.Background(), directory, "payload", "")
	_ = unix.Unlinkat(int(parent.Fd()), name, unix.AT_REMOVEDIR)
}

func (f mountedFS) Move(ctx context.Context, name, dest string, opts *webdav.MoveOptions) (bool, error) {
	if pathOverlap(name, dest) {
		return false, webdav.NewHTTPError(http.StatusForbidden, os.ErrPermission)
	}
	srcParent, srcLeaf, err := f.mutableParent(name)
	if err != nil {
		return false, err
	}
	defer srcParent.Close()
	dstParent, dstLeaf, err := f.mutableParent(dest)
	if err != nil {
		return false, err
	}
	defer dstParent.Close()
	if f.exactNames {
		if err := exactName(srcParent, srcLeaf); err != nil {
			return false, davError(err)
		}
	}
	source, err := pinnedEntry(int(srcParent.Fd()), srcLeaf)
	if err != nil {
		return false, davError(err)
	}
	defer source.fd.Close()
	if err := ctx.Err(); err != nil {
		return false, err
	}
	err = unix.Renameat2(int(srcParent.Fd()), srcLeaf, int(dstParent.Fd()), dstLeaf, unix.RENAME_NOREPLACE)
	return err == nil, davError(err)
}

func (f mountedFS) Copy(ctx context.Context, name, dest string, opts *webdav.CopyOptions) (bool, error) {
	if pathOverlap(name, dest) {
		return false, webdav.NewHTTPError(http.StatusForbidden, os.ErrPermission)
	}
	src, err := f.relative(name)
	if err != nil {
		return false, err
	}
	source, err := f.resource(src)
	if err != nil {
		return false, davError(err)
	}
	defer source.fd.Close()
	if f.exactNames {
		target, err := f.relative(dest)
		if err != nil {
			return false, err
		}
		action := "copy"
		if source.info.IsDir() {
			if opts.NoRecursive {
				action = "copy-directory"
			} else {
				action = "copy-tree"
			}
		}
		if err := f.runDesktopSMB(ctx, nil, action, src, target); err != nil {
			return false, err
		}
		return true, nil
	}
	dstParent, dstLeaf, err := f.mutableParent(dest)
	if err != nil {
		return false, err
	}
	defer dstParent.Close()
	staging, err := f.stagingRoot()
	if err != nil {
		return false, davError(err)
	}
	defer staging.Close()
	temporary, temporaryName, err := stage(staging)
	if err != nil {
		return false, davError(err)
	}
	defer cleanupStage(staging, temporary, temporaryName)
	if err = copyEntry(ctx, source, temporary, "payload", !opts.NoRecursive); err != nil {
		return false, davError(err)
	}
	if err := ctx.Err(); err != nil {
		return false, err
	}
	err = unix.Renameat2(int(temporary.Fd()), "payload", int(dstParent.Fd()), dstLeaf, unix.RENAME_NOREPLACE)
	return err == nil, davError(err)
}

func copyEntry(ctx context.Context, source davEntry, destination *os.File, leaf string, recursive bool) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	if source.info.IsDir() {
		if err := unix.Mkdirat(int(destination.Fd()), leaf, uint32(source.info.Mode().Perm())|0700); err != nil {
			return err
		}
		if !recursive {
			return nil
		}
		reader, err := readPinned(source)
		if err != nil {
			return err
		}
		defer reader.Close()
		subdir, err := pinnedOpen(int(destination.Fd()), leaf, unix.O_PATH|unix.O_DIRECTORY, 0)
		if err != nil {
			return err
		}
		defer subdir.Close()
		for {
			entries, readErr := reader.ReadDir(64)
			for _, item := range entries {
				if strings.HasPrefix(strings.ToLower(item.Name()), stagingPrefix) {
					continue
				}
				child, err := pinnedEntry(int(source.fd.Fd()), item.Name())
				if err != nil {
					return err
				}
				err = copyEntry(ctx, child, subdir, item.Name(), true)
				child.fd.Close()
				if err != nil {
					return err
				}
			}
			if errors.Is(readErr, io.EOF) {
				return nil
			}
			if readErr != nil {
				return readErr
			}
		}
	}
	in, err := readPinned(source)
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := pinnedOpen(int(destination.Fd()), leaf, unix.O_WRONLY|unix.O_CREAT|unix.O_EXCL, uint64(source.info.Mode().Perm()))
	if err != nil {
		return err
	}
	_, err = finishStageFile(out, in, nil)
	return err
}

func finishStageFile(file *os.File, body io.Reader, metadata func() error) (os.FileInfo, error) {
	if _, err := io.Copy(file, body); err != nil {
		return nil, errors.Join(err, file.Close())
	}
	if metadata != nil {
		if err := metadata(); err != nil {
			return nil, errors.Join(err, file.Close())
		}
	}
	if err := file.Sync(); err != nil {
		return nil, errors.Join(err, file.Close())
	}
	info, err := file.Stat()
	return info, errors.Join(err, file.Close())
}

func pathOverlap(source, target string) bool {
	first := strings.Split(path.Clean(source), "/")
	second := strings.Split(path.Clean(target), "/")
	for index := 0; index < min(len(first), len(second)); index++ {
		if !strings.EqualFold(first[index], second[index]) {
			return false
		}
	}
	return true
}

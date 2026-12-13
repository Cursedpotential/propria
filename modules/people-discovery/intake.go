package main

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"strings"
	"time"
)

type watchedSource struct {
	info      fs.FileInfo
	completed bool
	delay     int
}

func watchMount(ctx context.Context, dir string, interval time.Duration, sink func(context.Context, LoadedSource) error, report func(BatchResult, error)) {
	if report == nil {
		return
	}
	if dir == "" || interval <= 0 || sink == nil {
		report(BatchResult{}, errors.New("watch requires a configured mount, positive interval and source sink"))
		return
	}
	ticker := time.NewTicker(interval)
	defer ticker.Stop()

	previous := make(map[string]watchedSource)
	for ctx.Err() == nil {
		previous = scanWatchMount(ctx, dir, previous, sink, report)
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
	}
}

func scanWatchMount(ctx context.Context, dir string, previous map[string]watchedSource, sink func(context.Context, LoadedSource) error, report func(BatchResult, error)) map[string]watchedSource {
	root, err := os.OpenRoot(dir)
	if err != nil {
		report(BatchResult{}, errors.New("configured watch mount is unavailable"))
		return previous
	}
	defer root.Close()

	current := make(map[string]watchedSource)
	ready := []string{}
	err = fs.WalkDir(root.FS(), ".", func(relative string, entry fs.DirEntry, walkErr error) error {
		if err := ctx.Err(); err != nil {
			return err
		}
		if walkErr != nil {
			return walkErr
		}
		if !entry.Type().IsRegular() {
			return nil
		}
		info, err := root.Lstat(filepath.FromSlash(relative))
		if errors.Is(err, fs.ErrNotExist) {
			return nil
		}
		if err != nil {
			return err
		}
		if !info.Mode().IsRegular() {
			return nil
		}
		old, exists := previous[relative]
		if !exists || !sameBatchFile(old.info, info) {
			current[relative] = watchedSource{info: info}
			return nil
		}
		if old.delay > 0 {
			old.delay--
		} else if !old.completed {
			ready = append(ready, relative)
		}
		current[relative] = old
		return nil
	})
	if err != nil {
		if ctx.Err() == nil {
			report(BatchResult{}, errors.New("could not scan configured watch mount"))
		}
		return previous
	}
	if len(ready) == 0 {
		return current
	}
	persist := func(ctx context.Context, source LoadedSource) error {
		info, err := root.Lstat(filepath.FromSlash(source.Path))
		if err != nil || !sameBatchFile(current[source.Path].info, info) {
			return errors.New("watched source changed during ingestion")
		}
		source.Path = path.Join("watch", source.Path)
		return sink(ctx, source)
	}
	batch, err := runBatchRoot(ctx, root, ready, persist)
	for index := range batch.Files {
		file := &batch.Files[index]
		state := current[file.Path]
		switch file.Status {
		case "ingested", "unchanged":
			state.completed = true
		default:
			// A transient read or write failure can be retried without
			// opening the same unchanged file on every poll.
			state.delay = 4
		}
		current[file.Path] = state
		file.Path = path.Join("watch", file.Path)
	}
	if ctx.Err() == nil {
		report(batch, err)
	}
	return current
}

func ingestUpload(ctx context.Context, uploadsDir, name string, body io.Reader, sink func(context.Context, LoadedSource) error) (BatchResult, error) {
	if uploadsDir == "" || body == nil || sink == nil {
		return BatchResult{}, errors.New("upload requires configured storage, a body and a source sink")
	}
	if name == "." || !filepath.IsLocal(name) || !fs.ValidPath(name) || strings.ContainsAny(name, "/\\:\x00") {
		return BatchResult{}, errors.New("upload filename must be a single safe path component")
	}
	fail := func(relative, digest, message string) (BatchResult, error) {
		return BatchResult{Files: []BatchFileResult{{Path: relative, SHA256: digest, Status: "failed", Error: message}}}, ctx.Err()
	}
	if err := ctx.Err(); err != nil {
		return BatchResult{}, err
	}
	if err := os.MkdirAll(uploadsDir, 0o700); err != nil {
		return fail(name, "", "could not initialize upload storage")
	}
	root, err := os.OpenRoot(uploadsDir)
	if err != nil {
		return fail(name, "", "could not open upload storage")
	}
	defer root.Close()

	stagingName := ".incoming-" + rand.Text()
	staging, err := root.OpenFile(stagingName, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return fail(name, "", "could not stage upload")
	}
	defer root.Remove(stagingName)
	hasher := sha256.New()
	size, copyErr := io.Copy(io.MultiWriter(staging, hasher), intakeReader{ctx: ctx, reader: body})
	var syncErr error
	if copyErr == nil {
		syncErr = staging.Sync()
	}
	closeErr := staging.Close()
	if copyErr != nil || syncErr != nil || closeErr != nil {
		return fail(name, "", "could not receive complete upload")
	}
	digest := fmt.Sprintf("%x", hasher.Sum(nil))
	stored := path.Join(digest, name)
	pinned := path.Join("upload", stored)
	if err := ctx.Err(); err != nil {
		return fail(pinned, digest, "upload interrupted before publication")
	}
	if err := root.Mkdir(digest, 0o700); err != nil && !errors.Is(err, fs.ErrExist) {
		return fail(pinned, digest, "could not allocate upload storage")
	}
	if err := checkBatchPath(root, digest); err != nil {
		return fail(pinned, digest, "upload storage path is invalid")
	}
	if err := root.Link(stagingName, filepath.FromSlash(stored)); err != nil {
		if !errors.Is(err, fs.ErrExist) {
			return fail(pinned, digest, "could not pin upload bytes")
		}
		if err := verifyUpload(ctx, root, stored, digest, size); err != nil {
			return fail(pinned, digest, "stored upload failed verification")
		}
	}
	if size > maxBatchDecodeBytes {
		return fail(pinned, digest, "original stored; source exceeds the 128 MiB decode limit")
	}

	batch, err := runBatchRoot(ctx, root, []string{stored}, func(ctx context.Context, source LoadedSource) error {
		if source.SHA256 != digest || source.Size != size {
			return errors.New("pinned upload bytes changed")
		}
		source.Path = pinned
		return sink(ctx, source)
	})
	for index := range batch.Files {
		batch.Files[index].Path = pinned
		batch.Files[index].SHA256 = digest
	}
	return batch, err
}

func verifyUpload(ctx context.Context, root *os.Root, relative, digest string, size int64) error {
	if err := checkBatchPath(root, relative); err != nil {
		return err
	}
	file, err := root.Open(filepath.FromSlash(relative))
	if err != nil {
		return err
	}
	defer file.Close()
	info, err := file.Stat()
	if err != nil || !info.Mode().IsRegular() || info.Size() != size {
		return errors.New("stored upload size or kind mismatch")
	}
	hasher := sha256.New()
	count, err := io.Copy(hasher, intakeReader{ctx: ctx, reader: file})
	if err != nil {
		return err
	}
	if count != size || fmt.Sprintf("%x", hasher.Sum(nil)) != digest {
		return errors.New("stored upload checksum mismatch")
	}
	return nil
}

type intakeReader struct {
	ctx    context.Context
	reader io.Reader
}

func (reader intakeReader) Read(data []byte) (int, error) {
	if err := reader.ctx.Err(); err != nil {
		return 0, err
	}
	return reader.reader.Read(data)
}

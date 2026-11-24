package sbv

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1, E1-ENGINE-DESIGN.md §2i; S1b: one shared attachments/ folder per
// package folder, each file stored once, layout approved by Matt 2026-11-16 02:02 and 02:08).

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"strconv"
	"strings"
	"sync"

	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// ContainerHomePrefix is the B2 prefix of every container's home (docs/OWNER-RULES.md: vault/propria-containers/<ctr_id>/).
const ContainerHomePrefix = "vault/propria-containers/"

// BesideSourceStorageClass names locators this sink returns.
const BesideSourceStorageClass = "b2_beside_source"

// OriginalXMLRangeStorageClass pins an MMS element to its immutable original object.
const OriginalXMLRangeStorageClass = "b2_original_xml_range"

// AttachmentsFolder is the folder, inside the package folder and next to the source XMLs, that holds every extracted part.
const AttachmentsFolder = "attachments"

// CreateOnlyStore writes one object only if its key is free, and accepts an identical replay. A conflict with
// different bytes must satisfy errors.Is(err, fs.ErrExist). derive/smsthreads.S3Store.PutIfAbsent satisfies it
// (If-None-Match: *, readback on conflict).
type CreateOnlyStore interface {
	PutIfAbsent(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, contentType string) error
}

// VersionedCreateOnlyStore is a CreateOnlyStore that also reports the object-store version of the stored bytes.
// The sink uses it when the store has it, so the wire entry can carry the version for a pinned read later.
// derive/smsthreads.S3Store.CreateOnlyVersioned satisfies it.
type VersionedCreateOnlyStore interface {
	CreateOnlyVersioned(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, contentType string) (string, error)
}

// RawRecordStore keeps the exact raw bytes of one streamed MMS record (a raw_record artifact). Raw records are not
// MMS parts, so they are never written beside the source; the caller decides where they live.
type RawRecordStore interface {
	StoreRawRecord(ctx context.Context, artifact parseonly.Artifact, stagedPath string) (parseonly.ArtifactLocator, error)
}

// OriginalXMLRecordStore references raw MMS bytes in the registered original without publishing a copy.
type OriginalXMLRecordStore struct {
	SourceRef, ProviderVersionID string
	ByteLength                   int64
}

func (s OriginalXMLRecordStore) StoreRawRecord(ctx context.Context, a parseonly.Artifact, _ string) (parseonly.ArtifactLocator, error) {
	if err := ctx.Err(); err != nil {
		return parseonly.ArtifactLocator{}, err
	}
	if a.RawByteStart == nil || *a.RawByteStart < 0 || a.ByteCount <= 0 || a.ByteCount > s.ByteLength-*a.RawByteStart ||
		s.ProviderVersionID == "" || s.ProviderVersionID == "null" || len(a.RawSHA256) != 64 {
		return parseonly.ArtifactLocator{}, errors.New("raw MMS element has no complete original byte range")
	}
	end := *a.RawByteStart + a.ByteCount
	return parseonly.ArtifactLocator{
		StorageClass: OriginalXMLRangeStorageClass, URI: s.SourceRef, VersionID: s.ProviderVersionID,
		ContentHash: a.RawSHA256, ByteStart: a.RawByteStart, ByteEnd: &end,
	}, nil
}

// storedPart is where one distinct file (by SHA-256) lives, and the version written.
type storedPart struct{ relative, version string }

// BesideSourceSink writes each decoded MMS part into the container's B2 home, beside the source file it came from,
// and remembers each part's path relative to the source file's folder (Matt, 2026-11-15 23:52: "mms will go next to
// the binary after indexing, Make sure there's a relative link"; 2026-11-16 02:02 and 02:08: an "attachments" folder
// right next to the source, part of the package because it is dependent, and "Do not want to be duplicating shit").
//
// Layout: <package folder>/attachments/<part file name>. The attachments folder is one per package folder and is
// shared by every XML in it, so two XMLs that carry the same image point to one file. A file is stored once: the
// same bytes (SHA-256) already stored by this sink are not written again, and the same name with the same bytes in
// B2 (written by an earlier XML) is a verified create-only replay, not a second copy. A different file with a name
// already taken gets the first 8 hex of its SHA-256 as a prefix. There is no per-record folder, because it would
// duplicate a shared image under every record that carries it; the record's own attachment entry (relative_path,
// sha256, version_id) is the link. The source must sit under vault/propria-containers/<ctr_id>/; anything else is
// refused, so nothing is ever written into an archive prefix.
//
// Hard rules: never split a file; never rip apart a dependent file structure. The attachments belong to the
// package of the XMLs that reference them and are never moved or written anywhere else.
//
// Known limit: the same bytes stored under two different names by two different XMLs cannot be seen without listing
// the folder, so they are stored twice; within one XML (one sink) identical bytes are always stored once.
//
// The deployed SMS activity supplies memory-backed scratch for the decoder's per-record spools. On a successful
// store the B2 locator identifies the exact verified attachment version, and the raw locator pins the original.
type BesideSourceSink struct {
	store   CreateOnlyStore
	raw     RawRecordStore
	scratch string
	scheme  string
	bucket  string
	folder  string

	mu       sync.Mutex
	attempts map[string]string
	nameSHA  map[string]string
	bySHA    map[string]storedPart
	relative map[string]storedPart
}

// NewBesideSourceSink binds the sink to one source object.
// Inputs: the source's object URI (b2://bucket/vault/propria-containers/<ctr>/.../<file>), an existing scratch root,
// a create-only store and an optional raw-record store. Outputs: the sink, or an error naming what is wrong.
// Effects: none (the scratch root must already exist). A package folder may hold several source XMLs: each gets its
// own sink and they share the folder's attachments/ folder.
func NewBesideSourceSink(sourceRef, scratchRoot string, store CreateOnlyStore, raw RawRecordStore) (*BesideSourceSink, error) {
	if store == nil && raw == nil {
		return nil, errors.New("beside-source sink needs a create-only object store")
	}
	uri, err := url.Parse(sourceRef)
	if err != nil || uri.Host == "" || uri.Scheme == "" {
		return nil, errors.New("beside-source sink needs the source's object URI")
	}
	key := strings.TrimPrefix(uri.Path, "/")
	rest := strings.TrimPrefix(key, ContainerHomePrefix)
	parts := strings.Split(rest, "/")
	if !strings.HasPrefix(key, ContainerHomePrefix) || len(parts) < 2 || parts[0] == "" || parts[len(parts)-1] == "" {
		return nil, fmt.Errorf("source %s is not in a container home (%s<ctr_id>/): MMS parts are written only beside a package that has moved into its container", sourceRef, ContainerHomePrefix)
	}
	info, err := os.Stat(scratchRoot)
	if err != nil || !info.IsDir() {
		return nil, errors.New("beside-source sink scratch root must exist")
	}
	return &BesideSourceSink{store: store, raw: raw, scratch: scratchRoot, scheme: uri.Scheme, bucket: uri.Host, folder: path.Dir(key),
		attempts: map[string]string{}, nameSHA: map[string]string{}, bySHA: map[string]storedPart{}, relative: map[string]storedPart{}}, nil
}

// ArtifactDir creates the attempt's private scratch directory (parseonly contract).
// Inputs: source association and attempt ID. Outputs: the directory. Effects: one new directory under scratch.
func (s *BesideSourceSink) ArtifactDir(ctx context.Context, source, attempt string) (string, error) {
	if err := ctx.Err(); err != nil {
		return "", err
	}
	if strings.TrimSpace(source) == "" || strings.TrimSpace(attempt) == "" {
		return "", errors.New("beside-source sink needs a source association and attempt")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	key := source + "\x00" + attempt
	if dir, ok := s.attempts[key]; ok {
		return dir, nil
	}
	dir, err := os.MkdirTemp(s.scratch, "sbv-beside-*")
	if err != nil {
		return "", errors.New("beside-source sink scratch unavailable")
	}
	s.attempts[key] = dir
	return dir, nil
}

// recordLocator turns SBV's source position into a folder name (element:12 -> element-12).
func recordLocator(pos string) string {
	return strings.Map(func(r rune) rune {
		if r < 32 || strings.ContainsRune(`<>:"/\|?*`, r) {
			return '-'
		}
		return r
	}, strings.TrimSpace(pos))
}

// partFileName returns the part's file name, sanitized for a key segment, falling back to part-<ordinal>.bin.
func partFileName(a parseonly.Artifact) string {
	name := path.Base(strings.ReplaceAll(strings.TrimSpace(a.OriginalName), "\\", "/"))
	if name == "" || name == "." || name == "/" {
		name = "part-" + strconv.FormatUint(a.AttachmentOrdinal, 10) + ".bin"
	}
	name = recordLocator(name)
	if name == "" || name == "." || name == ".." {
		name = "part-" + strconv.FormatUint(a.AttachmentOrdinal, 10) + ".bin"
	}
	return name
}

// put writes one part and returns the stored version when the store reports one. B2 verifies an existing key
// before reuse and pins a normal PUT to the returned version because the provider rejects conditional PUT.
func (s *BesideSourceSink) put(ctx context.Context, key string, file *os.File, size int64, contentType, digest string) (string, error) {
	if s.store == nil {
		return "", errors.New("MMS attachment object store is unavailable")
	}
	if _, err := file.Seek(0, io.SeekStart); err != nil {
		return "", errors.New("staged MMS part unreadable")
	}
	if store, ok := s.store.(smsthreads.S3Store); ok && s.scheme == "b2" {
		version, err := store.PutRecoveredVersion(ctx, s.bucket, key, file, size, contentType, digest, nil)
		if errors.Is(err, smsthreads.ErrRecoveredVersionMismatch) {
			return "", fs.ErrExist
		}
		return version, err
	}
	if versioned, ok := s.store.(VersionedCreateOnlyStore); ok {
		return versioned.CreateOnlyVersioned(ctx, s.bucket, key, file, size, contentType)
	}
	return "", s.store.PutIfAbsent(ctx, s.bucket, key, file, size, contentType)
}

// Store writes one staged artifact (parseonly contract). An MMS part goes into <package folder>/attachments/ in B2
// with a create-only write, once per distinct file; a raw record goes to the RawRecordStore.
// Inputs: the staged artifact. Outputs: the locator with the part's SHA-256, relative_path (attachments/<name>) and
// the stored B2 version ID (empty when the store reports none).
// Effects: at most one B2 PUT (none when this sink already stored the same bytes; a verified identical replay when
// an earlier XML stored the same name and bytes), then removal of the staged scratch file. A name taken by different
// bytes gets the first 8 hex of the new file's SHA-256 as a prefix. Never splits a file; never moves an attachment
// out of the package that references it.
func (s *BesideSourceSink) Store(ctx context.Context, a parseonly.Artifact) (parseonly.ArtifactLocator, error) {
	var empty parseonly.ArtifactLocator
	s.mu.Lock()
	dir, owned := s.attempts[a.SourceAssociation+"\x00"+a.AttemptID]
	s.mu.Unlock()
	if !owned {
		return empty, errors.New("beside-source sink does not own this attempt")
	}
	staged, err := filepath.Abs(a.StagedPath)
	if err != nil {
		return empty, errors.New("staged artifact path invalid")
	}
	if relative, err := filepath.Rel(dir, staged); err != nil || relative == ".." || strings.HasPrefix(relative, ".."+string(filepath.Separator)) || filepath.IsAbs(relative) {
		return empty, errors.New("staged artifact escaped its attempt directory")
	}
	info, err := os.Lstat(staged)
	if err != nil || !info.Mode().IsRegular() || info.Size() != a.ByteCount {
		return empty, errors.New("staged artifact is not the declared regular file")
	}
	switch a.Kind {
	case parseonly.ArtifactRawRecord:
		if s.raw == nil {
			return empty, errors.New("raw MMS record store is not configured")
		}
		locator, err := s.raw.StoreRawRecord(ctx, a, staged)
		if err != nil {
			return empty, err
		}
		removeStaged(staged)
		return locator, nil
	case parseonly.ArtifactAttachment:
	default:
		return empty, fmt.Errorf("unsupported SBV artifact kind %q", a.Kind)
	}
	if strings.TrimSpace(a.ParentSourcePos) == "" {
		return empty, errors.New("MMS part has no parent record locator")
	}
	file, err := os.Open(staged)
	if err != nil {
		return empty, errors.New("staged MMS part unreadable")
	}
	defer file.Close()
	hash := sha256.New()
	if _, err := io.Copy(hash, file); err != nil {
		return empty, errors.New("staged MMS part unreadable")
	}
	digest := hex.EncodeToString(hash.Sum(nil))

	s.mu.Lock()
	known, seen := s.bySHA[digest]
	s.mu.Unlock()
	if !seen {
		known, err = s.writeDistinct(ctx, file, digest, a)
		if err != nil {
			return empty, err
		}
	}
	s.mu.Lock()
	s.relative[relativeKey(a.ParentSourcePos, a.AttachmentOrdinal)] = known
	s.mu.Unlock()
	file.Close()
	removeStaged(staged)
	return parseonly.ArtifactLocator{StorageClass: BesideSourceStorageClass, URI: s.scheme + "://" + s.bucket + "/" + s.folder + "/" + known.relative,
		ContentHash: digest, RelativePath: known.relative, VersionID: known.version}, nil
}

// writeDistinct stores one file not yet stored by this sink: under its own name, or with an 8-hex SHA-256 prefix when
// that name holds different bytes. Inputs: the open staged file, its SHA-256 and the artifact. Outputs: where it lives.
// Effects: one or two create-only B2 writes; remembers the result so the same bytes are never written again.
func (s *BesideSourceSink) writeDistinct(ctx context.Context, file *os.File, digest string, a parseonly.Artifact) (storedPart, error) {
	name := partFileName(a)
	s.mu.Lock()
	taken, mine := s.nameSHA[name]
	s.mu.Unlock()
	contentType := strings.TrimSpace(a.MIME)
	if contentType == "" || contentType == "null" {
		contentType = "application/octet-stream"
	}
	candidates := []string{name, digest[:8] + "-" + name}
	if mine && taken != digest {
		candidates = candidates[1:]
	}
	var lastErr error
	for _, candidate := range candidates {
		version, err := s.put(ctx, s.folder+"/"+AttachmentsFolder+"/"+candidate, file, a.ByteCount, contentType, digest)
		if err == nil {
			part := storedPart{relative: AttachmentsFolder + "/" + candidate, version: version}
			s.mu.Lock()
			s.nameSHA[candidate] = digest
			s.bySHA[digest] = part
			s.mu.Unlock()
			return part, nil
		}
		lastErr = err
		if !errors.Is(err, fs.ErrExist) {
			break
		}
	}
	return storedPart{}, fmt.Errorf("write MMS part beside the source: %w", lastErr)
}

// removeStaged releases a transient spool after its bytes have a durable locator.
func removeStaged(staged string) {
	_ = os.Remove(staged)
}

func relativeKey(parentPos string, ordinal uint64) string {
	return parentPos + "#" + strconv.FormatUint(ordinal, 10)
}

// RelativePath returns where one stored MMS part sits, relative to the source file's folder.
// Inputs: the record's SBV source position and the part's ordinal. Outputs: for example "attachments/photo.jpg",
// and false when the part was not stored. Effects: none.
func (s *BesideSourceSink) RelativePath(parentPos string, ordinal uint64) (string, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	part, ok := s.relative[relativeKey(parentPos, ordinal)]
	return part.relative, ok
}

// VersionID returns the B2 version ID written for one stored MMS part ("" when the store reported none).
// Inputs: the record's SBV source position and the part's ordinal. Outputs: the version, and false when the part was
// not stored. Effects: none.
func (s *BesideSourceSink) VersionID(parentPos string, ordinal uint64) (string, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	part, ok := s.relative[relativeKey(parentPos, ordinal)]
	return part.version, ok
}

// finish removes an attempt's scratch directory: every part in it is already in B2 or was never valid, and every
// remaining spool is regenerable from the pinned B2 source.
func (s *BesideSourceSink) finish(source, attempt string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	key := source + "\x00" + attempt
	dir, ok := s.attempts[key]
	if !ok {
		return nil
	}
	delete(s.attempts, key)
	if err := os.RemoveAll(dir); err != nil {
		return fmt.Errorf("beside-source sink scratch cleanup: %w", err)
	}
	return nil
}

// CompleteAttempt ends a parse attempt (parseonly contract). Effects: removes the attempt's scratch directory.
func (s *BesideSourceSink) CompleteAttempt(_ context.Context, source, attempt string) error {
	return s.finish(source, attempt)
}

// QuarantineAttempt ends a failed parse attempt (parseonly contract). Parts already in B2 stay (create-only, so a
// re-run replays them exactly); the scratch directory is removed, since the source in B2 regenerates it.
func (s *BesideSourceSink) QuarantineAttempt(_ context.Context, source, attempt, _ string) error {
	return s.finish(source, attempt)
}

var _ parseonly.ImmutableArtifactSink = (*BesideSourceSink)(nil)

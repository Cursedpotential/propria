package sbv

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 S1, E1-ENGINE-DESIGN.md §2i; layout approved by Matt, E2).

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"strconv"
	"strings"
	"sync"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// ContainerHomePrefix is the B2 prefix of every container's home (docs/OWNER-RULES.md: vault/propria-containers/<ctr_id>/).
const ContainerHomePrefix = "vault/propria-containers/"

// BesideSourceStorageClass names locators this sink returns.
const BesideSourceStorageClass = "b2_beside_source"

// CreateOnlyStore writes one object only if its key is free, and accepts an identical replay.
// derive/smsthreads.S3Store.PutIfAbsent satisfies it (If-None-Match: *, readback on conflict).
type CreateOnlyStore interface {
	PutIfAbsent(ctx context.Context, bucket, key string, body io.ReadSeeker, size int64, contentType string) error
}

// RawRecordStore keeps the exact raw bytes of one streamed MMS record (a raw_record artifact). Raw records are not
// MMS parts, so they are never written beside the source; the caller decides where they live.
type RawRecordStore interface {
	StoreRawRecord(ctx context.Context, artifact parseonly.Artifact, stagedPath string) (parseonly.ArtifactLocator, error)
}

// BesideSourceSink writes each decoded MMS part into the container's B2 home, beside the source file it came from,
// and remembers each part's path relative to the source file's folder (Matt, 2026-11-15 23:52: "mms will go next to
// the binary after indexing, Make sure there's a relative link").
//
// Layout: <source folder>/<source stem>.attachments/<record locator>/<part file name>, where the record locator is
// SBV's source position with ":" written as "-" (element:12 -> element-12) and a part name repeated inside one
// record is prefixed with its ordinal. The source must sit under vault/propria-containers/<ctr_id>/; anything else
// is refused, so nothing is ever written into an archive prefix.
//
// STUB: SBV's decoder still writes each decoded part (and the raw MMS spool) to a local scratch file before Store
// is called, because parseonly.ImmutableArtifactSink hands over a StagedPath. The streaming fix belongs in the SBV
// fork (modules/forks/sbv: let the decoder hand Store an io.Reader so no part touches local disk). Until then this
// sink keeps at most one record's parts on scratch and removes each staged file as soon as B2 holds a verified copy.
// Tracked in the S1 report (2026-11-16).
type BesideSourceSink struct {
	store   CreateOnlyStore
	raw     RawRecordStore
	scratch string
	scheme  string
	bucket  string
	folder  string
	stem    string

	mu       sync.Mutex
	attempts map[string]string
	names    map[string]map[string]bool
	relative map[string]string
}

// NewBesideSourceSink binds the sink to one source object.
// Inputs: the source's object URI (b2://bucket/vault/propria-containers/<ctr>/.../<file>), an existing scratch root,
// a create-only store and an optional raw-record store. Outputs: the sink, or an error naming what is wrong.
// Effects: none (the scratch root must already exist).
func NewBesideSourceSink(sourceRef, scratchRoot string, store CreateOnlyStore, raw RawRecordStore) (*BesideSourceSink, error) {
	if store == nil {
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
	base := path.Base(key)
	stem := strings.TrimSuffix(base, path.Ext(base))
	if stem == "" {
		stem = base
	}
	info, err := os.Stat(scratchRoot)
	if err != nil || !info.IsDir() {
		return nil, errors.New("beside-source sink scratch root must exist")
	}
	return &BesideSourceSink{store: store, raw: raw, scratch: scratchRoot, scheme: uri.Scheme, bucket: uri.Host, folder: path.Dir(key), stem: stem,
		attempts: map[string]string{}, names: map[string]map[string]bool{}, relative: map[string]string{}}, nil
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

// partName returns the part's file name inside its record folder, prefixing the ordinal on a repeat.
func (s *BesideSourceSink) partName(locator string, a parseonly.Artifact) string {
	name := path.Base(strings.ReplaceAll(strings.TrimSpace(a.OriginalName), "\\", "/"))
	if name == "" || name == "." || name == "/" {
		name = "part-" + strconv.FormatUint(a.AttachmentOrdinal, 10) + ".bin"
	}
	name = recordLocator(name)
	used := s.names[locator]
	if used == nil {
		used = map[string]bool{}
		s.names[locator] = used
	}
	if used[name] {
		name = fmt.Sprintf("%03d-%s", a.AttachmentOrdinal, name)
	}
	used[name] = true
	return name
}

// Store writes one staged artifact (parseonly contract). An MMS part goes beside the source in B2 with a create-only
// write; a raw record goes to the RawRecordStore. Outputs: the locator with the part's SHA-256. Effects: one B2 PUT
// (or a verified identical replay), then removal of the staged scratch file.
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
	if _, err := file.Seek(0, io.SeekStart); err != nil {
		return empty, errors.New("staged MMS part unreadable")
	}
	locator := recordLocator(a.ParentSourcePos)
	if locator == "" {
		return empty, errors.New("MMS part has no parent record locator")
	}
	s.mu.Lock()
	name := s.partName(locator, a)
	s.mu.Unlock()
	relative := s.stem + ".attachments/" + locator + "/" + name
	key := s.folder + "/" + relative
	contentType := strings.TrimSpace(a.MIME)
	if contentType == "" || contentType == "null" {
		contentType = "application/octet-stream"
	}
	if err := s.store.PutIfAbsent(ctx, s.bucket, key, file, a.ByteCount, contentType); err != nil {
		return empty, fmt.Errorf("write MMS part beside the source: %w", err)
	}
	s.mu.Lock()
	s.relative[relativeKey(a.ParentSourcePos, a.AttachmentOrdinal)] = relative
	s.mu.Unlock()
	file.Close()
	removeStaged(staged)
	return parseonly.ArtifactLocator{StorageClass: BesideSourceStorageClass, URI: s.scheme + "://" + s.bucket + "/" + key, ContentHash: digest}, nil
}

// removeStaged removes a transient scratch file once its bytes are safely stored (see the STUB note on the type).
func removeStaged(staged string) {
	_ = os.Remove(staged)
}

func relativeKey(parentPos string, ordinal uint64) string {
	return parentPos + "#" + strconv.FormatUint(ordinal, 10)
}

// RelativePath returns where one stored MMS part sits, relative to the source file's folder.
// Inputs: the record's SBV source position and the part's ordinal. Outputs: for example
// "sms-20250218025955.attachments/element-12/photo.jpg", and false when the part was not stored. Effects: none.
func (s *BesideSourceSink) RelativePath(parentPos string, ordinal uint64) (string, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	relative, ok := s.relative[relativeKey(parentPos, ordinal)]
	return relative, ok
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

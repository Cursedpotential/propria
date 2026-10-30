package sbv

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

// ContextSelection binds every publication to the caller's exact authorized source selection.
// Inputs: authenticated refs. Outputs: backend request coordinates; effects: none.
type ContextSelection struct {
	MatterID     string `json:"matter_id"`
	UnitID       string `json:"unit_id"`
	OccurrenceID string `json:"occurrence_id"`
	VersionID    string `json:"version_id"`
	GenerationID string `json:"generation_id"`
	Mode         string `json:"mode"`
}

// ContextBackend sends bounded authenticated parser output to the existing backend.
// Inputs: configured URL/token and trusted subject. Outputs: decoded receipts.
// Effects: HTTP only; use from parsing Activities, never workflow code.
type ContextBackend struct {
	URL, Token, Subject string
	HTTP                *http.Client
}

// NewContextBackend validates explicit existing-service configuration without making requests.
// Inputs: URL, mounted token text and subject. Output: transport; effects: none.
func NewContextBackend(endpoint, token, subject string) (*ContextBackend, error) {
	u, err := url.Parse(endpoint)
	if err != nil || u.Host == "" || (u.Scheme != "http" && u.Scheme != "https") || u.User != nil || u.RawQuery != "" || u.Fragment != "" || strings.TrimSpace(subject) == "" || strings.TrimSpace(token) == "" {
		return nil, errors.New("SBV context backend configuration is incomplete")
	}
	return &ContextBackend{URL: strings.TrimRight(endpoint, "/"), Token: strings.TrimSpace(token), Subject: subject, HTTP: &http.Client{Timeout: 10 * time.Minute, CheckRedirect: func(*http.Request, []*http.Request) error { return errors.New("SBV context redirects forbidden") }}}, nil
}

// Call sends JSON or a bounded binary chunk and decodes one bounded receipt.
// Inputs: fixed operation path, body and result pointer. Outputs: HTTP/decode error.
// Effects: authenticated HTTP; errors omit bodies, tokens and private locators.
func (b *ContextBackend) Call(ctx context.Context, method, path string, body any, out any) error {
	var reader io.Reader
	contentType := "application/json"
	if chunk, ok := body.([]byte); ok {
		if len(chunk) > 1048576 {
			return errors.New("SBV attachment chunk exceeds bound")
		}
		reader = bytes.NewReader(chunk)
		contentType = "application/octet-stream"
	} else if body != nil {
		raw, err := json.Marshal(body)
		if err != nil {
			return errors.New("SBV context request encoding failed")
		}
		if len(raw) > 5*1024*1024 {
			return errors.New("SBV context request exceeds metadata bound")
		}
		reader = bytes.NewReader(raw)
	}
	req, err := http.NewRequestWithContext(ctx, method, b.URL+path, reader)
	if err != nil {
		return errors.New("SBV context request invalid")
	}
	req.Header.Set("Authorization", "Bearer "+b.Token)
	req.Header.Set("X-Propria-Subject", b.Subject)
	req.Header.Set("Content-Type", contentType)
	response, err := b.HTTP.Do(req)
	if err != nil {
		return errors.New("SBV context backend unavailable")
	}
	defer response.Body.Close()
	if response.StatusCode < 200 || response.StatusCode >= 300 {
		return fmt.Errorf("SBV context backend HTTP %d", response.StatusCode)
	}
	if out == nil {
		_, err = io.Copy(io.Discard, io.LimitReader(response.Body, 1048577))
		return err
	}
	limit := &io.LimitedReader{R: response.Body, N: 1048577}
	decoder := json.NewDecoder(limit)
	if err := decoder.Decode(out); err != nil {
		return errors.New("SBV context receipt invalid")
	}
	var trailing json.RawMessage
	if decoder.Decode(&trailing) != io.EOF || limit.N <= 0 {
		return errors.New("SBV context receipt exceeds bound or has trailing data")
	}
	return nil
}

// SurrealArtifactSink synchronously publishes streamed parse artifacts to hosted Surreal storage.
// Inputs: preprovisioned scratch root, exact selection and authenticated backend.
// Outputs: verified surrealfs locators. Effects: own scratch files and chunk uploads only.
type SurrealArtifactSink struct {
	root      string
	selection ContextSelection
	backend   *ContextBackend
	mu        sync.Mutex
	attempts  map[string]string
}

// NewSurrealArtifactSink claims no source path and creates no adjacent sidecars.
// Inputs: existing scratch root, selection, backend. Output: sink; effects: root validation.
func NewSurrealArtifactSink(root string, selection ContextSelection, backend *ContextBackend) (*SurrealArtifactSink, error) {
	absolute, err := filepath.Abs(root)
	if err != nil || root == "" {
		return nil, errors.New("SBV scratch root required")
	}
	if err := noSymlinks(absolute); err != nil {
		return nil, err
	}
	info, err := os.Lstat(absolute)
	if err != nil || !info.IsDir() {
		return nil, errors.New("SBV scratch root must be preprovisioned")
	}
	if backend == nil {
		return nil, errors.New("SBV artifact backend required")
	}
	return &SurrealArtifactSink{root: absolute, selection: selection, backend: backend, attempts: map[string]string{}}, nil
}
func noSymlinks(path string) error {
	for current := filepath.Clean(path); ; current = filepath.Dir(current) {
		info, err := os.Lstat(current)
		if err != nil {
			return errors.New("SBV scratch path unavailable")
		}
		if info.Mode()&os.ModeSymlink != 0 {
			return errors.New("SBV scratch symlink refused")
		}
		parent := filepath.Dir(current)
		if parent == current {
			break
		}
	}
	return nil
}
func attemptKey(source, attempt string) string {
	sum := sha256.Sum256([]byte(source + "\x00" + attempt))
	return hex.EncodeToString(sum[:])
}

// ArtifactDir exclusively creates one hashed source/attempt staging directory.
// Inputs: parser-owned source association and random attempt ID. Output: private directory.
// Effects: creates own directory; collisions and symlinks fail rather than sharing scratch.
func (s *SurrealArtifactSink) ArtifactDir(ctx context.Context, source, attempt string) (string, error) {
	if err := ctx.Err(); err != nil {
		return "", err
	}
	if source == "" || source != s.selection.VersionID || attempt == "" {
		return "", errors.New("SBV source and attempt required")
	}
	key := attemptKey(source, attempt)
	s.mu.Lock()
	defer s.mu.Unlock()
	if path, ok := s.attempts[key]; ok {
		return path, nil
	}
	if err := noSymlinks(s.root); err != nil {
		return "", err
	}
	path := filepath.Join(s.root, "sbv-"+key)
	if err := os.Mkdir(path, 0700); err != nil {
		return "", errors.New("SBV attempt staging collision or unavailable")
	}
	s.attempts[key] = path
	return path, nil
}

// Store uploads one exact regular staged file in one-MiB chunks and verifies every receipt.
// Inputs: parseonly artifact identity and file. Output: hosted immutable locator.
// Effects: synchronous file reads and uploads; completion verifies full digest independently.
func (s *SurrealArtifactSink) Store(ctx context.Context, a parseonly.Artifact) (parseonly.ArtifactLocator, error) {
	var empty parseonly.ArtifactLocator
	s.mu.Lock()
	dir, owned := s.attempts[attemptKey(a.SourceAssociation, a.AttemptID)]
	s.mu.Unlock()
	if !owned {
		return empty, errors.New("SBV artifact attempt is not owned")
	}
	path, err := filepath.Abs(a.StagedPath)
	if err != nil {
		return empty, errors.New("SBV artifact path invalid")
	}
	relative, err := filepath.Rel(dir, path)
	if err != nil || relative == "." || relative == ".." || strings.HasPrefix(relative, ".."+string(filepath.Separator)) || filepath.IsAbs(relative) {
		return empty, errors.New("SBV artifact escaped attempt directory")
	}
	if err := noSymlinks(path); err != nil {
		return empty, err
	}
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() || info.Size() != a.ByteCount {
		return empty, errors.New("SBV artifact byte count or regular file changed")
	}
	rooted, err := os.OpenRoot(dir)
	if err != nil {
		return empty, errors.New("SBV artifact root unavailable")
	}
	defer rooted.Close()
	file, err := rooted.Open(relative)
	if err != nil {
		return empty, errors.New("SBV artifact file unavailable")
	}
	defer file.Close()
	opened, err := file.Stat()
	if err != nil || !os.SameFile(info, opened) {
		return empty, errors.New("SBV artifact identity changed")
	}
	var begin struct {
		ID         string `json:"attachment_id"`
		ChunkBytes int    `json:"chunk_bytes"`
	}
	request := map[string]any{"selection": s.selection, "kind": string(a.Kind), "parent_native_id": a.ParentSourcePos, "attachment_ordinal": a.AttachmentOrdinal, "original_name": a.OriginalName, "mime": a.MIME, "byte_count": a.ByteCount}
	if err := s.backend.Call(ctx, http.MethodPost, "/context/attachments/begin", request, &begin); err != nil {
		return empty, err
	}
	if begin.ID == "" || strings.ContainsAny(begin.ID, "/\\?#") || begin.ChunkBytes != 1048576 {
		return empty, errors.New("SBV attachment begin receipt differs")
	}
	digest := sha256.New()
	buffer := make([]byte, 1048576)
	var count, total int64
	for {
		if err := ctx.Err(); err != nil {
			return empty, err
		}
		n, readErr := io.ReadFull(file, buffer)
		if n > 0 {
			chunk := buffer[:n]
			digest.Write(chunk)
			sum := sha256.Sum256(chunk)
			var receipt struct {
				Index int64  `json:"index"`
				Bytes int    `json:"bytes"`
				SHA   string `json:"sha256"`
			}
			if err := s.backend.Call(ctx, http.MethodPut, fmt.Sprintf("/context/attachments/%s/chunks/%d", begin.ID, count), chunk, &receipt); err != nil {
				return empty, err
			}
			if receipt.Index != count || receipt.Bytes != n || receipt.SHA != hex.EncodeToString(sum[:]) {
				return empty, errors.New("SBV attachment chunk readback differs")
			}
			count++
			total += int64(n)
		}
		if readErr == io.EOF || readErr == io.ErrUnexpectedEOF {
			break
		}
		if readErr != nil {
			return empty, errors.New("SBV artifact file read failed")
		}
	}
	if total != a.ByteCount {
		return empty, errors.New("SBV artifact length changed during publication")
	}
	sha := hex.EncodeToString(digest.Sum(nil))
	var complete struct {
		URI   string `json:"uri"`
		SHA   string `json:"sha256"`
		Bytes int64  `json:"byte_count"`
		ID    string `json:"attachment_id"`
	}
	if err := s.backend.Call(ctx, http.MethodPost, "/context/attachments/"+begin.ID+"/complete", map[string]any{"sha256": sha, "byte_count": total, "chunk_count": count}, &complete); err != nil {
		return empty, err
	}
	if complete.ID != begin.ID || complete.Bytes != total || complete.SHA != sha || !strings.HasPrefix(complete.URI, "surrealfs+chunks:///") {
		return empty, errors.New("SBV attachment complete readback differs")
	}
	return parseonly.ArtifactLocator{StorageClass: "surrealfs_chunked", URI: complete.URI, ContentHash: sha}, nil
}

func (s *SurrealArtifactSink) quarantine(source, attempt string) error {
	key := attemptKey(source, attempt)
	s.mu.Lock()
	defer s.mu.Unlock()
	dir, ok := s.attempts[key]
	if !ok {
		return nil
	}
	if err := noSymlinks(dir); err != nil {
		return err
	}
	quarantine := filepath.Join(s.root, "to_be_deleted")
	if err := os.Mkdir(quarantine, 0700); err != nil && !os.IsExist(err) {
		return errors.New("SBV quarantine directory unavailable")
	}
	if err := noSymlinks(quarantine); err != nil {
		return err
	}
	if err := os.Rename(dir, filepath.Join(quarantine, filepath.Base(dir))); err != nil {
		return errors.New("SBV attempt quarantine move failed")
	}
	delete(s.attempts, key)
	return nil
}

// CompleteAttempt preserves completed scratch files in the owner-only deletion quarantine.
// Inputs: source/attempt IDs. Output: move error; effects: moves only an owned attempt directory.
func (s *SurrealArtifactSink) CompleteAttempt(_ context.Context, source, attempt string) error {
	return s.quarantine(source, attempt)
}

// QuarantineAttempt retains failed or partial scratch output without publishing readiness.
// Inputs: source/attempt IDs and diagnostic reason. Output: move error; effects: own-directory move only.
func (s *SurrealArtifactSink) QuarantineAttempt(_ context.Context, source, attempt, reason string) error {
	return s.quarantine(source, attempt)
}

var _ parseonly.ImmutableArtifactSink = (*SurrealArtifactSink)(nil)

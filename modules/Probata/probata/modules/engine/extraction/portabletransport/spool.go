// Package portabletransport supplies bounded exact-version transport for portable AI packages.
// Inputs: existing VersionStore and explicit scratch policy; outputs: seekable leases.
// Effects: exact-version reads and retained scratch files; never chooses production destinations.
package portabletransport

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"strings"

	"github.com/Cursedpotential/probata/engine/humancontext"
)

var safeID = regexp.MustCompile(`^[A-Za-z0-9:_-]{1,160}$`)
var digestID = regexp.MustCompile(`^[a-f0-9]{64}$`)

// Source pins provider bytes without imposing an original-source hashing gate.
// Inputs/outputs: native coordinates, version, size and optional known derivative hash.
// Effects: none. Choose exact provider versions over mutable latest-object reads.
type Source struct {
	Provider string `json:"provider,omitempty"`
	Bucket   string `json:"bucket"`
	Key      string `json:"key"`
	Version  string `json:"version"`
	Bytes    int64  `json:"bytes"`
	SHA256   string `json:"sha256,omitempty"`
}

// Policy bounds retained spool space per operation, including interrupted attempts.
// Inputs/outputs: explicit root, byte ceiling and attempt slots. Effects: none.
// Choose on an owner-bound shared volume; exhaustion requires owner-managed retention handling.
type Policy struct {
	Root     string
	MaxBytes int64
	Attempts int
}

// Lease is a compact immutable completed-spool receipt, usable after worker restart.
// Inputs/outputs: operation/source pin, path and transport checksum. Effects: none.
// Choose for seekable ZIP reads on the configured shared volume.
type Lease struct {
	Operation string `json:"operation"`
	Source    Source `json:"source"`
	Path      string `json:"path"`
	SHA256    string `json:"sha256"`
}

// Spool reuses the native source reader and retains failed writes without deletion.
// Inputs: explicit configuration. Outputs: leases. Effects occur only in Materialize/Open.
type Spool struct {
	Source humancontext.SourceOpener
	Policy Policy
}

// validate rejects ambiguous references and unbounded policies before any remote read.
// Inputs: operation/source. Outputs: error. Effects: none; choose at every lease boundary.
func (s Spool) validate(operation string, source Source) error {
	if err := validateSource(operation, source, s.Policy.MaxBytes); err != nil {
		return err
	}
	if s.Policy.MaxBytes <= 0 || s.Policy.MaxBytes > 64<<20 || s.Policy.Attempts < 1 || s.Policy.Attempts > 8 || !filepath.IsAbs(s.Policy.Root) {
		return errors.New("explicit bounded spool policy required")
	}
	return nil
}

// validateSource checks reference bounds without filesystem-dependent workflow decisions.
// Inputs: operation/source/ceiling; output: error; effects: none. Choose before dispatch or I/O.
func validateSource(operation string, source Source, ceiling int64) error {
	if !safeID.MatchString(operation) || source.Bucket == "" || len(source.Bucket) > 255 || strings.ContainsAny(source.Bucket, "/\\?#@:\x00\r\n") || source.Key == "" || len(source.Key) > 4096 || path.Clean(source.Key) != source.Key || strings.HasPrefix(source.Key, "/") || strings.HasPrefix(source.Key, "../") || source.Key == ".." || strings.ContainsAny(source.Key, "\\\x00\r\n") || source.Version == "" || source.Version == "null" || len(source.Version) > 2048 || source.Bytes < 0 || source.Bytes > ceiling || (source.SHA256 != "" && !digestID.MatchString(source.SHA256)) {
		return errors.New("invalid exact-version spool request")
	}
	return nil
}

// confinedDir creates a trusted path only after rejecting links in every existing ancestor.
// Inputs: absolute directory. Outputs: error. Effects: directory creation only.
// Choose inside a private worker-owned root, not an attacker-writable shared directory.
func confinedDir(dir string) error {
	dir = filepath.Clean(dir)
	parent := filepath.Dir(dir)
	if parent != dir {
		if err := confinedDir(parent); err != nil {
			return err
		}
	}
	st, err := os.Lstat(dir)
	if os.IsNotExist(err) {
		err = os.Mkdir(dir, 0700)
		if err == nil {
			return nil
		}
		st, err = os.Lstat(dir)
	}
	if err != nil {
		return err
	}
	if !st.IsDir() || st.Mode()&os.ModeSymlink != 0 {
		return errors.New("spool ancestor is not a regular directory")
	}
	return nil
}

// sum names retained derived bytes; inputs: bytes; outputs: lowercase digest; effects: none.
func sum(raw []byte) string { h := sha256.Sum256(raw); return hex.EncodeToString(h[:]) }

// directory scopes all attempt slots to a stable operation without interpreting its text as a path.
// Inputs: operation. Output: configured child path. Effects: none; choose before local I/O.
func (s Spool) directory(operation string) string {
	return filepath.Join(s.Policy.Root, sum([]byte(operation)))
}

// readRegular rejects links and bounds metadata reads; inputs: path/limit; outputs: bytes; effects: read.
func readRegular(name string, limit int64) ([]byte, error) {
	st, err := os.Lstat(name)
	if err != nil {
		return nil, err
	}
	if !st.Mode().IsRegular() || st.Size() > limit {
		return nil, errors.New("invalid retained file")
	}
	f, err := os.Open(name)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	raw, err := io.ReadAll(io.LimitReader(f, limit+1))
	if int64(len(raw)) > limit {
		return nil, errors.New("retained file exceeds bound")
	}
	return raw, err
}

// syncDir persists publication directory entries; inputs: directory; output: error; effects: fsync.
// Choose on the server filesystem after immutable hardlink publication.
func syncDir(dir string) error {
	f, e := os.Open(dir)
	if e != nil {
		return e
	}
	defer f.Close()
	return f.Sync()
}

// retain publishes small immutable metadata through a synced content-addressed pending file.
// Inputs: path/bytes. Output: error. Effects: additive files/hardlink, never overwrite or delete.
func retain(name string, raw []byte) error {
	if prior, e := readRegular(name, int64(len(raw))+1); e == nil {
		if string(prior) != string(raw) {
			return errors.New("immutable binding differs")
		}
		return nil
	} else if !os.IsNotExist(e) {
		return e
	}
	var pending string
	var f *os.File
	var e error
	ready := false
	for i := 0; i < 3; i++ {
		// Slots depend on the output name, not caller-controlled payload hashes.
		pending = fmt.Sprintf("%s.%d.pending", name, i)
		f, e = os.OpenFile(pending, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
		if e != nil {
			if !os.IsExist(e) {
				return e
			}
			prior, re := readRegular(pending, int64(len(raw))+1)
			if re != nil || string(prior) != string(raw) {
				continue
			}
			f, e = os.Open(pending)
			if e != nil {
				return e
			}
			e = f.Sync()
			f.Close()
			if e != nil {
				return e
			}
			ready = true
			break
		}
		_, e = f.Write(raw)
		if e == nil {
			e = f.Sync()
		}
		ce := f.Close()
		if e == nil {
			e = ce
		}
		if e != nil {
			return e
		}
		ready = true
		break
	}
	if !ready {
		return errors.New("retained metadata attempt budget exhausted")
	}
	if e = os.Link(pending, name); e != nil {
		prior, re := readRegular(name, int64(len(raw))+1)
		if re != nil || string(prior) != string(raw) {
			return errors.New("concurrent immutable publication differs")
		}
	}
	return syncDir(filepath.Dir(name))
}

// copyBounded reads exactly the declared version length and checks cancellation between reads.
// Inputs: context, stream, writer, size. Outputs: transport digest. Effects: streamed read/write only.
func copyBounded(ctx context.Context, src io.Reader, dst io.Writer, size int64) (string, error) {
	h := sha256.New()
	w := io.MultiWriter(dst, h)
	buf := make([]byte, 64<<10)
	var n int64
	for {
		if err := ctx.Err(); err != nil {
			return "", err
		}
		want := int64(len(buf))
		if size-n+1 < want {
			want = size - n + 1
		}
		got, e := src.Read(buf[:want])
		if got > 0 {
			n += int64(got)
			if n > size {
				return "", errors.New("version exceeds declared bytes")
			}
			if _, err := w.Write(buf[:got]); err != nil {
				return "", err
			}
		}
		if e == io.EOF {
			break
		}
		if e != nil {
			return "", e
		}
		if got == 0 {
			return "", io.ErrNoProgress
		}
	}
	if n != size {
		return "", errors.New("version shorter than declared bytes")
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

// Materialize retains one exact provider version as a seekable, restart-readable lease.
// Inputs: operation and source; outputs: compact lease. Effects: bounded GET and immutable scratch writes.
// Retries reuse a verified completed lease; partial attempts consume bounded slots and are retained.
func (s Spool) Materialize(ctx context.Context, operation string, source Source) (Lease, error) {
	if e := s.validate(operation, source); e != nil {
		return Lease{}, e
	}
	if e := ctx.Err(); e != nil {
		return Lease{}, e
	}
	dir := s.directory(operation)
	if e := confinedDir(dir); e != nil {
		return Lease{}, e
	}
	binding, _ := json.Marshal(struct {
		Operation string
		Source    Source
		MaxBytes  int64
		Attempts  int
	}{operation, source, s.Policy.MaxBytes, s.Policy.Attempts})
	if e := retain(filepath.Join(dir, "binding.json"), binding); e != nil {
		return Lease{}, e
	}
	if raw, e := readRegular(filepath.Join(dir, "lease.json"), 16384); e == nil {
		var l Lease
		if json.Unmarshal(raw, &l) != nil || l.Operation != operation || l.Source != source {
			return Lease{}, errors.New("lease binding differs")
		}
		f, e := s.Open(ctx, l)
		if e == nil {
			e = f.Close()
		}
		return l, e
	} else if !os.IsNotExist(e) {
		return Lease{}, e
	}
	if s.Source == nil || source.Provider == "" {
		return Lease{}, errors.New("native version store is unbound")
	}
	var f *os.File
	var err error
	for i := 0; i < s.Policy.Attempts; i++ {
		f, err = os.OpenFile(filepath.Join(dir, fmt.Sprintf("attempt-%d", i)), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
		if err == nil {
			break
		}
		if !os.IsExist(err) {
			return Lease{}, err
		}
	}
	if err != nil {
		return Lease{}, errors.New("retained spool attempt budget exhausted")
	}
	name := f.Name()
	defer f.Close()
	locator := url.URL{Scheme: source.Provider, Host: source.Bucket, Path: "/" + source.Key}
	stream, _, err := s.Source.Open(ctx, humancontext.Source{
		SourceRef: locator.String(), ProviderVersionID: source.Version, ByteLength: source.Bytes,
	})
	if err != nil {
		return Lease{}, errors.New("exact provider version unavailable")
	}
	digest, err := copyBounded(ctx, stream, f, source.Bytes)
	closeErr := stream.Close()
	if err == nil {
		err = closeErr
	}
	if err != nil {
		return Lease{}, err
	}
	if source.SHA256 != "" && source.SHA256 != digest {
		return Lease{}, errors.New("known derivative checksum differs")
	}
	if err = f.Sync(); err != nil {
		return Lease{}, err
	}
	if err = f.Close(); err != nil {
		return Lease{}, err
	}
	l := Lease{Operation: operation, Source: source, Path: filepath.Join(dir, "body-"+digest), SHA256: digest}
	if err = os.Link(name, l.Path); err != nil && !os.IsExist(err) {
		return Lease{}, err
	}
	check, err := s.Open(ctx, l)
	if err != nil {
		return Lease{}, err
	}
	check.Close()
	raw, _ := json.Marshal(l)
	if err = retain(filepath.Join(dir, "lease.json"), raw); err != nil {
		return Lease{}, err
	}
	return l, nil
}

// Open independently verifies a completed local spool and rewinds it for ReaderAt/Seek consumers.
// Inputs: exact lease. Outputs: caller-owned file. Effects: bounded local read only.
// Choose before U03 retained ZIP processing; never accept an arbitrary caller path.
func (s Spool) Open(ctx context.Context, l Lease) (*os.File, error) {
	if e := s.validate(l.Operation, l.Source); e != nil {
		return nil, e
	}
	if !digestID.MatchString(l.SHA256) || l.Path != filepath.Join(s.directory(l.Operation), "body-"+l.SHA256) {
		return nil, errors.New("lease path differs")
	}
	if e := confinedDir(filepath.Dir(l.Path)); e != nil {
		return nil, e
	}
	expected, _ := json.Marshal(struct {
		Operation string
		Source    Source
		MaxBytes  int64
		Attempts  int
	}{l.Operation, l.Source, s.Policy.MaxBytes, s.Policy.Attempts})
	bound, err := readRegular(filepath.Join(s.directory(l.Operation), "binding.json"), 16384)
	if err != nil || string(bound) != string(expected) {
		return nil, errors.New("spool source or policy binding differs")
	}
	st, e := os.Lstat(l.Path)
	if e != nil {
		return nil, e
	}
	if !st.Mode().IsRegular() || st.Size() != l.Source.Bytes {
		return nil, errors.New("lease file differs")
	}
	f, e := os.Open(l.Path)
	if e != nil {
		return nil, e
	}
	hash, e := copyBounded(ctx, f, io.Discard, l.Source.Bytes)
	if e != nil || hash != l.SHA256 || (l.Source.SHA256 != "" && hash != l.Source.SHA256) {
		f.Close()
		return nil, errors.New("lease readback differs")
	}
	if _, e = f.Seek(0, io.SeekStart); e != nil {
		f.Close()
		return nil, e
	}
	return f, nil
}

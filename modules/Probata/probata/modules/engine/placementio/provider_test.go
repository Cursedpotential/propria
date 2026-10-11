package placementio

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
	"sync"
	"testing"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	s3types "github.com/aws/aws-sdk-go-v2/service/s3/types"
)

type fakeObjects struct {
	bytes         []byte
	version       string
	metadata      map[string]string
	puts          int
	lost          bool
	wrongGET      bool
	headErr       error
	delayed       bool
	retryAttempts int
}

// HeadObject returns the synthetic current version or a provider failure without touching a network.
func (f *fakeObjects) HeadObject(_ context.Context, in *s3.HeadObjectInput, _ ...func(*s3.Options)) (*s3.HeadObjectOutput, error) {
	if f.headErr != nil {
		return nil, f.headErr
	}
	if f.version == "" {
		return nil, &s3types.NotFound{}
	}
	return &s3.HeadObjectOutput{VersionId: aws.String(f.version), Metadata: f.metadata}, nil
}

// GetObject returns a synthetic pinned stream and can simulate a provider returning the wrong version.
func (f *fakeObjects) GetObject(_ context.Context, in *s3.GetObjectInput, _ ...func(*s3.Options)) (*s3.GetObjectOutput, error) {
	if aws.ToString(in.VersionId) != f.version {
		return nil, &s3types.NoSuchKey{}
	}
	v := f.version
	if f.wrongGET {
		v = "wrong-version"
	}
	return &s3.GetObjectOutput{VersionId: aws.String(v), Body: io.NopCloser(bytes.NewReader(f.bytes))}, nil
}

// PutObject records synthetic versioned writes and optionally loses the successful response.
func (f *fakeObjects) PutObject(_ context.Context, in *s3.PutObjectInput, opts ...func(*s3.Options)) (*s3.PutObjectOutput, error) {
	f.puts++
	cfg := s3.Options{}
	for _, option := range opts {
		option(&cfg)
	}
	if cfg.Retryer != nil {
		f.retryAttempts = cfg.Retryer.MaxAttempts()
	}
	f.bytes, _ = io.ReadAll(in.Body)
	f.metadata = in.Metadata
	if f.delayed {
		return nil, errors.New("remote outcome delayed")
	}
	f.version = "new-version"
	if f.lost {
		return nil, errors.New("response lost")
	}
	return &s3.PutObjectOutput{VersionId: aws.String(f.version)}, nil
}

// providerFixture preserves all generated transport scratch for owner inspection instead of deleting it.
func providerFixture(t *testing.T) (*Provider, *fakeObjects, placement.Location, string) {
	t.Helper()
	dir, err := os.MkdirTemp(os.Getenv("TEMP"), "probata-placement-provider-")
	if err != nil {
		t.Fatal(err)
	}
	t.Log("preserved synthetic fixture:", dir)
	data := []byte("synthetic source\n")
	hash := sha256.Sum256(data)
	digest := hex.EncodeToString(hash[:])
	source := &fakeObjects{bytes: data, version: "source-version"}
	dest := &fakeObjects{}
	var mapMu sync.Mutex
	locks := map[string]*sync.Mutex{}
	intents := map[string]string{}
	p := &Provider{Stores: map[string]ObjectAPI{"b2": dest, "s3": source}, ScratchRoot: dir, MaxBytes: 1024, Lock: func(_ context.Context, key string, f func() error) error {
		mapMu.Lock()
		mu := locks[key]
		if mu == nil {
			mu = &sync.Mutex{}
			locks[key] = mu
		}
		mapMu.Unlock()
		mu.Lock()
		defer mu.Unlock()
		return f()
	}, ClaimWrite: func(_ context.Context, token string, loc placement.Location, digest string, size int64) (bool, error) {
		key, _ := json.Marshal(loc)
		raw, _ := json.Marshal([]any{token, loc, digest, size})
		if old, exists := intents[string(key)]; exists {
			if old != string(raw) {
				return false, placement.ErrConflict
			}
			return false, nil
		}
		intents[string(key)] = string(raw)
		return true, nil
	}}
	return p, dest, placement.Location{Provider: "s3", Bucket: "source", Key: "original", VersionID: "source-version"}, digest
}

// TestCopyOwnershipAndLostResponse verifies operation ownership and exact-version recovery without blind recopy.
func TestCopyOwnershipAndLostResponse(t *testing.T) {
	p, d, s, digest := providerFixture(t)
	d.lost = true
	dest := placement.Location{Provider: "b2", Bucket: "vault", Key: "SourceCorpus/documents/unit/original"}
	pin, err := p.Copy(context.Background(), s, dest, "operation-member", digest, int64(len("synthetic source\n")))
	if err != nil || pin.VersionID != "new-version" || d.puts != 1 || d.retryAttempts != 1 {
		t.Fatalf("copy: %+v %v puts=%d", pin, err, d.puts)
	}
	_, err = p.Copy(context.Background(), s, dest, "operation-member", digest, int64(len("synthetic source\n")))
	if err != nil || d.puts != 1 {
		t.Fatal("recovery recopied", err, d.puts)
	}
	_, err = p.Copy(context.Background(), s, dest, "foreign-operation", digest, int64(len("synthetic source\n")))
	if !errors.Is(err, placement.ErrConflict) || d.puts != 1 {
		t.Fatal("foreign equal bytes adopted", err)
	}
	entries, _ := os.ReadDir(filepath.Join(p.ScratchRoot, "to_be_deleted"))
	if len(entries) != 1 {
		t.Fatal("scratch not preserved")
	}
}

// TestCopyRejectsBadSourceAndWrongVersion checks bytes before writing and rejects unpinned provider reads.
func TestCopyRejectsBadSourceAndWrongVersion(t *testing.T) {
	p, d, s, digest := providerFixture(t)
	dest := placement.Location{Provider: "b2", Bucket: "vault", Key: "target"}
	_, err := p.Copy(context.Background(), s, dest, "operation", digest, 2)
	if !errors.Is(err, placement.ErrConflict) || d.puts != 0 {
		t.Fatal("bad length wrote destination", err)
	}
	source := p.Stores["s3"].(*fakeObjects)
	source.wrongGET = true
	if _, err = p.Open(context.Background(), s); !errors.Is(err, placement.ErrConflict) {
		t.Fatal("wrong returned version admitted")
	}
	d.headErr = errors.New("transport unavailable")
	if _, err = p.Head(context.Background(), dest); !errors.Is(err, placement.ErrUnavailable) {
		t.Fatal("outage reported as absence")
	}
}

// TestUploadSealLayout verifies the existing digest.source layout without moving the sealed landing object.
func TestUploadSealLayout(t *testing.T) {
	p, _, _, digest := providerFixture(t)
	p.UploadRoot = p.ScratchRoot
	name := filepath.Join(p.UploadRoot, "objects", "sha256", digest[:2], digest+".source")
	if err := os.MkdirAll(filepath.Dir(name), 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(name, []byte("synthetic source\n"), 0600); err != nil {
		t.Fatal(err)
	}
	loc := placement.Location{Provider: "upload", Key: digest, VersionID: digest}
	f, err := p.Open(context.Background(), loc)
	if err != nil {
		t.Fatal(err)
	}
	raw, _ := io.ReadAll(f)
	f.Close()
	if string(raw) != "synthetic source\n" {
		t.Fatal("wrong seal bytes")
	}
	if _, err = os.Stat(name); err != nil {
		t.Fatal("landing moved")
	}
}

// TestDelayedWriteOutcomeNeverRecopies preserves an uncertain intent until the original provider write becomes visible.
func TestDelayedWriteOutcomeNeverRecopies(t *testing.T) {
	p, d, s, digest := providerFixture(t)
	d.delayed = true
	dest := placement.Location{Provider: "b2", Bucket: "vault", Key: "delayed"}
	size := int64(len("synthetic source\n"))
	_, err := p.Copy(context.Background(), s, dest, "same-operation", digest, size)
	if !errors.Is(err, placement.ErrUnavailable) {
		t.Fatal(err)
	}
	_, err = p.Copy(context.Background(), s, dest, "same-operation", digest, size)
	var b *placement.Blocker
	if !errors.As(err, &b) || b.Code != "uncertain_write" || d.puts != 1 {
		t.Fatal("uncertain write recopied", err, d.puts)
	}
	_, err = p.Copy(context.Background(), s, dest, "another-operation", digest, size)
	if !errors.Is(err, placement.ErrConflict) || d.puts != 1 {
		t.Fatal("foreign intent recopied", err, d.puts)
	}
	d.version = "new-version"
	pin, err := p.Copy(context.Background(), s, dest, "same-operation", digest, size)
	if err != nil || pin.VersionID != "new-version" || d.puts != 1 {
		t.Fatal("visible owned version not reconciled", err)
	}
}

// TestCompetingOperationsSerializeDestination proves different operation tokens cannot write the same destination concurrently.
func TestCompetingOperationsSerializeDestination(t *testing.T) {
	p, d, s, digest := providerFixture(t)
	dest := placement.Location{Provider: "b2", Bucket: "vault", Key: "competing"}
	start := make(chan struct{})
	results := make(chan error, 2)
	for _, token := range []string{"operation-a", "operation-b"} {
		go func(token string) {
			<-start
			_, err := p.Copy(context.Background(), s, dest, token, digest, int64(len("synthetic source\n")))
			results <- err
		}(token)
	}
	close(start)
	a, b := <-results, <-results
	if d.puts != 1 || !((a == nil && errors.Is(b, placement.ErrConflict)) || (b == nil && errors.Is(a, placement.ErrConflict))) {
		t.Fatal("competing operations wrote twice", d.puts, a, b)
	}
}

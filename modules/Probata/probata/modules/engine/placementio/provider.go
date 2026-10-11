// Package placementio adapts existing upload seals and versioned object stores to shared placement.
// Inputs: configured stores, durable catalog locking and bounded scratch; outputs: exact retained pins.
// Effects: read originals, add new operation-owned B2 versions and preserve scratch; choose for ordinary-source placement only.
package placementio

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"

	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	s3types "github.com/aws/aws-sdk-go-v2/service/s3/types"
)

// ObjectAPI is the existing S3 client's bounded version-aware transport subset.
// Inputs: exact object coordinates; outputs: provider responses. Effects: storage I/O; choose injected clients for synthetic tests.
type ObjectAPI interface {
	HeadObject(context.Context, *s3.HeadObjectInput, ...func(*s3.Options)) (*s3.HeadObjectOutput, error)
	GetObject(context.Context, *s3.GetObjectInput, ...func(*s3.Options)) (*s3.GetObjectOutput, error)
	PutObject(context.Context, *s3.PutObjectInput, ...func(*s3.Options)) (*s3.PutObjectOutput, error)
}

// MemberLock serializes one reservation across worker processes using the existing catalog connection.
// Inputs: durable reservation token and bounded effect; outputs: effect error. Effects: lock lifecycle; choose database locks rather than process mutexes in production.
type MemberLock func(context.Context, string, func() error) error

// Provider preserves originals while reconciling only operation-owned destination versions.
// Inputs: configured provider clients and absolute upload/scratch roots; outputs: placement.Provider. Effects: bounded storage I/O.
// MaxBytes explicitly bounds the supported single-PUT slice; larger objects remain unsupported until multipart support is added.
type Provider struct {
	Stores      map[string]ObjectAPI
	UploadRoot  string
	ScratchRoot string
	MaxBytes    int64
	Lock        MemberLock
	// ClaimWrite persists intent before PUT; false means a previous uncertain attempt must only reconcile.
	ClaimWrite func(context.Context, string, placement.Location, string, int64) (bool, error)
}

// Validate checks explicit provider, scratch and cross-process lock configuration without touching storage.
// Inputs: provider configuration; outputs: error. Effects: none; choose at construction before any placement request.
func (p *Provider) Validate() error {
	if p == nil || p.Stores["b2"] == nil || !filepath.IsAbs(p.ScratchRoot) || p.MaxBytes < 1 || p.MaxBytes > 5_000_000_000 || p.Lock == nil || p.ClaimWrite == nil {
		return errors.New("placement provider requires B2, absolute scratch, a bounded single-PUT size and durable member lock")
	}
	if p.UploadRoot != "" && !filepath.IsAbs(p.UploadRoot) {
		return errors.New("placement upload seal root must be absolute")
	}
	return nil
}

// Head returns an exact version pin or confirmed absence while preserving dependency failures.
// Inputs: configured object or sealed-upload locator; outputs: retained Location. Effects: one HEAD/stat; choose before collision review.
func (p *Provider) Head(ctx context.Context, loc placement.Location) (placement.Location, error) {
	if loc.Provider == "upload" {
		f, err := p.openUpload(ctx, loc)
		if err != nil {
			return loc, err
		}
		_ = f.Close()
		return loc, nil
	}
	client := p.Stores[loc.Provider]
	if client == nil {
		return loc, placement.ErrUnavailable
	}
	in := &s3.HeadObjectInput{Bucket: aws.String(loc.Bucket), Key: aws.String(loc.Key)}
	if loc.VersionID != "" {
		in.VersionId = aws.String(loc.VersionID)
	}
	out, err := client.HeadObject(ctx, in)
	if err != nil {
		return loc, providerError(err)
	}
	if out == nil {
		return loc, placement.ErrUnavailable
	}
	version := aws.ToString(out.VersionId)
	if !validVersion(version) || loc.VersionID != "" && version != loc.VersionID {
		return loc, placement.ErrConflict
	}
	loc.VersionID = version
	return loc, nil
}

// Open streams only the exact requested provider version or immutable upload seal.
// Inputs: retained pin; outputs: stream. Effects: GET/read only; choose over latest-key object reads.
func (p *Provider) Open(ctx context.Context, loc placement.Location) (io.ReadCloser, error) {
	if loc.Provider == "upload" {
		return p.openUpload(ctx, loc)
	}
	client := p.Stores[loc.Provider]
	if client == nil {
		return nil, placement.ErrUnavailable
	}
	if !validVersion(loc.VersionID) {
		return nil, placement.ErrConflict
	}
	out, err := client.GetObject(ctx, &s3.GetObjectInput{Bucket: aws.String(loc.Bucket), Key: aws.String(loc.Key), VersionId: aws.String(loc.VersionID)})
	if err != nil {
		return nil, providerError(err)
	}
	if out == nil || out.Body == nil {
		return nil, placement.ErrUnavailable
	}
	if aws.ToString(out.VersionId) != loc.VersionID {
		_ = out.Body.Close()
		return nil, placement.ErrConflict
	}
	return out.Body, nil
}

// Copy reconciles an operation-owned version before making at most one bounded add-only PUT under a durable lock.
// Inputs: exact source/destination, reservation token, digest and size; outputs: retained destination version.
// Effects: source read, preserved scratch and versioned B2 write; never rename originals or accept foreign equal bytes.
func (p *Provider) Copy(ctx context.Context, source, dest placement.Location, token, digest string, size int64) (placement.Location, error) {
	if err := p.Validate(); err != nil {
		return dest, err
	}
	if dest.Provider != "b2" || dest.VersionID != "" || token == "" || len(token) > 512 || size < 0 || size > p.MaxBytes || !validDigest(digest) {
		return dest, placement.ErrConflict
	}
	lockRaw, _ := json.Marshal([]string{dest.Provider, dest.Bucket, dest.Key})
	lockHash := sha256.Sum256(lockRaw)
	err := p.Lock(ctx, "destination-v1:"+hex.EncodeToString(lockHash[:]), func() (copyErr error) {
		owned, err := p.ownedVersion(ctx, dest, token, digest)
		if err == nil {
			dest = owned
			return nil
		}
		if !errors.Is(err, placement.ErrNotFound) {
			return err
		}
		stream, err := p.Open(ctx, source)
		if err != nil {
			return err
		}
		defer stream.Close()
		if err = os.MkdirAll(p.ScratchRoot, 0700); err != nil {
			return err
		}
		spool, err := os.CreateTemp(p.ScratchRoot, "placement-*.partial")
		if err != nil {
			return err
		}
		defer func() {
			closeErr := spool.Close()
			preserveErr := preserveScratch(p.ScratchRoot, spool.Name())
			if closeErr != nil || preserveErr != nil {
				copyErr = errors.Join(copyErr, &placement.Blocker{Code: "scratch_preservation", Message: "Transport scratch could not be safely quarantined; inspect durable operation status and resolve local storage before continuing", Action: "review-preserved-scratch", Cause: placement.ErrUnavailable})
			}
		}()
		hash := sha256.New()
		n, err := io.Copy(io.MultiWriter(spool, hash), io.LimitReader(&contextReader{ctx, stream}, size+1))
		if err != nil {
			return err
		}
		if n != size || hex.EncodeToString(hash.Sum(nil)) != digest {
			return placement.ErrConflict
		}
		if _, err = spool.Seek(0, io.SeekStart); err != nil {
			return err
		}
		first, claimErr := p.ClaimWrite(ctx, token, dest, digest, size)
		if claimErr != nil {
			return claimErr
		}
		if !first {
			return &placement.Blocker{Code: "uncertain_write", Message: "A previous destination write has no independently visible owned version yet; preserve this operation and reconcile its outcome before any further transfer", Action: "reconcile-uncertain-write", Cause: placement.ErrConflict}
		}
		out, putErr := p.Stores["b2"].PutObject(ctx, &s3.PutObjectInput{Bucket: aws.String(dest.Bucket), Key: aws.String(dest.Key), Body: spool, ContentLength: aws.Int64(size), ContentType: aws.String("application/octet-stream"), Metadata: map[string]string{"probata-placement": token, "probata-sha256": digest}}, func(o *s3.Options) { o.Retryer = aws.NopRetryer{} })
		if putErr != nil {
			// A lost response is recovered only by the operation's provider metadata. The service independently verifies its exact bytes.
			owned, readErr := p.ownedVersion(ctx, dest, token, digest)
			if readErr != nil {
				return placement.ErrUnavailable
			}
			dest = owned
			return nil
		}
		if out == nil || !validVersion(aws.ToString(out.VersionId)) {
			return placement.ErrUnavailable
		}
		dest.VersionID = aws.ToString(out.VersionId)
		return nil
	})
	return dest, err
}

// ownedVersion proves provider-side reservation ownership before reusing a previously attempted write.
// Inputs: destination and durable token/digest; outputs: exact version. Effects: HEAD only; choose for uncertain-copy recovery.
func (p *Provider) ownedVersion(ctx context.Context, dest placement.Location, token, digest string) (placement.Location, error) {
	out, err := p.Stores["b2"].HeadObject(ctx, &s3.HeadObjectInput{Bucket: aws.String(dest.Bucket), Key: aws.String(dest.Key)})
	if err != nil {
		return dest, providerError(err)
	}
	if out == nil {
		return dest, placement.ErrUnavailable
	}
	if out.Metadata["probata-placement"] != token || out.Metadata["probata-sha256"] != digest || !validVersion(aws.ToString(out.VersionId)) {
		return dest, placement.ErrConflict
	}
	dest.VersionID = aws.ToString(out.VersionId)
	return dest, nil
}

// openUpload opens a digest-addressed regular seal without hydrating or moving local originals.
// Inputs: upload pin; outputs: safe stream. Effects: local read only; choose only for the configured ingress seal root.
func (p *Provider) openUpload(ctx context.Context, loc placement.Location) (*os.File, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	if !filepath.IsAbs(p.UploadRoot) || loc.Bucket != "" || !validDigest(loc.Key) || loc.VersionID != loc.Key {
		return nil, placement.ErrConflict
	}
	name := filepath.Join(p.UploadRoot, "objects", "sha256", loc.Key[:2], loc.Key+".source")
	actual, err := filepath.EvalSymlinks(name)
	if errors.Is(err, os.ErrNotExist) {
		return nil, placement.ErrNotFound
	}
	if err != nil {
		return nil, placement.ErrUnavailable
	}
	if !strings.EqualFold(filepath.Clean(actual), filepath.Clean(name)) {
		return nil, placement.ErrConflict
	}
	info, err := os.Lstat(name)
	if err != nil {
		return nil, placement.ErrUnavailable
	}
	if !info.Mode().IsRegular() {
		return nil, placement.ErrConflict
	}
	f, err := os.Open(name)
	if err != nil {
		return nil, placement.ErrUnavailable
	}
	opened, err := f.Stat()
	if err != nil || !os.SameFile(info, opened) {
		_ = f.Close()
		return nil, placement.ErrConflict
	}
	return f, nil
}

// preserveScratch quarantines transport scratch instead of deleting files after a copy attempt.
// Inputs: configured scratch root and owned spool; outputs: error. Effects: scoped rename of generated scratch only.
func preserveScratch(root, name string) error {
	if filepath.Dir(name) != filepath.Clean(root) {
		return placement.ErrConflict
	}
	quarantine := filepath.Join(root, "to_be_deleted")
	if err := os.MkdirAll(quarantine, 0700); err != nil {
		return err
	}
	return os.Rename(name, filepath.Join(quarantine, filepath.Base(name)))
}

// providerError distinguishes confirmed absence from permission, transport and service failures.
// Inputs: SDK error; outputs: placement sentinel. Effects: none; choose rather than converting outages to missing objects.
func providerError(err error) error {
	var absent *s3types.NotFound
	var noKey *s3types.NoSuchKey
	if errors.As(err, &absent) || errors.As(err, &noKey) {
		return placement.ErrNotFound
	}
	return placement.ErrUnavailable
}

// validVersion admits one non-null retained provider version; inputs: version; outputs: validity; effects: none.
func validVersion(v string) bool {
	return v != "" && v != "null" && len(v) <= 2048 && !strings.ContainsAny(v, "\r\n\x00")
}

// validDigest admits a canonical lowercase SHA-256 input; inputs: digest; outputs: validity; effects: none.
func validDigest(v string) bool {
	b, err := hex.DecodeString(v)
	return err == nil && len(b) == sha256.Size && strings.ToLower(v) == v
}

// contextReader observes cancellation between transport reads; inputs: stream/context; outputs: bytes; effects: advances source stream only.
type contextReader struct {
	ctx    context.Context
	source io.Reader
}

// Read forwards one bounded stream read; inputs: buffer; outputs: bytes/error; effects: source read only.
func (r *contextReader) Read(b []byte) (int, error) {
	if err := r.ctx.Err(); err != nil {
		return 0, err
	}
	return r.source.Read(b)
}

var _ placement.Provider = (*Provider)(nil)

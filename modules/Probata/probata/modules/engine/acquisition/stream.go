package acquisition

// Streaming (copy-free) acquisition for the tool gateway (owner, 2026-11-04).
//
// Sources live in the bucket; a server never keeps its own copy of one. The
// streaming resolvers below read an object once to compute its SHA-256 and byte
// length and return an ImmutableAcquisition whose ObjectURI is the pinned
// bucket reference itself ("<scheme>://<bucket>/<key>?versionId=<v>"). Nothing
// is written to disk. Callers that need the bytes open that reference with an
// Opener and must re-verify the digest (toolgateway.materialize does), so an
// object that changed between acquisition and use fails closed.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-04.

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"

	"github.com/Cursedpotential/probata/engine/objectstores"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/proffer"
)

// storageClassObjectStore labels an acquisition that IS the bucket object: the
// retained original is the pinned provider version, not a server-side copy.
const storageClassObjectStore = "immutable_object_store"

// Opener returns the bytes of an acquisition's ObjectURI. It never verifies the
// digest; the caller does, because only the caller knows what it expects.
type Opener func(ctx context.Context, objectURI string) (io.ReadCloser, error)

// hashStream reads source to the end without storing it.
// Inputs: context and reader. Outputs: SHA-256, byte length, or a read/cancel error. Effects: consumes source.
func hashStream(ctx context.Context, source io.Reader) ([]byte, int64, error) {
	digest := sha256.New()
	n, err := sealCopy(ctx, digest, source)
	if err != nil {
		return nil, 0, err
	}
	return digest.Sum(nil), n, nil
}

// ObjectGetter is the one S3 call HashObjectVersion needs (*s3.Client and *LazyObjectClient satisfy it).
type ObjectGetter interface {
	GetObject(context.Context, *s3.GetObjectInput, ...func(*s3.Options)) (*s3.GetObjectOutput, error)
}

// progressReader reports the bytes read so far to onProgress every progressStep bytes and at the end.
type progressReader struct {
	source     io.Reader
	onProgress func(int64)
	read, next int64
}

const progressStep = 64 << 20

func (p *progressReader) Read(buffer []byte) (int, error) {
	n, err := p.source.Read(buffer)
	p.read += int64(n)
	if p.read >= p.next || err != nil {
		p.onProgress(p.read)
		p.next = p.read + progressStep
	}
	return n, err
}

// HashObjectVersion streams one exact object version through SHA-256 without keeping any of it.
// Inputs: a store client, bucket, key, the provider version (required: the hash belongs to that version) and an
// optional progress callback (bytes read so far, every 64 MiB; an Activity heartbeats with it). Outputs: the SHA-256
// and the byte length. Effects: one provider GET, read to the end and discarded. Errors when the provider serves a
// different version, or a length other than the one it announced. An empty object is hashed like any other (the
// streaming resolver refuses empty sources for acquisition; an uploaded folder can hold empty files). The same read
// and checks as newStreamingObjectStorageResolver, for one pinned version. Claude Code · Opus 5.5 · 2026-11-23 (task
// upload: the original-file hash of an uploaded object).
func HashObjectVersion(ctx context.Context, client ObjectGetter, bucket, key, versionID string, onProgress func(int64)) ([]byte, int64, error) {
	if client == nil {
		return nil, 0, errors.New("acquisition: object storage client is required")
	}
	if strings.TrimSpace(bucket) == "" || strings.TrimSpace(key) == "" || versionID == "" || versionID == "null" {
		return nil, 0, errors.New("acquisition: bucket, key and an exact version are required")
	}
	out, err := client.GetObject(ctx, &s3.GetObjectInput{Bucket: aws.String(bucket), Key: aws.String(key), VersionId: aws.String(versionID)})
	if err != nil {
		return nil, 0, fmt.Errorf("acquisition: fetch object %s/%s: %w", bucket, key, err)
	}
	defer out.Body.Close()
	if aws.ToString(out.VersionId) != versionID {
		return nil, 0, errors.New("acquisition: provider returned a different object version")
	}
	var source io.Reader = out.Body
	if onProgress != nil {
		source = &progressReader{source: out.Body, onProgress: onProgress, next: progressStep}
	}
	digest, length, err := hashStream(ctx, source)
	if err != nil {
		return nil, 0, fmt.Errorf("acquisition: read object %s/%s: %w", bucket, key, err)
	}
	if out.ContentLength != nil && *out.ContentLength != length {
		return nil, 0, fmt.Errorf("acquisition: object %s/%s reported %d bytes but %d were read", bucket, key, *out.ContentLength, length)
	}
	return digest, length, nil
}

// pinnedObjectURI is the bucket reference with the exact provider version, when the provider gave one.
func pinnedObjectURI(scheme, bucket, key, versionID string) string {
	base := string(objectStorageRef(scheme, bucket, key))
	if versionID == "" {
		return base
	}
	return base + "?versionId=" + url.QueryEscape(versionID)
}

// newStreamingObjectStorageResolver resolves "<scheme>://<bucket>/<key>[?versionId=v]" without a local copy.
// Inputs: scheme and S3 getter. Outputs: a resolver returning the pinned bucket URI, digest and length.
// Effects per call: one provider GET, streamed through a hasher and discarded.
func newStreamingObjectStorageResolver(scheme string, client objectStorageGetter) (platformpostgres.ImmutableAcquisitionResolver, error) {
	if client == nil {
		return nil, errors.New("acquisition: object storage client is required")
	}
	return func(ctx context.Context, ref proffer.Ref) (platformpostgres.ImmutableAcquisition, error) {
		if err := ctx.Err(); err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		bucket, key, err := parseObjectStorageRef(scheme, ref)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		versionID, err := objectStorageVersion(ref)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		input := &s3.GetObjectInput{Bucket: aws.String(bucket), Key: aws.String(key)}
		if versionID != "" {
			input.VersionId = aws.String(versionID)
		}
		out, err := client.GetObject(ctx, input)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: fetch %s object %s/%s: %w", scheme, bucket, key, err)
		}
		defer out.Body.Close()
		returned := aws.ToString(out.VersionId)
		if versionID != "" && returned != versionID {
			return platformpostgres.ImmutableAcquisition{}, errors.New("acquisition: provider returned a different object version")
		}
		digest, length, err := hashStream(ctx, out.Body)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: read %s object %s/%s: %w", scheme, bucket, key, err)
		}
		if length == 0 {
			return platformpostgres.ImmutableAcquisition{}, errors.New("acquisition: refusing an empty source")
		}
		if out.ContentLength != nil && *out.ContentLength != length {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf(
				"acquisition: %s object %s/%s reported %d bytes but %d were read", scheme, bucket, key, *out.ContentLength, length)
		}
		pin := versionID
		if pin == "" && returned != "null" {
			pin = returned
		}
		return platformpostgres.ImmutableAcquisition{
			StorageClass:  storageClassObjectStore,
			ObjectURI:     pinnedObjectURI(scheme, bucket, key, pin),
			ContentSHA256: digest,
			ByteLength:    length,
		}, nil
	}, nil
}

// StreamingObjectStoreResolvers builds a copy-free resolver per configured store plus one Opener for all of them.
// Inputs: configured stores (OBJECT_STORES_JSON) and the legacy per-provider credential paths (used only when
// stores is empty). Outputs: resolvers by scheme and an Opener for the URIs they return. Effects: none until used;
// credentials are read lazily so a bad file never stops the service starting.
// Pick this over ObjectStoreResolvers wherever the bytes are only needed transiently (the tool gateway).
func StreamingObjectStoreResolvers(stores objectstores.Stores, legacy map[string]string) (map[string]platformpostgres.ImmutableAcquisitionResolver, Opener, error) {
	if len(stores) == 0 {
		stores = objectstores.Stores{}
		for scheme, path := range legacy {
			if strings.TrimSpace(path) != "" {
				stores[scheme] = path
			}
		}
	}
	clients := map[string]objectStorageGetter{}
	resolvers := make(map[string]platformpostgres.ImmutableAcquisitionResolver, len(stores))
	for _, scheme := range stores.Schemes() {
		client := NewLazyObjectClient(scheme, stores[scheme])
		resolver, err := newStreamingObjectStorageResolver(scheme, client)
		if err != nil {
			return nil, nil, err
		}
		clients[strings.ToLower(scheme)] = client
		resolvers[scheme] = resolver
	}
	return resolvers, objectStoreOpener(clients), nil
}

// objectStoreOpener opens "<scheme>://<bucket>/<key>[?versionId=v]" with the matching store client.
func objectStoreOpener(clients map[string]objectStorageGetter) Opener {
	return func(ctx context.Context, objectURI string) (io.ReadCloser, error) {
		parsed, err := url.Parse(strings.TrimSpace(objectURI))
		if err != nil {
			return nil, fmt.Errorf("acquisition: parse object URI: %w", err)
		}
		scheme := strings.ToLower(parsed.Scheme)
		client, ok := clients[scheme]
		if !ok {
			return nil, fmt.Errorf("acquisition: no object store configured for scheme %q", scheme)
		}
		ref := proffer.Ref(objectURI)
		bucket, key, err := parseObjectStorageRef(scheme, ref)
		if err != nil {
			return nil, err
		}
		versionID, err := objectStorageVersion(ref)
		if err != nil {
			return nil, err
		}
		input := &s3.GetObjectInput{Bucket: aws.String(bucket), Key: aws.String(key)}
		if versionID != "" {
			input.VersionId = aws.String(versionID)
		}
		out, err := client.GetObject(ctx, input)
		if err != nil {
			return nil, fmt.Errorf("acquisition: open %s object %s/%s: %w", scheme, bucket, key, err)
		}
		return out.Body, nil
	}
}

// NewStreamingRemoteUploadResolver resolves "upload://<sha256-hex>" from the accepting host without a local copy.
// Inputs: origin base URL (the Proffer starter's object endpoint), byte bound, HTTP client.
// Outputs: a resolver returning an acquisition whose ObjectURI is the origin object URL, and an Opener for it.
// Effects per call: one GET streamed through a hasher; fails closed unless the digest equals the reference.
func NewStreamingRemoteUploadResolver(originURL string, maxBytes int64, client *http.Client) (platformpostgres.ImmutableAcquisitionResolver, Opener, error) {
	origin, err := url.Parse(strings.TrimSpace(originURL))
	if err != nil || (origin.Scheme != "http" && origin.Scheme != "https") || origin.Host == "" {
		return nil, nil, fmt.Errorf("acquisition: remote upload origin %q must be an http(s) URL", originURL)
	}
	if maxBytes <= 0 {
		return nil, nil, errors.New("acquisition: remote upload resolver needs a positive byte bound")
	}
	if client == nil {
		return nil, nil, errors.New("acquisition: remote upload resolver needs an HTTP client")
	}
	objectURL := func(digestHex string) string {
		return strings.TrimRight(origin.String(), "/") + UploadObjectPathPrefix + digestHex
	}
	get := func(ctx context.Context, target string) (io.ReadCloser, error) {
		req, err := http.NewRequestWithContext(ctx, http.MethodGet, target, nil)
		if err != nil {
			return nil, err
		}
		resp, err := client.Do(req)
		if err != nil {
			return nil, fmt.Errorf("acquisition: fetch uploaded object: %w", err)
		}
		if resp.StatusCode != http.StatusOK {
			resp.Body.Close()
			return nil, fmt.Errorf("acquisition: upload origin answered %d", resp.StatusCode)
		}
		return resp.Body, nil
	}
	resolver := func(ctx context.Context, ref proffer.Ref) (platformpostgres.ImmutableAcquisition, error) {
		digestHex, err := parseUploadRef(ref)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		wantDigest, err := hex.DecodeString(digestHex)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: decode uploaded object digest: %w", err)
		}
		target := objectURL(digestHex)
		body, err := get(ctx, target)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, err
		}
		defer body.Close()
		digest, length, err := hashStream(ctx, io.LimitReader(body, maxBytes+1))
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: read uploaded object %s: %w", digestHex, err)
		}
		if length > maxBytes {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: uploaded object exceeds %d bytes", maxBytes)
		}
		if string(digest) != string(wantDigest) {
			return platformpostgres.ImmutableAcquisition{}, errors.New("acquisition: uploaded object digest does not match its reference")
		}
		return platformpostgres.ImmutableAcquisition{
			StorageClass: storageClassObjectStore, ObjectURI: target, ContentSHA256: digest, ByteLength: length,
		}, nil
	}
	opener := func(ctx context.Context, objectURI string) (io.ReadCloser, error) {
		if !strings.HasPrefix(objectURI, strings.TrimRight(origin.String(), "/")+UploadObjectPathPrefix) {
			return nil, fmt.Errorf("acquisition: %q is not an object of this upload origin", objectURI)
		}
		return get(ctx, objectURI)
	}
	return resolver, opener, nil
}

// CombineOpeners routes an ObjectURI to the first opener whose prefix it carries.
// Inputs: prefix -> opener (prefix "s3-like" schemes as "b2://", origin URLs in full). Output: one Opener.
func CombineOpeners(byPrefix map[string]Opener) Opener {
	return func(ctx context.Context, objectURI string) (io.ReadCloser, error) {
		best := ""
		for prefix := range byPrefix {
			if strings.HasPrefix(strings.ToLower(objectURI), strings.ToLower(prefix)) && len(prefix) > len(best) {
				best = prefix
			}
		}
		if best == "" {
			return nil, fmt.Errorf("acquisition: no opener for %q", objectURI)
		}
		return byPrefix[best](ctx, objectURI)
	}
}

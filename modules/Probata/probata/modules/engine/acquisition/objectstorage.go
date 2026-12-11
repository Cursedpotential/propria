// Byline: Codex · GPT-5 · 2026-08-28 (object-storage acquisition resolver)
package acquisition

import (
	"context"
	"errors"
	"fmt"
	"net/url"
	"strings"

	"github.com/Cursedpotential/probata/engine/objectstores"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/credentials"
	"github.com/aws/aws-sdk-go-v2/service/s3"
)

// ObjectStorageConfig names one S3-compatible account the acquisition
// boundary is authorized to read from. Cloudflare R2 and Backblaze B2 both
// speak the S3 API, so the same struct and the same fetch path in this file
// serve either provider; only the endpoint, region, and credentials differ,
// and callers supply all three — nothing here is a compiled-in endpoint or
// credential. Zero-value fields fail validate() closed.
type ObjectStorageConfig struct {
	// Endpoint is the provider's S3-compatible endpoint, e.g.
	// "https://<accountid>.r2.cloudflarestorage.com" for R2 or
	// "https://s3.<region>.backblazeb2.com" for B2. Required.
	Endpoint string
	// Region is required by SigV4 signing even when the provider does not
	// use AWS regions; R2 accepts "auto".
	Region          string
	AccessKeyID     string
	SecretAccessKey string
	// SessionToken is optional; most R2/B2 static credentials do not use one.
	SessionToken string
	// UsePathStyle selects <endpoint>/<bucket>/<key> addressing instead of
	// <bucket>.<endpoint>/<key>. Both providers' own documentation
	// recommends path style; it also avoids requiring bucket-name-safe DNS
	// labels. Defaults to true via the provider constructors below.
	UsePathStyle bool
}

func (c ObjectStorageConfig) validate(label string) error {
	var problems []string
	if strings.TrimSpace(c.Endpoint) == "" {
		problems = append(problems, "endpoint is required")
	}
	if strings.TrimSpace(c.Region) == "" {
		problems = append(problems, "region is required")
	}
	if strings.TrimSpace(c.AccessKeyID) == "" {
		problems = append(problems, "access key id is required")
	}
	if strings.TrimSpace(c.SecretAccessKey) == "" {
		problems = append(problems, "secret access key is required")
	}
	if len(problems) > 0 {
		return fmt.Errorf("acquisition: %s object storage config invalid: %s", label, strings.Join(problems, "; "))
	}
	return nil
}

// objectStorageGetter is the minimal S3 surface this package depends on, so
// tests can substitute a fake client instead of a live bucket.
type objectStorageGetter interface {
	GetObject(context.Context, *s3.GetObjectInput, ...func(*s3.Options)) (*s3.GetObjectOutput, error)
}

// NewCloudflareR2AcquisitionResolver resolves acquisition references of the
// form "r2://<bucket>/<key>" against one Cloudflare R2 account and seals
// the fetched object into root using the same content-addressed layout
// every other resolver in this package uses.
func NewCloudflareR2AcquisitionResolver(root string, cfg ObjectStorageConfig) (platformpostgres.ImmutableAcquisitionResolver, error) {
	if err := cfg.validate("Cloudflare R2"); err != nil {
		return nil, err
	}
	if !cfg.UsePathStyle {
		cfg.UsePathStyle = true
	}
	return newObjectStorageAcquisitionResolver(root, "r2", newS3Client(cfg))
}

// NewBackblazeB2AcquisitionResolver resolves acquisition references of the
// form "b2://<bucket>/<key>" against one Backblaze B2 account's S3-
// compatible API endpoint, sealed identically to the R2 resolver above.
func NewBackblazeB2AcquisitionResolver(root string, cfg ObjectStorageConfig) (platformpostgres.ImmutableAcquisitionResolver, error) {
	if err := cfg.validate("Backblaze B2"); err != nil {
		return nil, err
	}
	if !cfg.UsePathStyle {
		cfg.UsePathStyle = true
	}
	return newObjectStorageAcquisitionResolver(root, "b2", newS3Client(cfg))
}

// NewObjectStoreResolver resolves "<scheme>://<bucket>/<key>" against any
// S3-compatible store. The scheme is whatever OBJECT_STORES_JSON calls the
// store; R2 and B2 are not special. (Claude Code · Fable 5.1 · 2026-09-20)
func NewObjectStoreResolver(root, scheme string, cfg ObjectStorageConfig) (platformpostgres.ImmutableAcquisitionResolver, error) {
	if err := cfg.validate("object store " + scheme); err != nil {
		return nil, err
	}
	if !cfg.UsePathStyle {
		cfg.UsePathStyle = true
	}
	return newObjectStorageAcquisitionResolver(root, scheme, newS3Client(cfg))
}

// ObjectStoreResolvers builds one resolver per configured store, sealing into
// root. legacy carries the pre-2026-09-20 per-provider variables
// (scheme -> credential path) and is used only when stores is empty, so a
// service whose compose file has not been updated keeps working.
func ObjectStoreResolvers(root string, stores objectstores.Stores, legacy map[string]string) (map[string]platformpostgres.ImmutableAcquisitionResolver, error) {
	if len(stores) == 0 {
		stores = objectstores.Stores{}
		for scheme, path := range legacy {
			if strings.TrimSpace(path) != "" {
				stores[scheme] = path
			}
		}
	}
	resolvers := make(map[string]platformpostgres.ImmutableAcquisitionResolver, len(stores))
	for _, scheme := range stores.Schemes() {
		// Credentials are read on first use so a bad file never stops the worker starting.
		credPath := stores[scheme]
		var (
			resolver platformpostgres.ImmutableAcquisitionResolver
			err      error
		)
		if strings.EqualFold(scheme, "gdrive") || isGDriveCredentialFile(credPath) {
			resolver, err = newLazyGDriveAcquisitionResolver(root, scheme, credPath)
		} else {
			resolver, err = newObjectStorageAcquisitionResolver(root, scheme, NewLazyObjectClient(scheme, credPath))
		}
		if err != nil {
			return nil, err
		}
		resolvers[scheme] = resolver
	}
	if _, ok := resolvers["gdrive"]; !ok && hasGDriveEnvConfig() {
		resolver, err := newLazyGDriveAcquisitionResolver(root, "gdrive", "")
		if err != nil {
			return nil, err
		}
		resolvers["gdrive"] = resolver
	}
	return resolvers, nil
}

// NewS3Client returns a path-style S3 client for one configured object store.
// It exists for units that WRITE derived objects beside a source (for example
// derive/smsthreads); acquisition itself stays read-only.
func NewS3Client(cfg ObjectStorageConfig) (*s3.Client, error) {
	if err := cfg.validate("object store"); err != nil {
		return nil, err
	}
	cfg.UsePathStyle = true
	return newS3Client(cfg), nil
}

func newS3Client(cfg ObjectStorageConfig) *s3.Client {
	awsCfg := aws.Config{
		Region: cfg.Region,
		Credentials: credentials.NewStaticCredentialsProvider(
			cfg.AccessKeyID, cfg.SecretAccessKey, cfg.SessionToken,
		),
	}
	endpoint := cfg.Endpoint
	usePathStyle := cfg.UsePathStyle
	return s3.NewFromConfig(awsCfg, func(o *s3.Options) {
		o.BaseEndpoint = aws.String(endpoint)
		o.UsePathStyle = usePathStyle
	})
}

// newObjectStorageAcquisitionResolver is the single provider-neutral core
// both the R2 and B2 constructors call. scheme names the opaque Ref prefix
// this resolver instance answers for ("r2" or "b2"); it never reaches the
// object-storage account itself, only the reference format.
func newObjectStorageAcquisitionResolver(root, scheme string, client objectStorageGetter) (platformpostgres.ImmutableAcquisitionResolver, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("acquisition: object storage resolver root is required")
	}
	if client == nil {
		return nil, errors.New("acquisition: object storage client is required")
	}
	if _, err := prepareSealRoot(root); err != nil {
		return nil, err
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
		if versionID != "" && aws.ToString(out.VersionId) != versionID {
			return platformpostgres.ImmutableAcquisition{}, errors.New("acquisition: provider returned a different object version")
		}

		sealed, err := sealStream(ctx, root, out.Body)
		if err != nil {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf("acquisition: seal %s object %s/%s: %w", scheme, bucket, key, err)
		}
		if out.ContentLength != nil && *out.ContentLength != sealed.ByteLength {
			return platformpostgres.ImmutableAcquisition{}, fmt.Errorf(
				"acquisition: %s object %s/%s reported %d bytes but %d were sealed",
				scheme, bucket, key, *out.ContentLength, sealed.ByteLength,
			)
		}
		return sealed, nil
	}, nil
}

// objectStorageVersion reads an optional exact provider version without changing legacy unversioned references.
// Inputs: object URI; outputs: a version or validation error. Effects: none.
// Choose before GET so malformed, duplicate or null version pins never silently read the latest object.
// Byline: Codex · GPT-6.1 · 2026-10-04.
func objectStorageVersion(ref proffer.Ref) (string, error) {
	parsed, err := url.Parse(string(ref))
	if err != nil {
		return "", errors.New("acquisition: malformed versioned reference")
	}
	query, err := url.ParseQuery(parsed.RawQuery)
	if err != nil {
		return "", errors.New("acquisition: malformed object query")
	}
	values, present := query["versionId"]
	if !present {
		return "", nil
	}
	if len(values) != 1 || values[0] == "" || values[0] == "null" || len(values[0]) > 2048 || strings.ContainsAny(values[0], "\r\n\x00") {
		return "", errors.New("acquisition: invalid exact object version")
	}
	return values[0], nil
}

// parseObjectStorageRef requires the exact "<scheme>://<bucket>/<key>"
// shape. Refs are opaque outside this package, but internally the scheme
// must match the resolver instance answering it — a filesystem resolver
// combined into the same dispatch table (dispatch.go) must never see an
// r2:// or b2:// ref, and this resolver must never see anything else.
func parseObjectStorageRef(scheme string, ref proffer.Ref) (bucket, key string, err error) {
	value := strings.TrimSpace(string(ref))
	if value == "" {
		return "", "", fmt.Errorf("acquisition: %s acquisition reference is empty", scheme)
	}
	parsed, parseErr := url.Parse(value)
	if parseErr != nil {
		return "", "", fmt.Errorf("acquisition: parse %s acquisition reference: %w", scheme, parseErr)
	}
	if !strings.EqualFold(parsed.Scheme, scheme) {
		return "", "", fmt.Errorf("acquisition: acquisition reference scheme %q does not match %s resolver", parsed.Scheme, scheme)
	}
	bucket = parsed.Host
	key = strings.TrimPrefix(parsed.Path, "/")
	if bucket == "" || key == "" {
		return "", "", fmt.Errorf("acquisition: %s acquisition reference must be %s://<bucket>/<key>", scheme, scheme)
	}
	if unescaped, unescapeErr := url.PathUnescape(key); unescapeErr == nil {
		key = unescaped
	}
	return bucket, key, nil
}

// objectStorageRef builds an opaque acquisition Ref for the given scheme,
// bucket, and key. It is exported for callers (the Windows upload handler's
// counterpart, ingest CLIs, or n8n's upstream fetch step) that need to mint
// a Ref this package's resolvers can consume without hand-assembling the
// URI format themselves.
func objectStorageRef(scheme, bucket, key string) proffer.Ref {
	return proffer.Ref(fmt.Sprintf("%s://%s/%s", scheme, bucket, strings.TrimPrefix(key, "/")))
}

// CloudflareR2Ref mints an opaque r2:// acquisition reference for the given
// bucket and object key.
func CloudflareR2Ref(bucket, key string) proffer.Ref { return objectStorageRef("r2", bucket, key) }

// BackblazeB2Ref mints an opaque b2:// acquisition reference for the given
// bucket and object key.
func BackblazeB2Ref(bucket, key string) proffer.Ref { return objectStorageRef("b2", bucket, key) }

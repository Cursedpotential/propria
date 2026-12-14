package objectstores

import (
	"errors"
	"os"
	"strings"
)

const (
	// DefaultPrimaryHomePrefix is the backwards-compatible container home prefix when PROPRIA_PRIMARY_STORAGE_HOME_PREFIX is unset.
	DefaultPrimaryHomePrefix = "vault/propria-containers/"
)

// PrimaryScheme returns the configured primary storage scheme, lowercased.
func PrimaryScheme() string {
	return strings.ToLower(strings.TrimSpace(os.Getenv("PROPRIA_PRIMARY_STORAGE_SCHEME")))
}

// PrimaryBucket returns the configured primary bucket.
func PrimaryBucket() string {
	return strings.TrimSpace(os.Getenv("PROPRIA_PRIMARY_STORAGE_BUCKET"))
}

// RequirePrimary returns the explicitly configured primary storage coordinates.
func RequirePrimary() (scheme, bucket string, err error) {
	scheme, bucket = PrimaryScheme(), PrimaryBucket()
	if scheme == "" || bucket == "" {
		return "", "", errors.New("set PROPRIA_PRIMARY_STORAGE_SCHEME and PROPRIA_PRIMARY_STORAGE_BUCKET")
	}
	return scheme, bucket, nil
}

// PrimaryHomePrefix returns PROPRIA_PRIMARY_STORAGE_HOME_PREFIX with a trailing slash,
// defaulting to "vault/propria-containers/".
func PrimaryHomePrefix() string {
	v := strings.TrimSpace(os.Getenv("PROPRIA_PRIMARY_STORAGE_HOME_PREFIX"))
	if v == "" {
		return DefaultPrimaryHomePrefix
	}
	if !strings.HasSuffix(v, "/") {
		v += "/"
	}
	return v
}

// UploadScheme returns PROPRIA_UPLOAD_STORAGE_SCHEME (lowercased), falling back to PrimaryScheme().
func UploadScheme() string {
	if v := strings.ToLower(strings.TrimSpace(os.Getenv("PROPRIA_UPLOAD_STORAGE_SCHEME"))); v != "" {
		return v
	}
	return PrimaryScheme()
}

// UploadBucket returns PROPRIA_UPLOAD_STORAGE_BUCKET, falling back to PrimaryBucket().
func UploadBucket() string {
	if v := strings.TrimSpace(os.Getenv("PROPRIA_UPLOAD_STORAGE_BUCKET")); v != "" {
		return v
	}
	return PrimaryBucket()
}

// IsSupportedPrimaryScheme reports whether scheme is an admitted primary object-store
// scheme ("b2", "linode", "gdrive", or the configured PrimaryScheme()).
func IsSupportedPrimaryScheme(scheme string) bool {
	s := strings.ToLower(strings.TrimSpace(scheme))
	return s == "b2" || s == "linode" || s == "gdrive" || (s != "" && s == PrimaryScheme())
}

package objectstores

import (
	"os"
	"strings"
)

const (
	// DefaultPrimaryScheme is the backwards-compatible primary storage scheme when PROPRIA_PRIMARY_STORAGE_SCHEME is unset.
	DefaultPrimaryScheme = "b2"
	// DefaultPrimaryBucket is the backwards-compatible primary bucket when PROPRIA_PRIMARY_STORAGE_BUCKET is unset.
	DefaultPrimaryBucket = "salem-data"
	// DefaultPrimaryHomePrefix is the backwards-compatible container home prefix when PROPRIA_PRIMARY_STORAGE_HOME_PREFIX is unset.
	DefaultPrimaryHomePrefix = "vault/propria-containers/"
)

// PrimaryScheme returns PROPRIA_PRIMARY_STORAGE_SCHEME (lowercased), defaulting to "b2".
func PrimaryScheme() string {
	if v := strings.ToLower(strings.TrimSpace(os.Getenv("PROPRIA_PRIMARY_STORAGE_SCHEME"))); v != "" {
		return v
	}
	return DefaultPrimaryScheme
}

// PrimaryBucket returns PROPRIA_PRIMARY_STORAGE_BUCKET, defaulting to "salem-data".
func PrimaryBucket() string {
	if v := strings.TrimSpace(os.Getenv("PROPRIA_PRIMARY_STORAGE_BUCKET")); v != "" {
		return v
	}
	return DefaultPrimaryBucket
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
	return s == "b2" || s == "linode" || s == "gdrive" || s == PrimaryScheme()
}

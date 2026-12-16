package objectstores

import (
	"errors"
	"os"
	"strings"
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
	if !IsSupportedPrimaryScheme(scheme) {
		return "", "", errors.New("primary storage requires gdrive or linode")
	}
	return scheme, bucket, nil
}

// PrimaryHomePrefix returns the configured folder with one trailing slash.
func PrimaryHomePrefix() string {
	v := strings.Trim(strings.TrimSpace(os.Getenv("PROPRIA_PRIMARY_STORAGE_HOME_PREFIX")), "/")
	if v == "" {
		return ""
	}
	return v + "/"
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

// IsSupportedPrimaryScheme reports whether scheme can serve active primary storage.
func IsSupportedPrimaryScheme(scheme string) bool {
	s := strings.ToLower(strings.TrimSpace(scheme))
	return s == "linode" || s == "gdrive"
}

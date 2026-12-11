package objectstores

import "testing"

func TestPrimaryStorageDefaultsAndOverrides(t *testing.T) {
	for _, key := range []string{
		"PROPRIA_PRIMARY_STORAGE_SCHEME",
		"PROPRIA_PRIMARY_STORAGE_BUCKET",
		"PROPRIA_PRIMARY_STORAGE_HOME_PREFIX",
		"PROPRIA_UPLOAD_STORAGE_SCHEME",
		"PROPRIA_UPLOAD_STORAGE_BUCKET",
	} {
		t.Setenv(key, "")
	}

	if got := PrimaryScheme(); got != "b2" {
		t.Fatalf("PrimaryScheme() = %q, want b2", got)
	}
	if got := PrimaryBucket(); got != "salem-data" {
		t.Fatalf("PrimaryBucket() = %q, want salem-data", got)
	}
	if got := PrimaryHomePrefix(); got != "vault/propria-containers/" {
		t.Fatalf("PrimaryHomePrefix() = %q, want vault/propria-containers/", got)
	}
	if got := UploadScheme(); got != "b2" {
		t.Fatalf("UploadScheme() = %q, want b2", got)
	}
	if got := UploadBucket(); got != "salem-data" {
		t.Fatalf("UploadBucket() = %q, want salem-data", got)
	}

	t.Setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", " Linode ")
	t.Setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", " propria-vault ")
	t.Setenv("PROPRIA_PRIMARY_STORAGE_HOME_PREFIX", " vault/custom ")

	if got := PrimaryScheme(); got != "linode" {
		t.Fatalf("PrimaryScheme() = %q, want linode", got)
	}
	if got := PrimaryBucket(); got != "propria-vault" {
		t.Fatalf("PrimaryBucket() = %q, want propria-vault", got)
	}
	if got := PrimaryHomePrefix(); got != "vault/custom/" {
		t.Fatalf("PrimaryHomePrefix() = %q, want vault/custom/", got)
	}
	if got := UploadScheme(); got != "linode" {
		t.Fatalf("UploadScheme() fallback = %q, want linode", got)
	}
	if got := UploadBucket(); got != "propria-vault" {
		t.Fatalf("UploadBucket() fallback = %q, want propria-vault", got)
	}

	t.Setenv("PROPRIA_UPLOAD_STORAGE_SCHEME", " GDrive ")
	t.Setenv("PROPRIA_UPLOAD_STORAGE_BUCKET", " upload-landing ")
	if got := UploadScheme(); got != "gdrive" {
		t.Fatalf("UploadScheme() override = %q, want gdrive", got)
	}
	if got := UploadBucket(); got != "upload-landing" {
		t.Fatalf("UploadBucket() override = %q, want upload-landing", got)
	}
}

func TestIsSupportedPrimaryScheme(t *testing.T) {
	t.Setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "wasabi")
	for _, wantYes := range []string{"b2", "B2", "linode", "gdrive", "wasabi"} {
		if !IsSupportedPrimaryScheme(wantYes) {
			t.Errorf("IsSupportedPrimaryScheme(%q) = false, want true", wantYes)
		}
	}
	for _, wantNo := range []string{"", "upload", "http", "file", "r2"} {
		if IsSupportedPrimaryScheme(wantNo) {
			t.Errorf("IsSupportedPrimaryScheme(%q) = true, want false", wantNo)
		}
	}
}

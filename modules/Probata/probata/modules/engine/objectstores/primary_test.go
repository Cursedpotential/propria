package objectstores

import "testing"

func TestPrimaryStorageConfiguration(t *testing.T) {
	for _, key := range []string{
		"PROPRIA_PRIMARY_STORAGE_SCHEME",
		"PROPRIA_PRIMARY_STORAGE_BUCKET",
		"PROPRIA_PRIMARY_STORAGE_HOME_PREFIX",
		"PROPRIA_UPLOAD_STORAGE_SCHEME",
		"PROPRIA_UPLOAD_STORAGE_BUCKET",
	} {
		t.Setenv(key, "")
	}

	if got := PrimaryScheme(); got != "" {
		t.Fatalf("PrimaryScheme() = %q, want empty", got)
	}
	if got := PrimaryBucket(); got != "" {
		t.Fatalf("PrimaryBucket() = %q, want empty", got)
	}
	if _, _, err := RequirePrimary(); err == nil {
		t.Fatal("RequirePrimary() accepted missing configuration")
	}
	if got := PrimaryHomePrefix(); got != "vault/propria-containers/" {
		t.Fatalf("PrimaryHomePrefix() = %q, want vault/propria-containers/", got)
	}
	if got := UploadScheme(); got != "" {
		t.Fatalf("UploadScheme() = %q, want empty", got)
	}
	if got := UploadBucket(); got != "" {
		t.Fatalf("UploadBucket() = %q, want empty", got)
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

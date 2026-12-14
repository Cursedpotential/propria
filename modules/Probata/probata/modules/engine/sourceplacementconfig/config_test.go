package sourceplacementconfig

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

// TestOptionalConfigurationHasNoImplicitDatabaseOrProvider effects proves disabled or relative configuration cannot start placement.
func TestOptionalConfigurationHasNoImplicitDatabaseOrProvider(t *testing.T) {
	t.Setenv("SOURCE_PLACEMENT_DATABASE_URL_FILE", "")
	s, close, err := ConfigureSourcePlacement(context.Background())
	if err != nil || s != nil || close == nil {
		t.Fatal("disabled configuration acquired dependencies", err)
	}
	close()
	t.Setenv("SOURCE_PLACEMENT_DATABASE_URL_FILE", "relative-private-dsn")
	s, close, err = ConfigureSourcePlacement(context.Background())
	if err == nil || s != nil || close != nil {
		t.Fatal("relative private config admitted")
	}
}

func TestLoadObjectStoresFromJSONValidatesGDriveAndLinodeS3(t *testing.T) {
	dir := t.TempDir()
	gdrivePath := filepath.Join(dir, "gdrive-oauth.json")
	if err := os.WriteFile(gdrivePath, []byte(`{
		"type": "gdrive_oauth",
		"client_id": "cid.apps.googleusercontent.com",
		"client_secret": "secret",
		"refresh_token": "refresh-tok",
		"root_folder_id": "root-folder"
	}`), 0600); err != nil {
		t.Fatal(err)
	}
	linodePath := filepath.Join(dir, "linode.json")
	if err := os.WriteFile(linodePath, []byte(`{
		"endpoint_url": "https://us-east-1.linodeobjects.com",
		"region": "us-east-1",
		"access_key_id": "AKIAEXAMPLE",
		"secret_access_key": "secret-key"
	}`), 0600); err != nil {
		t.Fatal(err)
	}

	raw, err := json.Marshal(map[string]string{
		"gdrive": gdrivePath,
		"linode": linodePath,
	})
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv("OBJECT_STORES_JSON", string(raw))
	stores, err := loadObjectStores()
	if err != nil {
		t.Fatalf("loadObjectStores(gdrive+linode) failed: %v", err)
	}
	if stores["linode"] == nil {
		t.Fatal("expected linode S3 client in stores map")
	}
	if _, hasGDrive := stores["gdrive"]; hasGDrive {
		t.Fatal("did not expect gdrive to be registered as an S3 ObjectAPI")
	}

	badGDrivePath := filepath.Join(dir, "bad-gdrive.json")
	if err := os.WriteFile(badGDrivePath, []byte(`{"type":"gdrive_oauth"}`), 0600); err != nil {
		t.Fatal(err)
	}
	badRaw, err := json.Marshal(map[string]string{"gdrive": badGDrivePath})
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv("OBJECT_STORES_JSON", string(badRaw))
	if _, err := loadObjectStores(); err == nil {
		t.Fatal("expected malformed gdrive credential file to fail validation")
	}
}

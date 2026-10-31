package acquisition

import (
	"context"
	"path/filepath"
	"strings"
	"testing"

	"github.com/aws/aws-sdk-go-v2/service/s3"
)

// TestLazyObjectClientReadsCredentialsOnlyOnUse proves a missing credential file does not fail construction and that
// the failure at first use names the store and the file to fix.
// Inputs: a path that does not exist. Outputs: assertions. Effects: none; no network call is made.
func TestLazyObjectClientReadsCredentialsOnlyOnUse(t *testing.T) {
	path := filepath.Join(t.TempDir(), "missing-credentials.json")
	client := NewLazyObjectClient("b2", path)
	_, err := client.GetObject(context.Background(), &s3.GetObjectInput{})
	if err == nil || !strings.Contains(err.Error(), path) || !strings.Contains(err.Error(), `"b2"`) {
		t.Fatalf("GetObject() error = %v, want the store and credential file named", err)
	}
	if _, err := client.HeadObject(context.Background(), &s3.HeadObjectInput{}); err == nil || !strings.Contains(err.Error(), path) {
		t.Fatalf("HeadObject() error = %v, want the credential file named", err)
	}
}

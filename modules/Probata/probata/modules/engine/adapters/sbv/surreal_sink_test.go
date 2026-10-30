package sbv

import (
	"testing"
)

func TestSBVAttemptOwnershipKeyCannotTraverseOrAlias(t *testing.T) {
	a := attemptKey("../../source", "attempt")
	if len(a) != 64 {
		t.Fatal("attempt key is not SHA256")
	}
	if a == attemptKey("../../source/attempt", "") {
		t.Fatal("source/attempt boundary lost")
	}
	if a == attemptKey("other", "attempt") {
		t.Fatal("source ownership lost")
	}
	if a != attemptKey("../../source", "attempt") {
		t.Fatal("unstable attempt key")
	}
}
func TestSBVBackendRejectsUntrustedTransportConfiguration(t *testing.T) {
	for _, endpoint := range []string{"file:///tmp", "https://user:secret@example.com", "https://example.com/?token=secret", ""} {
		if _, err := NewContextBackend(endpoint, "token", "actor"); err == nil {
			t.Fatalf("untrusted endpoint accepted: %s", endpoint)
		}
	}
}

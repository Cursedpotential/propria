package chatshistory

import (
	"strings"
	"testing"
)

func TestAcceptedMessageRunIdentifiers(t *testing.T) {
	for _, id := range []string{"run_0123456789ab", "native_" + strings.Repeat("a1", 32)} {
		if !validAcceptedMessageRun(id) {
			t.Fatalf("rejected accepted import identifier %q", id)
		}
	}
	for _, id := range []string{"", "native_", "native_" + strings.Repeat("g", 64), "native_" + strings.Repeat("A", 64), "native_" + strings.Repeat("a", 65)} {
		if validAcceptedMessageRun(id) {
			t.Fatalf("accepted invalid native import identifier %q", id)
		}
	}
}

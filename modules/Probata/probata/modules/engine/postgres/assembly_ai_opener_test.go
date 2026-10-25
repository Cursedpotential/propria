package postgres

import (
	"context"
	"io"
	"strings"
	"testing"
)

// TestAssemblyAIOriginalConstructor preserves baseline explicit-opener admission without database or source I/O.
// Inputs: nil/default/explicit constructor dependencies. Outputs: unchanged fail-closed behavior and opener identity.
// Effects: synthetic in-memory reader only; choose for the operator-donor preservation splice.
func TestAssemblyAIOriginalConstructor(t *testing.T) {
	if _, err := NewEntityExtractionStoreWithAIOriginal(testDB{}, nil); err == nil {
		t.Fatal("nil opener admitted")
	}
	calls := 0
	opener := func(context.Context, string) (io.ReadCloser, error) {
		calls++
		return io.NopCloser(strings.NewReader("synthetic original")), nil
	}
	if _, err := NewEntityExtractionStoreWithAIOriginal(nil, opener); err == nil {
		t.Fatal("nil database admitted")
	}
	ordinary, err := NewEntityExtractionStore(testDB{})
	if err != nil || ordinary.aiOriginalOpener != nil {
		t.Fatal("default constructor gained ambient original authority")
	}
	if err := aiOpenerAvailable(ordinary.aiOriginalOpener); err == nil {
		t.Fatal("default original read did not fail closed")
	}
	configured, err := NewEntityExtractionStoreWithAIOriginal(testDB{}, opener)
	if err != nil || configured.aiOriginalOpener == nil || calls != 0 {
		t.Fatalf("construction performed I/O: %v calls%d", err, calls)
	}
	reader, err := configured.aiOriginalOpener(context.Background(), "file:///synthetic/original")
	if err != nil {
		t.Fatal(err)
	}
	defer reader.Close()
	data, err := io.ReadAll(reader)
	if err != nil || string(data) != "synthetic original" || calls != 1 {
		t.Fatal("explicit reader changed")
	}
}

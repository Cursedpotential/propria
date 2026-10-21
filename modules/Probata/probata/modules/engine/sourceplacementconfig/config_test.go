package sourceplacementconfig

import (
	"context"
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

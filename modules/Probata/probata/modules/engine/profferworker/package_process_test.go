package profferworker

import (
	"errors"
	"os"
	"path/filepath"
	"testing"

	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/sdk/temporal"
)

// TestBuildPackageProcessConfiguration covers the three states of the optional Intake backend configuration.
func TestBuildPackageProcessConfiguration(t *testing.T) {
	cfg := Config{DeriveScratchDir: t.TempDir()}
	t.Setenv(intakeBackendURLEnv, "")
	t.Setenv(intakeBackendTokenFileEnv, "")
	detect, sbv, err := buildPackageProcess(objectstores.Stores{}, cfg)
	if err != nil || detect != nil || sbv != nil {
		t.Fatalf("unset configuration must leave both groups off: %v %v %v", detect, sbv, err)
	}
	t.Setenv(intakeBackendURLEnv, "http://intake.test")
	if _, _, err := buildPackageProcess(objectstores.Stores{}, cfg); err == nil {
		t.Fatal("a URL without a token file was accepted")
	}
	t.Setenv(intakeBackendURLEnv, "")
	t.Setenv(intakeBackendTokenFileEnv, filepath.Join(cfg.DeriveScratchDir, "token"))
	if _, _, err := buildPackageProcess(objectstores.Stores{}, cfg); err == nil {
		t.Fatal("a token file without a URL was accepted")
	}
	token := filepath.Join(cfg.DeriveScratchDir, "token")
	if err := os.WriteFile(token, []byte("service-token\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv(intakeBackendURLEnv, "http://intake.test")
	detect, sbv, err = buildPackageProcess(objectstores.Stores{}, cfg)
	if err != nil || detect == nil || sbv == nil || detect.Token != "service-token" || detect.BackendURL != "http://intake.test" {
		t.Fatalf("configured groups: %+v %v %v", detect, sbv, err)
	}
	if info, err := os.Stat(filepath.Join(cfg.DeriveScratchDir, "sbv-context")); err != nil || !info.IsDir() {
		t.Fatalf("SBV scratch directory was not created: %v", err)
	}
}

// TestUnconfiguredSBVExtractionFailsClosedAndNamesTheConfiguration proves the registered handler never skips silently.
func TestUnconfiguredSBVExtractionFailsClosedAndNamesTheConfiguration(t *testing.T) {
	_, err := Registrations{}.sbvExtractContext(t.Context(), superindex.SynapseRequest{})
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || !app.NonRetryable() || app.Type() != "SBVUnconfigured" {
		t.Fatalf("expected a non-retryable SBVUnconfigured error, got %v", err)
	}
}

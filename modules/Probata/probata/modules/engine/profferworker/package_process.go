package profferworker

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"strings"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/sdk/temporal"
)

const intakeBackendURLEnv = "INTAKE_CONTEXT_BACKEND_URL"

// buildPackageProcess composes the Go Activities of STEP 2: member detection and SBV streaming extraction.
// Inputs: the configured object stores, the worker config (scratch root) and INTAKE_CONTEXT_BACKEND_URL.
// Outputs: both Activity groups, or two nil values when the URL is unset (the worker then registers fail-closed
// handlers that name the missing configuration). Effects: builds lazy S3 clients and creates the private SBV
// scratch directory; no network call and no Authorization header is ever sent to the backend.
// Choose it at worker startup; the detection and SBV Activities share one opener and one backend.
func buildPackageProcess(stores objectstores.Stores, cfg Config) (*packageprocess.Activities, *superindex.SBVContextActivities, error) {
	backendURL := strings.TrimSpace(os.Getenv(intakeBackendURLEnv))
	if backendURL == "" {
		return nil, nil, nil
	}
	clients, err := humanObjectClients(stores)
	if err != nil {
		return nil, nil, err
	}
	opener := &acquisition.HumanObjectSource{Clients: clients}
	scratch := filepath.Join(cfg.DeriveScratchDir, "sbv-context")
	if err := os.MkdirAll(scratch, 0o700); err != nil {
		return nil, nil, errors.New("SBV scratch directory unavailable")
	}
	sbv, err := superindex.NewSBVContextActivities(backendURL, scratch, opener)
	if err != nil {
		return nil, nil, err
	}
	return &packageprocess.Activities{BackendURL: backendURL, Opener: opener}, sbv, nil
}

// sbvExtractContext is sbv_extract_context_activity as registered on the worker.
// Inputs: the SBV extraction selection (exact LIVE refs and a deterministic generation ID). Outputs: the extraction
// receipt. Effects: when SBV is configured, exactly those of SBVContextActivities.Extract (streaming B2 read, hosted
// Surreal batch publication, completion readback); when it is not, none: it fails with a non-retryable error that
// names the missing configuration. Choose it for SMS Backup XML only; independent verification is the Python
// sbv_verify_context_activity.
func (r Registrations) sbvExtractContext(ctx context.Context, in superindex.SynapseRequest) (superindex.SBVContextReceipt, error) {
	if r.SBVContext == nil {
		return superindex.SBVContextReceipt{}, temporal.NewNonRetryableApplicationError(
			"SBV streaming extraction is not configured: set "+intakeBackendURLEnv+" on the Go worker",
			"SBVUnconfigured", nil)
	}
	return r.SBVContext.Extract(ctx, in)
}

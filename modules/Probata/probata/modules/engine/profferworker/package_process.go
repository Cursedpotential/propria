package profferworker

import (
	"context"
	"errors"
	"log/slog"
	"os"
	"path/filepath"
	"strconv"
	"strings"

	"github.com/Cursedpotential/probata/engine/acquisition"
	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/sdk/temporal"
)

const intakeBackendURLEnv = "INTAKE_CONTEXT_BACKEND_URL"
const sbvBatchRecordsEnv = "SBV_CONTEXT_BATCH_RECORDS"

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
	batchRecords, err := strconv.Atoi(strings.TrimSpace(os.Getenv(sbvBatchRecordsEnv)))
	if err != nil {
		return nil, nil, errors.New(sbvBatchRecordsEnv + " must be a positive integer")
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
	// The decoder needs one record's temporary spools. Keep new SMS processing off the persistent volume.
	smsScratch := "/dev/shm/propria-sbv"
	if err := os.MkdirAll(smsScratch, 0o700); err != nil {
		return nil, nil, errors.New("SBV SMS memory scratch directory unavailable")
	}
	openStore := derivationStores(stores)
	sbv, err := superindex.NewSBVContextActivities(backendURL, scratch, smsScratch, opener, batchRecords, func(scheme string) (sbvadapter.CreateOnlyStore, error) {
		if scheme == "gdrive" {
			// Drive has no create-only writer. The sink reports an error if an MMS part needs one.
			return nil, nil
		}
		store, err := openStore(scheme)
		if err != nil {
			return nil, err
		}
		versioned, ok := store.(interface {
			sbvadapter.CreateOnlyStore
			sbvadapter.VersionedCreateOnlyStore
		})
		if !ok {
			return nil, errors.New("MMS attachment store cannot publish versioned objects")
		}
		return versioned, nil
	})
	if err != nil {
		return nil, nil, err
	}
	activities := &packageprocess.Activities{BackendURL: backendURL, Opener: opener}
	configureE1(activities, clients)
	return activities, sbv, nil
}

// configureE1 adds the E1 settings to the package Activities: the format registry, PLATFORM_STORE, the Brain stages
// switch, the review API URL and HEAD-capable object clients.
// Inputs: the Activities and the scheme-to-client map. Outputs: none. Effects: one registry file read
// (FORMAT_REGISTRY_FILE). A registry that fails to load is logged loudly and left nil: legacy runs keep working,
// and every E1 run then fails at its first Activity with an error naming FORMAT_REGISTRY_FILE (E1 §2g: fail
// loudly). Byline: Claude Code · Opus 5.5 · 2026-11-16.
func configureE1(a *packageprocess.Activities, clients map[string]acquisition.ObjectGetter) {
	registry, err := packageprocess.LoadFormatRegistry(os.Getenv(packageprocess.FormatRegistryEnv))
	if err != nil {
		slog.Error("format registry not loaded; every new package run will fail until it is fixed", "setting", packageprocess.FormatRegistryEnv, "error", err)
	} else {
		slog.Info("format registry loaded", "version", registry.Version, "formats", registry.Len())
	}
	a.Registry = registry
	a.PlatformStore = strings.TrimSpace(os.Getenv(packageprocess.PlatformStoreEnv))
	a.BrainStagesEnabled = strings.EqualFold(strings.TrimSpace(os.Getenv(packageprocess.BrainStagesEnv)), "on")
	a.ReviewAPIURL = strings.TrimSpace(os.Getenv(packageprocess.ReviewAPIURLEnv))
	a.Heads = map[string]packageprocess.ObjectHeader{}
	for scheme, client := range clients {
		if header, ok := client.(packageprocess.ObjectHeader); ok {
			a.Heads[scheme] = header
		}
	}
}

// sbvExtractContext is sbv_extract_context_activity as registered on the worker.
// Inputs: the SBV extraction request (exact LIVE refs, a deterministic generation ID, the member's registry format
// and its parser ID). Outputs: the extraction receipt. Effects: when SBV is configured, exactly those of
// SBVContextActivities.Extract (streaming B2 read, hosted Surreal batch publication, completion readback); when it
// is not, none: it fails with a non-retryable error that names the missing configuration. Choose it for every
// SBV-routed format; independent verification is the Python sbv_verify_context_activity. Format input added by
// Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).
func (r Registrations) sbvExtractContext(ctx context.Context, in superindex.SBVContextRequest) (superindex.SBVContextReceipt, error) {
	if r.SBVContext == nil {
		return superindex.SBVContextReceipt{}, temporal.NewNonRetryableApplicationError(
			"SBV streaming extraction is not configured: set "+intakeBackendURLEnv+" on the Go worker",
			"SBVUnconfigured", nil)
	}
	return r.SBVContext.Extract(ctx, in)
}

func (r Registrations) publishSelectedMessenger(ctx context.Context, in superindex.MessengerSelectionInput) (map[string]any, error) {
	if r.PackageProcess == nil || r.PackageProcess.BackendURL == "" {
		return nil, temporal.NewNonRetryableApplicationError("The selected Messenger writer needs the configured Intake backend", "SBVUnconfigured", nil)
	}
	return superindex.PublishSelectedMessenger(ctx, r.PackageProcess.BackendURL, in)
}

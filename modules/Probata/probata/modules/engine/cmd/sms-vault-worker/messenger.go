package main

import (
	"context"
	"errors"
	"os"
	"strconv"
	"strings"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/packageprocess"
	"github.com/Cursedpotential/probata/engine/superindex"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

func registerVaultMessenger(w packageprocess.Registrar) error {
	registryFile := strings.TrimSpace(os.Getenv(packageprocess.FormatRegistryEnv))
	if registryFile == "" {
		return errors.New("missing " + packageprocess.FormatRegistryEnv)
	}
	registry, err := packageprocess.LoadFormatRegistry(registryFile)
	if err != nil {
		return err
	}
	batchRecords, err := strconv.Atoi(strings.TrimSpace(os.Getenv("SBV_CONTEXT_BATCH_RECORDS")))
	if err != nil {
		return errors.New("SBV_CONTEXT_BATCH_RECORDS must be a positive integer")
	}
	backend := setting("PROPRIA_WORKER_PLATFORM_URL")
	scratch := os.Getenv("TMPDIR")
	extract, err := superindex.NewSBVContextActivities(backend, scratch, scratch, acquisition.VaultSource{}, batchRecords, nil)
	if err != nil {
		return err
	}
	detect := &packageprocess.Activities{BackendURL: backend, Registry: registry}
	w.RegisterActivityWithOptions(detect.DetectMemberFromRegistry, activity.RegisterOptions{Name: packageprocess.RegistryDetectActivityName})
	w.RegisterActivityWithOptions(detect.DetectMemberFormat, activity.RegisterOptions{Name: packageprocess.DetectActivityName})
	w.RegisterActivityWithOptions(func(ctx context.Context, in superindex.SBVContextRequest) (superindex.SBVContextReceipt, error) {
		if in.VaultMember == nil {
			return superindex.SBVContextReceipt{}, temporal.NewNonRetryableApplicationError("missing vault member", "PackageProcessSelection", nil)
		}
		return extract.Extract(ctx, in)
	}, activity.RegisterOptions{Name: superindex.SBVExtractContextActivityName})
	return nil
}

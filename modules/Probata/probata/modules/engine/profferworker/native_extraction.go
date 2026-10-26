package profferworker

import (
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"

	"github.com/Cursedpotential/probata/engine/nativeextraction"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	platformtemporal "github.com/Cursedpotential/probata/engine/temporal"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/workflow"
)

// nativeExtractionPaths reads only explicit deployment-owned bindings for the optional group.
// Inputs: environment getter. Outputs: producer, catalog root, enabled flag or configuration error.
// Effects: filesystem stat only; no directory creation, inferred spool root or source/provider access.
func nativeExtractionPaths(getenv func(string) string) (*nativeextraction.PythonProducer, string, error) {
	keys := []string{"NATIVE_EXTRACTION_PYTHON", "NATIVE_EXTRACTION_MODULE_ROOT", "NATIVE_EXTRACTION_MASTER_ROOT", "NATIVE_EXTRACTION_ORIGINAL_ROOT", "NATIVE_EXTRACTION_RESULT_ROOT", "NATIVE_EXTRACTION_CATALOG_ROOT"}
	values := make([]string, len(keys))
	configured := false
	for i, k := range keys {
		values[i] = strings.TrimSpace(getenv(k))
		configured = configured || values[i] != ""
	}
	if !configured {
		return nil, "", nil
	}
	for i, p := range values {
		if !filepath.IsAbs(p) {
			return nil, "", fmt.Errorf("native extraction: %s requires an explicit absolute path", keys[i])
		}
		info, err := os.Stat(p)
		if err != nil || (i == 0 && !info.Mode().IsRegular()) || (i > 0 && !info.IsDir()) {
			return nil, "", fmt.Errorf("native extraction: %s is unavailable or has the wrong type", keys[i])
		}
		if i == 0 && runtime.GOOS != "windows" && info.Mode().Perm()&0111 == 0 {
			return nil, "", fmt.Errorf("native extraction: %s is not executable", keys[i])
		}
	}
	for _, name := range []string{"native_semantica.py", "native_semantica_result.py"} {
		info, err := os.Stat(filepath.Join(values[1], "server", "analysis", name))
		if err != nil || !info.Mode().IsRegular() {
			return nil, "", fmt.Errorf("native extraction: configured module is incomplete")
		}
	}
	return &nativeextraction.PythonProducer{Executable: values[0], ModuleRoot: values[1], MasterRoot: values[2], OriginalRoot: values[3], ResultRoot: values[4]}, values[5], nil
}

// buildNativeExtraction composes existing SQL, memo-verified workflow and private Python authority.
// Inputs: worker pool/client/queue and fixed environment. Outputs: optional group or explicit startup error.
// Effects: dependency construction only; no new connection, table, migration, workflow or file mutation.
func buildNativeExtraction(db platformpostgres.SourcePlacementDB, c client.Client, queue string, getenv func(string) string) (*nativeextraction.Activities, error) {
	producer, catalog, err := nativeExtractionPaths(getenv)
	if err != nil || producer == nil {
		return nil, err
	}
	reader, err := platformtemporal.NewContextStarter(c, queue)
	if err != nil {
		return nil, err
	}
	native, err := platformpostgres.NewNativeReviewStore(db, reader, catalog)
	if err != nil {
		return nil, err
	}
	registry, err := platformpostgres.NewMixedContextCollectionRegistry(native)
	if err != nil {
		return nil, err
	}
	members, err := platformpostgres.NewMixedCollectionMembership(native)
	if err != nil {
		return nil, err
	}
	return &nativeextraction.Activities{Worker: &nativeextraction.Worker{Registry: registry, Members: members, Native: native, Workflows: reader, Producer: producer}, Inspector: producer}, nil
}

// RegisterNativeExtraction adds the optional reference-only workflow and both Activities together.
// Inputs: existing registrar and configured group. Outputs: exact names. Effects: registry only; nil leaves this group disabled.
func RegisterNativeExtraction(r ExtractionRegistrar, a *nativeextraction.Activities) {
	if a == nil {
		return
	}
	r.RegisterWorkflowWithOptions(nativeextraction.Workflow, workflow.RegisterOptions{Name: nativeextraction.WorkflowName})
	nativeextraction.RegisterActivities(r, a)
}

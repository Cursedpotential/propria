package profferworker

import (
	"os"
	"path/filepath"
	"reflect"
	"sort"
	"testing"

	"github.com/Cursedpotential/probata/engine/nativeextraction"
)

// TestNativeExtractionConfigurationAndRegistration proves optional activation and exact existing-registry preservation.
// Inputs: absent/partial/relative/missing/explicit paths. Outputs: group and registry delta. Effects: stat and in-memory registration only.
func TestNativeExtractionConfigurationAndRegistration(t *testing.T) {
	values := map[string]string{}
	get := func(k string) string { return values[k] }
	if p, _, err := nativeExtractionPaths(get); err != nil || p != nil {
		t.Fatal("unset config enabled")
	}
	values["NATIVE_EXTRACTION_PYTHON"] = "relative"
	if _, _, err := nativeExtractionPaths(get); err == nil {
		t.Fatal("partial config accepted")
	}
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	root, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	values["NATIVE_EXTRACTION_PYTHON"] = exe
	for _, key := range []string{"MODULE", "MASTER", "ORIGINAL", "RESULT", "CATALOG"} {
		values["NATIVE_EXTRACTION_"+key+"_ROOT"] = root
	}
	values["NATIVE_EXTRACTION_MODULE_ROOT"] = filepath.Clean(filepath.Join(root, "../../.."))
	if p, c, err := nativeExtractionPaths(get); err != nil || p == nil || c != root || p.MasterRoot != root {
		t.Fatal("explicit binding failed", err)
	}
	values["NATIVE_EXTRACTION_RESULT_ROOT"] = exe
	if _, _, err := nativeExtractionPaths(get); err == nil {
		t.Fatal("file accepted as directory")
	}
	base, enabled := &registrationRecorder{}, &registrationRecorder{}
	RegisterAll(base, Registrations{})
	RegisterAll(enabled, Registrations{NativeExtraction: &nativeextraction.Activities{}})
	if len(enabled.names) != len(base.names)+2 || len(enabled.workflowNames) != len(base.workflowNames)+1 {
		t.Fatal("wrong optional delta")
	}
	rest := []string{}
	for _, name := range enabled.names {
		if name != nativeextraction.AssociateActivityName && name != nativeextraction.VerifyActivityName {
			rest = append(rest, name)
		}
	}
	sort.Strings(rest)
	sort.Strings(base.names)
	if !reflect.DeepEqual(rest, base.names) || enabled.workflowNames[0] != nativeextraction.WorkflowName || !reflect.DeepEqual(enabled.workflowNames[1:], base.workflowNames) {
		t.Fatal("legacy registry changed")
	}
}

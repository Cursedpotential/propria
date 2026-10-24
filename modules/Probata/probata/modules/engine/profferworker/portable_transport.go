package profferworker

import (
	"errors"
	"os"
	"path/filepath"
	"strconv"
	"strings"

	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/Cursedpotential/probata/engine/extraction/libraryvalidation"
	"github.com/Cursedpotential/probata/engine/extraction/portabletransport"
	"go.temporal.io/sdk/activity"
)

// configurePortableTransport binds explicitly enabled scratch transport to the existing native store.
// Inputs: configured shared scratch ancestor, environment, existing scheme resolver; output: optional group.
// Effects: client construction only; no source GET, local mkdir, provider PUT or catalog mutation.
// Choose for standalone source transport; master roots and derivative publication remain separate bindings.
func configurePortableTransport(sharedRoot string, getenv func(string) string, stores func(string) (smsthreads.ObjectStore, error)) (*portabletransport.Activities, error) {
	root := getenv("PORTABLE_TRANSPORT_ROOT")
	max := getenv("PORTABLE_TRANSPORT_MAX_BYTES")
	attempts := getenv("PORTABLE_TRANSPORT_ATTEMPTS")
	if root == "" && max == "" && attempts == "" {
		return nil, nil
	}
	if root == "" || strings.TrimSpace(root) != root || !filepath.IsAbs(root) || filepath.Clean(root) != root || !filepath.IsAbs(sharedRoot) {
		return nil, errors.New("portable transport requires an explicit absolute scratch root")
	}
	rel, err := filepath.Rel(sharedRoot, root)
	if err != nil || rel == "." || rel == ".." || strings.HasPrefix(rel, ".."+string(os.PathSeparator)) {
		return nil, errors.New("portable transport root must be a dedicated child of shared derive scratch")
	}
	bytes, err := strconv.ParseInt(max, 10, 64)
	if err != nil || bytes < 1 || bytes > 64<<20 {
		return nil, errors.New("portable transport explicit byte ceiling must be between 1 and 67108864")
	}
	n, err := strconv.Atoi(attempts)
	if err != nil || n < 1 || n > 8 {
		return nil, errors.New("portable transport explicit attempt ceiling must be between 1 and 8")
	}
	if stores == nil {
		return nil, errors.New("portable transport native resolver unavailable")
	}
	store, err := stores("b2")
	if err != nil {
		return nil, errors.New("portable transport configured native store unavailable")
	}
	versioned, ok := store.(libraryvalidation.VersionStore)
	if !ok || versioned == nil {
		return nil, errors.New("portable transport native store lacks exact-version support")
	}
	return &portabletransport.Activities{Spool: portabletransport.Spool{Store: versioned, Policy: portabletransport.Policy{Root: root, MaxBytes: bytes, Attempts: n}}}, nil
}

// RegisterPortableTransport installs only configured transport and separately bound publication capabilities.
// Inputs: worker registry and optional explicit bindings; outputs: none; effects: registration only.
// Choose independently of legacy ingestion; an unset group does not register an unusable workflow.
func RegisterPortableTransport(w ExtractionRegistrar, group *portabletransport.Activities) {
	if group == nil {
		return
	}
	portabletransport.RegisterWorkflow(w)
	w.RegisterActivityWithOptions(group.Materialize, activity.RegisterOptions{Name: portabletransport.MaterializeActivity})
	w.RegisterActivityWithOptions(group.ReadMembers, activity.RegisterOptions{Name: portabletransport.ReadMembersActivity})
	if group.Generations != nil {
		w.RegisterActivityWithOptions(group.Publish, activity.RegisterOptions{Name: portabletransport.PublishGenerationActivity})
	}
	if group.Heads != nil {
		w.RegisterActivityWithOptions(group.PublishHeads, activity.RegisterOptions{Name: portabletransport.PublishHeadsActivity})
	}
}

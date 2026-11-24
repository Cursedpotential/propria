package profferworker

import (
	"errors"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/sbvsummary"
	"github.com/Cursedpotential/probata/engine/sourcepreview"
)

// newSourcePreviewActivity builds the optional read-only raw-source viewer using existing object-store configuration.
// Inputs: stores plus SOURCE_PREVIEW_CALLBACK_URL . Outputs: optional Activity.
// Effects: reads config only; choose for raw inspection with no changes to ingestion or the normalized preview path.
func newSourcePreviewActivity(stores objectstores.Stores) (*sourcepreview.Activity, error) {
	callback := strings.TrimSpace(os.Getenv("SOURCE_PREVIEW_CALLBACK_URL"))
	if callback == "" {
		return nil, nil
	}
	u, err := url.Parse(callback)
	if err != nil || u.Host == "" || u.User != nil || u.RawQuery != "" || u.Fragment != "" || u.Scheme != "https" && u.Scheme != "http" || u.Path != "" && u.Path != "/" {
		return nil, sourcepreview.ErrInvalid
	}
	provider, err := sourcepreview.NewProvider(stores, map[string]string{"r2": os.Getenv("CASEBIBLE_R2_CONFIG_PATH"), "b2": os.Getenv("B2_CONFIG_PATH")})
	if err != nil {
		return nil, err
	}
	return &sourcepreview.Activity{Provider: provider, CallbackURL: strings.TrimRight(callback, "/"), Client: &http.Client{Timeout: 10 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}}, nil
}

// newSMSSummaryActivities builds the SBV summary Activity on the worker's object stores (the same read-only
// clients as the human-context opener) with a scratch folder for SBV's per-MMS spool files.
// Inputs: object-store configuration and DeriveScratchDir. Outputs: the Activities; with no object store configured
// the opener is nil and every call fails naming it. Effects: creates the scratch folder. Claude Code · Opus 5.5 ·
// 2026-11-23 (task sbvsummary).
func newSMSSummaryActivities(stores objectstores.Stores, cfg Config) (*sbvsummary.Activities, error) {
	clients, err := humanObjectClients(stores)
	if err != nil {
		return nil, err
	}
	scratch := filepath.Join(cfg.DeriveScratchDir, "sbv-summary")
	if err := os.MkdirAll(scratch, 0o700); err != nil {
		return nil, errors.New("SBV summary scratch directory unavailable")
	}
	out := &sbvsummary.Activities{Scratch: scratch}
	// SMS_PEOPLE_FILE names the owner-confirmed number-to-person reference (people.json shape, the one Container
	// Studio's naming reads). Unset leaves every device holder null ("holder not mapped"); a file that cannot be read
	// fails the worker start rather than silently dropping holders.
	if path := strings.TrimSpace(os.Getenv("SMS_PEOPLE_FILE")); path != "" {
		holders, err := sbvsummary.LoadHolders(path)
		if err != nil {
			return nil, errors.New("SMS_PEOPLE_FILE unreadable: " + err.Error())
		}
		out.Holders = holders
	}
	if len(clients) > 0 {
		out.Opener = &acquisition.HumanObjectSource{Clients: clients}
	}
	return out, nil
}

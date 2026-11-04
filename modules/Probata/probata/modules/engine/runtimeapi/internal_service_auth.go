// Byline: Codex · GPT-5 · 2026-10-07 (owner-authorized internal service network repair).
// Internal service token removed 2026-10-31: the private tailnet peer check is the only boundary.
package runtimeapi

import (
	"errors"
	"net/http"

	"github.com/Cursedpotential/probata/engine/servicepeer"
)

const profferInternalServiceCIDRsEnv = servicepeer.InternalCIDRsEnv

// profferServiceNetworks validates explicit internal IPv4 networks beside the tailnet.
// Inputs: comma-separated canonical RFC1918 CIDRs, /16 or narrower; empty means tailnet only.
// Outputs: complete allowlist or an error (never a partially accepted list). Effects: none.
// Choose for shared Proffer routes, not independently governed toolkit/user gates.
func profferServiceNetworks(value string) (servicepeer.Networks, error) {
	return servicepeer.Parse(value)
}

// profferServiceAuth admits only direct socket peers on the tailnet or the configured private service networks.
// Inputs: denial text and next handler; network configuration is captured at route construction.
// Outputs: handler; invalid network configuration denies every request, including tailnet peers.
// Effects: none beyond response headers. There is no bearer token; downstream actor, idempotency and case-binding gates still apply.
// Choose for both reads and writes.
func profferServiceAuth(denied string, next http.HandlerFunc) http.HandlerFunc {
	networks, networkErr := servicepeer.FromEnvironment()
	return func(w http.ResponseWriter, r *http.Request) {
		if networkErr != nil || !networks.Allows(r.RemoteAddr) {
			previewError(w, http.StatusUnauthorized, errors.New(denied))
			return
		}
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		next(w, r)
	}
}

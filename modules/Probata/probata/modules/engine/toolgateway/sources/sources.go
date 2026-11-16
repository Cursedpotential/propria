// Package sources builds the tool gateway's streaming source resolver from the environment.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps): moved here from cmd/tool-gateway's buildResolver, unchanged
// in behaviour, so the tool-gateway binary and the proffer worker's repair steps (engine/repairsteps) build the same
// streaming resolver from the same settings instead of two copies (owner 2026-11-16 10:44: no overlapping
// functionality). It is its own package because runtimeapi imports toolgateway (through atomictool), so toolgateway
// cannot import runtimeapi.
package sources

import (
	"errors"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/objectstores"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/Cursedpotential/probata/engine/runtimeapi"
)

// FromEnv assembles the scheme router from whatever credentials are mounted, plus the opener for the
// references it returns. An unregistered scheme fails closed rather than silently falling back to some default
// provider. Owner, 2026-11-04: the gateway keeps no copy of any source. Bucket objects and remote uploads are hashed
// while streaming and referenced where they live; the only bytes on this host are the short-lived materialized copy
// a tool reads.
// Inputs: an environment getter: SOURCE_OBJECT_DIR (file:// and upload:// on this host), UPLOAD_ORIGIN_URL with
// PROFFER_UPLOAD_MAX_BYTES (upload:// streamed from the host that accepted it), OBJECT_STORES_JSON (or the legacy
// CASEBIBLE_R2_CONFIG_PATH / B2_CONFIG_PATH; objectstores.StoresFromEnv reads the process environment).
// Outputs: the resolver, the opener and the registered schemes, or an error naming the bad setting.
// Effects: reads credential files; opens no object.
func FromEnv(getenv func(string) string) (platformpostgres.ImmutableAcquisitionResolver, acquisition.Opener, []string, error) {
	env := func(name string) string { return strings.TrimSpace(getenv(name)) }
	resolvers := map[string]platformpostgres.ImmutableAcquisitionResolver{}
	openers := map[string]acquisition.Opener{}
	var schemes []string

	// Local objects, when the gateway shares a host with the upload store.
	if dir := env("SOURCE_OBJECT_DIR"); dir != "" {
		fsResolver, err := runtimeapi.NewFilesystemImmutableAcquisitionResolver(dir)
		if err != nil {
			return nil, nil, nil, err
		}
		uploadResolver, err := acquisition.NewUploadIngressResolver(dir)
		if err != nil {
			return nil, nil, nil, err
		}
		resolvers["file"] = fsResolver
		resolvers["upload"] = uploadResolver
		schemes = append(schemes, "file", "upload")
	}

	// D-132: upload:// objects live on the host that accepted them (the Proffer
	// starter). Off that host, stream by digest and re-hash before trusting.
	if origin := env("UPLOAD_ORIGIN_URL"); origin != "" && resolvers["upload"] == nil {
		maxBytes, err := strconv.ParseInt(env("PROFFER_UPLOAD_MAX_BYTES"), 10, 64)
		if err != nil || maxBytes <= 0 {
			return nil, nil, nil, errors.New("tool gateway: UPLOAD_ORIGIN_URL requires PROFFER_UPLOAD_MAX_BYTES (positive integer, same bound as the starter)")
		}
		remote, open, err := acquisition.NewStreamingRemoteUploadResolver(origin, maxBytes, &http.Client{Timeout: 10 * time.Minute})
		if err != nil {
			return nil, nil, nil, err
		}
		resolvers["upload"] = remote
		openers[strings.TrimRight(origin, "/")+acquisition.UploadObjectPathPrefix] = open
		schemes = append(schemes, "upload")
	}

	// Cross-host source bytes travel via object storage. Stores are configuration
	// (OBJECT_STORES_JSON): any S3-compatible provider, under the scheme it is given.
	stores, err := objectstores.StoresFromEnv()
	if err != nil {
		return nil, nil, nil, err
	}
	storeResolvers, storeOpen, err := acquisition.StreamingObjectStoreResolvers(stores, map[string]string{
		"r2": env("CASEBIBLE_R2_CONFIG_PATH"),
		"b2": env("B2_CONFIG_PATH"),
	})
	if err != nil {
		return nil, nil, nil, err
	}
	for scheme, resolver := range storeResolvers {
		resolvers[scheme] = resolver
		openers[scheme+"://"] = storeOpen
		schemes = append(schemes, scheme)
	}

	if len(resolvers) == 0 {
		return nil, nil, nil, errors.New("tool gateway: no acquisition resolvers configured — set SOURCE_OBJECT_DIR, UPLOAD_ORIGIN_URL and/or OBJECT_STORES_JSON")
	}
	router, err := acquisition.NewSchemeRouter(resolvers)
	if err != nil {
		return nil, nil, nil, err
	}
	return router, acquisition.CombineOpeners(openers), schemes, nil
}

package profferworker

import (
	"path/filepath"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/Cursedpotential/probata/engine/objectstores"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/jackc/pgx/v5/pgxpool"
)

// buildHumanContext composes native human bundles (framing and DuckDB extraction) using existing configured transports.
// Inputs: platform metadata/DuckDB pool, worker scratch root and object-store configuration.
// Outputs: the Frame and Extract Activities. Search publication is not a worker concern.
// Effects: reads existing credential configuration only; no source reads, database queries, schema creation or model calls.
// Choose for registered native human sources rather than legacy normalized SQL, retained originals or AI packages.
func buildHumanContext(pool *pgxpool.Pool, cfg Config, stores objectstores.Stores) (*humancontext.Activities, error) {
	clients, err := humanObjectClients(stores)
	if err != nil {
		return nil, err
	}
	bundles := &humancontext.Bundles{
		Root:      filepath.Join(cfg.DeriveScratchDir, "human-context"),
		Opener:    &acquisition.HumanObjectSource{Clients: clients},
		Extractor: &platformpostgres.HumanSourceDuckDB{Pool: pool},
		Metadata:  &platformpostgres.HumanSourceMetadata{DB: pool},
	}
	return &humancontext.Activities{Bundles: bundles}, nil
}

// humanObjectClients returns one lazy S3 client per configured native object-store scheme.
// Inputs: the configured stores. Outputs: scheme-to-client map.
// Effects: none at boot; each credential file is read on the first read of that store. Choose it for every worker
// Activity that reads native originals directly (human context and package processing).
func humanObjectClients(stores objectstores.Stores) (map[string]acquisition.ObjectGetter, error) {

	clients := make(map[string]acquisition.ObjectGetter, len(stores))
	for _, scheme := range stores.Schemes() {
		clients[scheme] = acquisition.NewLazyObjectClient(scheme, stores[scheme])
	}
	return clients, nil
}

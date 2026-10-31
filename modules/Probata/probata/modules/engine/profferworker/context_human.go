package profferworker

import (
	"errors"
	"os"
	"path/filepath"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/Cursedpotential/probata/engine/objectstores"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/jackc/pgx/v5/pgxpool"
)

// buildHumanContext composes native human bundles (framing and DuckDB extraction) using existing configured transports.
// Inputs: platform metadata/DuckDB pool, worker scratch root and object-store configuration.
// Outputs: the Frame and Extract Activities. Search publication is not a worker concern: Weaviate is retired for the Go engine.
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

// humanObjectClients opens one S3 client per configured native object-store scheme.
// Inputs: the configured stores; when empty, CASEBIBLE_R2_CONFIG_PATH and B2_CONFIG_PATH. Outputs: scheme-to-client map
// or a configuration error. Effects: reads credential files and builds clients; no network call. Choose it for every
// worker Activity that reads native originals directly (human context and package processing).
func humanObjectClients(stores objectstores.Stores) (map[string]*s3.Client, error) {
	configured := stores
	if len(configured) == 0 {
		configured = objectstores.Stores{}
		for scheme, file := range map[string]string{"r2": os.Getenv("CASEBIBLE_R2_CONFIG_PATH"), "b2": os.Getenv("B2_CONFIG_PATH")} {
			if file != "" {
				configured[scheme] = file
			}
		}
	}
	clients := make(map[string]*s3.Client, len(configured))
	for _, scheme := range configured.Schemes() {
		storeConfig, err := acquisition.LoadObjectStorageConfigFile(configured[scheme])
		if err != nil {
			return nil, errors.New("native human object-store configuration unavailable")
		}
		client, err := acquisition.NewS3Client(storeConfig)
		if err != nil {
			return nil, errors.New("native human object-store client unavailable")
		}
		clients[scheme] = client
	}
	return clients, nil
}

// Byline: Claude Code · Sonnet · 2026-10-02
//
// Wiring for ContactsImportWorkflow (package contacts). The registry is reached only through the case
// identity store; the catalog is a separate read-only connection (INTAKE_DISCOVERY_PG_*, the metabase_ro login).
// Source reads use the shared native object-store bindings. Anything not configured leaves its Activity answering with a permanent "not configured" error
// instead of stopping the worker.
package profferworker

import (
	"context"
	"path/filepath"

	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/activities"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
)

func buildContacts(ctx context.Context, pool *pgxpool.Pool, schemes []string, source *acquisition.HumanObjectSource, cfg Config) (activities.ContactsActivities, error) {
	identity, err := platformpostgres.NewCaseIdentityStore(pool)
	if err != nil {
		return activities.ContactsActivities{}, err
	}
	registry, err := platformpostgres.NewContactsRegistry(pool)
	if err != nil {
		return activities.ContactsActivities{}, err
	}
	// The catalog is read with the same read-only login the Workbench uses for Sources (metabase_ro):
	// INTAKE_DISCOVERY_PG_* name the host, database and user; the password is read from its mounted file.
	var catalog activities.ContactsCatalog
	if cfg.Catalog.Enabled {
		catalogCfg, err := pgxpool.ParseConfig("postgres://")
		if err != nil {
			return activities.ContactsActivities{}, err
		}
		catalogCfg.ConnConfig.Host = cfg.Catalog.Host
		catalogCfg.ConnConfig.Port = uint16(cfg.Catalog.Port)
		catalogCfg.ConnConfig.Database = cfg.Catalog.Database
		catalogCfg.ConnConfig.User = cfg.Catalog.User
		catalogCfg.ConnConfig.Password = cfg.Catalog.Password
		catalogCfg.ConnConfig.RuntimeParams["default_transaction_read_only"] = "on"
		catalogCfg.ConnConfig.RuntimeParams["statement_timeout"] = "60000"
		catalogPool, err := pgxpool.NewWithConfig(ctx, catalogCfg)
		if err != nil {
			return activities.ContactsActivities{}, err
		}
		reader, err := platformpostgres.NewContactsCatalog(catalogPool, schemes)
		if err != nil {
			return activities.ContactsActivities{}, err
		}
		catalog = reader
	}
	var fetcher activities.ContactsFetcher
	if len(source.Clients) > 0 {
		fetcher = activities.NativeContactsFetcher{Source: source}
	}
	return activities.NewContactsActivities(catalog, fetcher, registry, identity, filepath.Join(cfg.DeriveScratchDir, "contacts")), nil
}

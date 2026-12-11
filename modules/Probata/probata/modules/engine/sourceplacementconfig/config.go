// Package sourceplacementconfig composes ordinary-source placement from explicit existing catalog and object-store configuration.
// Inputs: mounted restricted writer DSN, object credentials and bounded roots; outputs: shared service and cleanup.
// Effects: configuration reads and database capability probe only; never applies DDL, copies files, starts workflows or deploys.
package sourceplacementconfig

import (
	"context"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/placement"
	"github.com/Cursedpotential/probata/engine/placementio"
	platformpostgres "github.com/Cursedpotential/probata/engine/postgres"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

// ConfigureSourcePlacement constructs the same optional catalog/provider service for starter and existing worker.
// Inputs: environment SOURCE_PLACEMENT_DATABASE_URL_FILE, SOURCE_PLACEMENT_BUCKET, SOURCE_PLACEMENT_PREFIX,
// SOURCE_PLACEMENT_SCRATCH_ROOT, SOURCE_PLACEMENT_MAX_BYTES, SOURCE_OBJECT_DIR and existing OBJECT_STORES_JSON.
// Outputs: admitted service plus cleanup, nil when disabled, or sanitized configuration error. Effects: mounted reads and DB probe only.
// Choose for ordinary-source placement; the read-only catalog pool and native AI v1 remain independent.
func ConfigureSourcePlacement(ctx context.Context) (*placement.Service, func(), error) {
	file := strings.TrimSpace(os.Getenv("SOURCE_PLACEMENT_DATABASE_URL_FILE"))
	if file == "" {
		return nil, func() {}, nil
	}
	fail := func(reason string) (*placement.Service, func(), error) {
		return nil, nil, errors.New("source placement unavailable: " + reason)
	}
	if !filepath.IsAbs(file) {
		return fail("SOURCE_PLACEMENT_DATABASE_URL_FILE must be an absolute path")
	}
	info, err := os.Lstat(file)
	if err != nil || !info.Mode().IsRegular() || info.Size() < 1 || info.Size() > 8192 {
		return fail("SOURCE_PLACEMENT_DATABASE_URL_FILE must name a regular file of 1-8192 bytes")
	}
	raw, err := os.ReadFile(file)
	if err != nil {
		return fail("SOURCE_PLACEMENT_DATABASE_URL_FILE cannot be read")
	}
	cfg, err := pgxpool.ParseConfig(strings.TrimSpace(string(raw)))
	if err != nil {
		return fail("SOURCE_PLACEMENT_DATABASE_URL_FILE does not hold a valid PostgreSQL connection string")
	}
	cfg.MaxConns = 4
	cfg.ConnConfig.ConnectTimeout = 10 * time.Second
	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return fail("the placement database pool cannot be created")
	}
	closePool := pool.Close
	probeCtx, cancelProbe := context.WithTimeout(ctx, 10*time.Second)
	defer cancelProbe()
	if err = pool.Ping(probeCtx); err != nil {
		closePool()
		return fail("the placement database does not answer a ping")
	}
	repo, err := platformpostgres.NewSourcePlacementCatalog(pool)
	if err != nil {
		closePool()
		return fail("the placement catalog repository cannot be built")
	}
	_, err = repo.ReadUnit(probeCtx, "__placement_capability_probe__")
	if err != nil && !errors.Is(err, placement.ErrNotFound) {
		closePool()
		return fail("the placement catalog does not answer the capability probe (restricted writer role or schema missing)")
	}
	max, err := strconv.ParseInt(os.Getenv("SOURCE_PLACEMENT_MAX_BYTES"), 10, 64)
	if err != nil || max < 1 || max > 5_000_000_000 {
		closePool()
		return fail("SOURCE_PLACEMENT_MAX_BYTES must be an integer from 1 to 5000000000")
	}
	stores, err := loadObjectStoresFromJSON(os.Getenv("OBJECT_STORES_JSON"))
	if err != nil {
		closePool()
		return fail(err.Error())
	}
	// Locks hold a connection throughout provider I/O. A separate bounded pool
	// leaves catalog connections available for the committed write-intent call.
	lockPool, err := pgxpool.NewWithConfig(ctx, cfg.Copy())
	if err != nil {
		closePool()
		return fail("the placement lock pool cannot be created")
	}
	closePool = func() { lockPool.Close(); pool.Close() }
	provider := &placementio.Provider{Stores: stores, UploadRoot: os.Getenv("SOURCE_OBJECT_DIR"), ScratchRoot: os.Getenv("SOURCE_PLACEMENT_SCRATCH_ROOT"), MaxBytes: max, ClaimWrite: repo.ClaimWriteAttempt, Lock: func(ctx context.Context, token string, effect func() error) error {
		return withMemberLock(ctx, lockPool, token, effect)
	}}
	if provider.Validate() != nil {
		closePool()
		return fail("the placement provider settings (SOURCE_OBJECT_DIR, SOURCE_PLACEMENT_SCRATCH_ROOT) are invalid")
	}
	service, err := placement.NewService(repo, provider, placement.Config{Bucket: os.Getenv("SOURCE_PLACEMENT_BUCKET"), Prefix: os.Getenv("SOURCE_PLACEMENT_PREFIX"), MaxMemberBytes: max, MaxMembers: 256})
	if err != nil {
		closePool()
		return fail("SOURCE_PLACEMENT_BUCKET or SOURCE_PLACEMENT_PREFIX is invalid")
	}
	return service, closePool, nil
}

// loadObjectStoresFromJSON validates OBJECT_STORES_JSON entries, routing Google Drive
// OAuth credentials through LoadGDriveConfigFile and S3-compatible stores through NewS3Client.
func loadObjectStoresFromJSON(rawStores string) (map[string]placementio.ObjectAPI, error) {
	if len(rawStores) > 64<<10 {
		return nil, errors.New("OBJECT_STORES_JSON is larger than 64 KiB")
	}
	var files map[string]string
	if json.Unmarshal([]byte(rawStores), &files) != nil {
		return nil, errors.New("OBJECT_STORES_JSON is not a JSON object of scheme to credential file")
	}
	stores := map[string]placementio.ObjectAPI{}
	for scheme, path := range files {
		if strings.EqualFold(scheme, "gdrive") || acquisition.IsGDriveCredentialFile(path) {
			c, e := acquisition.LoadGDriveConfigFile(path)
			if e != nil {
				return nil, errors.New("a gdrive credential file in OBJECT_STORES_JSON cannot be loaded")
			}
			if _, e := acquisition.NewGDriveClient(c); e != nil {
				return nil, errors.New("a gdrive client in OBJECT_STORES_JSON cannot be built")
			}
			continue
		}
		c, e := acquisition.LoadObjectStorageConfigFile(path)
		if e != nil {
			return nil, errors.New("an object-store credential file in OBJECT_STORES_JSON cannot be loaded")
		}
		client, e := acquisition.NewS3Client(c)
		if e != nil {
			return nil, errors.New("an object-store client in OBJECT_STORES_JSON cannot be built")
		}
		stores[scheme] = client
	}
	return stores, nil
}

// withMemberLock serializes a durable destination reservation across starter and worker processes.
// Inputs: dedicated lock pool, token and bounded copy effect; outputs: effect/lock error. Effects: transaction advisory lock plus delegated I/O.
// Choose before reconciling uncertain provider writes; lock hash collisions serialize harmlessly and never establish source identity.
func withMemberLock(ctx context.Context, pool *pgxpool.Pool, token string, effect func() error) error {
	tx, err := pool.BeginTx(ctx, pgx.TxOptions{})
	if err != nil {
		return placement.ErrUnavailable
	}
	defer tx.Rollback(ctx)
	hash := sha256.Sum256([]byte("probata-placement-lock-v1\x00" + token))
	id := int64(binary.BigEndian.Uint64(hash[:8]))
	if _, err = tx.Exec(ctx, "SELECT pg_catalog.pg_advisory_xact_lock($1)", id); err != nil {
		return placement.ErrUnavailable
	}
	if err = effect(); err != nil {
		return err
	}
	if err = tx.Commit(ctx); err != nil {
		return placement.ErrUnavailable
	}
	return nil
}

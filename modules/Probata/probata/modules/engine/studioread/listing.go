// Package studioread reads Container Studio's committed membership in process.
package studioread

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"strconv"
	"strings"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
	"github.com/surrealdb/surrealdb.go/v2/pkg/models"
)

const (
	contract    = "container-studio.listing/v1"
	summaryKind = "listing_summary/v2"
)

// Error carries the status and optional membership error code from Studio's listing contract.
type Error struct {
	Status  int
	Code    string
	Message string
}

func (e *Error) Error() string { return e.Message }

type Page struct {
	Contract   string      `json:"contract"`
	Containers []Container `json:"containers"`
	NextCursor *string     `json:"next_cursor"`
}

type Container struct {
	Contract             string  `json:"contract"`
	ContainerID          string  `json:"container_id"`
	Label                *string `json:"label"`
	CreatedAt            *string `json:"created_at"`
	MembershipRevision   int     `json:"membership_revision"`
	MembershipRevisionID string  `json:"membership_revision_id"`
	MembershipDigest     string  `json:"membership_digest"`
	Home                 Home    `json:"home"`
	Counts               Counts  `json:"counts"`
}

type Counts struct {
	Packages   int   `json:"packages"`
	Files      int   `json:"files"`
	Bytes      int64 `json:"bytes"`
	LooseFiles int   `json:"loose_files"`
}

type Home struct {
	Bucket             string         `json:"bucket"`
	Prefix             string         `json:"prefix"`
	MetadataPrefix     string         `json:"metadata_prefix"`
	PropriaPrefix      string         `json:"propria_prefix"`
	ManifestKey        string         `json:"manifest_key"`
	InventoryKey       string         `json:"inventory_key"`
	LegacyManifestKey  string         `json:"legacy_manifest_key"`
	LegacyInventoryKey string         `json:"legacy_inventory_key"`
	Folder             string         `json:"folder"`
	Written            map[string]any `json:"written"`
}

type containerRow struct {
	UnitID      string  `json:"unit_id"`
	ContainerID string  `json:"container_id"`
	Label       *string `json:"label"`
	Revision    int     `json:"membership_revision"`
	HomeFolder  any     `json:"home_folder"`
}

type revisionRow struct {
	UnitID          string  `json:"unit_id"`
	State           string  `json:"state"`
	Revision        int     `json:"revision"`
	CommittedAt     *string `json:"committed_at"`
	Digest          string  `json:"digest"`
	EntryRevisionID string  `json:"entry_revision_id"`
	EntryCount      int     `json:"entry_count"`
	PackagesJSON    string  `json:"packages_json"`
}

type metaRow struct {
	UnitID  string         `json:"unit_id"`
	Written map[string]any `json:"result"`
	Counts  *Counts        `json:"summary_counts"`
}

// Containers lists working containers by unit_id, with one committed membership revision per item.
func (l *Listing) Containers(ctx context.Context, after string, limit int) (Page, error) {
	if limit < 1 || limit > 500 {
		return Page{}, &Error{Status: 422, Code: "invalid_page_size", Message: "Page size must be 1-500"}
	}
	db, err := l.open(ctx)
	if err != nil {
		return Page{}, err
	}
	defer closeDB(db)
	rows, err := query[[]containerRow](ctx, db, `
		SELECT unit_id, container_id, label, membership_revision, payload.home_folder AS home_folder
		FROM cs_container WHERE record_kind = 'working' AND (membership_revision ?? 0) >= 1
		AND unit_id > $after ORDER BY unit_id LIMIT $limit;`, map[string]any{"after": after, "limit": limit + 1})
	if err != nil {
		return Page{}, err
	}
	page := Page{Contract: contract, Containers: make([]Container, 0, min(len(rows), limit))}
	if len(rows) > limit {
		page.NextCursor = &rows[limit-1].UnitID
		rows = rows[:limit]
	}
	if len(rows) == 0 {
		return page, nil
	}

	revisionIDs := make([]models.RecordID, 0, len(rows)*2)
	for _, row := range rows {
		revisionIDs = append(revisionIDs, models.NewRecordID("cs_membership_revision", revisionID(row)))
		if row.Revision != 1 {
			revisionIDs = append(revisionIDs, models.NewRecordID("cs_membership_revision", digestID(row.ContainerID, "1")))
		}
	}
	revisions, err := query[[]revisionRow](ctx, db, `
		SELECT unit_id, state, revision, committed_at, digest, entry_revision_id, entry_count, packages_json
		FROM $records;`, map[string]any{"records": revisionIDs})
	if err != nil {
		return Page{}, err
	}
	revisionsByID := make(map[string]revisionRow, len(revisions))
	for _, row := range revisions {
		revisionsByID[row.UnitID] = row
	}
	metaIDs := make([]models.RecordID, 0, len(rows)*2)
	for _, row := range rows {
		rev := revisionsByID[revisionID(row)]
		if rev.State != "committed" {
			return Page{}, &Error{Status: 404, Code: "revision_not_found", Message: "Unknown committed membership revision"}
		}
		metaIDs = append(metaIDs, models.NewRecordID("cs_meta", summaryID(rev)),
			models.NewRecordID("cs_meta", digestID("home-write", row.ContainerID)))
	}
	metadata, err := query[[]metaRow](ctx, db,
		`SELECT unit_id, result, summary.counts AS summary_counts FROM $records;`, map[string]any{"records": metaIDs})
	if err != nil {
		return Page{}, err
	}
	metaByID := make(map[string]metaRow, len(metadata))
	for _, row := range metadata {
		metaByID[row.UnitID] = row
	}
	for _, row := range rows {
		rev := revisionsByID[revisionID(row)]
		first := revisionsByID[digestID(row.ContainerID, "1")]
		counts, err := listingCounts(ctx, db, rev, metaByID[summaryID(rev)])
		if err != nil {
			return Page{}, err
		}
		written := metaByID[digestID("home-write", row.ContainerID)].Written
		page.Containers = append(page.Containers, Container{
			Contract: contract, ContainerID: row.ContainerID, Label: row.Label, CreatedAt: first.CommittedAt,
			MembershipRevision: rev.Revision, MembershipRevisionID: rev.UnitID, MembershipDigest: rev.Digest,
			Home: l.home(row, written), Counts: counts,
		})
	}
	return page, nil
}

func (l *Listing) home(row containerRow, written map[string]any) Home {
	folder, _ := row.HomeFolder.(string)
	if folder == "" {
		folder = row.ContainerID
	}
	prefix := l.homeRoot + "/" + folder + "/"
	metadata := prefix + ".CELL/"
	legacy := prefix + ".propria/"
	keys, _ := written["keys"].([]any)
	var hasCurrent, hasLegacy bool
	for _, value := range keys {
		key, _ := value.(string)
		hasCurrent = hasCurrent || key == metadata+"manifest.json"
		hasLegacy = hasLegacy || key == legacy+"manifest.json"
	}
	selected := metadata
	if !hasCurrent && hasLegacy {
		selected = legacy
	}
	return Home{
		Bucket: l.bucket, Folder: folder, Prefix: prefix, MetadataPrefix: metadata, PropriaPrefix: legacy,
		ManifestKey: selected + "manifest.json", InventoryKey: selected + "inventory.parquet",
		LegacyManifestKey: legacy + "manifest.json", LegacyInventoryKey: legacy + "inventory.parquet", Written: written,
	}
}

func listingCounts(ctx context.Context, db *surrealdb.DB, revision revisionRow, cached metaRow) (Counts, error) {
	if cached.Counts != nil {
		return *cached.Counts, nil
	}
	var packages map[string]json.RawMessage
	if err := json.Unmarshal([]byte(revision.PackagesJSON), &packages); err != nil {
		return Counts{}, fmt.Errorf("decode Studio membership packages: %w", err)
	}
	counts := Counts{Packages: len(packages)}
	// The membership writer uses sorted keys, UTF-8 and the same JSON encoder
	// for the stored components and fingerprint. Compact just removes the added
	// whitespace, preserving Python's original numeric and string encoding.
	digest := sha256.New()
	_, _ = digest.Write([]byte(`{"entries":[`))
	var compact bytes.Buffer
	after := ""
	entryCount := 0
	for {
		rows, err := query[[]struct {
			UnitID       string `json:"unit_id"`
			DecisionJSON string `json:"decision_json"`
		}](ctx, db, `SELECT unit_id, decision_json FROM cs_membership_entry WHERE revision_id = $revision
			AND unit_id > $after ORDER BY unit_id LIMIT 500;`, map[string]any{"revision": revision.EntryRevisionID, "after": after})
		if err != nil {
			return Counts{}, err
		}
		for _, row := range rows {
			var entry struct {
				Decision  string  `json:"decision"`
				PackageID *string `json:"package_id"`
				Source    struct {
					Size int64 `json:"size"`
				} `json:"source"`
			}
			if err := json.Unmarshal([]byte(row.DecisionJSON), &entry); err != nil {
				return Counts{}, fmt.Errorf("decode Studio membership entry: %w", err)
			}
			if entryCount > 0 {
				_, _ = digest.Write([]byte{','})
			}
			compact.Reset()
			if err := json.Compact(&compact, []byte(row.DecisionJSON)); err != nil {
				return Counts{}, err
			}
			_, _ = digest.Write(compact.Bytes())
			entryCount++
			if entry.Decision == "include" {
				counts.Files++
				counts.Bytes += entry.Source.Size
				if entry.PackageID == nil {
					counts.LooseFiles++
				}
			}
			after = row.UnitID
		}
		if len(rows) < 500 {
			break
		}
	}
	if entryCount != revision.EntryCount {
		return Counts{}, &Error{Status: 503, Code: "incomplete_revision", Message: "Stored membership pages are incomplete"}
	}
	_, _ = digest.Write([]byte(`],"packages":`))
	compact.Reset()
	if err := json.Compact(&compact, []byte(revision.PackagesJSON)); err != nil {
		return Counts{}, err
	}
	_, _ = digest.Write(compact.Bytes())
	_, _ = digest.Write([]byte{'}'})
	if hex.EncodeToString(digest.Sum(nil)) != revision.Digest {
		return Counts{}, &Error{Status: 503, Code: "revision_digest_mismatch", Message: "Stored membership digest differs"}
	}
	return counts, nil
}

func query[T any](ctx context.Context, db *surrealdb.DB, sql string, variables map[string]any) (T, error) {
	var zero T
	result, err := surrealdb.Query[T](ctx, db, sql, variables)
	if err != nil {
		return zero, fmt.Errorf("read Studio membership: %w", err)
	}
	if result == nil || len(*result) != 1 || (*result)[0].Status != "OK" {
		return zero, fmt.Errorf("unexpected Studio membership query result")
	}
	return (*result)[0].Result, nil
}

func digestID(parts ...string) string {
	digest := sha256.Sum256([]byte(strings.Join(parts, "\x1f")))
	return hex.EncodeToString(digest[:16])
}

func revisionID(row containerRow) string {
	return digestID(row.ContainerID, strconv.Itoa(row.Revision))
}

func summaryID(revision revisionRow) string {
	return digestID(summaryKind, revision.UnitID, revision.Digest)
}

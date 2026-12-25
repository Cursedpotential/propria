// Package postgres provides source metadata guards around dedicated extraction.
// Non-SMS originals execute on the dedicated DuckDB service; the Activity preserves
// its immutable parser bundle and receipts. SMS keeps its separate parser exception.
package postgres

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"strconv"
	"strings"

	"github.com/Cursedpotential/probata/engine/activities"
	"github.com/Cursedpotential/probata/engine/contextsearch"
	"github.com/Cursedpotential/probata/engine/dedicatedelt"
	"github.com/Cursedpotential/probata/engine/parser"
	"github.com/Cursedpotential/probata/engine/proffer"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/Cursedpotential/probata/engine/objectstores"
)

// eltDuckDBQuoteTag is the dollar-quote tag wrapping the inner DuckDB SQL
// text passed to duckdb.query(). A distinctive tag (rather than bare "$$")
// avoids collision with any "$$" that could appear inside a pathological
// source URL.
const eltDuckDBQuoteTag = "elt_duckdb_sql"

// StructuredELTRepository implements activities.StructuredELTRowRepository.
type StructuredELTRepository struct {
	acquire      func(context.Context) (structuredELTSession, error)
	dedicated    *dedicatedelt.Client
	openOriginal func(context.Context, string) (io.ReadCloser, error)
}

// structuredELTSession is a leased PostgreSQL connection. pg_duckdb keeps
// extension load state on that backend session, so Webbed must be loaded and
// the DuckDB query must execute through the same lease. A transaction is not
// used: the R2 read can be slow and must not hold an open PostgreSQL
// transaction while it streams.
type structuredELTSession interface {
	Exec(context.Context, string, ...any) (pgconn.CommandTag, error)
	Query(context.Context, string, ...any) (pgx.Rows, error)
	QueryRow(context.Context, string, ...any) pgx.Row
	Release()
}

// NewStructuredELTRepository constructs the metadata repository without a dedicated transport.
// Inputs: metadata pool. Output: repository; effects: none. Non-SMS extraction fails
// without explicit dedicated wiring; use NewDedicatedStructuredELTRepository in the worker.
func NewStructuredELTRepository(pool *pgxpool.Pool) (*StructuredELTRepository, error) {
	if pool == nil {
		return nil, errors.New("postgres structured elt repository: database is required")
	}
	return newStructuredELTRepository(func(ctx context.Context) (structuredELTSession, error) {
		return pool.Acquire(ctx)
	}), nil
}

func newStructuredELTRepository(acquire func(context.Context) (structuredELTSession, error)) *StructuredELTRepository {
	return &StructuredELTRepository{acquire: acquire}
}

// NewDedicatedStructuredELTRepository retains source metadata guards while moving non-SMS extraction to HTTP.
// Inputs: metadata pool, dedicated client and existing original-object opener. Output: repository.
// Effects: none at construction; choose in worker wiring. SMS retains its separate existing parser route.
func NewDedicatedStructuredELTRepository(pool *pgxpool.Pool, client *dedicatedelt.Client, opener func(context.Context, string) (io.ReadCloser, error)) (*StructuredELTRepository, error) {
	r, err := NewStructuredELTRepository(pool)
	if err != nil {
		return nil, err
	}
	if opener == nil {
		return nil, errors.New("dedicated structured extraction requires original opener")
	}
	r.dedicated = client
	r.openOriginal = opener
	return r, nil
}

// OpenStructuredELTRows implements activities.StructuredELTRowRepository.
// Inputs: original StageRequest and authorized format. Outputs: native row stream.
// Effects: metadata reads and dedicated HTTP for non-SMS formats after source/workflow
// ownership is proven. Bytes are opened with the worker original-object reader.
func (r *StructuredELTRepository) OpenStructuredELTRows(
	ctx context.Context, req proffer.StageRequest, format activities.StructuredELTFormat,
) (activities.StructuredELTRowReader, error) {
	if strings.TrimSpace(req.RequestID) == "" || req.SourceVersionRef == "" {
		return nil, errors.New("structured elt row query requires request and source version references")
	}
	sourceID, err := uuid.Parse(string(req.SourceVersionRef))
	if err != nil {
		return nil, fmt.Errorf("structured elt source version reference: %w", err)
	}
	originalRef := req.Refs["original"]
	if strings.TrimSpace(string(originalRef)) == "" {
		return nil, errors.New("structured elt row query requires original reference")
	}
	originalID, err := uuid.Parse(string(originalRef))
	if err != nil {
		return nil, fmt.Errorf("structured elt original reference: %w", err)
	}
	if r.acquire == nil {
		return nil, errors.New("structured elt row query requires a PostgreSQL session acquirer")
	}
	session, err := r.acquire(ctx)
	if err != nil {
		return nil, fmt.Errorf("acquire structured elt PostgreSQL session: %w", err)
	}
	releaseSession := true
	defer func() {
		if releaseSession {
			session.Release()
		}
	}()

	var sourceKey, retainedURI, workflowID, sourceStatus, declaredFormat string
	var byteLength int64
	var retainedSHAPinned string
	if err := session.QueryRow(ctx, `
		SELECT CASE WHEN object.object_uri LIKE 'r2://%' OR object.object_uri LIKE 's3://%'
		            THEN object.object_uri ELSE source.source_key END,
		       object.object_uri,
		       version.workflow_id, version.status, version.declared_format, object.byte_length,
		       encode(object.content_sha256, 'hex')
		FROM context.source_version version
		JOIN context.source source ON source.id = version.source_id
		JOIN context.retained_object object ON object.id = version.original_object_id
		WHERE version.id = $1::uuid AND version.original_object_id = $2::uuid`,
		sourceID, originalID,
	).Scan(&sourceKey, &retainedURI, &workflowID, &sourceStatus, &declaredFormat, &byteLength, &retainedSHAPinned); err != nil {
		return nil, fmt.Errorf("resolve structured elt source locator: %w", err)
	}
	if workflowID != req.RequestID || sourceStatus != "retained" {
		return nil, errors.New("structured elt source is not retained by this workflow")
	}
	if declaredFormat != req.DeclaredFormat {
		return nil, errors.New("structured elt declared format does not match retained source")
	}
	if format == activities.StructuredELTFormatClaudeJSON && !contextsearch.IsAIChatFormat(declaredFormat) {
		return nil, errors.New("native Claude detection conflicts with the retained non-AI source declaration")
	}
	// The retained original is the exact, hash-verified bytes. When it is a
	// file under the shared retained-object root (mounted read-only into the
	// database at the same path), DuckDB reads it directly; otherwise the
	// object-store locator is used as before (owner decision 2026-10-16).
	sourceURL := "__PROPRIA_SOURCE_URL__"
	// SMS is the parser exception; its active SBV streaming registration is unchanged.
	// Only the retained compatibility SMS route can reach this existing SQL branch.
	if format == activities.StructuredELTFormatSMSXML {
		var retainedLocal bool
		sourceURL, retainedLocal = retainedObjectLocalPath(retainedURI)
		if !retainedLocal {
			sourceURL, err = duckDBSourceURL(sourceKey)
			if err != nil {
				return nil, err
			}
		}
		if err := ensureWebbedLoaded(ctx, session); err != nil {
			return nil, err
		}
	}
	templateKey := string(format)
	// The Facebook Messenger template also needs the source locator itself.
	// Byline: Claude Code · Opus 5.5 · 2026-10-02
	innerSQL, err := structuredELTQueryFor(format, sourceURL, sourceKey)
	if err != nil {
		return nil, err
	}
	extendedStatus := format == activities.StructuredELTFormatClaudeJSON
	if format == activities.StructuredELTFormatChatGPTJSON || format == activities.StructuredELTFormatClaudeJSON {
		selectionID, parseErr := uuid.Parse(string(req.Refs["parser_selection"]))
		if parseErr != nil {
			return nil, errors.New("native AI extraction requires a persisted selection reference")
		}
		var pin string
		if err := session.QueryRow(ctx, `SELECT COALESCE(receipt.result_ref->>'duckdb_template','')
			FROM context.activity_receipt receipt
			JOIN context.activity_execution execution ON execution.id=receipt.activity_execution_id
			WHERE receipt.id=$1 AND receipt.status='success' AND execution.source_version_id=$2
			AND execution.workflow_id=$3 AND execution.activity_name='select_parser_activity'
			AND receipt.result_ref->>'parser_id'=$4 AND receipt.result_ref->>'parser_version'=$5
			AND receipt.result_ref->>'declared_format'=$6`,
			selectionID, sourceID, req.RequestID, activities.StructuredELTParserID, activities.StructuredELTParserVersion, declaredFormat).Scan(&pin); err != nil {
			return nil, fmt.Errorf("reload source-bound native template pin: %w", err)
		}
		if format == activities.StructuredELTFormatClaudeJSON {
			if pin != "claude_ai_export_json_v1" {
				return nil, errors.New("persisted Claude template is unsupported")
			}
		} else {
			switch pin {
			case "", "chatgpt_json_array_v1": // Historic selections retain the exact old query.
				templateKey = string(legacyChatGPTQueryFormat)
				innerSQL, err = structuredELTQuery(legacyChatGPTQueryFormat, sourceURL)
			case "chatgpt_json_array_v2":
				if !contextsearch.IsAIChatFormat(declaredFormat) {
					return nil, errors.New("native ChatGPT v2 pin conflicts with the retained non-AI source declaration")
				}
				innerSQL, err = chatGPTNativeQuery(sourceURL)
				extendedStatus = true
			default:
				return nil, errors.New("persisted ChatGPT template is unsupported")
			}
		}
		if err != nil {
			return nil, err
		}
	}
	if format != activities.StructuredELTFormatSMSXML {
		templates, err := DedicatedELTTemplates()
		if err != nil {
			return nil, err
		}
		sql, ok := templates[templateKey]
		if !ok {
			return nil, errors.New("unsupported dedicated extraction template")
		}
		// Metadata lease ends before extraction; PostgreSQL executes no extraction SQL here.
		session.Release()
		releaseSession = false
		// When the retained original is already at an object-store locator the extraction
		// host reads it directly, so no source bytes are staged on either side (owner rule:
		// original and derived bytes stay in B2). Only a source this worker alone can reach
		// falls back to transferring the bytes.
		if locator, err := dedicatedLocator(retainedURI, sourceKey); err == nil {
			stream, err := r.dedicated.ExtractLocator(
				ctx, templateKey, dedicatedelt.TemplateHash(sql), locator, byteLength, retainedSHAPinned,
			)
			if err != nil {
				return nil, err
			}
			return &locatorStructuredRows{stream: stream, extendedStatus: extendedStatus}, nil
		}
		if r.openOriginal == nil {
			return nil, errors.New("dedicated structured extraction requires original opener")
		}
		original, err := r.openOriginal(ctx, retainedURI)
		if err != nil {
			return nil, fmt.Errorf("open retained original for dedicated extraction: %w", err)
		}
		defer original.Close()
		stream, err := r.dedicated.Extract(ctx, templateKey, dedicatedelt.TemplateHash(sql), sourceKey, original, byteLength)
		if err != nil {
			return nil, err
		}
		return &dedicatedStructuredRows{stream: stream, extendedStatus: extendedStatus}, nil
	}
	projection := `(elt['stored_bytes'])::text, (elt['native_fields'])::text, (elt['native_metadata'])::text`
	if extendedStatus {
		projection += `, (elt['record_status'])::text, (elt['status_reason'])::text`
	}
	query := fmt.Sprintf(
		// pg_duckdb returns one duckdb.row per result row: columns are reached by
		// subscript on the alias, never by bare name ("column does not exist", live 2026-09-20).
		`SELECT %[3]s FROM duckdb.query($%[1]s$%[2]s$%[1]s$) AS elt`,
		eltDuckDBQuoteTag, innerSQL, projection,
	)
	rows, err := session.Query(ctx, query)
	if err != nil {
		return nil, fmt.Errorf("query DuckDB structured rows: %w", err)
	}
	releaseSession = false
	return &structuredELTRows{rows: rows, release: session.Release, extendedStatus: extendedStatus}, nil
}

// defaultXMLMaximumFileSize raises Webbed's 16 MB read_xml default (owner
// 2026-09-20: "still raise the limit"). The DuckDB 1.4.3 build of Webbed has no
// streaming mode, so read_xml holds the whole document in memory inside the
// shared PostgreSQL: keep this modest. Full-size SMS backups (500 MB and up)
// never come here; derive/smsthreads turns them into NDJSON first.
const defaultXMLMaximumFileSize = 256 << 20

// xmlMaximumFileSize is configuration (DUCKDB_XML_MAX_BYTES), not a constant
// baked into the template.
func xmlMaximumFileSize() int64 {
	if raw := strings.TrimSpace(os.Getenv("DUCKDB_XML_MAX_BYTES")); raw != "" {
		if value, err := strconv.ParseInt(raw, 10, 64); err == nil && value > 0 {
			return value
		}
	}
	return defaultXMLMaximumFileSize
}

// defaultHTMLMaximumFileSize bounds the page the html templates parse in memory inside PostgreSQL.
const defaultHTMLMaximumFileSize = 24 << 20

// htmlMaximumFileSize is configuration (DUCKDB_HTML_MAX_BYTES), like DUCKDB_XML_MAX_BYTES.
func htmlMaximumFileSize() int64 {
	if raw := strings.TrimSpace(os.Getenv("DUCKDB_HTML_MAX_BYTES")); raw != "" {
		if value, err := strconv.ParseInt(raw, 10, 64); err == nil && value > 0 {
			return value
		}
	}
	return defaultHTMLMaximumFileSize
}

func structuredELTRequiresWebbed(format activities.StructuredELTFormat) bool {
	return format == activities.StructuredELTFormatSMSXML || isHTMLFormat(format)
}

// ensureWebbedLoaded verifies, from DuckDB itself and on the exact leased
// PostgreSQL connection that will execute read_xml, that the Webbed reader is
// available. It deliberately does NOT call duckdb.load_extension or
// duckdb_extensions(): the engine connects as a non-superuser, and pg_duckdb
// disables LocalFileSystem for those roles, so both calls fail with
// "File system LocalFileSystem has been disabled by configuration" (seen live
// 2026-09-20). Webbed is registered once by a superuser
// (scripts/duckdb_install_extensions.sql -> duckdb.extensions, autoload) and
// pg_duckdb loads it at session start; duckdb_functions() is a catalog read
// that needs no filesystem.
func ensureWebbedLoaded(ctx context.Context, session structuredELTSession) error {
	var loaded bool
	if err := session.QueryRow(ctx, `
		SELECT (extension_status['ready'])::boolean
		FROM duckdb.query($webbed_status$
			SELECT count(*) > 0 AS ready FROM duckdb_functions() WHERE function_name = 'read_xml'
		$webbed_status$) AS extension_status`).Scan(&loaded); err != nil {
		return fmt.Errorf("verify DuckDB Webbed extension on extraction session: %w", err)
	}
	if !loaded {
		return errors.New("DuckDB Webbed extension is not loaded on extraction session; run scripts/duckdb_install_extensions.sql as a superuser")
	}
	return nil
}

type structuredELTRows struct {
	rows    pgx.Rows
	release func()
	closed  bool
	// extendedStatus identifies templates that emit status/reason explicitly;
	// false retains the legacy three-column parsed-row transport.
	extendedStatus bool
}

// Next reads one canonical extraction row and its optional explicit status.
// Input is a cancellation context; output is one row or EOF. It advances the
// leased cursor and closes it on EOF/error. Pick through the existing immutable
// bundle Activity; legacy templates preserve their three-column shape.
func (r *structuredELTRows) Next(ctx context.Context) (activities.StructuredELTRow, error) {
	if err := ctx.Err(); err != nil {
		return activities.StructuredELTRow{}, err
	}
	if !r.rows.Next() {
		if err := r.rows.Err(); err != nil {
			_ = r.Close()
			return activities.StructuredELTRow{}, err
		}
		_ = r.Close()
		return activities.StructuredELTRow{}, io.EOF
	}
	var storedBytes, nativeFields, nativeMetadata, status, reason string
	destinations := []any{&storedBytes, &nativeFields, &nativeMetadata}
	if r.extendedStatus {
		destinations = append(destinations, &status, &reason)
	}
	if err := r.rows.Scan(destinations...); err != nil {
		return activities.StructuredELTRow{}, err
	}
	return activities.StructuredELTRow{
		StoredBytes: []byte(storedBytes), NativeFields: []byte(nativeFields),
		NativeMetadata: []byte(nativeMetadata),
		RecordStatus:   parser.RecordStatus(status), StatusReason: reason,
	}, nil
}

func (r *structuredELTRows) Close() error {
	if r.closed {
		return nil
	}
	r.closed = true
	r.rows.Close()
	if r.release != nil {
		r.release()
	}
	return nil
}

// defaultRetainedObjectRoot is where the worker retains originals
// (file:///data/proffer/source-objects/objects/sha256/..). The database mounts
// the same host folder read-only at the same path (deploy/data-pg.yaml).
const defaultRetainedObjectRoot = "/data/proffer/source-objects/"

// retainedObjectRoot is the database-visible retained-object folder;
// DUCKDB_RETAINED_OBJECT_ROOT overrides it and "off" disables local reads.
func retainedObjectRoot() string {
	root := strings.TrimSpace(os.Getenv("DUCKDB_RETAINED_OBJECT_ROOT"))
	switch root {
	case "":
		return defaultRetainedObjectRoot
	case "off":
		return ""
	}
	return strings.TrimSuffix(root, "/") + "/"
}

// retainedObjectLocalPath returns the local path of a file:// retained object
// inside the retained-object root. Anything else -- another scheme, a path
// outside the root, a traversal segment, the reserved quote tag -- is refused
// and the caller falls back to the object-store locator.
func retainedObjectLocalPath(objectURI string) (string, bool) {
	root := retainedObjectRoot()
	trimmed := strings.TrimSpace(objectURI)
	if root == "" || !strings.HasPrefix(trimmed, "file://") {
		return "", false
	}
	local := strings.TrimPrefix(trimmed, "file://")
	if !strings.HasPrefix(local, root) || len(local) == len(root) {
		return "", false
	}
	if strings.ContainsAny(local, "?#\x00") || strings.Contains(local, "$"+eltDuckDBQuoteTag+"$") {
		return "", false
	}
	for _, segment := range strings.Split(local, "/") {
		if segment == ".." || segment == "." {
			return "", false
		}
	}
	return local, true
}

// duckDBSourceURL maps only locators that the PostgreSQL-hosted DuckDB can
// resolve. upload:// and retained worker-local file:// references fail closed;
// callers must first retain the source at a shared object-store locator.
func duckDBSourceURL(sourceKey string) (string, error) {
	trimmed := strings.TrimSpace(sourceKey)
	if strings.Contains(trimmed, "$"+eltDuckDBQuoteTag+"$") {
		return "", errors.New("structured elt source locator contains the reserved DuckDB quote tag")
	}
	switch {
	case strings.HasPrefix(trimmed, "r2://"):
		return "s3://" + strings.TrimPrefix(trimmed, "r2://"), nil
	case strings.HasPrefix(trimmed, "s3://"), strings.HasPrefix(trimmed, "https://"):
		return trimmed, nil
	default:
		// Any configured S3-compatible store (OBJECT_STORES_JSON) reads as s3://; the
		// matching DuckDB secret is scoped to its bucket (scripts/duckdb_object_store_secrets.sh).
		if scheme, rest, found := strings.Cut(trimmed, "://"); found {
			if stores, err := objectstores.StoresFromEnv(); err == nil && stores.Has(scheme) {
				return "s3://" + rest, nil
			}
		}
		return "", fmt.Errorf("structured elt source locator %q is not PostgreSQL/DuckDB-readable", sourceKey)
	}
}

// structuredELTQuery renders the default query for one structured format.
// Inputs are a format and source URL; output is SQL without I/O or writes.
// Legacy templates use three columns; native ChatGPT v2 also carries raw status
// and reason. Pick for new selections; legacy pinned receipts use v1 dispatch.
// Each template preserves source-native data in
// stored_bytes/native_metadata and projects the common native fields needed by
// the existing generic normalizer. No template writes a database table.
func structuredELTQuery(format activities.StructuredELTFormat, sourceURL string) (string, error) {
	if format == activities.StructuredELTFormatChatGPTJSON {
		return chatGPTNativeQuery(sourceURL)
	}
	if strings.TrimSpace(sourceURL) == "" {
		return "", errors.New("structured elt requires a non-empty DuckDB source url")
	}
	url := strings.ReplaceAll(sourceURL, "'", "''")
	switch format {
	case activities.StructuredELTFormatClaudeJSON:
		return claudeAIExportQuery(sourceURL)
	case activities.StructuredELTFormatCSV:
		return fmt.Sprintf(`
			WITH source_rows AS (
				SELECT to_json(row_value)::VARCHAR AS raw_json
				FROM read_csv_auto('%s', all_varchar=true) AS row_value
			)
			SELECT raw_json AS stored_bytes,
				json_object('record_kind', 'row', 'body', raw_json)::VARCHAR AS native_fields,
				json_object('duckdb_template', 'csv_v1', 'source_row', raw_json::JSON)::VARCHAR AS native_metadata
			FROM source_rows`, url), nil
	case activities.StructuredELTFormatNDJSON:
		return fmt.Sprintf(`
			-- read_json_objects keeps each line as written (no schema inference across
			-- lines). A line shaped like derive/smsthreads output (source_pos + thread +
			-- kind message) becomes a MESSAGE row, so SBV-derived thread chunks of a large
			-- SMS backup normalize exactly like the sms_xml_v1 rows; every other line stays
			-- a generic object. Normalization keys on native_fields shape, never on format.
			-- Proven live on a real derived chunk as platform_runtime, 2026-09-20.
			WITH source_rows AS (
				SELECT json::VARCHAR AS raw_json, json AS doc
				FROM read_json_objects('%s', format='newline_delimited')
			), shaped AS (
				SELECT *, (json_extract_string(doc, '$.source_pos') IS NOT NULL
					AND json_extract_string(doc, '$.thread') IS NOT NULL
					AND json_extract_string(doc, '$.kind') IN ('sms', 'mms', 'message')) AS is_thread_line
				FROM source_rows
			)
			SELECT raw_json AS stored_bytes,
				CASE WHEN is_thread_line THEN json_object(
					'record_kind', 'message',
					'body', coalesce(json_extract_string(doc, '$.content'), ''),
					'sender', json_extract_string(doc, '$.sender'),
					'recipients', coalesce(json_extract(doc, '$.recipients[*].identity'), json_array()),
					'participants', coalesce(json_extract(doc, '$.participants'), json_array()),
					'occurred_at', json_extract_string(doc, '$.occurred_at'),
					'attachments', coalesce(json_extract(doc, '$.attachments'), json_array()),
					-- Parts the backup names but carries no bytes for (SBV kind
					-- mms_part_without_payload) and failed decodes: the missing-payload
					-- check reads these, so they must survive normalization (2026-09-20).
					'attachment_references', coalesce(json_extract(doc, '$.attachment_references'), json_array()),
					'attachment_failures', coalesce(json_extract(doc, '$.attachment_failures'), json_array()))
				ELSE json_object('record_kind', 'object', 'body', raw_json) END::VARCHAR AS native_fields,
				json_object('duckdb_template', 'ndjson_v1',
					'line_schema', CASE WHEN is_thread_line THEN 'smsthreads' ELSE 'generic' END,
					'source_row', doc)::VARCHAR AS native_metadata
			FROM shaped`, url), nil
	case activities.StructuredELTFormatSMSXML:
		return fmt.Sprintf(`
			WITH source_rows AS (
				SELECT 'sms' AS source_kind, to_json(row_value)::JSON AS source_row
				FROM read_xml('%[1]s', record_element := 'sms', all_varchar := true, maximum_file_size := %[2]d) AS row_value
				UNION ALL
				SELECT 'mms' AS source_kind, to_json(row_value)::JSON AS source_row
				FROM read_xml('%[1]s', record_element := 'mms', all_varchar := true, maximum_file_size := %[2]d) AS row_value
			), projected AS (
				SELECT *,
					coalesce(
						json_extract_string(source_row, '$.address'),
						json_extract_string(source_row, '$."@address"')
					) AS address,
					coalesce(
						json_extract_string(source_row, '$.type'),
						json_extract_string(source_row, '$."@type"')
					) AS message_type,
					coalesce(
						json_extract_string(source_row, '$.date'),
						json_extract_string(source_row, '$."@date"')
					) AS date_ms,
					coalesce(
						nullif(json_extract_string(source_row, '$.body'), 'null'),
						nullif(json_extract_string(source_row, '$."@body"'), 'null'),
						json_extract_string(source_row, '$.parts.part[0].text'),
						json_extract_string(source_row, '$.parts.part[0]."@text"'),
						json_extract_string(source_row, '$.parts.part.text'),
						json_extract_string(source_row, '$.parts.part."@text"'),
						''
					) AS body
				FROM source_rows
			), timestamped AS (
				SELECT *, CASE
					WHEN try_cast(date_ms AS BIGINT) IS NULL THEN NULL
					ELSE strftime(
						epoch_ms(try_cast(date_ms AS BIGINT)),
						'%%Y-%%m-%%dT%%H:%%M:%%S.%%fZ'
					)
				END AS occurred_at
				FROM projected
			)
			SELECT source_row::VARCHAR AS stored_bytes,
				json_object(
					'record_kind', 'message', 'body', body,
					'sender', CASE WHEN message_type = '2' THEN 'self' ELSE address END,
					'recipients', CASE WHEN message_type = '2' THEN json_array(address) ELSE json_array('self') END,
					'participants', json_array('self', address),
					'occurred_at', occurred_at
				)::VARCHAR AS native_fields,
				json_object(
					'duckdb_template', 'sms_xml_v1', 'source_kind', source_kind,
					'date_ms', date_ms, 'source_row', source_row
				)::VARCHAR AS native_metadata
			FROM timestamped
			ORDER BY try_cast(date_ms AS BIGINT), source_kind`, url, xmlMaximumFileSize()), nil
	case legacyChatGPTQueryFormat:
		return fmt.Sprintf(`
			WITH source_document AS (
				SELECT content::JSON AS document FROM read_text('%s')
			), conversations AS (
				SELECT try_cast(conversation.key AS BIGINT) AS conversation_index,
					conversation.value AS conversation
				FROM source_document, json_each(document) AS conversation
			), nodes AS (
				SELECT conversation_index, conversation, node.key AS node_id,
					json_extract(node.value, '$.message') AS message
				FROM conversations, json_each(json_extract(conversation, '$.mapping')) AS node
			), messages AS (
				SELECT *, json_extract_string(message, '$.author.role') AS role,
					coalesce(json_extract_string(message, '$.content.parts[0]'), '') AS body,
					coalesce(
						try_cast(json_extract_string(message, '$.create_time') AS DOUBLE),
						try_cast(json_extract_string(conversation, '$.create_time') AS DOUBLE)
					) AS created_at
				FROM nodes WHERE json_type(message) = 'OBJECT'
			)
			SELECT message::VARCHAR AS stored_bytes,
				json_object(
					'record_kind', 'message', 'body', body, 'sender', role,
					'participants', json_array(role)
				)::VARCHAR AS native_fields,
				json_object(
					'duckdb_template', 'chatgpt_json_array_v1',
					'conversation_index', conversation_index,
					'conversation_id', json_extract_string(conversation, '$.id'),
					'conversation_title', json_extract_string(conversation, '$.title'),
					'node_id', node_id, 'created_at', created_at
				)::VARCHAR AS native_metadata
			FROM messages WHERE length(trim(body)) > 0
			ORDER BY conversation_index, created_at, node_id`, url), nil
	case "bracketed_message_transcript_v1":
		// Split on the same headers as sourceformat.Detect. Preserve source order,
		// blank lines within messages, and timestamp text without assuming a zone.
		return fmt.Sprintf(`
			WITH lines AS (
				SELECT rtrim(line, chr(13)) AS line, line_no
				FROM read_text('%s'), unnest(string_split(content, chr(10))) WITH ORDINALITY AS l(line, line_no)
			), classified AS (
				SELECT *, regexp_extract(trim(line), '^\[(\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?)\]\s*([^:]+):\s*$', ['timestamp', 'sender']) AS header
				FROM lines
			), numbered AS (
				SELECT *, count(nullif(header.timestamp, '')) OVER (ORDER BY line_no) AS block_index
				FROM classified
			), blocks AS (
				SELECT block_index, string_agg(line, chr(10) ORDER BY line_no) AS raw_block,
					first(trim(header.timestamp) ORDER BY line_no) AS raw_timestamp,
					first(trim(header.sender) ORDER BY line_no) AS sender,
					coalesce(string_agg(line, chr(10) ORDER BY line_no)
						FILTER (WHERE header.timestamp = ''), '') AS body
				FROM numbered GROUP BY block_index
			)
			SELECT raw_block AS stored_bytes,
				CASE WHEN block_index = 0 THEN json_object('record_kind', 'object', 'doc_text', body)
					ELSE json_object('record_kind', 'message', 'body', trim(body, chr(10)),
						'sender', sender, 'occurred_at', raw_timestamp) END::VARCHAR AS native_fields,
				json_object('duckdb_template', 'bracketed_message_transcript_v1', 'block_index', block_index,
					'raw_timestamp', nullif(raw_timestamp, ''), 'sender_label', nullif(sender, ''))::VARCHAR AS native_metadata
			FROM blocks WHERE block_index > 0 OR regexp_matches(raw_block, '\S')
			ORDER BY block_index`, url), nil
	case activities.StructuredELTFormatIMessageText:
		return fmt.Sprintf(`
			WITH source_document AS (
				SELECT regexp_split_to_array(content, '\r?\n\r?\n+') AS record_blocks
				FROM read_text('%s')
			), blocks AS (
				SELECT generate_subscripts(record_blocks, 1) AS block_index,
					unnest(record_blocks) AS raw_block
				FROM source_document
			), parsed AS (
				SELECT *, regexp_split_to_array(raw_block, '\r?\n') AS lines
				FROM blocks WHERE length(trim(raw_block)) > 0
			), projected AS (
				SELECT *,
					CASE WHEN array_length(lines) >= 2 AND length(trim(list_extract(lines, 2))) > 0
						THEN trim(list_extract(lines, 2)) ELSE 'system' END AS sender,
					CASE WHEN array_length(lines) >= 3
						THEN array_to_string(list_slice(lines, 3, array_length(lines)), '\n')
						ELSE regexp_replace(raw_block, '^[^\r\n]*[AP]M\s*', '') END AS body
				FROM parsed
			)
			SELECT raw_block AS stored_bytes,
				json_object(
					'record_kind', 'message', 'body', trim(body),
					'sender', CASE WHEN lower(sender) IN ('me', 'you') THEN 'self' ELSE sender END,
					'participants', CASE WHEN lower(sender) IN ('me', 'you')
						THEN json_array('self') ELSE json_array('self', sender) END
				)::VARCHAR AS native_fields,
				json_object(
					'duckdb_template', 'imessage_text_v1', 'block_index', block_index,
					'raw_timestamp', regexp_extract(raw_block, '^([^\r\n]+?[AP]M)', 1),
					'sender_label', sender
				)::VARCHAR AS native_metadata
			FROM projected ORDER BY block_index`, url), nil
	default:
		return "", fmt.Errorf("structured elt format %q has no query template", format)
	}
}

// DedicatedELTTemplates exports unchanged retained SQL variants for dedicated-server deployment.
// Inputs: none. Outputs: template map with source markers. Effects: none; choose for manifest generation.
func DedicatedELTTemplates() (map[string]string, error) {
	formats := []activities.StructuredELTFormat{activities.StructuredELTFormatCSV, activities.StructuredELTFormatNDJSON,
		activities.StructuredELTFormatSMSXML, activities.StructuredELTFormatChatGPTJSON, activities.StructuredELTFormatClaudeJSON,
		activities.StructuredELTFormatIMessageText, activities.StructuredELTFormatFacebookMessenger, activities.StructuredELTFormatFacebookMessengerHTML,
		activities.StructuredELTFormatGenericHTML, activities.StructuredELTFormatPlainText, legacyChatGPTQueryFormat,
		"bracketed_message_transcript_v1"}
	result := make(map[string]string, len(formats))
	for _, format := range formats {
		sql, err := structuredELTQueryFor(format, "__PROPRIA_SOURCE_URL__", "b2://__PROPRIA_BUCKET__/__PROPRIA_FOLDER__/__PROPRIA_FILE__")
		if err != nil {
			return nil, err
		}
		result[string(format)] = strings.ReplaceAll(sql, "\r\n", "\n")
	}
	for name, sql := range dedicatedelt.NativeRawTemplates() {
		result[name] = sql
	}
	return result, nil
}

type dedicatedStructuredRows struct {
	stream         *dedicatedelt.Stream
	extendedStatus bool
}

// Next preserves all native parser fields while requiring the server completion receipt.
// Input: Activity context. Output: one source-native row; effects: reads dedicated transport.
func (r *dedicatedStructuredRows) Next(ctx context.Context) (activities.StructuredELTRow, error) {
	raw, err := r.stream.Next(ctx)
	if err != nil {
		return activities.StructuredELTRow{}, err
	}
	return decodeDedicatedStructuredRow(raw, r.extendedStatus)
}

func decodeDedicatedStructuredRow(raw json.RawMessage, extended bool) (activities.StructuredELTRow, error) {
	var values map[string]json.RawMessage
	if err := json.Unmarshal(raw, &values); err != nil {
		return activities.StructuredELTRow{}, err
	}
	required := []string{"stored_bytes", "native_fields", "native_metadata"}
	if extended {
		required = append(required, "record_status", "status_reason")
	}
	fields := map[string]string{}
	for _, key := range required {
		value, ok := values[key]
		if !ok {
			return activities.StructuredELTRow{}, fmt.Errorf("dedicated row lacks %s", key)
		}
		// SQL VARCHAR values arrive as JSON strings. Never marshal native JSON strings again.
		if string(value) == "null" {
			if key == "status_reason" {
				continue
			}
			return activities.StructuredELTRow{}, fmt.Errorf("dedicated row has null %s", key)
		}
		var text string
		if err := json.Unmarshal(value, &text); err != nil {
			return activities.StructuredELTRow{}, fmt.Errorf("dedicated row %s: %w", key, err)
		}
		fields[key] = text
	}
	return activities.StructuredELTRow{StoredBytes: []byte(fields["stored_bytes"]), NativeFields: json.RawMessage(fields["native_fields"]), NativeMetadata: json.RawMessage(fields["native_metadata"]), RecordStatus: parser.RecordStatus(fields["record_status"]), StatusReason: fields["status_reason"]}, nil
}

// Close releases the dedicated HTTP response; it does not finalize parser output.
// Inputs: none. Outputs: transport error; effects: closes response. Choose on all Activity exits.
func (r *dedicatedStructuredRows) Close() error { return r.stream.Close() }

// locatorStructuredRows adapts a locator-mode extraction to the same row contract.
// The extraction host read the source itself from object storage, so no bytes were
// staged on either side; every other guarantee (server completion receipt, native
// field shape) is identical to the byte-transfer path.
type locatorStructuredRows struct {
	stream         *dedicatedelt.LocatorStream
	extendedStatus bool
}

// Next preserves all native parser fields while requiring the server completion receipt.
func (r *locatorStructuredRows) Next(ctx context.Context) (activities.StructuredELTRow, error) {
	raw, err := r.stream.Next(ctx)
	if err != nil {
		return activities.StructuredELTRow{}, err
	}
	return decodeDedicatedStructuredRow(raw, r.extendedStatus)
}

// Close releases the locator HTTP response without claiming successful completion.
func (r *locatorStructuredRows) Close() error { return r.stream.Close() }

// dedicatedLocator reports the object-store locator the extraction host can read directly,
// or an error when only this worker can reach the source.
// Inputs: the retained object URI and the resolved source key. Output: an s3:// or b2://
// locator. Effects: none. Choose it to keep source bytes out of both the worker and the
// extraction host; a file://, upload:// or unrecognized locator fails so the caller falls
// back to transferring the bytes it can open.
func dedicatedLocator(retainedURI, sourceKey string) (string, error) {
	for _, candidate := range []string{retainedURI, sourceKey} {
		trimmed := strings.TrimSpace(candidate)
		if strings.HasPrefix(trimmed, "s3://") || strings.HasPrefix(trimmed, "b2://") {
			return trimmed, nil
		}
	}
	return "", errors.New("retained original is not at an object-store locator")
}

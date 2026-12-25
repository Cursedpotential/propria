package smsraw

import (
	"archive/zip"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path"
	"regexp"
	"strconv"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/dedicatedelt"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
	"golang.org/x/sync/semaphore"
)

// NativeInput describes one approved native source, with a direct thread only where applicable.
type NativeInput struct {
	Format                 string `json:"format"`
	ThreadKey              string `json:"thread_key"`
	Zone                   string `json:"zone"`
	Actor                  string `json:"actor"`
	ExpectedCount          int    `json:"expected_count"`
	SHA256                 string `json:"sha256"`
	ArchiveMemberOperation string `json:"archive_member_operation,omitempty"`
}

type NativeReceipt struct {
	Table          string `json:"table"`
	Parsed         int    `json:"parsed"`
	Added          int    `json:"added"`
	AlreadyPresent int    `json:"already_present"`
	Normalized     int    `json:"normalized"`
	RunID          string `json:"run_id"`
	TemplateSHA256 string `json:"template_sha256,omitempty"`
}

var nativeDirectThread = regexp.MustCompile(`^\+[1-9][0-9]{1,14}$`)

func wholeNativeSource(format string) bool {
	switch format {
	case formatGoogleFiHistory, formatGoogleFiTakeout, formatGooglePhotos:
		return true
	default:
		return false
	}
}

func nativeExtension(format, ext string) bool {
	switch format {
	case formatGoogleFiHistory:
		return ext == ".csv"
	case formatGoogleFiTakeout:
		return ext == ".txt" || ext == ".tsv"
	case formatGooglePhotos:
		return ext == ".json"
	default:
		return ext == ".html" || ext == ".zip" || (format == parseonly.FormatTextNowHTML && ext == "")
	}
}

func archiveSource(store *SourceStore) *VaultArchiveLineage {
	if store != nil && store.Pin != nil {
		return store.Pin.Archive
	}
	return nil
}

func approvedArchiveNative(r ProcessRequest) bool {
	archive := archiveSource(r.SourceStore)
	if archive == nil {
		return r.Native == nil || r.Native.ArchiveMemberOperation == ""
	}
	return r.Native != nil && wholeNativeSource(r.Native.Format) &&
		r.BackupHolder == "matt" && r.Native.ArchiveMemberOperation != "" &&
		r.Native.ArchiveMemberOperation == archive.MemberOperation &&
		archive.MemberOperation == r.SourceStore.Pin.Member &&
		r.Native.SHA256 == r.SourceStore.Pin.Digest &&
		r.VersionID == r.SourceStore.Pin.Commit && r.SourceSize == r.SourceStore.Pin.Size
}

// The current move's membership generation may be revalidated, but the saved
// source version, manifest, and complete archive lineage must remain identical.
func nativeArchiveRunMatches(saved, current *VaultPin) bool {
	return saved != nil && current != nil && saved.Archive != nil && current.Archive != nil &&
		*saved.Archive == *current.Archive && saved.Manifest == current.Manifest &&
		saved.Library == current.Library && saved.Member == current.Member &&
		saved.Commit == current.Commit && saved.Digest == current.Digest &&
		saved.Path == current.Path && saved.Key == current.Key && saved.Size == current.Size &&
		saved.Cell == current.Cell && saved.Package == current.Package && saved.Holder == current.Holder
}

func (s *Service) processNative(ctx context.Context, r ProcessRequest) (*Processed, error) {
	if !approvedArchiveNative(r) {
		return nil, errors.New("Archive derivative requires its explicit approved native source pin")
	}
	n := *r.Native
	table := ""
	switch n.Format {
	case parseonly.FormatIMessageHTML:
		table = "imessage_raw"
	case parseonly.FormatGoogleVoice:
		table = "google_voice_raw"
	case parseonly.FormatTextNowHTML:
		table = "textnow_raw"
	case formatGoogleFiHistory, formatGoogleFiTakeout:
		table = "google_fi_usage_raw"
	case formatGooglePhotos:
		table = "google_photos_comment_raw"
	default:
		return nil, errors.New("unsupported native SMS source format")
	}
	whole := wholeNativeSource(n.Format)
	templateSHA := ""
	if whole {
		sql, ok := dedicatedelt.NativeRawTemplate(n.Format)
		if !ok {
			return nil, errors.New("native raw source has no retained template")
		}
		templateSHA = dedicatedelt.TemplateHash(sql)
	}
	scopeValid := (!whole && nativeDirectThread.MatchString(n.ThreadKey)) ||
		(whole && n.ThreadKey == "" && n.Zone == "")
	digest, err := hex.DecodeString(n.SHA256)
	if err != nil || len(digest) != sha256.Size || n.ExpectedCount < 1 || strings.TrimSpace(n.Actor) == "" ||
		r.BackupHolder != "matt" || !cellName.MatchString(r.CellID) || !scopeValid ||
		r.SourceSize <= 0 || r.VersionID == "" || r.VersionID == "null" {
		return nil, errors.New("native import requires an approved Matt Cell source, exact pin, digest, count and applicable source scope")
	}
	n.SHA256 = hex.EncodeToString(digest)
	keyBytes, err := base64.RawURLEncoding.DecodeString(r.SourceID)
	key := string(keyBytes)
	ext := strings.ToLower(path.Ext(key))
	if err != nil || key == "." || path.IsAbs(key) || path.Clean(key) != key || strings.HasPrefix(key, "../") ||
		strings.ContainsAny(key, "\\\x00") || !nativeExtension(n.Format, ext) || (r.ReadKey != "" && r.ReadKey != key) {
		return nil, ErrNotFound
	}
	var zone *time.Location
	if n.Zone != "" {
		if n.Zone == "Local" {
			return nil, errors.New("native import requires a named IANA zone")
		}
		zone, err = time.LoadLocation(n.Zone)
		if err != nil {
			return nil, fmt.Errorf("load native source zone: %w", err)
		}
	}
	source := s.sourceAddress(key)
	runIdentity := []string{n.Format, r.CellID, source, r.VersionID}
	archive := archiveSource(r.SourceStore)
	if archive != nil {
		runIdentity = append(runIdentity, archive.MemberOperation)
	}
	runHash := sha256.Sum256([]byte(lit(runIdentity)))
	runID := "native_" + hex.EncodeToString(runHash[:])
	value, _ := s.cacheLocks.LoadOrStore(runID, semaphore.NewWeighted(1))
	lock := value.(*semaphore.Weighted)
	if err := lock.Acquire(ctx, 1); err != nil {
		return nil, err
	}
	defer lock.Release(1)
	processed := &Processed{SourceID: r.SourceID, CellID: r.CellID, Package: path.Base(path.Dir(key)), Threads: 1, VersionID: r.VersionID}
	if archive != nil {
		processed.Package = path.Base(path.Dir(archive.Original.Path))
	}
	statement := fmt.Sprintf("SELECT status, native_input, native_receipt, native_template_sha256, vault_source FROM ONLY type::record('run', %s);", lit(runID))
	if !whole {
		statement += fmt.Sprintf(" SELECT VALUE decision FROM sms_thread_decision WHERE thread_key = %s;", lit(n.ThreadKey))
	} else {
		processed.Threads = 0
	}
	result, err := s.query(ctx, statement)
	if err != nil {
		return nil, err
	}
	if (whole && len(result) != 1) || (!whole && (len(result) != 2 || string(result[1]) != `["keep"]`)) {
		return nil, errors.New("native import requires the saved Keep decision for this exact thread")
	}
	var saved *struct {
		Status      string         `json:"status"`
		Input       NativeInput    `json:"native_input"`
		Receipt     *NativeReceipt `json:"native_receipt"`
		TemplateSHA string         `json:"native_template_sha256"`
		VaultSource *VaultPin      `json:"vault_source"`
	}
	if err := json.Unmarshal(result[0], &saved); err != nil {
		return nil, err
	}
	if saved != nil {
		if whole && saved.TemplateSHA != templateSHA {
			return nil, errors.New("native source version is already bound to a different retained template; preserve the existing result")
		}
		if saved.Input.Format != n.Format || saved.Input.ThreadKey != n.ThreadKey ||
			saved.Input.ExpectedCount != n.ExpectedCount || saved.Input.SHA256 != n.SHA256 ||
			saved.Input.ArchiveMemberOperation != n.ArchiveMemberOperation {
			return nil, errors.New("native source version already bound to different import inputs")
		}
		if archive != nil && !nativeArchiveRunMatches(saved.VaultSource, r.SourceStore.Pin) {
			return nil, errors.New("Native run belongs to a different retained archive lineage")
		}
		// Revisit missing projections after a reviewed identifier correction.
		recheck := saved.Status == "completed" && saved.Receipt != nil && table == "imessage_raw" &&
			n.Zone == "UTC" && saved.Input.Zone == n.Zone && saved.Receipt.Normalized < saved.Receipt.Parsed
		if saved.Input.Zone != n.Zone || recheck {
			if saved.Status != "completed" || saved.Receipt == nil || saved.Receipt.Parsed != n.ExpectedCount ||
				table != "imessage_raw" || (saved.Input.Zone != "" && !recheck) || n.Zone != "UTC" {
				return nil, errors.New("only an unresolved completed iMessage export can be confirmed as UTC")
			}
			count, err := s.projectNative(ctx, table, runID, n.ThreadKey, &n)
			if err != nil {
				return nil, err
			}
			saved.Receipt.Normalized = count
			if _, err := s.query(ctx, fmt.Sprintf(`UPDATE type::record('run', %s)
				SET native_input.zone = %s, native_receipt.normalized = %d,
				zone_review = zone_review ?? {actor: %s, zone: %s, confirmed_at: time::now()} RETURN NONE;`,
				lit(runID), lit(n.Zone), count, lit(n.Actor), lit(n.Zone))); err != nil {
				return nil, err
			}
		}
		if saved.Status == "completed" && saved.Receipt != nil {
			processed.Native = saved.Receipt
			return processed, nil
		}
	}

	// Retain parser output only for this attempt. No RAW write precedes digest,
	// timestamp and count validation over the complete pinned original.
	rows, err := os.CreateTemp("", "sms-native-*.ndjson")
	if err != nil {
		return nil, err
	}
	defer os.Remove(rows.Name())
	defer rows.Close()
	if err := s.stageNative(ctx, r, n, key, ext, source, zone, rows); err != nil {
		return nil, err
	}
	if _, err := rows.Seek(0, io.SeekStart); err != nil {
		return nil, err
	}
	selected := []string{}
	if !whole {
		selected = append(selected, n.ThreadKey)
	}
	start := map[string]any{
		"run_id": runID, "status": "running", "format": n.Format, "native_input": n,
		"source_b2_address": source, "source_b2_version_id": r.VersionID, "source_file_name": path.Base(key),
		"cell_id": r.CellID, "backup_holder": r.BackupHolder, "tables": []string{table}, "selected_threads": selected,
	}
	if whole {
		start["native_template_sha256"] = templateSHA
	}
	if archive != nil {
		start["vault_source"] = r.SourceStore.Pin
		start["archive_lineage"] = archive
	}
	if _, err := s.query(ctx, fmt.Sprintf("UPSERT type::record('run', %s) MERGE %s RETURN NONE;", lit(runID), lit(start))); err != nil {
		return nil, err
	}
	added, err := s.writeNative(ctx, json.NewDecoder(rows), table, runID, n.ThreadKey)
	if err != nil {
		statusCtx, cancel := context.WithTimeout(context.WithoutCancel(ctx), 5*time.Second)
		defer cancel()
		_, _ = s.query(statusCtx, fmt.Sprintf("UPDATE type::record('run', %s) SET status = 'failed' WHERE status = 'running' RETURN NONE;", lit(runID)))
		return nil, err
	}
	counts, err := s.query(ctx, fmt.Sprintf("SELECT VALUE count() FROM %s WHERE runs CONTAINS %s GROUP ALL;", table, lit(runID)))
	if err != nil || len(counts) != 1 || string(counts[0]) != fmt.Sprintf("[%d]", n.ExpectedCount) {
		s.fail(ctx, runID, errors.New("native RAW count mismatch"))
		return nil, errors.New("native RAW readback did not match the reviewed count")
	}
	normalized := 0
	if !whole {
		normalized, err = s.normalizeNative(ctx, table, runID, n.ThreadKey)
		if err != nil {
			s.fail(ctx, runID, errors.New("native RAW verified, normalization incomplete"))
			return nil, err
		}
	}
	receipt := &NativeReceipt{Table: table, Parsed: n.ExpectedCount, Added: added, AlreadyPresent: n.ExpectedCount - added, Normalized: normalized, RunID: runID, TemplateSHA256: templateSHA}
	complete := map[string]any{
		"status": "completed", "native_receipt": receipt, "selected_count": receipt.Parsed,
		"rows_added": receipt.Added, "rows_already_present": receipt.AlreadyPresent,
	}
	if _, err := s.query(ctx, fmt.Sprintf("UPDATE type::record('run', %s) MERGE object::extend(%s, {completed_at: time::now()}) RETURN NONE;", lit(runID), lit(complete))); err != nil {
		return nil, err
	}
	processed.Native = receipt
	return processed, nil
}

// archiveRange reuses the pinned object reader and its range cache for ZIP members.
type archiveRange struct{ rawcopy.RangeOpener }

func (a archiveRange) OpenRange(_ context.Context, _ humancontext.Source, start, end int64) (io.ReadCloser, error) {
	return a.RangeOpener(start, end-start)
}

func (s *Service) stageNative(ctx context.Context, r ProcessRequest, n NativeInput, key, ext, source string, zone *time.Location, rows io.Writer) error {
	original, err := s.open(ctx, key, r.VersionID, r.SourceSize)
	if err != nil {
		return err
	}
	defer original.Close()
	hash := sha256.New()
	var content io.Reader = io.TeeReader(original, hash)
	memberName := ""
	if ext == ".zip" {
		if _, err := io.Copy(hash, original); err != nil {
			return err
		}
		pin := humancontext.Source{ByteLength: r.SourceSize, ProviderVersionID: r.VersionID}
		reader := acquisition.NewPinnedArchiveReaderAt(ctx, archiveRange{s.openRange(ctx, key, r.VersionID)}, pin)
		archive, err := acquisition.OpenNativeZIP(ctx, reader, r.SourceSize)
		if err != nil {
			return err
		}
		var selected *zip.File
		for _, entry := range archive.File {
			if !strings.EqualFold(path.Base(entry.Name), "index.html") {
				continue
			}
			if selected != nil || !entry.Mode().IsRegular() || path.IsAbs(entry.Name) || path.Clean(entry.Name) != entry.Name ||
				strings.ContainsAny(entry.Name, "\\\x00:") || strings.HasPrefix(entry.Name, "../") {
				return errors.New("native archive requires one canonical index.html")
			}
			selected = entry
		}
		if selected == nil {
			return errors.New("native archive is missing index.html")
		}
		member, err := selected.Open()
		if err != nil {
			return err
		}
		defer member.Close()
		content, memberName = member, selected.Name
	}
	ordinal := 0
	if wholeNativeSource(n.Format) {
		ordinal, err = stageStructuredNative(ctx, n, r, source, content, rows)
	} else {
		importer, newErr := parseonly.New(n.Format)
		if newErr != nil {
			return newErr
		}
		encoder := json.NewEncoder(rows)
		err = importer.Parse(ctx, content, func(_ context.Context, record parseonly.Record) error {
			ordinal++
			if ordinal > n.ExpectedCount || record.Status != parseonly.StatusParsed {
				return fmt.Errorf("native parser produced unexpected record at ordinal %d", ordinal)
			}
			row, err := nativeRow(n, r, source, memberName, zone, ordinal, record)
			if err != nil {
				return fmt.Errorf("native record %d: %w", ordinal, err)
			}
			return encoder.Encode(row)
		})
	}
	if err != nil {
		return err
	}
	if _, err := io.Copy(io.Discard, content); err != nil {
		return err
	}
	if ordinal != n.ExpectedCount || hex.EncodeToString(hash.Sum(nil)) != n.SHA256 {
		return errors.New("native source differs from approved count or whole-file digest")
	}
	return nil
}

func nativeRow(n NativeInput, r ProcessRequest, source, member string, zone *time.Location, ordinal int, rec parseonly.Record) (map[string]any, error) {
	direction, _ := rec.Metadata["direction"].(string)
	msgType := ""
	switch direction {
	case "inbound":
		msgType = "1"
	case "outbound":
		msgType = "2"
	default:
		// Voice can include a delivery notice or media with an empty sender.
		// Keep the native record in RAW. Only known directions can be projected.
		if n.Format != parseonly.FormatGoogleVoice || direction != "unknown" {
			return nil, errors.New("source does not establish message direction")
		}
	}
	if n.Format == parseonly.FormatGoogleVoice && rec.Kind != "message" {
		return nil, errors.New("source record is outside the selected message thread")
	}
	telephone, _ := rec.Metadata["telephone"].(string)
	if direction == "inbound" && nativeDirectThread.MatchString(telephone) && telephone != n.ThreadKey {
		return nil, errors.New("source telephone differs from selected thread")
	}
	stamp, wall, timeStatus := nativeTime(rec, zone)
	rawTimestamp, _ := rec.Metadata["raw_timestamp"].(string)
	row := map[string]any{
		"record_id": n.SHA256 + "_" + strconv.Itoa(ordinal), "record_hash": fmt.Sprintf("%x", sha256.Sum256(rec.Raw)),
		"platform": rec.Metadata["platform"], "format": n.Format, "element": "sms", "direction": direction, "type": msgType,
		"thread_key": n.ThreadKey, "address": n.ThreadKey, "body": rec.Content,
		"raw_timestamp": rawTimestamp, "time_status": timeStatus,
		"source_id": r.SourceID, "source_b2_address": source, "source_b2_version_id": r.VersionID,
		"source_sha256": n.SHA256, "source_position": rec.SourcePos, "ordinal": ordinal, "source_zone": n.Zone,
		"metadata": rec.Metadata, "native_record": rec, "attachment_references": rec.AttachmentReferences,
	}
	if !wall.IsZero() {
		row["date_local"] = wall.Format("2006-01-02T15:04:05.999999999")
		row["date_sort"] = wall.UnixMilli()
	}
	if !stamp.IsZero() {
		row["date"] = strconv.FormatInt(stamp.UnixMilli(), 10)
		row["date_sort"] = stamp.UnixMilli()
	}
	if member != "" {
		row["archive_member"] = member
	}
	label, _ := rec.Metadata["contact_label"].(string)
	if label == "" && direction == "inbound" {
		label, _ = rec.Metadata["sender_label"].(string)
	}
	label = strings.TrimSpace(label)
	if label != "" && !nativeDirectThread.MatchString(label) && !strings.EqualFold(label, "unknown") &&
		!strings.EqualFold(label, "me") && !strings.EqualFold(label, "self") {
		row["contact_name"] = label
	}
	return row, nil
}

func nativeTime(rec parseonly.Record, zone *time.Location) (stamp, wall time.Time, status string) {
	raw, _ := rec.Metadata["raw_timestamp"].(string)
	raw = strings.TrimSpace(raw)
	for _, layout := range []string{time.RFC3339Nano, "2006-01-02 15:04 UTC", "2006-01-02T15:04:05-0700", "2006-01-02 15:04:05 -0700"} {
		if t, err := time.Parse(layout, raw); err == nil {
			return t, time.Time{}, "source_offset"
		}
	}
	if _, err := strconv.ParseInt(raw, 10, 64); err == nil && rec.OccurredAt != nil {
		return *rec.OccurredAt, time.Time{}, "source_epoch"
	}
	if rec.OccurredAt == nil {
		return time.Time{}, time.Time{}, "unparsed"
	}
	// SBV retains the displayed wall clock in UTC for offset-less HTML. Convert
	// that wall clock only when it maps to exactly one instant in the approved zone.
	wall = rec.OccurredAt.UTC()
	if zone == nil {
		return time.Time{}, wall, "local_zone_unconfirmed"
	}
	local := time.Date(wall.Year(), wall.Month(), wall.Day(), wall.Hour(), wall.Minute(), wall.Second(), wall.Nanosecond(), zone)
	if local.Format(time.DateTime) != wall.Format(time.DateTime) {
		return time.Time{}, wall, "local_time_nonexistent"
	}
	_, offset := local.Zone()
	before, after := local.ZoneBounds()
	for _, adjacent := range []time.Time{before.Add(-time.Nanosecond), after} {
		_, other := adjacent.In(zone).Zone()
		if other != offset && local.Add(time.Duration(offset-other)*time.Second).Format(time.DateTime) == wall.Format(time.DateTime) {
			return time.Time{}, wall, "local_time_ambiguous"
		}
	}
	return local, wall, "local_zone_confirmed"
}

// nativeBatchSQL rejects any source-ordinal collision before attaching another
// run. Exact source duplicates may share rows only when the source position
// and derived payload are identical. The first row's source/version is kept;
// subsequent source pins remain in their own run record.
func nativeBatchSQL(batch []json.RawMessage, table, runID, thread string) string {
	keepCheck := ""
	collisionCheck := `IF $existing.source_sha256 != $row.source_sha256 OR
		$existing.ordinal != $row.ordinal OR $existing.source_position != $row.source_position OR
		$existing.derived_row_sha256 = NONE OR $existing.derived_row_sha256 != $row.derived_row_sha256 OR
		$existing.native_projection_sha256 = NONE OR $existing.native_projection_sha256 != $row.native_projection_sha256 OR
		$existing.template_sha256 != $row.template_sha256 OR
		$existing.native_record != $row.native_record OR $existing.metadata != $row.metadata
		{ THROW 'Native raw source ordinal already contains a different payload'; };`
	if thread != "" {
		keepCheck = fmt.Sprintf("LET $keep = SELECT VALUE decision FROM sms_thread_decision WHERE thread_key = %s; IF $keep != ['keep'] { THROW 'Native thread no longer has a saved Keep decision'; };", lit(thread))
		collisionCheck = fmt.Sprintf(`IF $existing.thread_key != %s OR
			$existing.record_hash = NONE OR $existing.record_hash != $row.record_hash OR
			$existing.source_sha256 != $row.source_sha256 OR $existing.ordinal != $row.ordinal OR
			$existing.source_position != $row.source_position
			{ THROW 'Native direct source ordinal already contains a different payload'; };`, lit(thread))
	}
	return fmt.Sprintf(`
BEGIN TRANSACTION;
%[1]s
FOR $row IN %[2]s {
	LET $id = type::record(%[3]s, $row.record_id);
	LET $existing = SELECT * FROM ONLY $id;
	IF $existing = NONE {
		CREATE ONLY $id CONTENT object::extend($row, {run: %[4]s, runs: [%[4]s]}) RETURN NONE;
	} ELSE {
		%[5]s
		UPDATE ONLY $id SET runs = array::union(runs ?? [], [%[4]s]) RETURN NONE;
	};
};
COMMIT TRANSACTION;`, keepCheck, lit(batch), lit(table), lit(runID), collisionCheck)
}

// writeNative scopes batches by count and serialized size. DB transactions keep
// each batch idempotent and preserve the first-run identity on existing rows.
func (s *Service) writeNative(ctx context.Context, rows *json.Decoder, table, runID, thread string) (int, error) {
	batch := make([]json.RawMessage, 0, 128)
	size := 0
	flush := func() error {
		if len(batch) == 0 {
			return nil
		}
		_, err := s.query(ctx, nativeBatchSQL(batch, table, runID, thread))
		batch = batch[:0]
		size = 0
		return err
	}
	for {
		var row json.RawMessage
		if err := rows.Decode(&row); err != nil {
			if err != io.EOF {
				return 0, err
			}
			break
		}
		if len(batch) == cap(batch) || size+len(row) > 2<<20 {
			if err := flush(); err != nil {
				return 0, err
			}
		}
		batch = append(batch, row)
		size += len(row)
	}
	if err := flush(); err != nil {
		return 0, err
	}
	result, err := s.query(ctx, fmt.Sprintf("RETURN (SELECT VALUE count() FROM %s WHERE run = %s GROUP ALL)[0] ?? 0;", table, lit(runID)))
	if err != nil {
		return 0, err
	}
	if len(result) != 1 {
		return 0, errors.New("native run count query returned an unexpected result")
	}
	var added int
	if err := json.Unmarshal(result[0], &added); err != nil {
		return 0, err
	}
	return added, nil
}

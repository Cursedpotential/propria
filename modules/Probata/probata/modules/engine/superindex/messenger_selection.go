package superindex

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/objectstores"
	"github.com/Cursedpotential/probata/engine/surrealsink"
	"go.temporal.io/sdk/activity"
)

// MessengerSelectionInput is assembled from the signed-in owner's decision and adopted Studio membership.
type MessengerSelectionInput struct {
	OwnerSender        string                     `json:"owner_sender"`
	PeerSender         string                     `json:"peer_sender"`
	OwnerID            string                     `json:"owner_id"`
	PeerID             string                     `json:"peer_id"`
	RequestKey         string                     `json:"request_key"`
	Subject            string                     `json:"subject"`
	MatterID           string                     `json:"matter_id"`
	PackageID          string                     `json:"package_id"`
	ContainerID        string                     `json:"container_id"`
	DeviceID           string                     `json:"device_id"`
	ConversationKey    string                     `json:"conversation_key"`
	ThreadPath         string                     `json:"thread_path"`
	AccountID          string                     `json:"account_id"`
	Verdict            string                     `json:"verdict"`
	MembershipRevision int                        `json:"membership_revision"`
	Sources            []MessengerSelectionSource `json:"sources"`
}

type MessengerSelectionSource struct {
	Path            string `json:"path"`
	SourceRef       string `json:"source_ref"`
	B2Version       string `json:"b2_version"`
	OccurrenceID    string `json:"occurrence_id"`
	VersionID       string `json:"version_id"`
	GenerationID    string `json:"generation_id"`
	Format          string `json:"format"`
	CatalogHash     string `json:"catalog_hash"`
	CatalogHashAlgo string `json:"catalog_hash_algo"`
	CatalogKey      string `json:"catalog_key"`
	ByteLength      int64  `json:"byte_length"`
	RecordCount     int64  `json:"record_count"`
	CommitDecision  string `json:"commit_decision"`
}

const messengerJSON = "facebook_messenger_json"
const messengerHTML = "facebook_messenger_html"

var messengerUnicodeEscapes = regexp.MustCompile(`\\(\\|u2028|u2029)`)

// Intake uses SHA-256 over compact UTF-8 JSON arrays with ensure_ascii=False.
func messengerKey(parts ...any) string {
	var buf bytes.Buffer
	enc := json.NewEncoder(&buf)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(parts) // inputs here are validated strings and integer ordinals
	// Go encodes literal Unicode line separators for JSONP safety. Distinguish
	// literal backslashes from escapes when matching Python's canonical bytes.
	b := bytes.TrimSuffix(buf.Bytes(), []byte{'\n'})
	b = messengerUnicodeEscapes.ReplaceAllFunc(b, func(match []byte) []byte {
		switch string(match) {
		case `\u2028`:
			return []byte("\u2028")
		case `\u2029`:
			return []byte("\u2029")
		default:
			return match // escaped backslash
		}
	})
	digest := sha256.Sum256(b)
	return hex.EncodeToString(digest[:])
}

func (s MessengerSelectionSource) generation(matter string) string {
	return messengerKey(matter, s.OccurrenceID, s.VersionID, s.GenerationID)
}

func (in MessengerSelectionInput) validate() error {
	if in.Verdict == "select" && (in.OwnerSender == "" || in.PeerSender == "" || in.OwnerSender == in.PeerSender ||
		in.OwnerID == "" || in.PeerID == "" || in.OwnerID == in.PeerID) {
		return errors.New("Messenger selection needs two approved sender identities")
	}
	for _, v := range []string{in.RequestKey, in.Subject, in.MatterID, in.PackageID, in.ContainerID, in.DeviceID, in.ThreadPath, in.AccountID} {
		if strings.TrimSpace(v) == "" || strings.ContainsAny(v, "\x00\r\n") {
			return errors.New("Messenger selection lacks a required identity")
		}
	}
	if in.ConversationKey != "messenger:"+messengerKey(in.AccountID, in.ThreadPath) ||
		(in.Verdict != "select" && in.Verdict != "noise") || len(in.Sources) == 0 || in.MembershipRevision < 1 {
		return errors.New("invalid Messenger selection or membership")
	}
	seen := make(map[string]bool)
	for _, s := range in.Sources {
		u, err := url.Parse(s.SourceRef)
		digest, hashErr := hex.DecodeString(s.CatalogHash)
		key := s.generation(in.MatterID)
		if err != nil || (u.Scheme != "seafile" && !objectstores.IsSupportedPrimaryScheme(u.Scheme)) || u.Host == "" || len(u.Path) <= 1 || u.User != nil || u.Fragment != "" || u.RawQuery != "" ||
			s.Path == "" || s.B2Version == "" || s.CommitDecision == "" || s.OccurrenceID == "" || s.VersionID == "" || s.GenerationID == "" ||
			s.ByteLength <= 0 || s.RecordCount <= 0 || hashErr != nil || s.CatalogHash != strings.ToLower(s.CatalogHash) ||
			!((s.CatalogHashAlgo == "sha1" && len(digest) == 20) || (s.CatalogHashAlgo == "sha256" && len(digest) == 32)) ||
			(s.Format != messengerJSON && s.Format != messengerHTML) || seen[key] {
			return errors.New("invalid or duplicated adopted Messenger source")
		}
		seen[key] = true
	}
	return nil
}

func messengerDB() (*surrealsink.Client, error) {
	u, err := url.Parse(os.Getenv("PACKAGE_ANALYSIS_SURREAL_URL"))
	if err != nil || u.Host == "" || u.User != nil || u.RawQuery != "" || u.Fragment != "" ||
		(u.Path != "" && u.Path != "/" && u.Path != "/rpc") {
		return nil, errors.New("invalid Analysis connection")
	}
	if u.Scheme == "ws" {
		u.Scheme = "http"
	} else if u.Scheme == "wss" {
		u.Scheme = "https"
	}
	u.Path = ""
	level := os.Getenv("PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL")
	if level == "" {
		level = "database"
	}
	cfg := surrealsink.Config{URL: u.String(), Namespace: os.Getenv("ANALYSIS_SURREAL_NAMESPACE"), Database: os.Getenv("ANALYSIS_SURREAL_DATABASE"), AuthLevel: level}
	for _, secret := range []struct {
		name string
		dst  *string
		max  int64
	}{{"USER", &cfg.User, 512}, {"PASSWORD", &cfg.Password, 4096}} {
		filename := os.Getenv("PACKAGE_ANALYSIS_SURREAL_" + secret.name + "_FILE")
		if !filepath.IsAbs(filename) {
			return nil, errors.New("Analysis credential mount required")
		}
		f, err := os.Open(filename)
		if err != nil {
			return nil, errors.New("Analysis credential unavailable")
		}
		value, err := io.ReadAll(io.LimitReader(f, secret.max+1))
		f.Close()
		*secret.dst = strings.TrimSpace(string(value))
		if err != nil || int64(len(value)) > secret.max || *secret.dst == "" || strings.ContainsAny(*secret.dst, "\r\n") {
			return nil, errors.New("invalid Analysis credential")
		}
	}
	client := &http.Client{Timeout: 60 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error {
		return http.ErrUseLastResponse
	}}
	return surrealsink.New(cfg, client)
}

type messengerRecord struct {
	Ordinal  int64  `json:"ordinal"`
	NativeID string `json:"native_id"`
	Kind     string `json:"kind"`
	Locator  struct {
		Kind          string `json:"kind"`
		SourcePos     string `json:"source_pos"`
		ParserID      string `json:"parser_id"`
		ParserVersion string `json:"parser_version"`
	} `json:"locator"`
	Native struct {
		Record struct {
			SourcePos            string
			Kind                 string
			Status               string
			Sender               string
			Content              string
			OccurredAt           *time.Time
			AttachmentReferences []struct {
				Kind         string `json:"kind"`
				URIOriginal  string `json:"uri_original"`
				SafeRelative bool   `json:"safe_relative"`
			}
			Raw      []byte
			Metadata struct {
				MessengerSource struct {
					Start    *int64          `json:"byte_start"`
					End      *int64          `json:"byte_end"`
					Complete bool            `json:"byte_complete"`
					Envelope json.RawMessage `json:"page_envelope"`
				}
			}
		} `json:"sbv_record"`
	} `json:"native"`
}

type messengerPage struct {
	Selection map[string]string `json:"selection"`
	Source    sbvSourceVersion  `json:"source"`
	Catalog   struct {
		Commit string `json:"committed_by_decision"`
	} `json:"catalog"`
	Generation struct {
		ID      string `json:"generation_id"`
		Parser  string `json:"parser_id"`
		Version string `json:"parser_version"`
	} `json:"generation"`
	Items []messengerRecord `json:"items"`
	Next  *int64            `json:"next_after_ordinal"`
}

func (p messengerPage) matches(in MessengerSelectionInput, s MessengerSelectionSource) bool {
	b := p.Source
	size := b.Metadata.ByteLength
	if size == nil {
		size = b.Metadata.Bytes
	}
	return p.Selection["unit_id"] == in.PackageID && p.Selection["occurrence_id"] == s.OccurrenceID &&
		p.Selection["version_id"] == s.VersionID && p.Selection["generation_id"] == s.GenerationID &&
		b.MatterID == in.MatterID && b.UnitID == in.PackageID && b.OccurrenceID == s.OccurrenceID && b.VersionID == s.VersionID &&
		b.SourceRef == s.SourceRef && b.ProviderVersionID == s.B2Version && size != nil && *size == s.ByteLength && b.SourceKind == "human_messaging" &&
		p.Generation.ID == s.GenerationID && p.Generation.Parser == sbvadapter.StreamingParserID(s.Format) &&
		p.Generation.Version == "1.5.0" && p.Catalog.Commit == s.CommitDecision
}

// The canonical reader takes authorization scope in headers. Reuse the SBV
// backend's private origin, redirect policy and HTTP client.
func readMessengerPage(ctx context.Context, b *sbvadapter.ContextBackend, in MessengerSelectionInput, s MessengerSelectionSource, after int64, limit int) (messengerPage, bool, error) {
	var page messengerPage
	q := url.Values{"unit_id": {in.PackageID}, "occurrence_id": {s.OccurrenceID}, "version_id": {s.VersionID}, "generation_id": {s.GenerationID},
		"after_ordinal": {strconv.FormatInt(after, 10)}, "limit": {strconv.Itoa(limit)}}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, b.URL+"/context/reader/records?"+q.Encode(), nil)
	if err != nil {
		return page, false, errors.New("invalid Messenger reader request")
	}
	req.Header.Set("X-Propria-Subject", b.Subject)
	req.Header.Set("X-Propria-Matter-Id", in.MatterID)
	resp, err := b.HTTP.Do(req)
	if err != nil {
		return page, false, errors.New("Messenger reader unavailable")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return page, false, fmt.Errorf("Messenger reader HTTP %d", resp.StatusCode)
	}
	const maxPage = 8 << 20
	body, err := io.ReadAll(io.LimitReader(resp.Body, maxPage+1))
	if err != nil {
		return page, false, errors.New("Messenger reader interrupted")
	}
	if len(body) > maxPage {
		return page, true, errors.New("Messenger reader page exceeds bounded transport")
	}
	if json.Unmarshal(body, &page) != nil || !page.matches(in, s) || page.Items == nil || len(page.Items) > limit {
		return page, false, errors.New("Messenger reader source, parser, commit, or page differs from selection")
	}
	return page, false, nil
}

type messengerBounds struct{ start, end int64 }

// Meta sometimes writes inbox/<thread> inside an export adopted with its
// messages or activity folder prefix. Only these exact outer folders may vary.
func sameMessengerThread(native, adopted string) bool {
	for _, value := range []string{native, adopted} {
		if value == "" || strings.HasPrefix(value, "/") || strings.Contains(value, "\\") {
			return false
		}
		for _, component := range strings.Split(value, "/") {
			if component == ".." {
				return false
			}
		}
	}
	native, adopted = path.Clean(native), path.Clean(adopted)
	if native == "." || adopted == "." {
		return false
	}
	if native == adopted {
		return true
	}
	for _, prefix := range []string{"messages/", "your_facebook_activity/messages/", "your_activity_across_facebook/messages/"} {
		if adopted == prefix+native {
			return true
		}
	}
	return false
}

// The JSON envelope brackets its array. The HTML envelope covers the page
// head up to the first record. All coordinates are absolute and end-exclusive.
func messengerEnvelope(in MessengerSelectionInput, s MessengerSelectionSource, raw json.RawMessage, first int64) (messengerBounds, error) {
	var env struct {
		Root      map[string]json.RawMessage `json:"root"`
		Prefix    *[]byte                    `json:"prefix_raw_base64"`
		Suffix    *[]byte                    `json:"suffix_raw_base64"`
		ListStart *int64                     `json:"messages_byte_start"`
		ListEnd   *int64                     `json:"messages_byte_end"`
		Start     *int64                     `json:"byte_start"`
		End       *int64                     `json:"byte_end"`
		Head      *[]byte                    `json:"raw_base64"`
		Elements  json.RawMessage            `json:"elements"`
	}
	var bounds messengerBounds
	if err := json.Unmarshal(raw, &env); err != nil {
		return bounds, errors.New("Messenger first record lacks its native page envelope")
	}
	if s.Format == messengerHTML {
		if env.Start == nil || *env.Start != 0 || env.End == nil || *env.End != first || env.Head == nil ||
			int64(len(*env.Head)) != first || len(env.Elements) == 0 {
			return bounds, errors.New("incomplete HTML page envelope")
		}
		return messengerBounds{first, s.ByteLength}, nil
	}
	if env.Root == nil || env.Prefix == nil || env.Suffix == nil || env.ListStart == nil || env.ListEnd == nil ||
		*env.ListStart != int64(len(*env.Prefix)) || *env.ListEnd != s.ByteLength-int64(len(*env.Suffix)) ||
		*env.ListEnd <= *env.ListStart || first <= *env.ListStart {
		return bounds, errors.New("incomplete JSON page envelope")
	}
	if member, ok := env.Root["thread_path"]; ok {
		var thread string
		if json.Unmarshal(member, &thread) != nil || !sameMessengerThread(thread, in.ThreadPath) {
			return bounds, errors.New("JSON native thread_path differs from selected conversation")
		}
	}
	return messengerBounds{*env.ListStart + 1, *env.ListEnd - 1}, nil
}

func (r messengerRecord) row(in MessengerSelectionInput, s MessengerSelectionSource, key string, ordinal, previousEnd int64, bounds messengerBounds) (map[string]any, int64, error) {
	rec := r.Native.Record
	loc := rec.Metadata.MessengerSource
	pos := fmt.Sprintf("html-record:%d", ordinal)
	if s.Format == messengerJSON {
		pos = fmt.Sprintf("messages[%d]", ordinal-1)
	}
	kind := rec.Kind
	if kind == "" && rec.Status == "rejected" {
		kind = "sbv.rejected" // canonical ContextRecord.kind for SBV's empty rejected Kind
	}
	if r.Ordinal != ordinal || r.NativeID != pos || rec.SourcePos != pos || r.Locator.SourcePos != pos ||
		r.Locator.Kind != "sbv_source_position" || r.Locator.ParserID != sbvadapter.StreamingParserID(s.Format) ||
		r.Locator.ParserVersion != "1.5.0" || (rec.Status != "parsed" && rec.Status != "rejected") ||
		kind == "" || kind != r.Kind || len(rec.Raw) == 0 || !loc.Complete || loc.Start == nil || loc.End == nil ||
		*loc.Start < previousEnd || *loc.Start < bounds.start || *loc.End > bounds.end || *loc.End <= *loc.Start ||
		*loc.End-*loc.Start != int64(len(rec.Raw)) || (ordinal != 1 && len(loc.Envelope) != 0) {
		return nil, 0, errors.New("incomplete or inconsistent Messenger occurrence, ordinal, or source byte range")
	}
	sum := sha256.Sum256(rec.Raw)
	row := map[string]any{
		"package_id": in.PackageID, "occurrence_id": s.OccurrenceID, "version_id": s.VersionID,
		"generation": s.GenerationID, "generation_key": key, "context_ordinal": ordinal,
		"context_record_id": "context_record:" + messengerKey("record", key, ordinal), "source_pos": pos,
		"source_ref": s.SourceRef, "b2_version_id": s.B2Version, "byte_start": *loc.Start, "byte_end": *loc.End,
		"source_b2_address": s.SourceRef, "source_b2_version_id": s.B2Version, "source_position": pos,
		"archive_member": s.Path,
		"record_sha256":  hex.EncodeToString(sum[:]), "record_kind": kind, "record_status": rec.Status,
		"source_raw_base64": base64.StdEncoding.EncodeToString(rec.Raw),
	}
	if rec.Status == "parsed" && rec.OccurredAt != nil && rec.Sender != "" {
		row["sender_name"] = rec.Sender
		row["date_ms"] = rec.OccurredAt.UnixMilli()
		row["date"] = rec.OccurredAt.UnixMilli()
		row["date_sort"] = rec.OccurredAt.UnixMilli()
		row["thread_key"] = in.ConversationKey
		row["contact_name"] = in.PeerSender
		row["element"] = kind
		switch rec.Sender {
		case in.OwnerSender:
			row["type"] = "2"
		case in.PeerSender:
			row["type"] = "1"
		}
		if rec.Content != "" {
			row["body"] = rec.Content
		}
	}
	references := make([]map[string]any, 0, len(rec.AttachmentReferences))
	for _, ref := range rec.AttachmentReferences {
		if ref.SafeRelative && ref.URIOriginal != "" {
			references = append(references, map[string]any{
				"kind": ref.Kind, "uri_original": ref.URIOriginal, "safe_relative": true,
				"resolution_status": "unresolved",
			})
		}
	}
	if len(references) > 0 {
		row["attachment_references"] = references
	}
	if s.Format == messengerJSON && utf8.Valid(rec.Raw) && json.Valid(rec.Raw) && bytes.HasPrefix(bytes.TrimSpace(rec.Raw), []byte("{")) {
		row["source_row"] = json.RawMessage(rec.Raw)
	}
	if s.Format == messengerHTML && utf8.Valid(rec.Raw) {
		row["source_block"] = string(rec.Raw)
	}
	return row, *loc.End, nil
}

const messengerTarget = `
LET $device = type::record('device', $device_id);
LET $thread = type::record('thread', ['facebook', $conversation]);
LET $run = type::record('run', $run_id);
`

const messengerBegin = "BEGIN TRANSACTION;" + messengerTarget + `
LET $prior = (SELECT * FROM ONLY review_decision WHERE request_key = $request_key LIMIT 1);
LET $anchor = {package_id: $package, conversation: $conversation};
IF $prior != NONE {
	IF $prior.target != $thread OR $prior.anchor != $anchor OR $prior.target_field != 'selection'
		OR $prior.surface != 'sbv_preview' OR $prior.decided_by != 'matt' OR $prior.verdict != $binding.verdict
		OR $prior.decided_value.v != $binding { THROW 'request_conflict'; };
} ELSE {
	LET $at = time::now();
	LET $decision = type::record('review_decision', [$thread, 'selection', $at]);
	CREATE $decision SET target = $thread, target_field = 'selection', verdict = $binding.verdict,
		decided_value = {v: $binding}, anchor = $anchor, surface = 'sbv_preview',
		request_key = $request_key, decided_by = 'matt', decided_at = $at RETURN NONE;

};
IF $binding.verdict = 'select' {
	LET $owner = type::record('person', <string>$binding.owner_id);
	LET $peer = type::record('person', <string>$binding.peer_id);
	IF !record::exists($owner) OR !record::exists($peer) OR $owner = $peer { THROW 'unknown_messenger_participant'; };
	LET $native_key = string::concat('facebook:', $binding.account_id);
	LET $existing = SELECT * FROM ONLY $device;
	IF $existing = NONE {
		CREATE $device SET kind = 'account_export', native_key = $native_key RETURN NONE;
	} ELSE IF $existing.kind != 'account_export' OR $existing.native_key != $native_key OR $existing.third_party_device {
		THROW 'invalid_device';
	};
	LET $holders = SELECT VALUE in FROM holder_of WHERE out = $device AND valid_to = NONE;
	IF array::len($holders) = 0 {
		RELATE $owner->holder_of->$device SET basis = 'approved_messenger_selection' RETURN NONE;
	} ELSE IF $holders != [$owner] { THROW 'device_holder_conflict'; };
};
COMMIT TRANSACTION;
`

const messengerCurrent = messengerTarget + `
LET $state = (SELECT VALUE status FROM ONLY $run);
LET $latest = (SELECT id, request_key, verdict, decided_at FROM review_decision
	WHERE target = $thread AND target_field = 'selection' ORDER BY decided_at DESC LIMIT 1)[0];
`

const messengerGuard = messengerCurrent + `
IF $latest = NONE OR $latest.request_key != $request_key OR $latest.verdict != 'select' { THROW 'selection_changed'; };
`

func messengerVars(in MessengerSelectionInput) map[string]any {
	return map[string]any{"device_id": in.DeviceID, "conversation": in.ConversationKey, "package": in.PackageID, "request_key": in.RequestKey, "cell": in.ContainerID, "run_id": "run_" + messengerKey("facebook", in.PackageID, in.RequestKey)[:12]}
}

func messengerQuery(ctx context.Context, db *surrealsink.Client, sql string, vars map[string]any) ([]json.RawMessage, error) {
	sql, vars, err := surrealsink.JSONWirePlan(sql, vars)
	if err != nil {
		return nil, errors.New("Messenger bindings cannot be encoded")
	}
	results, err := db.Query(ctx, sql, vars)
	if err != nil {
		// Surreal errors may contain private source bytes and locators.
		if strings.HasPrefix(err.Error(), "surreal request is ") {
			return nil, errors.New("Messenger source envelope, binding, or occurrence exceeds the Analysis RPC budget")
		}
		return nil, errors.New("Analysis rejected the Messenger transaction or its response was unavailable")
	}
	if len(results) == 0 {
		return nil, errors.New("Analysis returned no Messenger statement result")
	}
	return results, nil
}

// The catalog hash identifies bytes. An additional physical occurrence may
// have a different B2 locator and package; its complete pins live on each RAW
// occurrence and in the immutable decision. Never reassign the first file's
// provenance when the same bytes are selected from another package.
func writeMessengerFile(ctx context.Context, db *surrealsink.Client, in MessengerSelectionInput, s MessengerSelectionSource, envelope json.RawMessage) error {
	u, _ := url.Parse(s.SourceRef) // validated before recording the decision
	vars := messengerVars(in)
	vars["hash"] = s.CatalogHash
	file := map[string]any{
		"initial_hash_algo": s.CatalogHashAlgo, "size_bytes": s.ByteLength, "format": s.Format,
		"container_id": in.ContainerID, "package_id": in.PackageID,
		"file_name": path.Base(s.Path), "b2_bucket": u.Host, "b2_key": strings.TrimPrefix(u.Path, "/"),
		"b2_version_id": s.B2Version, "platform": "facebook_messenger",
	}
	if s.CatalogKey != "" {
		file["catalog_key"] = s.CatalogKey
	}
	vars["file"] = file
	vars["envelope"] = envelope
	field := "embedded_extra." + s.Format + "_envelope" // closed enum in validate()
	sql := "BEGIN TRANSACTION;" + messengerGuard + `
LET $id = type::record('source_file', $hash);
LET $old = SELECT * FROM ONLY $id;
IF $old = NONE {
	CREATE $id CONTENT $file RETURN NONE;
	UPDATE $id SET device = $device RETURN NONE;
} ELSE IF $old.initial_hash_algo != $file.initial_hash_algo OR $old.size_bytes != $file.size_bytes OR $old.format != $file.format {
	THROW 'source_conflict';
};
IF $old.` + field + ` = NONE {
	UPDATE $id SET ` + field + ` = $envelope RETURN NONE;
};
LET $stored = SELECT * FROM ONLY $id;
IF $stored.` + field + ` != $envelope { THROW 'source_conflict'; };
IF $old = NONE {
	FOR $k IN object::keys($file) {
		IF $stored[$k] != $file[$k] { THROW 'source_conflict'; };
	};
};
COMMIT TRANSACTION;`
	_, err := messengerQuery(ctx, db, sql, vars)
	return err
}

func writeMessengerRows(ctx context.Context, db *surrealsink.Client, in MessengerSelectionInput, s MessengerSelectionSource, rows []map[string]any) error {
	vars := messengerVars(in)
	vars["table"] = "facebook_raw"
	vars["hash"] = s.CatalogHash
	vars["rows"] = rows
	_, err := messengerQuery(ctx, db, "BEGIN TRANSACTION;"+messengerGuard+`
LET $file = type::record('source_file', $hash);
FOR $row IN $rows {
	LET $id = type::record($table, [$row.generation_key, $row.context_ordinal]);
	LET $fields = object::extend($row, {thread: $thread, source_file: $file});
	IF !record::exists($id) { CREATE $id CONTENT object::extend($fields, {run: $run_id, runs: [$run_id]}) RETURN NONE; };
	UPDATE $id SET runs = array::union(runs, [$run_id]) RETURN NONE;
	LET $stored = SELECT * FROM ONLY $id;
	FOR $k IN object::keys($fields) {
		IF $stored[$k] != $fields[$k] { THROW 'raw_conflict'; };
	};
};
COMMIT TRANSACTION;`, vars)
	return err
}

// Stage at most one Intake page at a time. The current decision guards every
// transaction. Its thread stays unpublished until all selected generations
// and exact occurrence counts have passed the final transaction.
func stageMessengerSource(ctx context.Context, backend *sbvadapter.ContextBackend, db *surrealsink.Client, in MessengerSelectionInput, s MessengerSelectionSource) error {
	const writeBudget = 540 << 10 // leave room for Surreal's 600 KiB RPC envelope
	key := s.generation(in.MatterID)
	var ordinal, previousEnd int64
	var bounds messengerBounds
	after := int64(-1)
	limit := sbvWireMaxRecords
	for {
		page, oversized, err := readMessengerPage(ctx, backend, in, s, after, limit)
		if oversized && limit > 1 {
			limit = (limit + 1) / 2
			continue
		}
		if err != nil {
			return err
		}
		var rows []map[string]any
		batchSize := 0
		for _, item := range page.Items {
			if ordinal >= s.RecordCount {
				return errors.New("Messenger generation exceeds selected count")
			}
			ordinal++
			if ordinal == 1 {
				loc := item.Native.Record.Metadata.MessengerSource
				if loc.Start == nil {
					return errors.New("Messenger record lacks first source byte offset")
				}
				bounds, err = messengerEnvelope(in, s, loc.Envelope, *loc.Start)
				if err != nil {
					return err
				}
			}
			row, end, err := item.row(in, s, key, ordinal, previousEnd, bounds)
			if err != nil {
				return err
			}
			previousEnd = end
			if ordinal == 1 {
				if err := writeMessengerFile(ctx, db, in, s, item.Native.Record.Metadata.MessengerSource.Envelope); err != nil {
					return err
				}
			}
			body, err := messengerWireRow(row)
			if err != nil {
				return errors.New("Messenger occurrence cannot be encoded")
			}
			if len(body) > writeBudget {
				// Both projections duplicate the authoritative source bytes.
				delete(row, "source_block")
				delete(row, "source_row")
				body, err = messengerWireRow(row)
				if err != nil || len(body) > writeBudget {
					return errors.New("one exact Messenger occurrence exceeds the Analysis RPC budget")
				}
			}
			if len(rows) > 0 && batchSize+len(body)+1 > writeBudget {
				if err := writeMessengerRows(ctx, db, in, s, rows); err != nil {
					return err
				}
				rows = nil
				batchSize = 0
			}
			rows = append(rows, row)
			batchSize += len(body) + 1
		}
		if len(rows) > 0 {
			if err := writeMessengerRows(ctx, db, in, s, rows); err != nil {
				return err
			}
		}
		if activity.IsActivity(ctx) {
			activity.RecordHeartbeat(ctx, map[string]any{"generation_key": key, "ordinal": ordinal})
		}
		if page.Next == nil {
			if ordinal != s.RecordCount {
				return errors.New("Messenger generation ended before the verified record count")
			}
			return nil
		}
		if len(page.Items) == 0 || *page.Next != ordinal || ordinal >= s.RecordCount {
			return errors.New("Messenger reader returned an invalid continuation")
		}
		after = ordinal
	}
}

// Account for escaping the JSON binding again in the outer RPC request.
func messengerWireRow(row map[string]any) ([]byte, error) {
	body, err := json.Marshal(row)
	if err != nil {
		return nil, err
	}
	return json.Marshal(string(body))
}

func finishMessenger(ctx context.Context, db *surrealsink.Client, in MessengerSelectionInput) error {
	expected := make([]map[string]any, 0, len(in.Sources))
	for _, s := range in.Sources {
		expected = append(expected, map[string]any{
			"table": "facebook_raw", "generation": s.generation(in.MatterID), "occurrence": s.OccurrenceID,
			"version": s.VersionID, "provider": s.B2Version, "count": s.RecordCount,
		})
	}
	vars := messengerVars(in)
	vars["sources"] = expected
	vars["owner_sender"] = in.OwnerSender
	vars["peer_sender"] = in.PeerSender
	vars["owner_id"] = in.OwnerID
	vars["peer_id"] = in.PeerID
	_, err := messengerQuery(ctx, db, "BEGIN TRANSACTION;"+messengerGuard+`
FOR $s IN $sources {
	LET $table = type::table($s.table);
	LET $counts = (SELECT count() AS n FROM $table WHERE thread = $thread AND package_id = $package
		AND generation_key = $s.generation AND occurrence_id = $s.occurrence
		AND version_id = $s.version AND b2_version_id = $s.provider GROUP ALL);
	IF $counts[0].n != $s.count { THROW 'incomplete_thread'; };
};
LET $owner = type::record('person', <string>$owner_id);
LET $peer = type::record('person', <string>$peer_id);
IF !record::exists($owner) OR !record::exists($peer) OR $owner = $peer { THROW 'unknown_messenger_participant'; };
UPSERT $thread SET platform = 'facebook', conversation_key = $conversation,
	device = $device, is_group = false, counterparts = [$peer] RETURN NONE;
COMMIT TRANSACTION;`, vars)
	if err != nil {
		return err
	}
	// Match the existing Context page size. Each chunk is a separate idempotent
	// transaction so a retry never has to repeat one unbounded write.
	const normalizeBatch = sbvWireMaxRecords
	for _, source := range in.Sources {
		vars["occurrence"] = source.OccurrenceID
		vars["generation"] = source.generation(in.MatterID)
		for after := int64(0); after < source.RecordCount; after += normalizeBatch {
			vars["after"] = after
			vars["through"] = min(after+normalizeBatch, source.RecordCount)
			if activity.IsActivity(ctx) {
				activity.RecordHeartbeat(ctx, map[string]any{"generation_key": vars["generation"], "normalized_through": after})
			}
			_, err = messengerQuery(ctx, db, "BEGIN TRANSACTION;"+messengerGuard+`
LET $owner = type::record('person', <string>$owner_id);
LET $peer = type::record('person', <string>$peer_id);
LET $rows = SELECT id, sender_name, date_ms, body FROM facebook_raw WHERE (run = $run_id OR runs CONTAINS $run_id)
		AND thread = $thread AND occurrence_id = $occurrence AND generation_key = $generation
		AND record_status = 'parsed' AND record_kind = 'message' AND date_ms != NONE AND context_ordinal > $after AND context_ordinal <= $through;
	FOR $row IN $rows {
		LET $sent = $row.sender_name = $owner_sender;
		IF !$sent AND $row.sender_name != $peer_sender { THROW 'unmapped_messenger_sender'; };
		LET $id = type::record('message', ['facebook', record::id($row.id)]);
		INSERT IGNORE INTO message {
			id: $id, kind: 'chat', platform: 'facebook', thread: $thread, device: $device, raw: $row.id,
			date: time::from_millis(<int>$row.date_ms), date_raw: <string>$row.date_ms,
			direction: IF $sent { 'sent' } ELSE { 'received' },
			sender: IF $sent { $owner } ELSE { $peer },
			recipients: IF $sent { [$peer] } ELSE { [$owner] },
			body: $row.body, attachments: []
		} RETURN NONE;
	};
COMMIT TRANSACTION;`, vars)
			if err != nil {
				return err
			}
		}
	}
	_, err = messengerQuery(ctx, db, "BEGIN TRANSACTION;"+messengerGuard+`
LET $expected = (SELECT VALUE count() FROM facebook_raw WHERE runs CONTAINS $run_id
	AND record_status = 'parsed' AND record_kind = 'message' AND date_ms != NONE GROUP ALL)[0] ?? 0;
LET $actual = (SELECT VALUE count() FROM message WHERE thread = $thread
	AND raw.runs CONTAINS $run_id GROUP ALL)[0] ?? 0;
IF $actual != $expected { THROW 'incomplete_normalized_thread'; };
UPSERT $run SET run_id = $run_id, status = 'completed', cell_id = $cell,
	package_id = $package, selection_request_key = $request_key, tables = ['facebook_raw'], created_at = time::now() RETURN NONE;
COMMIT TRANSACTION;`, vars)
	return err
}

func messengerState(ctx context.Context, db *surrealsink.Client, in MessengerSelectionInput) (string, error) {
	results, err := messengerQuery(ctx, db, messengerCurrent+`
RETURN IF $latest = NONE { 'inconsistent' }
	ELSE IF $latest.request_key != $request_key { 'superseded' }
	ELSE IF $latest.verdict = 'noise' { 'noise' }
	ELSE IF $latest.verdict = 'select' AND $state = 'completed' { 'published' }
	ELSE IF $latest.verdict = 'select' { 'pending' }
	ELSE { 'inconsistent' };`, messengerVars(in))
	if err != nil {
		return "", err
	}
	var state string
	if json.Unmarshal(results[len(results)-1], &state) != nil ||
		(state != "superseded" && state != "noise" && state != "pending" && state != "published") {
		return "", errors.New("Analysis did not confirm the Messenger selection state")
	}
	return state, nil
}

// PublishSelectedMessenger is the writer activity's entry point. It returns
// only the decision reference and publication state to Temporal.
func PublishSelectedMessenger(ctx context.Context, backendURL string, in MessengerSelectionInput) (map[string]any, error) {
	if err := in.validate(); err != nil {
		return nil, err
	}
	backend, err := sbvadapter.NewContextBackend(backendURL, in.Subject)
	if err != nil {
		return nil, err
	}
	db, err := messengerDB()
	if err != nil {
		return nil, err
	}
	vars := messengerVars(in)
	vars["binding"] = in
	if _, err := messengerQuery(ctx, db, messengerBegin, vars); err != nil {
		return nil, err
	}
	state, err := messengerState(ctx, db, in)
	if err != nil {
		return nil, err
	}
	if state == "pending" {
		for _, source := range in.Sources {
			if err := stageMessengerSource(ctx, backend, db, in, source); err != nil {
				return nil, err
			}
		}
		if err := finishMessenger(ctx, db, in); err != nil {
			return nil, err
		}
		state, err = messengerState(ctx, db, in)
		if err != nil {
			return nil, err
		}
		if state == "pending" {
			return nil, errors.New("Analysis has not published the complete Messenger thread")
		}
	}
	receipt := map[string]any{"status": state, "request_key": in.RequestKey, "verdict": in.Verdict}
	if state == "published" {
		results, err := messengerQuery(ctx, db, `
RETURN {
	raw: (SELECT VALUE count() FROM facebook_raw WHERE runs CONTAINS $run_id GROUP ALL)[0] ?? 0,
	normalized: (SELECT VALUE count() FROM message WHERE platform = 'facebook' AND raw.runs CONTAINS $run_id GROUP ALL)[0] ?? 0
};`, vars)
		if err != nil {
			return nil, err
		}
		var counts map[string]int
		if err := json.Unmarshal(results[len(results)-1], &counts); err != nil {
			return nil, errors.New("Analysis did not confirm Messenger row counts")
		}
		receipt["counts"] = counts
		receipt["run_id"] = vars["run_id"]
	}
	return receipt, nil
}

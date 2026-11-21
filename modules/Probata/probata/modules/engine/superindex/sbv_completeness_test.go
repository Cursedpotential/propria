package superindex

// Per-format completeness: does the stored SBV record hold every field the source holds?
// Owner, 2026-11-21 00:53: "And then for each parser ... Check that it extracts all the data."
// Each case reads its synthetic fixture INDEPENDENTLY of the importer (golang.org/x/net/html tokenizer,
// encoding/json, plain line splitting), lists every field the source holds, then parses the same bytes the way
// the live route does and looks for every field, under its original name and with its original value, in the
// stored record: the wire JSON of parseonly.Record that Extract posts and Intake stores as sbv_record. SBV-routed
// formats go through Extract itself (stand-in backend); formats on other routes are parsed with parseonly for
// the report only. A routed format must miss nothing. An unrouted format's missing fields are listed by name
// in knownMissing, and the test fails when that list stops being exact, so a gap can neither hide nor go stale.
// The SMS and calls XML have their own test: forks/sbv/pkg/parseonly/sms_fields_test.go.
// All fixtures are synthetic. Byline: Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"testing"

	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
	"golang.org/x/net/html"
)

const forkTestdata = "../../forks/sbv/internal/testdata"

// completenessTranscript is the messages-transcript fixture of forks/sbv/internal/universal_engine_test.go, CRLF kept.
const completenessTranscript = "[2024-01-02 9:15 AM] Ex:\r\nhello\r\n[2024-01-02 9:16 AM] Me:\r\nMissed call\r\n"

// completenessChatGPT is the ChatGPT export fixture of forks/sbv/internal/chatgpt_json_importer_test.go.
const completenessChatGPT = `[
  {
    "title": "Custody Test",
    "create_time": 1700000000.0,
    "conversation_id": "conv-1",
    "mapping": {
      "root": {"id": "root", "message": null, "parent": null, "children": ["n1"]},
      "n1": {"id": "n1", "parent": "root", "children": ["n2"], "message": {"id": "m1", "author": {"role": "user"}, "create_time": 1700000000.0, "content": {"content_type": "text", "parts": ["hello there"]}}},
      "n2": {"id": "n2", "parent": "n1", "children": [], "message": {"id": "m2", "author": {"role": "assistant"}, "create_time": 1700000005.0, "content": {"content_type": "text", "parts": ["hi, how can I help"]}}}
    }
  }
]`

type completenessCase struct {
	format       string // registry format ID
	fixture      string // file path, or inline data when inline is set
	inline       string
	kind         string // html | txt | json
	knownMissing []string
}

var completenessCases = []completenessCase{
	{format: "imessage_txt", fixture: "testdata/sbv_completeness/imessage_thread.txt", kind: "txt"},
	{format: "imessage_html", fixture: "testdata/sbv_completeness/imessage_stock.html", kind: "html"},
	{format: "imessage_html", fixture: "testdata/sbv_completeness/imessage_bubbles.html", kind: "html"},
	{format: "google_voice_html", fixture: forkTestdata + "/google_voice_messages.html", kind: "html"},
	{format: "google_voice_html", fixture: forkTestdata + "/google_voice_voicemail.html", kind: "html"},
	// Not routed to SBV in this branch: listed so the report is complete. knownMissing is filled from the devbox run.
	{format: "google_chat_json", fixture: forkTestdata + "/google_chat_messages.json", kind: "json",
		knownMissing: []string{"(file) topic_read_time_usec"}},
	{format: "messages_transcript", inline: completenessTranscript, kind: "txt"},
	{format: "facebook_messenger_html", fixture: "testdata/sbv_completeness/facebook_messenger.html", kind: "html"},
	// The SBV Facebook JSON importer keeps the whole message object under Metadata.raw_message and the thread
	// object (without messages) under Metadata.raw_thread_context (facebook_json_importer.go:534), beside its
	// renamed projections. Its route is DuckDB in this branch; listed for the report.
	{format: "facebook_messenger_json", fixture: forkTestdata + "/facebook_message_1.json", kind: "json"},
	// The SBV ChatGPT importer keeps a typed subset under its own names (message_id, role, conversation_title, ...)
	// and leaves the content parts only in Raw (chatgpt_json_importer.go:178-190), so no field is under its source
	// path. Its route is DuckDB in this branch; listed for the report.
	{format: "chatgpt_official_json", inline: completenessChatGPT, kind: "json", knownMissing: []string{
		`(record 0) author.role`,
		`(record 0) content.content_type`,
		`(record 0) content.parts[0]`,
		`(record 0) create_time`,
		`(record 0) id`,
		`(record 1) author.role`,
		`(record 1) content.content_type`,
		`(record 1) content.parts[0]`,
		`(record 1) create_time`,
		`(record 1) id`,
		`(file) conversation[0].conversation_id`,
		`(file) conversation[0].create_time`,
		`(file) conversation[0].mapping.n1.children[0]`,
		`(file) conversation[0].mapping.n1.id`,
		`(file) conversation[0].mapping.n1.parent`,
		`(file) conversation[0].mapping.n2.children`,
		`(file) conversation[0].mapping.n2.id`,
		`(file) conversation[0].mapping.n2.parent`,
		`(file) conversation[0].mapping.root.children[0]`,
		`(file) conversation[0].mapping.root.id`,
		`(file) conversation[0].mapping.root.parent`,
		`(file) conversation[0].title`,
	}},
}

// TestSBVEveryFormatKeepsEverySourceField runs every completeness case and reports, per format, the source
// fields found, the fields found in the stored record and the missing ones.
func TestSBVEveryFormatKeepsEverySourceField(t *testing.T) {
	routed := map[string]bool{}
	for _, format := range sbvadapter.StreamingFormats() {
		routed[format] = true
	}
	for _, c := range completenessCases {
		name := c.format + "/" + filepath.Base(c.fixture)
		if c.inline != "" {
			name = c.format + "/inline"
		}
		t.Run(name, func(t *testing.T) {
			data := c.inline
			if data == "" {
				raw, err := os.ReadFile(c.fixture)
				if err != nil {
					t.Fatal(err)
				}
				data = string(raw)
			}
			var wires []map[string]any
			if routed[c.format] {
				wires = extractedWires(t, c.format, data)
			} else {
				wires = parsedWires(t, c.format, data)
			}
			var source []string
			var missing []string
			switch c.kind {
			case "html":
				source = independentHTMLItems(t, data)
				missing = missingItems(source, storedHTMLItems(t, wires))
			case "txt":
				source = independentLines(data)
				missing = missingItems(source, storedLines(t, wires))
			case "json":
				source, missing = jsonCompleteness(t, c.format, data, wires)
			}
			t.Logf("REPORT format=%s routed=%v records=%d source_fields=%d missing=%d %v", c.format, routed[c.format], len(wires), len(source), len(missing), missing)
			if routed[c.format] && len(missing) > 0 {
				t.Fatalf("%s is routed to SBV but the stored record misses %d source field(s): %v", c.format, len(missing), missing)
			}
			if strings.Join(missing, "\n") != strings.Join(c.knownMissing, "\n") {
				t.Fatalf("%s missing fields changed:\n got  %q\n want %q", c.format, missing, c.knownMissing)
			}
		})
	}
}

// extractedWires runs Extract for a routed format and decodes every posted wire record.
func extractedWires(t *testing.T, format, data string) []map[string]any {
	t.Helper()
	receipt, err, batches, _ := extractFormat(t, format, data, sbvadapter.StreamingParserID(format))
	if err != nil {
		t.Fatalf("extract %s: %v", format, err)
	}
	var wires []map[string]any
	for _, batch := range batches {
		for _, wire := range batch.WireRecords {
			wires = append(wires, decodeWire(t, wire))
		}
	}
	if int64(len(wires)) != receipt.RecordCount || len(wires) == 0 {
		t.Fatalf("%s: %d wires, receipt %d", format, len(wires), receipt.RecordCount)
	}
	return wires
}

// parsedWires parses an unrouted format with parseonly and encodes each record exactly as Extract does.
func parsedWires(t *testing.T, format, data string) []map[string]any {
	t.Helper()
	importer, err := parseonly.New(format)
	if err != nil {
		t.Fatal(err)
	}
	var wires []map[string]any
	if err := importer.ParseWithArtifacts(context.Background(), strings.NewReader(data), "source-version-test", tempArtifactSink{dir: t.TempDir()}, func(_ context.Context, record parseonly.Record) error {
		wire, err := json.Marshal(record)
		if err != nil {
			return err
		}
		wires = append(wires, decodeWire(t, string(wire)))
		return nil
	}); err != nil {
		t.Fatalf("parse %s: %v", format, err)
	}
	if len(wires) == 0 {
		t.Fatalf("%s: no records", format)
	}
	return wires
}

// tempArtifactSink keeps parse outputs in a test directory and returns their digest as the locator, standing in for
// the Surreal sink so formats that stream raw records (Facebook JSON) can be parsed for the report.
type tempArtifactSink struct{ dir string }

func (s tempArtifactSink) ArtifactDir(context.Context, string, string) (string, error) {
	return s.dir, nil
}
func (s tempArtifactSink) Store(_ context.Context, artifact parseonly.Artifact) (parseonly.ArtifactLocator, error) {
	data, err := os.ReadFile(artifact.StagedPath)
	if err != nil {
		return parseonly.ArtifactLocator{}, err
	}
	sum := sha256.Sum256(data)
	return parseonly.ArtifactLocator{StorageClass: "test", URI: "test://" + filepath.Base(artifact.StagedPath), ContentHash: hex.EncodeToString(sum[:])}, nil
}
func (tempArtifactSink) CompleteAttempt(context.Context, string, string) error           { return nil }
func (tempArtifactSink) QuarantineAttempt(context.Context, string, string, string) error { return nil }

func decodeWire(t *testing.T, wire string) map[string]any {
	t.Helper()
	decoder := json.NewDecoder(strings.NewReader(wire))
	decoder.UseNumber()
	var value map[string]any
	if err := decoder.Decode(&value); err != nil {
		t.Fatal(err)
	}
	if value["Status"] != "parsed" {
		t.Fatalf("record %v is %v: %v", value["SourcePos"], value["Status"], value["StatusReason"])
	}
	return value
}

// htmlItem renders one source item as a comparable string.
func htmlItem(kind, value string, attrs map[string]string) string {
	if kind != "Tag" {
		return kind + " " + value
	}
	keys := make([]string, 0, len(attrs))
	for key := range attrs {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	parts := make([]string, 0, len(keys))
	for _, key := range keys {
		parts = append(parts, key+"="+attrs[key])
	}
	return "Tag " + value + " {" + strings.Join(parts, " ") + "}"
}

// independentHTMLItems tokenizes the fixture itself: every start tag with every attribute, every non-blank text,
// every comment and the doctype. End tags carry no data.
func independentHTMLItems(t *testing.T, data string) []string {
	t.Helper()
	z := html.NewTokenizer(strings.NewReader(data))
	var items []string
	for {
		tt := z.Next()
		if tt == html.ErrorToken {
			if z.Err() != io.EOF {
				t.Fatal(z.Err())
			}
			return items
		}
		tok := z.Token()
		switch tt {
		case html.StartTagToken, html.SelfClosingTagToken:
			attrs := map[string]string{}
			for _, attr := range tok.Attr {
				attrs[attr.Key] = attr.Val
			}
			items = append(items, htmlItem("Tag", tok.Data, attrs))
		case html.TextToken:
			if strings.TrimSpace(tok.Data) != "" {
				items = append(items, htmlItem("Text", tok.Data, nil))
			}
		case html.CommentToken:
			items = append(items, htmlItem("Comment", tok.Data, nil))
		case html.DoctypeToken:
			items = append(items, htmlItem("Doctype", tok.Data, nil))
		}
	}
}

// storedHTMLItems reads every PrecedingElements and Elements item of every stored record.
func storedHTMLItems(t *testing.T, wires []map[string]any) []string {
	t.Helper()
	var items []string
	for _, wire := range wires {
		metadata, _ := wire["Metadata"].(map[string]any)
		for _, key := range []string{"PrecedingElements", "Elements"} {
			list, _ := metadata[key].([]any)
			for _, raw := range list {
				item, _ := raw.(map[string]any)
				switch {
				case item["Tag"] != nil:
					attrs := map[string]string{}
					if values, ok := item["Attributes"].(map[string]any); ok {
						for k, v := range values {
							attrs[k] = fmt.Sprint(v)
						}
					}
					items = append(items, htmlItem("Tag", fmt.Sprint(item["Tag"]), attrs))
				case item["Text"] != nil:
					items = append(items, htmlItem("Text", fmt.Sprint(item["Text"]), nil))
				case item["Comment"] != nil:
					items = append(items, htmlItem("Comment", fmt.Sprint(item["Comment"]), nil))
				case item["Doctype"] != nil:
					items = append(items, htmlItem("Doctype", fmt.Sprint(item["Doctype"]), nil))
				}
			}
		}
	}
	return items
}

// independentLines splits the fixture into lines (LF, CR LF removed) and keeps every non-blank one exactly.
func independentLines(data string) []string {
	var lines []string
	for _, line := range strings.Split(data, "\n") {
		line = strings.TrimSuffix(line, "\r")
		if strings.TrimSpace(line) != "" {
			lines = append(lines, line)
		}
	}
	return lines
}

// storedLines reads every PrecedingLines and Lines entry of every stored record.
func storedLines(t *testing.T, wires []map[string]any) []string {
	t.Helper()
	var lines []string
	for _, wire := range wires {
		metadata, _ := wire["Metadata"].(map[string]any)
		for _, key := range []string{"PrecedingLines", "Lines"} {
			list, _ := metadata[key].([]any)
			for _, raw := range list {
				lines = append(lines, fmt.Sprint(raw))
			}
		}
	}
	return lines
}

// missingItems returns the source items the stored items do not hold, counting repeats.
func missingItems(source, stored []string) []string {
	have := map[string]int{}
	for _, item := range stored {
		have[item]++
	}
	var missing []string
	for _, item := range source {
		if have[item] > 0 {
			have[item]--
			continue
		}
		missing = append(missing, item)
	}
	return missing
}

// jsonLeaves lists every leaf of a JSON value as path=value, with array indexes in the path.
func jsonLeaves(prefix string, value any, out *[]string) {
	switch typed := value.(type) {
	case map[string]any:
		keys := make([]string, 0, len(typed))
		for key := range typed {
			keys = append(keys, key)
		}
		sort.Strings(keys)
		for _, key := range keys {
			path := key
			if prefix != "" {
				path = prefix + "." + key
			}
			jsonLeaves(path, typed[key], out)
		}
	case []any:
		if len(typed) == 0 {
			*out = append(*out, prefix+"=[]")
		}
		for index, item := range typed {
			jsonLeaves(fmt.Sprintf("%s[%d]", prefix, index), item, out)
		}
	default:
		encoded, _ := json.Marshal(typed)
		*out = append(*out, prefix+"="+string(encoded))
	}
}

// leafPath drops the value from a path=value leaf, so a missing field is named by its source path.
func leafPath(leaf string) string {
	if index := strings.Index(leaf, "="); index >= 0 {
		return leaf[:index]
	}
	return leaf
}

func decodeJSON(t *testing.T, data string) any {
	t.Helper()
	decoder := json.NewDecoder(bytes.NewReader([]byte(data)))
	decoder.UseNumber()
	var value any
	if err := decoder.Decode(&value); err != nil {
		t.Fatal(err)
	}
	return value
}

// jsonCompleteness lists every leaf of each source record and of the file-level object, independently of the
// importer, and reports each leaf the stored Metadata does not hold at the same path with the same value. The path
// is the source path, under the raw map the importer names for the format (Facebook JSON: raw_message for a
// message, raw_thread_context for the thread), or at Metadata's top level. A record
// leaf is looked up in the record emitted for it (same index when every source record emitted one, otherwise in
// any record); a file-level leaf in any record. Missing leaves are prefixed (record N) or (file).
func jsonCompleteness(t *testing.T, format, data string, wires []map[string]any) ([]string, []string) {
	t.Helper()
	root := decodeJSON(t, data)
	var records []any
	file := map[string]any{}
	recordPrefix, filePrefix := "", ""
	switch format {
	case "google_chat_json", "facebook_messenger_json":
		if format == "facebook_messenger_json" {
			recordPrefix, filePrefix = "raw_message", "raw_thread_context"
		}
		object := root.(map[string]any)
		records, _ = object["messages"].([]any)
		for key, value := range object {
			if key != "messages" {
				file[key] = value
			}
		}
	case "chatgpt_official_json":
		for ci, conversation := range root.([]any) {
			object := conversation.(map[string]any)
			mapping, _ := object["mapping"].(map[string]any)
			keys := make([]string, 0, len(mapping))
			for key := range mapping {
				keys = append(keys, key)
			}
			sort.Strings(keys)
			for _, key := range keys {
				node := mapping[key].(map[string]any)
				if message, ok := node["message"].(map[string]any); ok {
					records = append(records, message)
				}
				for nodeKey, value := range node {
					if nodeKey != "message" {
						file[fmt.Sprintf("conversation[%d].mapping.%s.%s", ci, key, nodeKey)] = value
					}
				}
			}
			for key, value := range object {
				if key != "mapping" {
					file[fmt.Sprintf("conversation[%d].%s", ci, key)] = value
				}
			}
		}
	default:
		t.Fatalf("no JSON shape for %s", format)
	}
	stored := make([]map[string]bool, len(wires))
	all := map[string]bool{}
	for index, wire := range wires {
		stored[index] = map[string]bool{}
		var leaves []string
		jsonLeaves("", wire["Metadata"], &leaves)
		for _, leaf := range leaves {
			stored[index][leaf] = true
			all[leaf] = true
		}
	}
	var source, missing []string
	for index, record := range records {
		var leaves []string
		jsonLeaves(recordPrefix, record, &leaves)
		for _, leaf := range leaves {
			source = append(source, leaf)
			found := all[leaf]
			if len(records) == len(wires) {
				found = stored[index][leaf]
			}
			if !found {
				missing = append(missing, fmt.Sprintf("(record %d) %s", index, strings.TrimPrefix(leafPath(leaf), recordPrefix+".")))
			}
		}
	}
	var fileLeaves []string
	keys := make([]string, 0, len(file))
	for key := range file {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	for _, key := range keys {
		path := key
		if filePrefix != "" {
			path = filePrefix + "." + key
		}
		jsonLeaves(path, file[key], &fileLeaves)
	}
	for _, leaf := range fileLeaves {
		source = append(source, leaf)
		if !all[leaf] {
			missing = append(missing, "(file) "+strings.TrimPrefix(leafPath(leaf), filePrefix+"."))
		}
	}
	return source, missing
}

package smsraw

import (
	"context"
	"crypto/sha256"
	"fmt"
	"strings"
	"testing"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

func TestNativePhotosRowRetainsCommentsReactionsAndOriginalPin(t *testing.T) {
	comment := `{"creationTime":{"timestamp":"1700000000","formatted":"ignored"},"contentUrl":"https://example.invalid/photo/1","contentOwnerName":"not the commenter","text":"original text"}`
	reaction := `{"creationTime":{"timestamp":"1700000001"},"contentUrl":"https://example.invalid/photo/1","liked":true}`
	input := `{"sharedAlbumComments":[` + comment + "," + reaction + "]}"
	parser, err := parseonly.New(parseonly.FormatGooglePhotosComments)
	if err != nil {
		t.Fatal(err)
	}
	digest := fmt.Sprintf("%x", sha256.Sum256([]byte(input)))
	n := NativeInput{Format: parseonly.FormatGooglePhotosComments, SHA256: digest, ExpectedCount: 2}
	r := ProcessRequest{SourceID: "fixture-source", VersionID: "fixture-pin"}
	var rows []map[string]any
	if err := parser.Parse(context.Background(), strings.NewReader(input), func(_ context.Context, rec parseonly.Record) error {
		row, err := nativePhotosRow(n, r, "fixture-store/source.json", "", nil, len(rows)+1, rec)
		if err == nil {
			rows = append(rows, row)
		}
		return err
	}); err != nil {
		t.Fatal(err)
	}
	if len(rows) != 2 {
		t.Fatalf("received %d records, expected two", len(rows))
	}
	for i, row := range rows {
		if row["source_sha256"] != digest || row["source_b2_version_id"] != r.VersionID || row["source_position"] != fmt.Sprintf("sharedAlbumComments[%d]", i) ||
			row["record_id"] != fmt.Sprintf("%s_%d", digest, i+1) || row["direction"] != "unknown" || row["identity_resolution"] != "unresolved_missing_author_and_recipients" {
			t.Fatalf("lost source lineage or introduced direction at row %d", i)
		}
		for _, forbidden := range []string{"contact_name", "address", "sender", "recipient", "thread_key"} {
			if _, exists := row[forbidden]; exists {
				t.Fatalf("invented %s", forbidden)
			}
		}
	}
	if rows[0]["event_type"] != "comment" || rows[0]["body"] != "original text" || rows[0]["content_owner_name"] != "not the commenter" ||
		rows[0]["record_hash"] != fmt.Sprintf("%x", sha256.Sum256([]byte(comment))) || rows[0]["date"] != "1700000000000" {
		t.Fatal("comment provenance or fields changed")
	}
	if rows[1]["event_type"] != "reaction" || rows[1]["body"] != "" || rows[1]["liked"] != true ||
		rows[1]["record_hash"] != fmt.Sprintf("%x", sha256.Sum256([]byte(reaction))) {
		t.Fatal("reaction was converted into a message or altered")
	}
	rec := rows[0]["native_record"].(parseonly.Record)
	rec.Sender = "invented"
	if _, err := nativePhotosRow(n, r, "fixture-store/source.json", "", nil, 1, rec); err == nil {
		t.Fatal("accepted an invented sender")
	}
}

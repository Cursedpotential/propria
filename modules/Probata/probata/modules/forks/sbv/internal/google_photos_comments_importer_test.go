package internal

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"strings"
	"testing"
	"time"
)

func TestGooglePhotosCommentsExactRecordsAndUnknownIdentity(t *testing.T) {
	comment := `{"creationTime":{"timestamp":"1700000000","formatted":"not authoritative"}, "contentUrl":"https://example.invalid/photo/1", "contentOwnerName":"Synthetic owner", "text":" hello \n\u2603 "}`
	reaction := `{"contentUrl":"https://example.invalid/photo/2","creationTime":{"timestamp":"1700000100","formatted":"irrelevant"},"liked":true}`
	source := "{\r\n  \"sharedAlbumComments\": [\n" + comment + ",\n" + reaction + "\n]}\r\n"
	importer := googlePhotosCommentsImporter{}
	if !importer.Detect([]byte(source), "shared_album_comments.json") || importer.Detect([]byte(source), "notes.txt") || importer.Detect([]byte(`{"nested":{"sharedAlbumComments":[]}}`), "shared_album_comments.json") {
		t.Fatal("unexpected detector behavior")
	}
	sink := &captureSink{}
	if err := importer.Run(sink, bufio.NewReader(strings.NewReader(source))); err != nil {
		t.Fatal(err)
	}
	if len(sink.records) != 2 || sink.rejects != 0 {
		t.Fatalf("records=%d rejects=%d", len(sink.records), sink.rejects)
	}
	first, second := sink.records[0], sink.records[1]
	if string(first.Raw) != comment || string(second.Raw) != reaction || first.RawCanon != RecordHashCanonRawV1 || second.RawCanon != RecordHashCanonRawV1 {
		t.Fatal("exact raw source span changed")
	}
	if first.SourcePos != "sharedAlbumComments[0]" || second.SourcePos != "sharedAlbumComments[1]" || first.Kind != KindMessage || second.Kind != KindObject || first.Content != " hello \n\u2603 " || second.Content != "" {
		t.Fatal("unexpected comment or reaction projection")
	}
	if first.Sender != "" || len(first.Participants) != 0 || len(first.Recipients) != 0 || second.Sender != "" || len(second.Participants) != 0 || len(second.Recipients) != 0 {
		t.Fatal("parser incorrectly attributed author or recipient")
	}
	if first.Metadata["contentOwnerName"] != "Synthetic owner" || first.Metadata["identity_resolution"] != "unresolved_missing_author_and_recipients" || second.Metadata["event_type"] != "reaction" || second.Metadata["liked"] != true || len(first.AttachmentReferences) != 0 {
		t.Fatal("raw metadata or unresolved attribution lost; content URL must not be treated as a resolved attachment")
	}
	if first.OccurredAt == nil || !first.OccurredAt.Equal(time.Unix(1700000000, 0)) || second.OccurredAt == nil || !second.OccurredAt.Equal(time.Unix(1700000100, 0)) {
		t.Fatal("epoch-second conversion failed")
	}
}

func TestGooglePhotosCommentsMalformedAndOversize(t *testing.T) {
	good := `{"contentUrl":"https://example.invalid/p","creationTime":{"timestamp":"1700000000"},"text":"ok"}`
	bad := `{"contentUrl":"https://example.invalid/p","creationTime":{"timestamp":"invalid"},"text":"ok"}`
	huge := `{"contentUrl":"https://example.invalid/p","creationTime":{"timestamp":"1700000000"},"text":"` + strings.Repeat("x", 256) + `"}`
	source := `{"sharedAlbumComments":[` + bad + `,` + huge + `,` + good + `]}`
	sink := &captureSink{}
	if err := runGooglePhotosComments(sink, bufio.NewReader(strings.NewReader(source)), 128); err != nil {
		t.Fatal(err)
	}
	sum := sha256.Sum256([]byte(huge))
	if len(sink.records) != 1 || sink.rejects != 2 || sink.records[0].SourcePos != "sharedAlbumComments[2]" || sink.lastRejectRawSize != int64(len(huge)) || sink.lastRejectH2 != hex.EncodeToString(sum[:]) {
		t.Fatal("rejection accounting, hash, or continued ordinal incorrect")
	}
	for _, malformed := range []string{
		`{"sharedAlbumComments":[` + good + `,]}`,
		`{"sharedAlbumComments":[` + good + ` ` + good + `]}`,
		`{"sharedAlbumComments":[]} extra`,
		`{"sharedAlbumComments":[`,
	} {
		if err := (googlePhotosCommentsImporter{}).Run(&captureSink{}, bufio.NewReader(strings.NewReader(malformed))); err == nil {
			t.Fatal("accepted malformed envelope")
		}
	}
}

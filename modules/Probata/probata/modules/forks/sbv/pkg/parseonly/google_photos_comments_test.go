package parseonly

import (
	"context"
	"strings"
	"testing"
)

func TestGooglePhotosCommentsFacade(t *testing.T) {
	source := `{"sharedAlbumComments":[{"contentUrl":"https://photos.example/item","creationTime":{"timestamp":"1720000000"},"text":"example"},{"contentUrl":"https://photos.example/item","creationTime":{"timestamp":"1720000001"},"liked":true}]}`
	format, ok := DetectFormat([]byte(source), "shared_album_comments.json")
	if !ok || format != FormatGooglePhotosComments {
		t.Fatalf("detected %q, ok=%v", format, ok)
	}
	importer, err := New(format)
	if err != nil {
		t.Fatal(err)
	}
	var rows []Record
	if err := importer.Parse(context.Background(), strings.NewReader(source), func(_ context.Context, row Record) error { rows = append(rows, row); return nil }); err != nil {
		t.Fatal(err)
	}
	if len(rows) != 2 || rows[0].Status != StatusParsed || rows[1].Status != StatusParsed || rows[0].Sender != "" || rows[0].OccurredAt == nil || rows[0].Content != "example" || rows[1].Content != "" {
		t.Fatalf("raw record distinction or attribution failed")
	}
}

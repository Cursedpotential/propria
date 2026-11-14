package packageprocess

import (
	"archive/zip"
	"bytes"
	"context"
	"encoding/binary"
	"testing"

	"github.com/Cursedpotential/probata/engine/archiveio"
)

type nativeArchiveEntry struct{ name, content string }

// nativeArchiveBytes constructs real ZIP bytes in memory; no source or service substitute.
func nativeArchiveBytes(t *testing.T, entries ...nativeArchiveEntry) []byte {
	t.Helper()
	var buffer bytes.Buffer
	writer := zip.NewWriter(&buffer)
	for _, entry := range entries {
		file, err := writer.Create(entry.name)
		if err != nil {
			t.Fatal(err)
		}
		if _, err = file.Write([]byte(entry.content)); err != nil {
			t.Fatal(err)
		}
	}
	if err := writer.Close(); err != nil {
		t.Fatal(err)
	}
	return buffer.Bytes()
}

const nativeArchiveConversation = `[{"title":"Draft alternatives","create_time":1710000000,"mapping":{"node-1":{"message":{"id":"message-1","author":{"role":"assistant"},"content":{"content_type":"text","parts":["Keep both alternatives. 😀"]},"create_time":1710000001},"parent":null,"children":[]}}}]`

// TestNativeZIPUsesTheExistingNativeRoute checks payload classification and exact member pins.
func TestNativeZIPUsesTheExistingNativeRoute(t *testing.T) {
	raw := nativeArchiveBytes(t, nativeArchiveEntry{"user.json", `{"name":"Fixture account"}`}, nativeArchiveEntry{"export/conversations.json", nativeArchiveConversation})
	got, found, err := detectNativeZIP(context.Background(), bytes.NewReader(raw), int64(len(raw)))
	if err != nil || !found {
		t.Fatalf("native detection = %+v, %v, %v", got, found, err)
	}
	direct := DetectMember([]byte(nativeArchiveConversation), "conversations.json")
	if got.DetectedFormat != direct.DetectedFormat || got.Route != RouteDuckDB || got.Template != direct.Template || SourceKindFor(got) != "ai_conversation" {
		t.Fatalf("ZIP must reuse native byte detection and route, got %+v; direct %+v", got, direct)
	}
	if got.ArchiveMember != "export/conversations.json" || got.ArchiveMemberBytes != int64(len([]byte(nativeArchiveConversation))) || got.NativeCount != nil {
		t.Fatalf("archive member identity/size changed or native count invented: %+v", got)
	}
}

// TestNativeZIPDoesNotTrustAConversationsFilename retains an unrelated JSON member's route.
func TestNativeZIPDoesNotTrustAConversationsFilename(t *testing.T) {
	raw := nativeArchiveBytes(t, nativeArchiveEntry{"conversations.json", `{"ordinary_document":"Not a native chat"}`})
	_, found, err := detectNativeZIP(context.Background(), bytes.NewReader(raw), int64(len(raw)))
	if err != nil || found {
		t.Fatalf("filename alone selected native chat: found=%v err=%v", found, err)
	}
}

// TestNativeZIPRejectsAmbiguousOrEscapingPayloads keeps explicit source selection.
func TestNativeZIPRejectsAmbiguousOrEscapingPayloads(t *testing.T) {
	cases := [][]nativeArchiveEntry{
		{{"conversations.json", nativeArchiveConversation}, {"other/conversations.json", nativeArchiveConversation}},
		{{"../conversations.json", nativeArchiveConversation}},
	}
	for _, entries := range cases {
		raw := nativeArchiveBytes(t, entries...)
		if _, _, err := detectNativeZIP(context.Background(), bytes.NewReader(raw), int64(len(raw))); err == nil {
			t.Fatalf("ambiguous/escaping native member accepted: %+v", entries)
		}
	}
}

// TestNativeZIPReusesTheExistingMetadataBudget checks rejection before directory allocation.
func TestNativeZIPReusesTheExistingMetadataBudget(t *testing.T) {
	raw := nativeArchiveBytes(t, nativeArchiveEntry{"conversations.json", nativeArchiveConversation})
	end := bytes.LastIndex(raw, []byte{'P', 'K', 5, 6})
	if end < 0 {
		t.Fatal("fixture has no end record")
	}
	binary.LittleEndian.PutUint32(raw[end+12:], uint32(archiveio.DefaultMaxDirectoryBytes+1))
	if _, _, err := detectNativeZIP(context.Background(), bytes.NewReader(raw), int64(len(raw))); err == nil {
		t.Fatal("oversized directory declaration accepted")
	}
}

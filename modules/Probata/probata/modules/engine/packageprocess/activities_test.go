package packageprocess

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/Cursedpotential/probata/engine/humancontext"
)

// memoryOpener is a pinned in-memory original; it enforces the same pins the production B2 opener does.
type memoryOpener struct {
	data          []byte
	version, etag string
	ranges        [][2]int64
	opens         int
}

func (m *memoryOpener) Open(_ context.Context, s humancontext.Source) (io.ReadCloser, humancontext.Source, error) {
	m.opens++
	if s.ProviderVersionID != m.version {
		return nil, s, errors.New("pin changed")
	}
	s.ByteLength = int64(len(m.data))
	return io.NopCloser(bytes.NewReader(m.data)), s, nil
}

func (m *memoryOpener) OpenRange(_ context.Context, s humancontext.Source, start, end int64) (io.ReadCloser, error) {
	m.ranges = append(m.ranges, [2]int64{start, end})
	if s.ProviderVersionID != m.version || end > int64(len(m.data)) {
		return nil, errors.New("pin or range changed")
	}
	return io.NopCloser(bytes.NewReader(m.data[start:end])), nil
}

func backend(t *testing.T, source map[string]any) *httptest.Server {
	t.Helper()
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/context/source" || r.Header.Get("Authorization") != "Bearer token" || r.Header.Get("X-Propria-Subject") != "owner" {
			http.Error(w, "unexpected", http.StatusForbidden)
			return
		}
		_ = json.NewEncoder(w).Encode(source)
	}))
	t.Cleanup(server.Close)
	return server
}

func registered(size *int64, kind string) map[string]any {
	metadata := map[string]any{}
	if size != nil {
		metadata["byte_length"] = *size
	}
	return map[string]any{"matter_id": "matter", "unit_id": "pkg", "occurrence_id": "occ", "version_id": "ver",
		"source_ref": "b2://bucket/export/sms.xml", "provider_version_id": "b2-v1", "source_kind": kind, "metadata": metadata}
}

func detectRequest() DetectRequest {
	return DetectRequest{Subject: "owner", MatterID: "matter", PackageID: "pkg", OccurrenceID: "occ", VersionID: "ver", Path: "export/sms.xml"}
}

// TestDetectMemberFormatReadsAPinnedRangeNotTheWholeMember reads only the prefix of a member far larger than it.
func TestDetectMemberFormatReadsAPinnedRangeNotTheWholeMember(t *testing.T) {
	sms := []byte("<?xml version='1.0' encoding='UTF-8'?>\n<smses count=\"1\"><sms address=\"+1\" date=\"1\" type=\"1\" body=\"x\"/></smses>")
	data := append(append([]byte{}, sms...), bytes.Repeat([]byte("\n"), 20<<20)...)
	size := int64(len(data))
	server := backend(t, registered(&size, "human_messaging"))
	opener := &memoryOpener{data: data, version: "b2-v1"}
	a := &Activities{BackendURL: server.URL, Token: "token", Opener: opener}
	got, err := a.DetectMemberFormat(t.Context(), detectRequest())
	if err != nil {
		t.Fatal(err)
	}
	if got.DetectedFormat != "smsbackuprestore_xml" || got.Route != RouteSBV {
		t.Fatalf("detection: %+v", got)
	}
	if opener.opens != 0 || len(opener.ranges) != 1 || opener.ranges[0] != [2]int64{0, PrefixBytes} {
		t.Fatalf("expected one pinned range of %d bytes, got opens=%d ranges=%v", PrefixBytes, opener.opens, opener.ranges)
	}
}

// TestDetectMemberFormatOpensAndCutsWhenTheLengthIsNotRegistered covers a source without byte_length metadata.
func TestDetectMemberFormatOpensAndCutsWhenTheLengthIsNotRegistered(t *testing.T) {
	server := backend(t, registered(nil, "document"))
	opener := &memoryOpener{data: []byte("plain notes\nsecond line\n"), version: "b2-v1"}
	a := &Activities{BackendURL: server.URL, Token: "token", Opener: opener}
	got, err := a.DetectMemberFormat(t.Context(), detectRequest())
	if err != nil || got.DetectedFormat != "text" || got.Route != RouteDuckDB || got.Template != "plain_text_document" {
		t.Fatalf("detection: %+v %v", got, err)
	}
	if opener.opens != 1 {
		t.Fatalf("opens=%d", opener.opens)
	}
}

// TestDetectMemberFormatAppliesTheRegisteredSourceKind downgrades SMS in a source that is not human messaging.
func TestDetectMemberFormatAppliesTheRegisteredSourceKind(t *testing.T) {
	sms := []byte("<?xml version='1.0' encoding='UTF-8'?>\n<smses count=\"1\"><sms address=\"+1\" date=\"1\" type=\"1\" body=\"x\"/></smses>")
	size := int64(len(sms))
	server := backend(t, registered(&size, "document"))
	a := &Activities{BackendURL: server.URL, Token: "token", Opener: &memoryOpener{data: sms, version: "b2-v1"}}
	got, err := a.DetectMemberFormat(t.Context(), detectRequest())
	if err != nil || got.Route != RouteNeedsParser || got.Reason == "" {
		t.Fatalf("detection: %+v %v", got, err)
	}
}

// pinnedRequest is a container member that is not registered yet: no occurrence or version, only its recorded pins.
func pinnedRequest(size int64) DetectRequest {
	return DetectRequest{Subject: "owner", MatterID: "matter", PackageID: "pkg", Path: "export/sms.xml",
		SourceRef: "b2://bucket/export/sms.xml", ProviderVersionID: "b2-v1", ByteLength: size}
}

// TestDetectMemberFormatReadsAnUnregisteredMemberThroughItsPins detects from the recorded B2 pins without calling the
// Intake backend, and returns the table's route with no source-kind downgrade (SMS keeps SBV).
func TestDetectMemberFormatReadsAnUnregisteredMemberThroughItsPins(t *testing.T) {
	sms := []byte("<?xml version='1.0' encoding='UTF-8'?>\n<smses count=\"1\"><sms address=\"+1\" date=\"1\" type=\"1\" body=\"x\"/></smses>")
	data := append(append([]byte{}, sms...), bytes.Repeat([]byte("\n"), 20<<20)...)
	called := false
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		called = true
		http.Error(w, "an unregistered member must not be looked up", http.StatusForbidden)
	}))
	t.Cleanup(server.Close)
	opener := &memoryOpener{data: data, version: "b2-v1"}
	a := &Activities{BackendURL: server.URL, Token: "token", Opener: opener}
	got, err := a.DetectMemberFormat(t.Context(), pinnedRequest(int64(len(data))))
	if err != nil {
		t.Fatal(err)
	}
	if got.DetectedFormat != "smsbackuprestore_xml" || got.Route != RouteSBV || got.NativeCount == nil || *got.NativeCount != 1 {
		t.Fatalf("detection: %+v", got)
	}
	if called {
		t.Fatal("the registered-source lookup ran for an unregistered member")
	}
	if opener.opens != 0 || len(opener.ranges) != 1 || opener.ranges[0] != [2]int64{0, PrefixBytes} {
		t.Fatalf("expected one pinned range of %d bytes, got opens=%d ranges=%v", PrefixBytes, opener.opens, opener.ranges)
	}
	if kind := SourceKindFor(got); kind != "human_messaging" || ApplySourceKind(got, kind).Route != RouteSBV {
		t.Fatalf("derived kind %q does not keep the SMS route", kind)
	}
}

// TestDetectMemberFormatOpensAnUnregisteredMemberOfUnknownLength falls back to a pinned open and a cut prefix.
func TestDetectMemberFormatOpensAnUnregisteredMemberOfUnknownLength(t *testing.T) {
	server := backend(t, registered(nil, "document"))
	opener := &memoryOpener{data: []byte("plain notes\nsecond line\n"), version: "b2-v1"}
	a := &Activities{BackendURL: server.URL, Token: "token", Opener: opener}
	got, err := a.DetectMemberFormat(t.Context(), pinnedRequest(0))
	if err != nil || got.DetectedFormat != "text" || got.Route != RouteDuckDB || opener.opens != 1 {
		t.Fatalf("detection: %+v %v opens=%d", got, err, opener.opens)
	}
}

// TestDetectMemberFormatRefusesAnUnregisteredMemberWithoutIdentityOrWithAChangedOriginal fails closed.
func TestDetectMemberFormatRefusesAnUnregisteredMemberWithoutIdentityOrWithAChangedOriginal(t *testing.T) {
	server := backend(t, registered(nil, "document"))
	a := &Activities{BackendURL: server.URL, Token: "token", Opener: &memoryOpener{data: []byte("0123456789"), version: "b2-v1"}}
	for _, mutate := range []func(*DetectRequest){
		func(r *DetectRequest) { r.Subject = "" },
		func(r *DetectRequest) { r.MatterID = "" },
		func(r *DetectRequest) { r.PackageID = "" },
		func(r *DetectRequest) { r.Path = "" },
	} {
		request := pinnedRequest(10)
		mutate(&request)
		if _, err := a.DetectMemberFormat(t.Context(), request); err == nil {
			t.Fatalf("an incomplete selection was accepted: %+v", request)
		}
	}
	changed := &Activities{BackendURL: server.URL, Token: "token", Opener: &memoryOpener{data: []byte("0123456789"), version: "b2-v2"}}
	if _, err := changed.DetectMemberFormat(t.Context(), pinnedRequest(10)); err == nil {
		t.Fatal("a changed original was followed")
	}
	if _, err := a.DetectMemberFormat(t.Context(), DetectRequest{Subject: "owner", MatterID: "matter", PackageID: "pkg", Path: "p", SourceRef: "b2://b/k"}); err == nil {
		t.Fatal("a member with neither a registered source nor a version pin was accepted")
	}
}

// TestDetectMemberFormatFailsClosed covers every refusal: unconfigured, wrong pins, changed original.
func TestDetectMemberFormatFailsClosed(t *testing.T) {
	size := int64(10)
	server := backend(t, registered(&size, "document"))
	if _, err := (&Activities{}).DetectMemberFormat(t.Context(), detectRequest()); err == nil {
		t.Fatal("an unconfigured worker detected a member")
	}
	var nilActivities *Activities
	if _, err := nilActivities.DetectMemberFormat(t.Context(), detectRequest()); err == nil {
		t.Fatal("a nil Activities detected a member")
	}
	a := &Activities{BackendURL: server.URL, Token: "token", Opener: &memoryOpener{data: []byte("0123456789"), version: "b2-v1"}}
	other := detectRequest()
	other.PackageID = "another-package"
	if _, err := a.DetectMemberFormat(t.Context(), other); err == nil {
		t.Fatal("a member of a different package was detected")
	}
	changed := &Activities{BackendURL: server.URL, Token: "token", Opener: &memoryOpener{data: []byte("0123456789"), version: "b2-v2"}}
	if _, err := changed.DetectMemberFormat(t.Context(), detectRequest()); err == nil {
		t.Fatal("a changed original was followed")
	}
	if _, err := a.DetectMemberFormat(t.Context(), DetectRequest{}); err == nil {
		t.Fatal("an empty selection was accepted")
	}
}

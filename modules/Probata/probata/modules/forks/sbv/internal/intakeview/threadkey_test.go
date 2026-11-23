package intakeview

import (
	"net/url"
	"testing"
)

// The cases follow 07 B0's own comments (synctech-xml-fields.md rules); values are synthetic.
func TestConversationKeyFollows07B0(t *testing.T) {
	cases := []struct {
		name    string
		address string
		addrs   []string
		own     []string
		want    string
	}{
		{"ten digits get +1", "(555) 000-0001", nil, nil, "+15550000001"},
		{"eleven digits starting 1 get +", "15550000001", nil, nil, "+15550000001"},
		{"leading plus kept", "+44 20 0000 0000", nil, nil, "+442000000000"},
		{"short code stays digits", "12345", nil, nil, "12345"},
		{"email lowercased", " Test@Example.Invalid ", nil, nil, "test@example.invalid"},
		{"alphanumeric sender kept lowercased", "ACME", nil, nil, "acme"},
		{"group sorted and distinct", "+15550000002~+15550000001~5550000002", nil, nil, "+15550000001~+15550000002"},
		{"own line removed", "+15550000001~+15550000009", nil, []string{"+15550000009"}, "+15550000001"},
		{"only own lines is self", "+15550000009", nil, []string{"+15550000009"}, "self"},
		{"rcs chat is its own key", "Group-1@RCS.Google.com", nil, nil, "group-1@rcs.google.com"},
		{"missing address falls back to addrs", "", []string{"+15550000002", "insert-address-token", "null", ""}, nil, "+15550000002"},
		{"null address falls back to addrs", "null", []string{"5550000003"}, nil, "+15550000003"},
		{"token address falls back to addrs", "insert-address-token", []string{"5550000004"}, nil, "+15550000004"},
		{"nothing at all is self", "", nil, nil, "self"},
	}
	for _, tc := range cases {
		if got := ConversationKey(tc.address, tc.addrs, tc.own); got != tc.want {
			t.Errorf("%s: ConversationKey(%q, %v, %v) = %q, want %q", tc.name, tc.address, tc.addrs, tc.own, got, tc.want)
		}
	}
}

func TestBoxAndDirectionFollow07B0(t *testing.T) {
	for code, want := range map[string][2]string{
		"1": {"received", "received"}, "2": {"sent", "sent"}, "3": {"draft", "sent"}, "4": {"outbox", "sent"},
		"5": {"failed", "sent"}, "6": {"queued", "sent"}, "9": {"other", "sent"}, "": {"other", "sent"},
	} {
		if Box(code) != want[0] || Direction(code) != want[1] {
			t.Errorf("code %q: box %q direction %q, want %v", code, Box(code), Direction(code), want)
		}
	}
}

func TestPinsAreAllOrNothing(t *testing.T) {
	if _, present, err := PinsFromQuery(url.Values{}); present || err != nil {
		t.Fatalf("no pins must mean the SQLite path, got present=%v err=%v", present, err)
	}
	partial := url.Values{"unit_id": {"u"}, "occurrence_id": {"o"}, "version_id": {"v"}}
	if _, present, err := PinsFromQuery(partial); !present || err != ErrPartialPins {
		t.Fatalf("three pins must be refused, got present=%v err=%v", present, err)
	}
	blank := url.Values{"unit_id": {"u"}, "occurrence_id": {"o"}, "version_id": {"v"}, "generation_id": {" "}}
	if _, _, err := PinsFromQuery(blank); err != ErrPartialPins {
		t.Fatalf("a blank pin must be refused, got %v", err)
	}
	full := url.Values{"unit_id": {"u"}, "occurrence_id": {"o"}, "version_id": {"v"}, "generation_id": {"g"}}
	pins, present, err := PinsFromQuery(full)
	if !present || err != nil || pins != (Pins{"u", "o", "v", "g"}) {
		t.Fatalf("full pins: %v %v %v", pins, present, err)
	}
}

// The expected digests were computed with Intake's own formula (context/store.py _digest:
// json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) then sha256).
func TestIdentitiesMatchIntake(t *testing.T) {
	pins := Pins{UnitID: "pkg", OccurrenceID: "occ", VersionID: "ver", GenerationID: "gen"}
	key := GenerationKey("matter", pins)
	if key != wantGenerationKey {
		t.Fatalf("GenerationKey = %s, want %s", key, wantGenerationKey)
	}
	if id := ContextRecordID(key, 7); id != "context_record:"+wantRecordDigest {
		t.Fatalf("ContextRecordID = %s, want context_record:%s", id, wantRecordDigest)
	}
}

// Computed on the devbox with casebible_index.context.store.generation_key("matter", "occ",
// "ver", "gen") and _digest(["record", key, 7]).
const (
	wantGenerationKey = "d311c95be44df35c099c110887bb2d49edc4b28d41c25b27a91936b7b49d96bb"
	wantRecordDigest  = "698f5e3439d1db38fd238f36a3acbb67f146732b40bac93e1a04c47573b5c6ec"
)

package model

import (
	"context"
	"encoding/json"
	"errors"
	"reflect"
	"strings"
	"testing"
	"unicode/utf8"
)

// retainedFixture uses the current Python adapter's support shape, including v2 refs.
// Inputs: native unit text. Outputs: synthetic worker-memory unit. Effects: none.
func retainedFixture(id, body string) RetainedUnit {
	raw, _ := json.Marshal(map[string]any{"contract": "ai-master-locator/v2", "master_id": "master:test", "generation": 2,
		"unit_id": id, "source_version_id": "html-v2", "native_locator": "/messages/2", "precision": "native_component",
		"native_value_pointer": "/extensions/propria.contributions", "native_resolver": "source-native-value/v1", "branch_id": "branch:a", "conversation_id": nil})
	return RetainedUnit{Body: body, Support: RetainedSupport{MasterID: "master:test", Generation: 2, UnitID: id,
		SourceRefs: []NativeSourceRef{{"html-v2", "/messages/2"}}, ContentPointer: "/content/0/text", TextLength: utf8.RuneCountInString(body), BranchID: "branch:a",
		Time: json.RawMessage(`{"kind":"relative","raw":"next Tuesday"}`), Order: json.RawMessage(`3`),
		NativeComponentLocators: []json.RawMessage{raw}, TextOrigin: "retained_content_projection"}}
}

const retainedReply = `{"statements":[],"relationships":[],"people":[{"name":"Zoë","aliases":[],"participant":null,"mentions":[{"message":"m1","text":"Zoë"}]}],"places":[],"organizations":[],"events":[{"title":"Planned visit","description":"Zoë plans a visit","message":"m1","date":null,"when":"next Tuesday","support_quote":"Zoë plans a visit next Tuesday.","type":"travel","people":["Zoë"],"places":[],"organizations":[]}]}`

// TestRetainedUnicodeSupportAndRetry proves literal Unicode reopening and deterministic retry.
// Inputs: fake provider and v2 native support. Outputs: identical grounded results.
// Effects: none; no source/store/model service is contacted.
func TestRetainedUnicodeSupportAndRetry(t *testing.T) {
	u := retainedFixture("u:1", "😀 Zoë plans a visit next Tuesday. Zoë agrees.")
	call := func() RetainedOutcome {
		fake := &scripted{replies: []Completion{{Content: retainedReply}}}
		out, err := ExtractRetainedWindow(context.Background(), fake, "fixture-kimi", []RetainedUnit{u})
		if err != nil || out.Status != "success" || fake.calls != 1 {
			t.Fatalf("%+v %v", out, err)
		}
		return out
	}
	out := call()
	if !reflect.DeepEqual(out, call()) {
		t.Fatal("retry changed deterministic results")
	}
	if out.Classification != "ai_context" || out.Extractor != "go-kimi-k3" || out.ModelID != "fixture-kimi" {
		t.Fatal(out)
	}
	if len(out.People) != 1 || len(out.People[0].Mentions) != 1 || len(out.People[0].Mentions[0].SourceSpans) != 2 {
		t.Fatal(out)
	}
	for _, span := range out.People[0].Mentions[0].SourceSpans {
		if string([]rune(u.Body)[span.Start:span.End]) != "Zoë" || span.SpanUnit != "unicode_codepoint" || !reflect.DeepEqual(span.RetainedSupport, u.Support) {
			t.Fatalf("lost source proof: %+v", span)
		}
	}
	if out.People[0].Mentions[0].SourceSpans[0].Start != 2 {
		t.Fatal("byte offset substituted for codepoint offset")
	}
	if len(out.Events) != 1 || out.Events[0].Date != nil || *out.Events[0].When != "next Tuesday" {
		t.Fatal("relative date changed", out.Events)
	}
	if string(out.Events[0].SourceSpans[0].Time) != string(u.Support.Time) {
		t.Fatal("raw time lost")
	}
	raw, _ := json.Marshal(out)
	if strings.Contains(string(raw), "normalized_generation_id") || strings.Contains(string(raw), "occurred_at") {
		t.Fatal("normalized identity or invented clock escaped")
	}
	if out.FamilyCoverage["statements"] != "partial" || out.FamilyCoverage["relationships"] != "partial" {
		t.Fatal("unsupported families hidden")
	}
}

// TestRetainedRejectsInventedSpansNamesAndTimes exercises partial rejection independently.
// Inputs: corrupted model responses. Outputs: no unsupported candidate. Effects: none.
func TestRetainedRejectsInventedSpansNamesAndTimes(t *testing.T) {
	cases := []struct {
		name, reply    string
		people, events int
	}{
		{"name", strings.Replace(retainedReply, `"name":"Zoë"`, `"name":"Invented"`, 1), 0, 1},
		{"mention", strings.Replace(retainedReply, `"text":"Zoë"`, `"text":"zoë"`, 1), 0, 1},
		{"quote", strings.Replace(retainedReply, `"support_quote":"Zoë plans a visit next Tuesday."`, `"support_quote":"never said"`, 1), 1, 0},
		{"date", strings.Replace(retainedReply, `"date":null`, `"date":"2027-01-01"`, 1), 1, 0},
		{"relative", strings.Replace(retainedReply, `"when":"next Tuesday"`, `"when":"yesterday"`, 1), 1, 0},
		{"relation", strings.Replace(retainedReply, `"people":["Zoë"]`, `"people":["Invented"]`, 1), 1, 0},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: tc.reply}}}, "fixture", []RetainedUnit{retainedFixture("u:1", "Zoë plans a visit next Tuesday.")})
			if err != nil || out.Status != "partial" || out.Ungrounded == 0 || len(out.People) != tc.people || len(out.Events) != tc.events {
				t.Fatalf("%+v %v", out, err)
			}
		})
	}
}

// TestRetainedConflictingDatesStaySeparate keeps independent accounts and unknown times.
// Inputs: two literal conflicting dates. Outputs: two source-pinned event accounts.
// Effects: none; no date reconciliation, midpoint or timezone is invented.
func TestRetainedConflictingDatesStaySeparate(t *testing.T) {
	units := []RetainedUnit{retainedFixture("u:1", "Visit 2026-01-02"), retainedFixture("u:2", "Visit 2026-01-03")}
	reply := `{"statements":[],"relationships":[],"people":[],"places":[],"organizations":[],"events":[{"title":"Visit","description":"First account","message":"m1","date":"2026-01-02","when":null,"support_quote":"Visit 2026-01-02","type":"travel","people":[],"places":[],"organizations":[]},{"title":"Visit","description":"Other account","message":"m2","date":"2026-01-03","when":null,"support_quote":"Visit 2026-01-03","type":"travel","people":[],"places":[],"organizations":[]}]}`
	out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", units)
	if err != nil || len(out.Events) != 2 || *out.Events[0].Date == *out.Events[1].Date || out.Events[0].RecordID == out.Events[1].RecordID {
		t.Fatalf("%+v %v", out, err)
	}
	reply = strings.ReplaceAll(reply, `"2026-01-02"`, "null")
	out, err = ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", units)
	if err != nil || out.Events[0].Date != nil {
		t.Fatal("unknown event time filled from source time")
	}
}

// TestRetainedCoverageAndEmpty proves exact selected/processed/unsupported accounting.
// Inputs: empty, oversized and unsupported units. Outputs: explicit prefix and gaps.
// Effects: fake completions only; unseen suffixes cannot ground a candidate.
func TestRetainedCoverageAndEmpty(t *testing.T) {
	fake := &scripted{}
	for _, units := range [][]RetainedUnit{nil, {retainedFixture("empty", "")}} {
		out, err := ExtractRetainedWindow(context.Background(), fake, "fixture", units)
		if err != nil || out.Status != "success" || out.Attempts != 0 {
			t.Fatal(out, err)
		}
	}
	unsupported := retainedFixture("image", "")
	unsupported.Unsupported = "image"
	out, err := ExtractRetainedWindow(context.Background(), fake, "fixture", []RetainedUnit{unsupported})
	if err != nil || out.Status != "unsupported" || fake.calls != 0 {
		t.Fatal(out, err)
	}
	long := retainedFixture("long", strings.Repeat("a", MaxBodyCharsShown)+"Zoë")
	reply := `{"statements":[],"relationships":[],"people":[{"name":"Zoë","aliases":[],"participant":null,"mentions":[{"message":"m1","text":"Zoë"}]}],"places":[],"organizations":[],"events":[]}`
	out, err = ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", []RetainedUnit{long, unsupported})
	if err != nil || out.Status != "partial" || len(out.People) != 0 || out.Outcomes[0].Shown != 1500 || out.Outcomes[0].Total != 1503 || out.Outcomes[1].Status != "unsupported" {
		t.Fatal(out, err)
	}
	var units []RetainedUnit
	for i := 0; i < 10; i++ {
		units = append(units, retainedFixture(string(rune('a'+i)), strings.Repeat("x", 1500)))
	}
	out, err = ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: `{"statements":[],"relationships":[],"people":[],"places":[],"organizations":[],"events":[]}`}}}, "fixture", units)
	if err != nil || out.Status != "partial" || out.Outcomes[8].Code != "window_budget" {
		t.Fatal(out, err)
	}
}

// TestRetainedInvalidOutputAndRepair preserves the existing bounded repair strategy.
// Inputs: empty, malformed and missing-support replies. Outputs: explicit failures
// or repaired output; no failed proposal escapes. Effects: fake provider only.
func TestRetainedInvalidOutputAndRepair(t *testing.T) {
	for _, reply := range []string{"", "{bad", `{"statements":[],"relationships":[],"people":[],"places":[],"organizations":[],"events":null}`, strings.Replace(retainedReply, `"support_quote":"Zoë plans a visit next Tuesday.",`, "", 1)} {
		fake := &scripted{replies: []Completion{{Content: reply}, {Content: reply}}}
		out, err := ExtractRetainedWindow(context.Background(), fake, "fixture", []RetainedUnit{retainedFixture("u:1", "Zoë plans a visit next Tuesday.")})
		if err != nil || out.Status != "failed" || out.Attempts != 2 || len(out.People) != 0 || out.Outcomes[0].Status != "failed" {
			t.Fatal(out, err)
		}
	}
	fake := &scripted{replies: []Completion{{Content: "{bad"}, {Content: retainedReply}}}
	out, err := ExtractRetainedWindow(context.Background(), fake, "fixture", []RetainedUnit{retainedFixture("u:1", "Zoë plans a visit next Tuesday.")})
	if err != nil || out.Status != "success" || out.Attempts != 2 {
		t.Fatal(out, err)
	}
}

type timeoutCompleter struct{}

func (timeoutCompleter) Complete(context.Context, []Message, CallOptions) (Completion, error) {
	return Completion{}, context.DeadlineExceeded
}

// TestRetainedTimeoutIsFailure exposes retryable provider failure without fake success.
// Inputs: timeout. Outputs: error plus failed coverage. Effects: none.
func TestRetainedTimeoutIsFailure(t *testing.T) {
	out, err := ExtractRetainedWindow(context.Background(), timeoutCompleter{}, "fixture", []RetainedUnit{retainedFixture("u:1", "text")})
	if !errors.Is(err, context.DeadlineExceeded) || out.Status != "failed" || out.Reason != "provider_failed" || out.Attempts != 1 || out.Outcomes[0].Status != "failed" {
		t.Fatal(out, err)
	}
}

// TestRetainedPinsFailBeforeProvider rejects changed or missing native identities.
// Inputs: invalid provenance and text. Outputs: error before inference. Effects: none.
func TestRetainedPinsFailBeforeProvider(t *testing.T) {
	cases := map[string]func(*RetainedUnit){
		"length":     func(u *RetainedUnit) { u.Support.TextLength++ },
		"source":     func(u *RetainedUnit) { u.Support.SourceRefs = nil },
		"pointer":    func(u *RetainedUnit) { u.Support.ContentPointer = "/wrong" },
		"generation": func(u *RetainedUnit) { u.Support.Generation++ },
		"native":     func(u *RetainedUnit) { u.Support.NativeComponentLocators[0] = json.RawMessage(`{bad`) },
		"time":       func(u *RetainedUnit) { u.Support.Time = json.RawMessage(`{bad`) },
		"branch":     func(u *RetainedUnit) { u.Support.BranchID = "other" },
		"utf8":       func(u *RetainedUnit) { u.Body = string([]byte{255}) },
	}
	for name, mutate := range cases {
		t.Run(name, func(t *testing.T) {
			u := retainedFixture("u:1", "text")
			mutate(&u)
			fake := &scripted{}
			out, err := ExtractRetainedWindow(context.Background(), fake, "fixture", []RetainedUnit{u})
			if err == nil || out.Status != "failed" || fake.calls != 0 {
				t.Fatal(out, err)
			}
		})
	}
	u := retainedFixture("u:1", "text")
	out, err := ExtractRetainedWindow(context.Background(), &scripted{}, "fixture", []RetainedUnit{u, u})
	if err == nil || out.Status != "failed" {
		t.Fatal(out, err)
	}
}

// TestRetainedPromptHasNoDeviceRoleOrTimestamp checks exact source text presentation.
// Inputs: retained text with newlines. Outputs: JSON-escaped text without source claims.
// Effects: none; choose to prevent legacy human prompt assumptions entering AI extraction.
func TestRetainedPromptHasNoDeviceRoleOrTimestamp(t *testing.T) {
	batch := testBatch()
	batch.Retained = true
	batch.Messages[0].Body = "😀 Zoë\nnext Tuesday"
	prompt := Prompt(batch)
	if strings.Contains(prompt[1].Content, "P1") || strings.Contains(prompt[1].Content, "2025-06-01") || !strings.Contains(prompt[1].Content, `Zoë\nnext Tuesday`) {
		t.Fatal(prompt)
	}
}

// TestRetainedSupportBudgetNeverEmitsUncitedEntity exercises repeated text expansion.
// Inputs: a bounded source with many literal occurrences and large valid metadata.
// Outputs: partial coverage instead of an oversized or uncited result. Effects: none.
func TestRetainedSupportBudgetNeverEmitsUncitedEntity(t *testing.T) {
	u := retainedFixture("u:1", strings.Repeat("Zoë ", 350))
	u.Support.Time, _ = json.Marshal(map[string]string{"kind": "unknown", "raw": strings.Repeat("x", 10000)})
	reply := `{"statements":[],"relationships":[],"people":[{"name":"Zoë","aliases":[],"participant":null,"mentions":[{"message":"m1","text":"Zoë"}]}],"places":[],"organizations":[],"events":[]}`
	out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", []RetainedUnit{u})
	if err != nil || out.Status != "partial" || out.Reason != "result_support_budget" || len(out.People) != 0 || out.Ungrounded == 0 {
		t.Fatal(out, err)
	}
}

// TestRetainedMissingUncertaintyIsMalformed distinguishes absent fields from null.
// Inputs: omitted date. Outputs: invalid after bounded repair. Effects: none.
func TestRetainedMissingUncertaintyIsMalformed(t *testing.T) {
	reply := strings.Replace(retainedReply, `"date":null,`, "", 1)
	out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}, {Content: reply}}}, "fixture", []RetainedUnit{retainedFixture("u:1", "Zoë plans a visit next Tuesday.")})
	if err != nil || out.Status != "failed" || out.Attempts != 2 {
		t.Fatal(out, err)
	}
}

// TestRetainedCalendarPrecisionAndCancellation guards against inferred midnight/timezone.
// Inputs: source containing more precise text than the stated model date and cancellation.
// Outputs: unchanged date precision or explicit failed coverage. Effects: none.
func TestRetainedCalendarPrecisionAndCancellation(t *testing.T) {
	u := retainedFixture("u:1", "Zoë plans a visit 2026-01-02T00:00.")
	reply := strings.ReplaceAll(retainedReply, "next Tuesday", "2026-01-02T00:00")
	reply = strings.Replace(reply, `"date":null`, `"date":"2026-01-02"`, 1)
	out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", []RetainedUnit{u})
	if err != nil || len(out.Events) != 1 || *out.Events[0].Date != "2026-01-02" {
		t.Fatal(out, err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	fake := &scripted{}
	out, err = ExtractRetainedWindow(ctx, fake, "fixture", []RetainedUnit{u})
	if !errors.Is(err, context.Canceled) || out.Status != "failed" || fake.calls != 0 || out.Outcomes[0].Status != "failed" {
		t.Fatal(out, err)
	}
}

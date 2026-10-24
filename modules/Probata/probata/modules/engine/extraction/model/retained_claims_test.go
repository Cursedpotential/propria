package model

import (
	"context"
	"encoding/json"
	"os"
	"reflect"
	"strings"
	"testing"
)

// claimsFixture supplies synthetic contradictory/qualified accounts and a fake reply.
// Inputs: test handle. Outputs: retained source units and JSON. Effects: reads fixture only.
func claimsFixture(t *testing.T) ([]RetainedUnit, string) {
	t.Helper()
	raw, err := os.ReadFile("testdata/retained-claims-reply.json")
	if err != nil {
		t.Fatal(err)
	}
	source, err := os.ReadFile("testdata/retained-graph-source.json")
	if err != nil {
		t.Fatal(err)
	}
	var units []RetainedUnit
	if err := json.Unmarshal(source, &units); err != nil {
		t.Fatal(err)
	}
	return units, string(raw)
}

// TestRetainedClaimsNativeReopening proves scoped Unicode support and preserved qualifiers.
// Inputs: fake provider, conflicting sources and repeated mentions. Outputs: unreviewed
// context accounts that reopen exactly, without resolved identities or inferred times.
// Effects: none beyond fixture reads; also checks deterministic replay and vocabulary lineage.
func TestRetainedClaimsNativeReopening(t *testing.T) {
	units, reply := claimsFixture(t)
	call := func() RetainedOutcome {
		out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture-kimi", units)
		if err != nil || out.Status != "success" {
			t.Fatalf("%+v %v", out, err)
		}
		return out
	}
	out := call()
	if !reflect.DeepEqual(out, call()) || len(out.People) != 3 || len(out.Statements) != 2 || len(out.Relationships) != 3 {
		t.Fatal(out)
	}
	if out.ExtractorVersion != "retained-window/v2" || out.FamilyCoverage["graph_endpoint_mapping"] != "unsupported" || !json.Valid(out.PredicateVocabulary) {
		t.Fatal(out)
	}
	check := func(text string, spans []RetainedSpan) {
		t.Helper()
		if len(spans) == 0 {
			t.Fatal("uncited result")
		}
		for _, span := range spans {
			found := false
			for _, unit := range units {
				if span.UnitID == unit.Support.UnitID {
					found = true
					if string([]rune(unit.Body)[span.Start:span.End]) != text || !reflect.DeepEqual(span.RetainedSupport, unit.Support) {
						t.Fatal("source changed", span)
					}
				}
			}
			if !found {
				t.Fatal("unknown native source")
			}
		}
	}
	for _, statement := range out.Statements {
		if statement.RecordType != "ctx_statement" || statement.ReviewState != "unreviewed" {
			t.Fatal(statement)
		}
		check(statement.Text, statement.SourceSpans)
	}
	for _, person := range out.People {
		for _, mention := range person.Mentions {
			check(mention.Text, mention.SourceSpans)
		}
	}
	for _, relation := range out.Relationships {
		if relation.RecordType != "ctx_relationship_assertion" || relation.ReviewState != "unreviewed" {
			t.Fatal(relation)
		}
		check(relation.SupportQuote, relation.SourceSpans)
		for _, endpoint := range []RetainedEndpoint{relation.Subject, relation.Object} {
			check(endpoint.Text, endpoint.SourceSpans)
			for _, span := range endpoint.SourceSpans {
				inside := false
				for _, quote := range relation.SourceSpans {
					if span.Start >= quote.Start && span.End <= quote.End && span.UnitID == quote.UnitID {
						inside = true
					}
				}
				if !inside {
					t.Fatal("endpoint escaped its supporting account", span)
				}
			}
		}
	}
	if len(out.Relationships[0].Subject.SourceSpans) != 2 || *out.Relationships[0].Qualifiers.Negation != "not" || *out.Relationships[2].Qualifiers.Negation != "denies" || *out.Statements[0].Qualifiers.Time != "next Tuesday" || *out.Statements[1].Qualifiers.Time != "tomorrow" {
		t.Fatal(out)
	}
	encoded, _ := json.Marshal(out)
	expected, err := os.ReadFile("testdata/retained-graph-result.json")
	if err != nil {
		t.Fatal(err)
	}
	var actualJSON, expectedJSON any
	if err := json.Unmarshal(encoded, &actualJSON); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(expected, &expectedJSON); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(actualJSON, expectedJSON) {
		t.Fatal("graph handoff fixture differs from actual adapter output")
	}
	for _, forbidden := range []string{"normalized_generation_id", "occurred_at", "person_id", "known_from"} {
		if strings.Contains(string(encoded), forbidden) {
			t.Fatal("invented normalized coordinate", forbidden)
		}
	}
}

// TestRetainedClaimsRejectUnsupportedContent drops plausible but uncited model candidates.
// Inputs: wrong quotes, endpoints and qualifiers, including a mention outside the account.
// Outputs: explicit partial outcomes and retained independent valid accounts. Effects: none.
func TestRetainedClaimsRejectUnsupportedContent(t *testing.T) {
	units, original := claimsFixture(t)
	for _, tc := range []struct {
		name, old, replacement string
		statements, relations  int
	}{
		{"statement_paraphrase", `"text":"Zoë says Alex might not visit next Tuesday."`, `"text":"Zoë confirms the visit."`, 1, 3},
		{"quote", `"support_quote":"Alex says the visit is tomorrow."`, `"support_quote":"Alex confirms yesterday."`, 2, 2},
		{"endpoint", `"object":{"record_type":"ctx_entity_mention","text":"Sam"}`, `"object":{"record_type":"ctx_entity_mention","text":"Invented"}`, 2, 2},
		{"outside_account", `"object":{"record_type":"ctx_entity_mention","text":"Sam"}`, `"object":{"record_type":"ctx_entity_mention","text":"Zoë"}`, 2, 2},
		{"attribution", `"attribution":"Zoë says"`, `"attribution":"Sam says"`, 1, 3},
		{"time", `"time":"next Tuesday"`, `"time":"2026-11-03"`, 1, 3},
		{"negation", `"negation":"denies"`, `"negation":"not"`, 2, 2},
		{"empty_qualifier", `"negation":"denies"`, `"negation":""`, 2, 2},
	} {
		t.Run(tc.name, func(t *testing.T) {
			reply := strings.Replace(original, tc.old, tc.replacement, 1)
			out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", units)
			if err != nil || out.Status != "partial" || out.Ungrounded != 1 || len(out.Statements) != tc.statements || len(out.Relationships) != tc.relations {
				t.Fatal(out, err)
			}
		})
	}
}

// TestRetainedClaimsSchemaRepair rejects malformed new contracts and unknown ontology.
// Inputs: corrupt model schema. Outputs: bounded repair/failure, no escaped claims.
// Effects: fake provider only; verifies legacy human unknown-key rejection too.
func TestRetainedClaimsSchemaRepair(t *testing.T) {
	units, original := claimsFixture(t)
	for _, tc := range []struct{ name, old, replacement string }{
		{"predicate", `"parent_of"`, `"gaslights"`},
		{"endpoint_type", `"ctx_entity_mention"`, `"person"`},
		{"endpoint_null", `"subject":{"record_type":"ctx_entity_mention","text":"Zoë"}`, `"subject":null`},
		{"missing_qualifier", `"modality":"might",`, ``},
		{"null_qualifiers", `"qualifiers":{"attribution":"Zoë says","modality":"might","negation":"not","time":"next Tuesday"}`, `"qualifiers":null`},
		{"unknown_key", `"predicate":"parent_of"`, `"predicate":"parent_of","resolved_id":"person:7"`},
		{"unknown_label", `"message":"m1"`, `"message":"m99"`},
	} {
		t.Run(tc.name, func(t *testing.T) {
			bad := strings.Replace(original, tc.old, tc.replacement, 1)
			fake := &scripted{replies: []Completion{{Content: bad}, {Content: bad}}}
			out, err := ExtractRetainedWindow(context.Background(), fake, "fixture", units)
			if err != nil || out.Status != "failed" || fake.calls != 2 || len(out.Statements)+len(out.Relationships) != 0 {
				t.Fatal(out, err)
			}
			fake = &scripted{replies: []Completion{{Content: bad}, {Content: original}}}
			out, err = ExtractRetainedWindow(context.Background(), fake, "fixture", units)
			if err != nil || out.Status != "success" || fake.calls != 2 {
				t.Fatal(out, err)
			}
		})
	}
	for _, extra := range []string{`"statements":[]`, `"relationships":null`} {
		if _, err := Decode(`{"people":[],"places":[],"organizations":[],"events":[],`+extra+`}`, testBatch()); err == nil {
			t.Fatal("human schema broadened", extra)
		}
	}
}

// TestRetainedClaimsMissingFamiliesAndBounds guards against silent v1-success fallback.
// Inputs: absent/null arrays and excess candidates. Outputs: failed retained decode.
// Effects: none; no provider invocation is necessary for these schema boundaries.
func TestRetainedClaimsMissingFamiliesAndBounds(t *testing.T) {
	batch := testBatch()
	batch.Retained = true
	for _, suffix := range []string{"", `,"statements":[],"relationships":null`, `,"statements":null,"relationships":[]`} {
		if _, err := Decode(`{"people":[],"places":[],"organizations":[],"events":[]`+suffix+`}`, batch); err == nil {
			t.Fatal("missing family accepted")
		}
	}
	_, reply := claimsFixture(t)
	var response Response
	if err := json.Unmarshal([]byte(reply), &response); err != nil {
		t.Fatal(err)
	}
	// Pin all candidates to the existing first label so count validation cannot
	// accidentally pass this test merely because another label was invalid.
	for i := range response.People {
		for j := range response.People[i].Mentions {
			response.People[i].Mentions[j].Message = "m1"
		}
	}
	for i := range response.Statements {
		response.Statements[i].Message = "m1"
	}
	for i := range response.Relationships {
		response.Relationships[i].Message = "m1"
	}
	raw, _ := json.Marshal(response)
	if _, err := Decode(string(raw), batch); err != nil {
		t.Fatal("baseline invalid", err)
	}
	for _, family := range []string{"statements", "relationships"} {
		bounded := response
		if family == "statements" {
			bounded.Statements = make([]StatementOut, 201)
			for i := range bounded.Statements {
				bounded.Statements[i] = response.Statements[0]
			}
		} else {
			bounded.Relationships = make([]RelationshipOut, 201)
			for i := range bounded.Relationships {
				bounded.Relationships[i] = response.Relationships[0]
			}
		}
		raw, _ := json.Marshal(bounded)
		if _, err := Decode(string(raw), batch); err == nil {
			t.Fatal("unbounded", family)
		}
	}
}

// TestRetainedClaimsCitationBudgetIsAtomic prevents partial endpoint provenance.
// Inputs: repeated accounts and large native metadata within valid input bounds.
// Outputs: omitted unsupported result with explicit partial accounting. Effects: none.
func TestRetainedClaimsCitationBudgetIsAtomic(t *testing.T) {
	unit := retainedFixture("unit", strings.Repeat("A reports B. ", 100))
	unit.Support.Time, _ = json.Marshal(map[string]string{"raw": strings.Repeat("x", 12000)})
	reply := `{"people":[],"places":[],"organizations":[],"events":[],"statements":[],"relationships":[{"message":"m1","support_quote":"A reports B.","subject":{"record_type":"ctx_entity_mention","text":"A"},"predicate":"reports","object":{"record_type":"ctx_statement","text":"B"},"qualifiers":{"attribution":null,"modality":null,"negation":null,"time":null}}]}`
	out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", []RetainedUnit{unit})
	if err != nil || out.Status != "partial" || out.Reason != "result_support_budget" || out.Ungrounded != 1 || len(out.Relationships) != 0 {
		t.Fatal(out, err)
	}
}

// TestRetainedClaimsUnseenSuffixCannotSupportAccount enforces the actual model window.
// Inputs: valid native text whose quoted statement falls beyond the shown prefix.
// Outputs: no uncited claims. Effects: fake provider only.
func TestRetainedClaimsUnseenSuffixCannotSupportAccount(t *testing.T) {
	units, reply := claimsFixture(t)
	units[0] = retainedFixture("unit:a", strings.Repeat("x", MaxBodyCharsShown)+units[0].Body)
	out, err := ExtractRetainedWindow(context.Background(), &scripted{replies: []Completion{{Content: reply}}}, "fixture", units)
	if err != nil || out.Status != "partial" || out.Ungrounded != 3 || len(out.People) != 2 || len(out.Statements) != 1 || len(out.Relationships) != 2 {
		t.Fatal(out, err)
	}
}

package model

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"strings"
	"unicode/utf8"
)

// retainedVocabulary is a verbatim family subset of the approved reference catalog.
// Input: packaged source-traced vocabulary. Output: allowed extraction predicates.
// Effects: none; these are not graph endpoint mappings, DDL, or reviewed assertions.
//
//go:embed retained-vocabulary.json
var retainedVocabulary []byte

// ClaimQualifiers preserves literal qualifications without inferring identity or clocks.
// Inputs/outputs: source phrases or explicit null. Effects: none. Use for context
// accounts; null means unknown/unextracted, never affirmative, certain or unnegated.
type ClaimQualifiers struct {
	Attribution *string `json:"attribution"`
	Modality    *string `json:"modality"`
	Negation    *string `json:"negation"`
	Time        *string `json:"time"`
}

// StatementOut is a model's literal statement candidate, including its qualifications.
// Inputs/outputs: transient message label and verbatim text. Effects: none.
type StatementOut struct {
	Message    string          `json:"message"`
	Text       string          `json:"text"`
	Qualifiers ClaimQualifiers `json:"qualifiers"`
}

// ClaimEndpoint names a source mention or statement, never a resolved graph identity.
// Inputs/outputs: approved record type and literal text. Effects: none. Local source
// spans identify this endpoint; downstream adapters must explicitly map it later.
type ClaimEndpoint struct {
	RecordType string `json:"record_type"`
	Text       string `json:"text"`
}

// RelationshipOut is an unreviewed assertion candidate, not a bare factual edge.
// Inputs/outputs: literal endpoints, approved predicate, quote and qualifications.
// Effects: none; both endpoints must be supported inside the same quoted account.
type RelationshipOut struct {
	Message      string          `json:"message"`
	SupportQuote string          `json:"support_quote"`
	Subject      ClaimEndpoint   `json:"subject"`
	Predicate    string          `json:"predicate"`
	Object       ClaimEndpoint   `json:"object"`
	Qualifiers   ClaimQualifiers `json:"qualifiers"`
}

// RetainedStatement retains a literal context statement and its original source pins.
// Inputs/outputs: quote, qualifiers and native support. Effects: none. Semantic
// truth, attribution resolution and normalized event times remain unverified.
type RetainedStatement struct {
	RecordType  string          `json:"record_type"`
	ReviewState string          `json:"review_state"`
	RecordID    string          `json:"record_id"`
	Text        string          `json:"text"`
	Qualifiers  ClaimQualifiers `json:"qualifiers"`
	SourceSpans []RetainedSpan  `json:"source_spans"`
}

// RetainedEndpoint anchors an endpoint to occurrences inside its supporting account.
// Inputs/outputs: local endpoint and native spans. Effects: none; no ID is minted.
type RetainedEndpoint struct {
	ClaimEndpoint
	SourceSpans []RetainedSpan `json:"source_spans"`
}

// RetainedRelationship reifies a source assertion without publishing a graph edge.
// Inputs/outputs: approved vocabulary and independently reopenable local endpoints.
// Effects: none. Review and graph mapping are separate downstream operations.
type RetainedRelationship struct {
	RecordType   string           `json:"record_type"`
	ReviewState  string           `json:"review_state"`
	RecordID     string           `json:"record_id"`
	SupportQuote string           `json:"support_quote"`
	Subject      RetainedEndpoint `json:"subject"`
	Predicate    string           `json:"predicate"`
	Object       RetainedEndpoint `json:"object"`
	Qualifiers   ClaimQualifiers  `json:"qualifiers"`
	SourceSpans  []RetainedSpan   `json:"source_spans"`
}

// retainedPredicates reads the checked-in catalog in source order and fails closed.
// Inputs: embedded JSON. Outputs: approved subset. Effects: none; no runtime fetch.
func retainedPredicates() []string {
	var catalog struct {
		Families []struct {
			Edges []string `json:"edges"`
		} `json:"graph_families"`
	}
	if json.Unmarshal(retainedVocabulary, &catalog) != nil {
		return nil
	}
	var out []string
	for _, family := range catalog.Families {
		out = append(out, family.Edges...)
	}
	return out
}

// retainedClaimsPrompt extends only the retained reply schema with bounded accounts.
// Inputs: approved predicate subset. Output: prompt text. Effects: none.
func retainedClaimsPrompt() string {
	predicates, _ := json.Marshal(retainedPredicates())
	return `
For this retained schema, add exactly two more required top-level arrays:
"statements": [{"message":"m1"..,"text":string,"qualifiers":QUALIFIERS}],
"relationships": [{"message":"m1"..,"support_quote":string,"subject":ENDPOINT,"predicate":string,"object":ENDPOINT,"qualifiers":QUALIFIERS}].
QUALIFIERS is {"attribution":string or null,"modality":string or null,"negation":string or null,"time":string or null}; every field is required. Copy qualifying phrases literally from the statement text or relationship support_quote. Preserve denials, allegations, uncertainty, hypothetical conditions and relative times. Null means unknown/unextracted, never affirmative or certain. Do not infer a speaker from a chat role or contact label.
ENDPOINT is {"record_type":"ctx_entity_mention" or "ctx_statement","text":string}. Use source mentions, never resolved people/graph IDs. Every endpoint text must occur literally inside that relationship's support_quote. Copy the whole qualifying account into support_quote, including negation and attribution. Statement text must be verbatim, never a paraphrase. Relations are model-extracted, unreviewed context assertions; a quote is provenance, not proof of truth. Do not emit relationships based on co-occurrence, motive or diagnosis. Keep conflicting and repeated accounts separate by source; never merge identities or invent identifiers. Cross-account relations without a single supporting quote are unsupported; omit them. At most 200 statements and 200 relationships. All arrays are required, including empty arrays. No other keys.
The only allowed relationship predicates are: ` + string(predicates)
}

// requireClaimFields distinguishes explicit null from an omitted qualification.
// Inputs: raw object and field names. Output: validation error. Effects: none.
func requireClaimFields(raw json.RawMessage, keys ...string) error {
	var object map[string]json.RawMessage
	if err := json.Unmarshal(raw, &object); err != nil || object == nil {
		return fmt.Errorf("retained claim requires an object")
	}
	for _, key := range keys {
		if _, ok := object[key]; !ok {
			return fmt.Errorf("retained claim missing %s", key)
		}
	}
	return nil
}

// validateRetainedClaims rejects missing families, unknown predicates and invalid shapes.
// Inputs: typed/raw model reply and shown labels. Output: error eligible for bounded
// schema repair. Effects: none; semantic grounding happens independently afterward.
func validateRetainedClaims(raw map[string]json.RawMessage, response Response, labels map[string]bool) error {
	if response.Statements == nil || response.Relationships == nil || len(response.Statements) > 200 || len(response.Relationships) > 200 {
		return fmt.Errorf("retained statements and relationships require arrays of at most 200")
	}
	for _, kind := range []string{"statements", "relationships"} {
		var items []map[string]json.RawMessage
		if err := json.Unmarshal(raw[kind], &items); err != nil {
			return err
		}
		for _, item := range items {
			encoded, _ := json.Marshal(item)
			keys := []string{"message", "text", "qualifiers"}
			if kind == "relationships" {
				keys = []string{"message", "support_quote", "subject", "predicate", "object", "qualifiers"}
			}
			if err := requireClaimFields(encoded, keys...); err != nil {
				return err
			}
			if err := requireClaimFields(item["qualifiers"], "attribution", "modality", "negation", "time"); err != nil {
				return err
			}
			if kind == "relationships" {
				for _, side := range []string{"subject", "object"} {
					if err := requireClaimFields(item[side], "record_type", "text"); err != nil {
						return err
					}
				}
			}
		}
	}
	textOK := func(s string) bool {
		return strings.TrimSpace(s) != "" && utf8.ValidString(s) && utf8.RuneCountInString(s) <= MaxBodyCharsShown
	}
	for _, item := range response.Statements {
		if !labels[item.Message] || !textOK(item.Text) {
			return fmt.Errorf("invalid retained statement label or text")
		}
	}
	allowed := map[string]bool{}
	for _, predicate := range retainedPredicates() {
		allowed[predicate] = true
	}
	for _, item := range response.Relationships {
		if !labels[item.Message] || !textOK(item.SupportQuote) || !allowed[item.Predicate] {
			return fmt.Errorf("invalid retained relationship label, quote or predicate")
		}
		for _, endpoint := range []ClaimEndpoint{item.Subject, item.Object} {
			if (endpoint.RecordType != "ctx_entity_mention" && endpoint.RecordType != "ctx_statement") || !textOK(endpoint.Text) {
				return fmt.Errorf("invalid retained relationship endpoint")
			}
		}
	}
	return nil
}

// qualifiersSupported verifies literal qualifications within the exact cited account.
// Inputs: qualifiers and quote. Output: grounding result. Effects: none; literal
// support does not verify the semantic assignment of a phrase to a qualifier.
func qualifiersSupported(q ClaimQualifiers, quote string) bool {
	for _, value := range []*string{q.Attribution, q.Modality, q.Negation, q.Time} {
		if value != nil && (strings.TrimSpace(*value) == "" || !strings.Contains(quote, *value)) {
			return false
		}
	}
	return true
}

// endpointSpans anchors all endpoint occurrences inside all cited quote occurrences.
// Inputs: endpoint, shown body, support spans and budget. Output: native spans.
// Effects: decrements budget only when all endpoint support fits; no outside hit escapes.
func endpointSpans(text, body string, containers []RetainedSpan, budget *int) []RetainedSpan {
	out := []RetainedSpan{}
	remaining := *budget
	runes := []rune(body)
	for _, container := range containers {
		unit := RetainedUnit{Support: container.RetainedSupport}
		spans := retainedSpans(unit, text, string(runes[container.Start:container.End]), &remaining)
		if len(spans) == 0 {
			return nil
		}
		for _, span := range spans {
			span.Start += container.Start
			span.End += container.Start
			out = append(out, span)
		}
	}
	*budget = remaining
	return out
}

// appendRetainedClaims grounds candidates using only shown text and native references.
// Inputs: decoded worker-local candidates and remaining citation budget. Outputs:
// statements/assertions appended to result. Effects: mutates result/budget only;
// no graph, registry, normalization, evidence or persistence calls are made.
func appendRetainedClaims(out *RetainedOutcome, result BatchOutcome, batch Batch, selected map[string]RetainedUnit, budget *int) {
	ids := map[string]string{}
	for i, message := range batch.Messages {
		ids[messageLabel(i)] = message.RecordID
	}
	reject := func(reason string) {
		out.Status = "partial"
		out.Ungrounded++
		if reason != "" {
			out.Reason = reason
		}
	}
	for _, candidate := range result.retainedStatements {
		id := ids[candidate.Message]
		body := shownBody(batch, id)
		if _, ok := exactOccurrence(body, candidate.Text); !ok || !qualifiersSupported(candidate.Qualifiers, candidate.Text) {
			reject("")
			continue
		}
		spans := retainedSpans(selected[id], candidate.Text, body, budget)
		if len(spans) == 0 {
			reject("result_support_budget")
			continue
		}
		out.Statements = append(out.Statements, RetainedStatement{RecordType: "ctx_statement", ReviewState: "unreviewed", RecordID: id, Text: candidate.Text, Qualifiers: candidate.Qualifiers, SourceSpans: spans})
	}
	for _, candidate := range result.retainedRelationships {
		id := ids[candidate.Message]
		body := shownBody(batch, id)
		if _, ok := exactOccurrence(body, candidate.SupportQuote); !ok || !qualifiersSupported(candidate.Qualifiers, candidate.SupportQuote) || !strings.Contains(candidate.SupportQuote, candidate.Subject.Text) || !strings.Contains(candidate.SupportQuote, candidate.Object.Text) {
			reject("")
			continue
		}
		remaining := *budget
		spans := retainedSpans(selected[id], candidate.SupportQuote, body, &remaining)
		if len(spans) == 0 {
			reject("result_support_budget")
			continue
		}
		subject := endpointSpans(candidate.Subject.Text, body, spans, &remaining)
		object := endpointSpans(candidate.Object.Text, body, spans, &remaining)
		if len(subject) == 0 || len(object) == 0 {
			reject("result_support_budget")
			continue
		}
		*budget = remaining
		out.Relationships = append(out.Relationships, RetainedRelationship{RecordType: "ctx_relationship_assertion", ReviewState: "unreviewed", RecordID: id, SupportQuote: candidate.SupportQuote, Subject: RetainedEndpoint{candidate.Subject, subject}, Predicate: candidate.Predicate, Object: RetainedEndpoint{candidate.Object, object}, Qualifiers: candidate.Qualifiers, SourceSpans: spans})
	}
}

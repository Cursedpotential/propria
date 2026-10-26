package runtimeapi

import (
	"context"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/proffer"
)

type documentResumeHTTPFixture struct {
	documentStatusFixture
	calls int
	pins  []string
}

func (f *documentResumeHTTPFixture) ResumeDocument(_ context.Context, actor, id, run, source string) (proffer.ContextStarted, error) {
	f.calls++
	f.pins = []string{actor, id, run, source}
	return proffer.ContextStarted{WorkflowID: "context-source:continuation", RunID: "new-run"}, nil
}

// TestDocumentResumeHTTPPins forwards only authenticated execution/source pins and rejects changed ownership.
// Inputs: synthetic actor-bound HTTP requests. Outputs: 202 or guarded error with no dispatch.
// Effects: in-memory starter recorder only; no credentials, files, providers or Temporal service.
func TestDocumentResumeHTTPPins(t *testing.T) {
	for _, tc := range []struct {
		actor, body string
		code        int
	}{
		{"owner", `{"run_id":"old-run","source_version_ref":"version"}`, 202},
		{"other", `{"run_id":"old-run","source_version_ref":"version"}`, 404},
		{"owner", `{"run_id":"old-run","source_version_ref":"replacement"}`, 409},
		{"owner", `{"run_id":"","source_version_ref":"version"}`, 409},
		{"owner", `{"run_id":"old-run","source_version_ref":"version","source_ref":"replacement"}`, 400},
	} {
		f := &documentResumeHTTPFixture{documentStatusFixture: documentStatusFixture{progress: proffer.ContextProgress{ContextSummary: proffer.ContextSummary{ActorSubjectUID: "owner", Status: "partial", SourceVersionRef: "version"}}}}
		h := &ContextSourceHTTPHandler{workflows: f}
		r := httptest.NewRequest("POST", "/", strings.NewReader(tc.body))
		r.SetPathValue("workflow_id", "context-source:original")
		r.Header.Set("X-authentik-uid", tc.actor)
		r.Header.Set("X-authentik-username", tc.actor)
		r.Header.Set("Idempotency-Key", "resume-click")
		w := httptest.NewRecorder()
		h.resumeDocument(w, r)
		if w.Code != tc.code {
			t.Fatalf("%s %s: %d %s", tc.actor, tc.body, w.Code, w.Body.String())
		}
		if tc.code == 202 {
			if f.calls != 1 || f.pins[0] != "owner" || f.pins[1] != "context-source:original" || f.pins[2] != "old-run" || f.pins[3] != "version" {
				t.Fatal("lost authoritative resume pins")
			}
		} else if f.calls != 0 {
			t.Fatal("invalid request dispatched")
		}
	}
}

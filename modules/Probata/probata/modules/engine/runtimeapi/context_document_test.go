package runtimeapi

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"testing"

	"github.com/Cursedpotential/probata/engine/proffer"
)

type documentStatusFixture struct{ progress proffer.ContextProgress }

func (f documentStatusFixture) Start(context.Context, proffer.WorkflowInput) (proffer.ContextStarted, error) {
	return proffer.ContextStarted{}, nil
}
func (f documentStatusFixture) Status(context.Context, string) (proffer.ContextProgress, error) {
	return f.progress, nil
}

// TestDocumentHTTPReadbackIsActorBound verifies complete retained text and denies unrelated actors/paths.
// Inputs: synthetic file/status. Outputs: exact text or safe error. Effects: temporary test file only.
func TestDocumentHTTPReadbackIsActorBound(t *testing.T) {
	root := t.TempDir()
	t.Setenv("DOCUMENT_CONTEXT_ROOT", root)
	path := filepath.Join(root, "body.raw")
	text := "# My account\nUnknown day. café 雪 🌳\n"
	if err := os.WriteFile(path, []byte(text), 0600); err != nil {
		t.Fatal(err)
	}
	ref := (&url.URL{Scheme: "file", Path: path}).String()
	progress := proffer.ContextProgress{ContextSummary: proffer.ContextSummary{ActorSubjectUID: "owner", RetainedRef: "retained", DecodedRef: "decoded", BodyRef: ref, SourceVersionRef: "version", SearchStatus: "not_searchable", SourceRef: "b2://fixture/story.md", Title: "My account", Attribution: "owner_account", SourceWorkflowID: "context-source:original", RunID: "actual-run"}}
	for _, actor := range []string{"owner", "another"} {
		h := &ContextSourceHTTPHandler{workflows: documentStatusFixture{progress}}
		r := httptest.NewRequest(http.MethodGet, "/reference-import/context/workflows/context-source:fixture/document", nil)
		r.SetPathValue("workflow_id", "context-source:fixture")
		r.Header.Set("X-authentik-uid", actor)
		r.Header.Set("X-authentik-username", actor)
		w := httptest.NewRecorder()
		h.document(w, r)
		if actor != "owner" {
			if w.Code != http.StatusNotFound {
				t.Fatalf("cross actor: %d", w.Code)
			}
			continue
		}
		var body map[string]any
		if err := json.Unmarshal(w.Body.Bytes(), &body); err != nil {
			t.Fatal(err)
		}
		if w.Code != http.StatusOK || body["text"] != text || body["source_version_ref"] != "version" {
			t.Fatalf("lost full text: %d %v", w.Code, body)
		}
		if body["title"] != progress.Title || body["attribution"] != progress.Attribution || body["source_ref"] != progress.SourceRef || body["source_workflow_id"] != progress.SourceWorkflowID || body["run_id"] != progress.RunID {
			t.Fatalf("cold read lost typed original metadata: %v", body)
		}
	}
	outside := filepath.Join(t.TempDir(), "outside.txt")
	if err := os.WriteFile(outside, []byte("outside"), 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := readContextDocument((&url.URL{Scheme: "file", Path: outside}).String()); err == nil {
		t.Fatal("outside body allowed")
	}
	link := filepath.Join(root, "escape")
	if err := os.Symlink(outside, link); err == nil {
		if _, err := readContextDocument((&url.URL{Scheme: "file", Path: link}).String()); err == nil {
			t.Fatal("symlink escape allowed")
		}
	}
}

// TestDocumentSourceHTTPPreservesAttribution exercises the existing HTTP starter without a new service.
// Inputs: narrative metadata, no original hash/date. Outputs: exact typed Go input or validation refusal.
// Effects: in-memory capture only.
func TestDocumentSourceHTTPPreservesAttribution(t *testing.T) {
	recorder := &nativeContextStartRecorder{}
	h := &ContextSourceHTTPHandler{workflows: recorder}
	body := contextSourceBody{ContractVersion: proffer.ContextContractVersion, SourceRef: "b2://fixture/story.md", SourceKind: "narrative", DeclaredFormat: "markdown", Attribution: "owner_account", Title: "My account"}
	w := submitNativeContextBody(t, h, body)
	if w.Code != http.StatusAccepted || len(recorder.inputs) != 1 {
		t.Fatalf("start: %d %s", w.Code, w.Body.String())
	}
	in := recorder.inputs[0]
	if in.DocumentAttribution != body.Attribution || in.DocumentTitle != body.Title || in.HumanSource != nil {
		t.Fatalf("misrouted narrative: %+v", in)
	}
	body.Attribution = "verified_fact"
	if w = submitNativeContextBody(t, h, body); w.Code != http.StatusUnprocessableEntity || len(recorder.inputs) != 1 {
		t.Fatal("invalid attribution dispatched")
	}
}

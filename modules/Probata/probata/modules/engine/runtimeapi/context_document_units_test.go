package runtimeapi

import (
	"context"
	"errors"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
	"github.com/Cursedpotential/probata/engine/proffer"
)

type documentUnitScope struct{}

func (documentUnitScope) ReadScope(_ context.Context, mode caseidentity.Mode) (caseidentity.ScopeView, error) {
	return caseidentity.ScopeView{Mode: mode, Matter: caseidentity.ScopeMatter{ID: caseidentity.AuthoritativeMatterID}, CourtCase: caseidentity.ScopeCourtCase{ID: caseidentity.AuthoritativeCourtCaseID, MatterID: caseidentity.AuthoritativeMatterID}}, nil
}

type documentUnitWorkflow struct {
	progress proffer.ContextProgress
	err      error
	got      string
}

func (f *documentUnitWorkflow) Start(context.Context, proffer.WorkflowInput) (proffer.ContextStarted, error) {
	return proffer.ContextStarted{}, errors.New("not used")
}
func (f *documentUnitWorkflow) Status(_ context.Context, id string) (proffer.ContextProgress, error) {
	f.got = id
	return f.progress, f.err
}

type documentUnitStore struct {
	registration collectionreview.SourceRegistration
	expected     collectionreview.Revision
	key          string
	pins         collectionreview.SourceUnitPins
	err          error
	calls        int
}

func (f *documentUnitStore) EnsureSourceUnit(_ context.Context, _ collectionreview.Scope, r collectionreview.SourceRegistration, n collectionreview.Revision, key string, p collectionreview.SourceUnitPins) (collectionreview.SourceUnit, error) {
	f.calls++
	f.registration, f.expected, f.key, f.pins = r, n, key, p
	return collectionreview.SourceUnit{UnitID: "5d5a1b5f-2b68-4d65-9fb4-bb80c9eb476c", Revision: 1, SourceWorkflowID: r.SourceWorkflowID, SourceRef: r.SourceRef, SourceVersionRef: r.SourceVersionRef, RegistrationReceiptRef: r.RegistrationReceiptRef, DeclaredFormat: "markdown"}, f.err
}
func (f *documentUnitStore) ReadSourceUnit(context.Context, collectionreview.Scope, string, collectionreview.Revision) (collectionreview.SourceUnit, error) {
	return collectionreview.SourceUnit{}, f.err
}

func TestContextDocumentUnitEnsureUsesActorOwnedProgressPinsOnly(t *testing.T) {
	workflow := &documentUnitWorkflow{progress: proffer.ContextProgress{ContextSummary: proffer.ContextSummary{ActorSubjectUID: "actor-1", WorkflowID: "context-source:resume", SourceWorkflowID: "context-source:original", SourceRef: "source-key", SourceVersionRef: "11111111-1111-4111-8111-111111111111", ReceiptRef: "22222222-2222-4222-8222-222222222222", GenerationRef: "generation-ref", BodyRef: "body-ref"}}}
	store := &documentUnitStore{}
	collections := &ContextCollectionsHTTPHandler{scopes: documentUnitScope{}}
	h := &ContextDocumentUnitsHTTPHandler{collections: collections, workflows: workflow, units: store}
	req := httptest.NewRequest("POST", "/reference-import/context/document-units?mode=LIVE", strings.NewReader(`{"workflow_id":"context-source:resume","expected_revision":"1"}`))
	req.Header.Set("X-authentik-uid", "actor-1")
	req.Header.Set("X-authentik-username", "owner")
	req.Header.Set("Idempotency-Key", "enroll-1")
	resp := httptest.NewRecorder()
	h.ensure(resp, req)
	if resp.Code != 200 {
		t.Fatalf("status=%d body=%s", resp.Code, resp.Body.String())
	}
	if workflow.got != "context-source:resume" || store.calls != 1 {
		t.Fatalf("workflow=%q calls=%d", workflow.got, store.calls)
	}
	want := collectionreview.SourceRegistration{SourceWorkflowID: "context-source:original", SourceRef: "source-key", SourceVersionRef: "11111111-1111-4111-8111-111111111111", RegistrationReceiptRef: "22222222-2222-4222-8222-222222222222"}
	if store.registration != want || store.expected != 1 || store.key != "enroll-1" || store.pins != (collectionreview.SourceUnitPins{Generation: "generation-ref", SupportRef: "body-ref"}) {
		t.Fatalf("registration=%+v expected=%d key=%q pins=%+v", store.registration, store.expected, store.key, store.pins)
	}
}

func TestContextDocumentUnitEnsureHidesForeignActorAndRejectsCallerPins(t *testing.T) {
	workflow := &documentUnitWorkflow{progress: proffer.ContextProgress{ContextSummary: proffer.ContextSummary{ActorSubjectUID: "another-actor", SourceRef: "source", SourceVersionRef: "11111111-1111-4111-8111-111111111111", ReceiptRef: "22222222-2222-4222-8222-222222222222"}}}
	store := &documentUnitStore{}
	h := &ContextDocumentUnitsHTTPHandler{collections: &ContextCollectionsHTTPHandler{scopes: documentUnitScope{}}, workflows: workflow, units: store}
	req := httptest.NewRequest("POST", "/reference-import/context/document-units?mode=LIVE", strings.NewReader(`{"workflow_id":"context-source:foreign","expected_revision":"0"}`))
	req.Header.Set("X-authentik-uid", "actor-1")
	req.Header.Set("X-authentik-username", "owner")
	req.Header.Set("Idempotency-Key", "enroll-1")
	resp := httptest.NewRecorder()
	h.ensure(resp, req)
	if resp.Code != 404 || store.calls != 0 {
		t.Fatalf("foreign actor status=%d calls=%d", resp.Code, store.calls)
	}
	req = httptest.NewRequest("POST", "/reference-import/context/document-units?mode=LIVE", strings.NewReader(`{"workflow_id":"context-source:foreign","expected_revision":"0","unit_id":"22222222-2222-4222-8222-222222222222"}`))
	req.Header.Set("X-authentik-uid", "actor-1")
	req.Header.Set("X-authentik-username", "owner")
	req.Header.Set("Idempotency-Key", "enroll-1")
	resp = httptest.NewRecorder()
	h.ensure(resp, req)
	if resp.Code != 422 || store.calls != 0 {
		t.Fatalf("caller unit id status=%d calls=%d", resp.Code, store.calls)
	}
}

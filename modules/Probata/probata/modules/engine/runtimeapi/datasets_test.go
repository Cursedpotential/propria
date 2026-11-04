// STUB: uncommitted dataset-processing work recovered 2026-11-04; does not compile against main
// (loadServiceToken missing, profferServiceAuth signature changed). Excluded from builds until
// finished; tracked in modules/Consignatio/docs/URGENT-TODO.md.
//go:build propria_wip_datasets

package runtimeapi

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/Cursedpotential/probata/engine/datasets"
	"github.com/stretchr/testify/require"
)

type datasetWorkflowFixture struct {
	inputs    []datasets.Input
	progress  datasets.Progress
	cancelled []string
}

// Start captures a synthetic dispatch with actual-format workflow identifiers.
// Inputs: bounded input. Outputs: stable IDs. Effects: test recorder only.
func (f *datasetWorkflowFixture) Start(_ context.Context, in datasets.Input) (datasets.Started, error) {
	f.inputs = append(f.inputs, in)
	return datasets.Started{WorkflowID: in.RequestID, RunID: "run-1"}, nil
}

// Status supplies a scoped synthetic workflow query response.
// Inputs: workflow ID. Outputs: progress. Effects: none; choose for handler tests.
func (f *datasetWorkflowFixture) Status(context.Context, string) (datasets.Progress, error) {
	return f.progress, nil
}

// Cancel records accepted cancellation requests without contacting Temporal.
// Inputs: workflow ID. Outputs: nil. Effects: test recorder only.
func (f *datasetWorkflowFixture) Cancel(_ context.Context, id string) error {
	f.cancelled = append(f.cancelled, id)
	return nil
}

// datasetRequest creates an authenticated trusted-peer request with optional JSON.
// Inputs: method, URL and JSON body. Outputs: HTTP request. Effects: none.
func datasetRequest(method, path string, body any) *http.Request {
	var b bytes.Buffer
	if body != nil {
		_ = json.NewEncoder(&b).Encode(body)
	}
	r := httptest.NewRequest(method, path, &b)
	r.RemoteAddr = "100.91.190.107:4444"
	r.Header.Set("Authorization", "Bearer "+string(bytes.Repeat([]byte("s"), 32)))
	r.Header.Set("X-authentik-uid", "owner")
	r.Header.Set("X-authentik-username", "owner")
	r.Header.Set("Idempotency-Key", "request-1")
	return r
}

// TestDatasetHTTPStartBindsIdempotencyAndRejectsContent verifies the public request stays reference-only.
// Inputs: exact pins, repeated key, changed version and injected body text. Outputs: actual IDs or refusal.
// Effects: synthetic workflow recorder only; existing service authentication is exercised.
func TestDatasetHTTPStartBindsIdempotencyAndRejectsContent(t *testing.T) {
	t.Setenv(profferInternalServiceCIDRsEnv, "")
	f := &datasetWorkflowFixture{}
	h, e := NewDatasetsHTTPHandler(f, serviceTokenPath(t))
	require.NoError(t, e)
	b := map[string]any{"contract_version": "datasets-v1", "dataset_id": "ds-1", "document_id": "doc-1", "source_ref": "b2://test/document.md", "provider_version_id": "v1", "matter_id": "matter-1"}
	for i := 0; i < 2; i++ {
		w := httptest.NewRecorder()
		h.Routes().ServeHTTP(w, datasetRequest(http.MethodPost, "/reference-import/datasets/workflows", b))
		require.Equal(t, http.StatusAccepted, w.Code, w.Body.String())
	}
	require.Len(t, f.inputs, 2)
	require.Equal(t, f.inputs[0].RequestID, f.inputs[1].RequestID)
	require.Equal(t, "owner", f.inputs[0].ActorSubjectUID)
	b["provider_version_id"] = "v2"
	w := httptest.NewRecorder()
	h.Routes().ServeHTTP(w, datasetRequest(http.MethodPost, "/reference-import/datasets/workflows", b))
	require.Equal(t, http.StatusAccepted, w.Code)
	require.NotEqual(t, f.inputs[0].RequestID, f.inputs[2].RequestID)
	b["text"] = "do not put source bytes in workflow history"
	w = httptest.NewRecorder()
	h.Routes().ServeHTTP(w, datasetRequest(http.MethodPost, "/reference-import/datasets/workflows", b))
	require.Equal(t, http.StatusBadRequest, w.Code)
	require.Len(t, f.inputs, 3)
}

// TestDatasetHTTPStatusAndCancelRequireExactActorMatterScope denies cross-owner references and cancellation.
// Inputs: owner, unrelated actor and unrelated matter. Outputs: scoped status or 404. Effects: test recorder.
func TestDatasetHTTPStatusAndCancelRequireExactActorMatterScope(t *testing.T) {
	t.Setenv(profferInternalServiceCIDRsEnv, "")
	f := &datasetWorkflowFixture{progress: datasets.Progress{ActorSubjectUID: "owner", MatterID: "matter-1", DatasetID: "ds-1", DocumentID: "doc-1", Status: "running", ParsedRef: "artifact:parsed"}}
	h, e := NewDatasetsHTTPHandler(f, serviceTokenPath(t))
	require.NoError(t, e)
	for _, test := range []struct {
		actor, matter string
		code          int
	}{{"owner", "matter-1", 200}, {"other", "matter-1", 404}, {"owner", "other", 404}} {
		r := datasetRequest(http.MethodGet, "/reference-import/datasets/workflows/dataset-document:test?matter_id="+test.matter, nil)
		r.Header.Set("X-authentik-uid", test.actor)
		w := httptest.NewRecorder()
		h.Routes().ServeHTTP(w, r)
		require.Equal(t, test.code, w.Code, w.Body.String())
		r = datasetRequest(http.MethodPost, "/reference-import/datasets/workflows/dataset-document:test/cancel", map[string]string{"matter_id": test.matter})
		r.Header.Set("X-authentik-uid", test.actor)
		w = httptest.NewRecorder()
		h.Routes().ServeHTTP(w, r)
		want := test.code
		if want == 200 {
			want = 202
		}
		require.Equal(t, want, w.Code, w.Body.String())
	}
	require.Equal(t, []string{"dataset-document:test"}, f.cancelled)
}

// TestDatasetHTTPServiceGuardDeniesUntrustedRequests verifies token, peer and Dev fences precede dispatch.
// Inputs: invalid token, public peer and Dev mode. Outputs: denied response. Effects: no workflow starts.
func TestDatasetHTTPServiceGuardDeniesUntrustedRequests(t *testing.T) {
	t.Setenv(profferInternalServiceCIDRsEnv, "")
	f := &datasetWorkflowFixture{}
	h, e := NewDatasetsHTTPHandler(f, serviceTokenPath(t))
	require.NoError(t, e)
	for _, test := range []string{"token", "peer", "dev"} {
		r := datasetRequest(http.MethodPost, "/reference-import/datasets/workflows", map[string]string{})
		want := http.StatusUnauthorized
		switch test {
		case "token":
			r.Header.Set("Authorization", "Bearer invalid")
		case "peer":
			r.RemoteAddr = "203.0.113.9:4444"
		case "dev":
			r.Header.Set("X-Propria-Operating-Mode", "DEV")
			want = http.StatusConflict
		}
		w := httptest.NewRecorder()
		h.Routes().ServeHTTP(w, r)
		require.Equal(t, want, w.Code, w.Body.String())
	}
	require.Empty(t, f.inputs)
}

// TestDatasetHTTPCompileAcceptsDatasetScopeWithoutSourceBody verifies compilation never requires reparsing a document.
// Inputs: operation compile and existing dataset/matter identity. Outputs: real-format workflow IDs.
// Effects: synthetic workflow recorder only; source bytes and citation arrays are absent from the request.
func TestDatasetHTTPCompileAcceptsDatasetScopeWithoutSourceBody(t *testing.T) {
	t.Setenv(profferInternalServiceCIDRsEnv, "")
	f := &datasetWorkflowFixture{}
	h, e := NewDatasetsHTTPHandler(f, serviceTokenPath(t))
	require.NoError(t, e)
	w := httptest.NewRecorder()
	h.Routes().ServeHTTP(w, datasetRequest(http.MethodPost, "/reference-import/datasets/workflows", map[string]string{"contract_version": "datasets-v1", "operation": "compile", "dataset_id": "ds-1", "matter_id": "matter-1"}))
	require.Equal(t, http.StatusAccepted, w.Code, w.Body.String())
	require.Len(t, f.inputs, 1)
	require.Equal(t, "compile", f.inputs[0].Operation)
	require.Empty(t, f.inputs[0].SourceRef)
	require.Empty(t, f.inputs[0].DocumentID)
}

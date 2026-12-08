package chatshistory

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestReconcilesExactApprovedIDsAfterRetry(t *testing.T) {
	approved := []string{"done", "retry", "excluded", "waiting"}
	failures := map[string]string{"retry": "model unavailable"}
	exclusions := map[string]string{"excluded": "approved exclusion"}
	pending, err := reconcile(approved, []string{"done"}, failures, exclusions)
	if err != nil || pending.State != "partial" || pending.Failed != 1 || pending.Outstanding != 1 {
		t.Fatalf("unexpected coverage %#v, %v", pending, err)
	}
	final, err := reconcile(approved, []string{"retry", "waiting", "done"}, failures, exclusions)
	if err != nil || final.State != "complete" || final.Failed != 0 || final.Excluded != 1 || final.Completed != 3 {
		t.Fatalf("unexpected completed coverage %#v, %v", final, err)
	}
	for _, ids := range [][]string{{"unapproved"}, {"done", "done"}} {
		if _, err := reconcile(approved, ids, nil, nil); err == nil {
			t.Fatalf("accepted invalid index IDs %v", ids)
		}
	}
}

func TestEmbedderResolvesProviderIndicesAndAsymmetricMode(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Model string `json:"model"`
			Mode  string `json:"input_type"`
		}
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
			t.Error(err)
		}
		if body.Model != "alias/m" || body.Mode != "document" {
			t.Errorf("unexpected embedding request %#v", body)
		}
		_, _ = w.Write([]byte(`{"data":[{"index":1,"embedding":[0,2]},{"index":0,"embedding":[1,0]}]}`))
	}))
	defer srv.Close()
	c := embeddingConfig{Model: "m", AliasPrefix: "alias/", Dimensions: 2, InputTypes: map[string]string{"passage": "document"}}
	e := &Embedder{settings: c, endpoint: srv.URL, client: srv.Client()}
	vectors, err := e.embedBatch(context.Background(), "passage", []string{"one", "two"})
	if err != nil || len(vectors) != 2 || vectors[0][0] != 1 || vectors[1][1] != 2 {
		t.Fatalf("ordered vectors %#v, %v", vectors, err)
	}
}

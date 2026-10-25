package runtimeapi

import (
	"errors"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"unicode/utf8"

	"github.com/Cursedpotential/probata/engine/proffer"
)

// document reopens an already-decoded narrative through its actor-owned workflow receipt.
// Inputs: workflow ID and authenticated actor; never a caller-supplied file path.
// Outputs: complete UTF-8 text and exact source identity. Effects: bounded retained-file read only.
func (h *ContextSourceHTTPHandler) document(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("workflow_id")
	if !strings.HasPrefix(id, proffer.ContextWorkflowIDPrefix) || len(id) > 160 {
		previewError(w, http.StatusNotFound, errors.New("unknown context workflow"))
		return
	}
	actor, _, err := authenticatedActor(r)
	if err != nil {
		previewError(w, http.StatusUnauthorized, err)
		return
	}
	progress, err := h.workflows.Status(r.Context(), id)
	if err != nil {
		previewError(w, http.StatusServiceUnavailable, errors.New("context status unavailable"))
		return
	}
	if progress.ActorSubjectUID == "" || progress.ActorSubjectUID != actor {
		previewError(w, http.StatusNotFound, errors.New("unknown context workflow"))
		return
	}
	if progress.RetainedRef == "" || progress.DecodedRef == "" || progress.BodyRef == "" {
		previewError(w, http.StatusConflict, errors.New("document text is not retained and decoded yet"))
		return
	}
	body, err := readContextDocument(progress.BodyRef)
	if err != nil {
		previewError(w, http.StatusServiceUnavailable, errors.New("retained document text unavailable"))
		return
	}
	w.Header().Set("Cache-Control", "private, no-store")
	w.Header().Set("X-Content-Type-Options", "nosniff")
	previewJSON(w, http.StatusOK, struct {
		WorkflowID       string `json:"workflow_id"`
		SourceVersionRef string `json:"source_version_ref"`
		BodyRef          string `json:"body_ref"`
		Text             string `json:"text"`
		SearchStatus     string `json:"search_status"`
		SourceRef        string `json:"source_ref"`
		Title            string `json:"title"`
		Attribution      string `json:"attribution"`
		SourceWorkflowID string `json:"source_workflow_id"`
		PipelineRecipe   string `json:"pipeline_recipe,omitempty"`
		GenerationRef    string `json:"generation_ref,omitempty"`
		ChunkerID        string `json:"chunker_id,omitempty"`
		RunID            string `json:"run_id"`
	}{id, progress.SourceVersionRef, progress.BodyRef, body, progress.SearchStatus,
		progress.SourceRef, progress.Title, progress.Attribution, progress.SourceWorkflowID,
		progress.PipelineRecipe, progress.GenerationRef, progress.ChunkerID, progress.RunID})
}

// readContextDocument resolves a receipt-pinned body inside the configured shared context root.
// Inputs: workflow-owned file URI. Outputs: exact UTF-8 prose. Effects: at most 2 MiB read.
// OpenRoot prevents traversal and symlink escapes even if directory entries change during open.
func readContextDocument(ref string) (string, error) {
	root := os.Getenv("DOCUMENT_CONTEXT_ROOT")
	if root == "" {
		root = os.Getenv("AI_CONTEXT_ROOT")
	}
	if root == "" {
		root = "/data/proffer/derive-scratch/ai-context"
	}
	if !filepath.IsAbs(root) {
		return "", errors.New("context root is not absolute")
	}
	u, err := url.Parse(ref)
	if err != nil || u.Scheme != "file" || u.Host != "" || u.RawQuery != "" || u.Fragment != "" || !filepath.IsAbs(u.Path) {
		return "", errors.New("invalid retained body reference")
	}
	rel, err := filepath.Rel(root, u.Path)
	if err != nil || !filepath.IsLocal(rel) {
		return "", errors.New("retained body outside context root")
	}
	directory, err := os.OpenRoot(root)
	if err != nil {
		return "", err
	}
	defer directory.Close()
	f, err := directory.Open(rel)
	if err != nil {
		return "", err
	}
	defer f.Close()
	stat, err := f.Stat()
	const limit = 2 << 20
	if err != nil || !stat.Mode().IsRegular() || stat.Size() > limit {
		return "", errors.New("invalid retained body size or type")
	}
	body, err := io.ReadAll(io.LimitReader(f, limit+1))
	if err != nil || len(body) > limit || !utf8.Valid(body) {
		return "", errors.New("invalid retained document text")
	}
	return string(body), nil
}

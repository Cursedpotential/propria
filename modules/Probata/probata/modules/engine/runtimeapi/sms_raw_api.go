// Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21)
//
// SMS raw copy routes on the Proffer starter. The platform API's /v1/sms/* operations proxy these one to one.
//
//	GET  /reference-import/sms/sources
//	GET  /reference-import/sms/sources/{source_id}/threads
//	POST /reference-import/sms/runs                              {source_id, thread_keys[]}
//	GET  /reference-import/sms/runs?source_id=
//	GET  /reference-import/sms/runs/{run_id}
//	GET  /reference-import/sms/runs/{run_id}/messages?cursor=&limit=
//	GET  /reference-import/sms/runs/{run_id}/attachments
//	GET  /reference-import/sms/runs/{run_id}/attachments/{index}/content
package runtimeapi

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strconv"

	"github.com/Cursedpotential/probata/engine/smsraw"
)

// SMSRaw is the raw copy service the routes call.
type SMSRaw interface {
	Sources(context.Context) ([]smsraw.Source, error)
	Threads(context.Context, string) ([]smsraw.Thread, error)
	StartRun(context.Context, string, []string) (*smsraw.Started, error)
	Runs(context.Context, string) ([]json.RawMessage, error)
	Run(context.Context, string) (json.RawMessage, error)
	Messages(context.Context, string, int, int) ([]json.RawMessage, int, error)
	Attachments(context.Context, string) ([]smsraw.Attachment, error)
	AttachmentContent(context.Context, string, int) (io.ReadCloser, string, string, error)
}

// SMSRawHTTPHandler serves the SMS raw copy routes.
type SMSRawHTTPHandler struct{ svc SMSRaw }

// NewSMSRawHTTPHandler wraps the service.
func NewSMSRawHTTPHandler(svc SMSRaw) (*SMSRawHTTPHandler, error) {
	if svc == nil {
		return nil, errors.New("sms raw handler requires its service")
	}
	return &SMSRawHTTPHandler{svc: svc}, nil
}

// Routes returns the mux for /reference-import/sms/.
func (h *SMSRawHTTPHandler) Routes() http.Handler {
	const denied = "sms raw tailnet authorization required"
	mux := http.NewServeMux()
	mux.HandleFunc("GET /reference-import/sms/sources", tailnetServiceAuth(denied, h.sources))
	mux.HandleFunc("GET /reference-import/sms/sources/{source_id}/threads", tailnetServiceAuth(denied, h.threads))
	mux.HandleFunc("POST /reference-import/sms/runs", tailnetServiceAuth(denied, h.start))
	mux.HandleFunc("GET /reference-import/sms/runs", tailnetServiceAuth(denied, h.runs))
	mux.HandleFunc("GET /reference-import/sms/runs/{run_id}", tailnetServiceAuth(denied, h.run))
	mux.HandleFunc("GET /reference-import/sms/runs/{run_id}/messages", tailnetServiceAuth(denied, h.messages))
	mux.HandleFunc("GET /reference-import/sms/runs/{run_id}/attachments", tailnetServiceAuth(denied, h.attachments))
	mux.HandleFunc("GET /reference-import/sms/runs/{run_id}/attachments/{index}/content", tailnetServiceAuth(denied, h.content))
	return mux
}

func smsFail(w http.ResponseWriter, err error) {
	if errors.Is(err, smsraw.ErrNotFound) {
		previewError(w, http.StatusNotFound, err)
		return
	}
	previewError(w, http.StatusBadGateway, err)
}

func (h *SMSRawHTTPHandler) sources(w http.ResponseWriter, r *http.Request) {
	items, err := h.svc.Sources(r.Context())
	if err != nil {
		smsFail(w, err)
		return
	}
	previewJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (h *SMSRawHTTPHandler) threads(w http.ResponseWriter, r *http.Request) {
	items, err := h.svc.Threads(r.Context(), r.PathValue("source_id"))
	if err != nil {
		smsFail(w, err)
		return
	}
	previewJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (h *SMSRawHTTPHandler) start(w http.ResponseWriter, r *http.Request) {
	var body struct {
		SourceID   string   `json:"source_id"`
		ThreadKeys []string `json:"thread_keys"`
	}
	if err := decodePreviewJSON(w, r, &body); err != nil {
		previewError(w, http.StatusBadRequest, err)
		return
	}
	started, err := h.svc.StartRun(r.Context(), body.SourceID, body.ThreadKeys)
	if err != nil {
		smsFail(w, err)
		return
	}
	previewJSON(w, http.StatusAccepted, started)
}

func (h *SMSRawHTTPHandler) runs(w http.ResponseWriter, r *http.Request) {
	items, err := h.svc.Runs(r.Context(), r.URL.Query().Get("source_id"))
	if err != nil {
		smsFail(w, err)
		return
	}
	previewJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (h *SMSRawHTTPHandler) run(w http.ResponseWriter, r *http.Request) {
	row, err := h.svc.Run(r.Context(), r.PathValue("run_id"))
	if err != nil {
		smsFail(w, err)
		return
	}
	previewJSON(w, http.StatusOK, row)
}

func (h *SMSRawHTTPHandler) messages(w http.ResponseWriter, r *http.Request) {
	cursor, _ := strconv.Atoi(r.URL.Query().Get("cursor"))
	limit, _ := strconv.Atoi(r.URL.Query().Get("limit"))
	rows, next, err := h.svc.Messages(r.Context(), r.PathValue("run_id"), cursor, limit)
	if err != nil {
		smsFail(w, err)
		return
	}
	var nextCursor any
	if next > 0 {
		nextCursor = strconv.Itoa(next)
	}
	previewJSON(w, http.StatusOK, map[string]any{"items": rows, "next_cursor": nextCursor})
}

func (h *SMSRawHTTPHandler) attachments(w http.ResponseWriter, r *http.Request) {
	items, err := h.svc.Attachments(r.Context(), r.PathValue("run_id"))
	if err != nil {
		smsFail(w, err)
		return
	}
	previewJSON(w, http.StatusOK, map[string]any{"items": items})
}

func (h *SMSRawHTTPHandler) content(w http.ResponseWriter, r *http.Request) {
	index, err := strconv.Atoi(r.PathValue("index"))
	if err != nil {
		previewError(w, http.StatusNotFound, errors.New("not found"))
		return
	}
	body, mime, name, err := h.svc.AttachmentContent(r.Context(), r.PathValue("run_id"), index)
	if err != nil {
		smsFail(w, err)
		return
	}
	defer body.Close()
	if mime == "" {
		mime = "application/octet-stream"
	}
	w.Header().Set("Content-Type", mime)
	w.Header().Set("Content-Disposition", "inline; filename="+strconv.Quote(name))
	_, _ = io.Copy(w, body)
}

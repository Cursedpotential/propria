package main

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/url"
	"regexp"
	"strconv"
	"strings"
)

// diagnostic is a deliberately closed vocabulary: error messages may contain
// source text, request payloads, URLs, tokens, or database record IDs.
type diagnostic struct {
	Stage      string `json:"stage"`
	Code       string `json:"code"`
	HTTPStatus int    `json:"http_status,omitempty"`
}

var embeddingHTTPStatus = regexp.MustCompile(`^message embedding: LiteLLM embedding returned HTTP ([1-5][0-9]{2})$`)

func classifyDiagnostic(stage string, err error) diagnostic {
	d := diagnostic{Stage: stage, Code: "unknown"}
	switch stage {
	case "input":
		d.Code = "invalid_request"
		return d
	case "receipt":
		d.Code = "receipt_write"
		return d
	case "plan", "index", "finalize":
	default:
		d.Stage = "unknown"
		return d
	}
	if err == nil {
		return d
	}
	if errors.Is(err, context.DeadlineExceeded) {
		d.Code = "timeout"
		return d
	}
	if errors.Is(err, context.Canceled) {
		d.Code = "canceled"
		return d
	}
	var dns *net.DNSError
	if errors.As(err, &dns) {
		d.Code = "dns"
		return d
	}
	var unknownAuthority x509.UnknownAuthorityError
	var hostName x509.HostnameError
	var certificateInvalid x509.CertificateInvalidError
	var certificateVerification *tls.CertificateVerificationError
	if errors.As(err, &unknownAuthority) || errors.As(err, &hostName) ||
		errors.As(err, &certificateInvalid) || errors.As(err, &certificateVerification) {
		d.Code = "tls"
		return d
	}
	var netErr net.Error
	if errors.As(err, &netErr) && netErr.Timeout() {
		d.Code = "timeout"
		return d
	}
	var urlErr *url.Error
	var opErr *net.OpError
	if errors.As(err, &urlErr) || errors.As(err, &opErr) {
		d.Code = "network"
		return d
	}
	msg := err.Error()
	if m := embeddingHTTPStatus.FindStringSubmatch(msg); m != nil {
		d.Code = "embedding_http"
		d.HTTPStatus, _ = strconv.Atoi(m[1])
		return d
	}
	switch {
	case strings.Contains(msg, "message free-token budget unavailable"):
		d.Code = "budget"
	case strings.Contains(msg, "message embedding reservation is not current"), strings.Contains(msg, "original uncertain charge is not current"):
		d.Code = "reservation"
	case msg == "message embedding usage receipt absent or exceeds conservative input bound":
		d.Code = "usage"
	case msg == "message embedding: malformed embedding response",
		msg == "message embedding: embedding response count differs from request",
		msg == "message embedding: embedding index or dimension differs from registry request",
		msg == "message embedding: non-finite embedding",
		msg == "message embedding: zero vector has undefined cosine similarity":
		d.Code = "embedding_response"
	case errors.Is(err, io.EOF), errors.Is(err, io.ErrUnexpectedEOF):
		d.Code = "network"
	}
	return d
}

func emitDiagnostic(output io.Writer, stage string, err error) {
	_ = json.NewEncoder(output).Encode(classifyDiagnostic(stage, err))
}

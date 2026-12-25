package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/url"
	"strings"
	"testing"
)

func TestDiagnosticClassificationAndPrivacy(t *testing.T) {
	const secret = "sensitive-content-token-raw-body"
	tests := []struct {
		stage  string
		err    error
		code   string
		status int
	}{
		{"plan", context.DeadlineExceeded, "timeout", 0},
		{"index", &url.Error{Op: "Post", URL: "https://example.invalid/" + secret, Err: &net.DNSError{Err: secret, Name: secret}}, "dns", 0},
		{"index", &url.Error{Op: "Post", URL: secret, Err: errors.New(secret)}, "network", 0},
		{"index", errors.New("message embedding: LiteLLM embedding returned HTTP 429"), "embedding_http", 429},
		{"index", errors.New("message embedding: embedding index or dimension differs from registry request"), "embedding_response", 0},
		{"index", errors.New("message embedding usage receipt absent or exceeds conservative input bound"), "usage", 0},
		{"index", fmt.Errorf("db: message free-token budget unavailable %s", secret), "budget", 0},
		{"finalize", errors.New(secret), "unknown", 0},
		{"input", errors.New(secret), "invalid_request", 0},
		{secret, errors.New(secret), "unknown", 0},
	}
	for _, tt := range tests {
		var output bytes.Buffer
		emitDiagnostic(&output, tt.stage, tt.err)
		if strings.Contains(output.String(), secret) {
			t.Fatal("diagnostic disclosed input")
		}
		var got diagnostic
		if err := json.Unmarshal(output.Bytes(), &got); err != nil {
			t.Fatal(err)
		}
		if got.Code != tt.code || got.HTTPStatus != tt.status {
			t.Fatalf("classification %s: %+v", tt.code, got)
		}
	}
}

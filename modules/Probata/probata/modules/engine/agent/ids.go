// Package agent is the langchaingo agent that runs inside proffer-worker (E1-ENGINE-DESIGN.md §0a, §2f).
//
// It drives the package process: it starts PackageProcessWorkflow runs, starts a container's packages in order,
// reads the `progress` and `pending_reviews` queries, asks for a cancel through the existing `cancel_request`
// signal, and reads the Brain. Every tool goes through Temporal: a workflow start, a query, a signal, or a small
// tool workflow that runs one Activity. It never sends a P1/P2/P3, conversation-selection or commit decision, never
// creates a container, never changes package membership and never makes the final commit: those stop at Matt
// (owner 2026-11-16 11:13, 17:04). It holds no state between requests.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-20 (task goagent; Matt 2026-11-20 14:05 "Take it").
package agent

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"strings"
	"unicode/utf8"
)

// PackageWorkflowPrefix is the workflow ID prefix of every PackageProcessWorkflow run (Intake package_process.py
// WORKFLOW_PREFIX).
const PackageWorkflowPrefix = "package-process-"

// PackageWorkflowID names a package run exactly as the Intake starter does.
// Inputs: the package ID and the request key. Outputs: "package-process-" + sha256 of the compact JSON array
// [package_id, request_key] (Python json.dumps, ensure_ascii=False, separators (",", ":")), or an error for input the
// two encoders would write differently (invalid UTF-8, U+2028, U+2029). Effects: none. The same pair always names
// the same run, so a start with an existing pair joins that run instead of starting a second one.
// Pick it whenever the agent starts or looks up a package run; never build the ID by hand.
func PackageWorkflowID(packageID, requestKey string) (string, error) {
	for _, part := range []string{packageID, requestKey} {
		if !utf8.ValidString(part) || strings.ContainsAny(part, "  ") {
			return "", errors.New("package ID and request key must be valid UTF-8 without U+2028/U+2029")
		}
	}
	var buffer bytes.Buffer
	encoder := json.NewEncoder(&buffer)
	encoder.SetEscapeHTML(false)
	if err := encoder.Encode([]string{packageID, requestKey}); err != nil {
		return "", err
	}
	sum := sha256.Sum256(bytes.TrimSuffix(buffer.Bytes(), []byte("\n")))
	return PackageWorkflowPrefix + hex.EncodeToString(sum[:]), nil
}

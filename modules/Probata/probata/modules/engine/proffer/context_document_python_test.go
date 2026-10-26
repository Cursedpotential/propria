package proffer

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"strings"
	"sync"
	"testing"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

// TestDocumentV2RecordedPythonBridge exercises the producer JSON bridge and Go SDK recovery scheduling.
// Inputs: explicitly installed synthetic Python runner and retained VPS fixture root.
// Outputs: actual producer receipts, complete resumed result and unchanged provider/publication files.
// Effects: retained synthetic files only; the runner replaces external provider/store ports.
// Choose after the paired producer and adapter are assembled; this is not a dual-SDK Temporal worker test.
func TestDocumentV2RecordedPythonBridge(t *testing.T) {
	runner, retained := os.Getenv("U01_DOCUMENT_PYTHON_RUNNER"), os.Getenv("U01_TEST_RETAIN_ROOT")
	if runner == "" {
		t.Skip("requires explicit synthetic Python runner on authorized VPS")
	}
	if runtime.GOOS == "windows" || !filepath.IsAbs(runner) || !filepath.IsAbs(retained) || !strings.Contains(retained, "/wb-u01-") {
		t.Fatal("explicit owned VPS runner and retained fixture root required")
	}
	root, err := os.MkdirTemp(retained, "document-python-bridge-")
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("retained fixture: %s", root)
	story := "# Synthetic owner account\n\nI recorded a fictional appointment on Monday. This document is test context.\n\n## Follow-up\n\nThe fictional follow-up happened Tuesday. Café and Unicode — remain exact.\n"
	path := filepath.Join(root, "story.md")
	if err := os.WriteFile(path, []byte(story), 0600); err != nil {
		t.Fatal(err)
	}
	source := (&url.URL{Scheme: "file", Path: path}).String()
	stages, descriptors, _ := DocumentContextPipeline(DocumentContextV2Recipe)
	producerNames := []string{"retain", "decode", "scan_tag", "split", "chunk", "embed", "publish", "verify"}
	var mu sync.Mutex
	var requests []DocumentContextRequest
	var completed []DocumentContextReceipt
	var order []string
	register := func(env *testsuite.TestWorkflowEnvironment, loseVerifyAck bool) {
		for i, descriptor := range descriptors {
			stage, producer := stages[i], producerNames[i]
			env.RegisterActivityWithOptions(func(ctx context.Context, request DocumentContextRequest) (DocumentContextReceipt, error) {
				payload, err := json.Marshal(request)
				if err != nil {
					return DocumentContextReceipt{}, err
				}
				if bytes.Contains(payload, []byte("fictional appointment")) {
					return DocumentContextReceipt{}, fmt.Errorf("source body leaked into request")
				}
				ctx, cancel := context.WithTimeout(ctx, 90*time.Second)
				defer cancel()
				command := exec.CommandContext(ctx, runner, producer)
				command.Env = append(os.Environ(), "U01_DOCUMENT_BRIDGE_ROOT="+root)
				command.Stdin = bytes.NewReader(payload)
				var stdout, stderr bytes.Buffer
				command.Stdout, command.Stderr = &stdout, &stderr
				err = command.Run()
				mu.Lock()
				defer mu.Unlock()
				index := len(requests)
				requests, order = append(requests, request), append(order, stage)
				for name, data := range map[string][]byte{"request": payload, "receipt": stdout.Bytes(), "stderr": stderr.Bytes()} {
					if writeErr := os.WriteFile(filepath.Join(root, fmt.Sprintf("%02d-%s-%s.json", index, stage, name)), data, 0600); writeErr != nil {
						return DocumentContextReceipt{}, writeErr
					}
				}
				if err != nil {
					return DocumentContextReceipt{}, temporal.NewNonRetryableApplicationError(fmt.Sprintf("synthetic Python stage %s failed; retained stderr: %v", stage, err), "FixtureFailure", err)
				}
				if stdout.Len() > 65536 || bytes.Contains(stdout.Bytes(), []byte("fictional appointment")) {
					return DocumentContextReceipt{}, fmt.Errorf("unbounded or body-bearing receipt")
				}
				// Validate the raw Python envelope before Go can discard unknown payload fields.
				var envelope struct {
					DocumentContextReceipt
					Attempt struct {
						RequestID  string `json:"request_id"`
						WorkflowID string `json:"workflow_id"`
						RunID      string `json:"temporal_run_id"`
						ActivityID string `json:"temporal_activity_id"`
					} `json:"attempt"`
					Paragraphs      int `json:"paragraphs"`
					Segments        int `json:"segments"`
					UntaggedWindows int `json:"untagged_windows"`
				}
				decoder := json.NewDecoder(bytes.NewReader(stdout.Bytes()))
				decoder.DisallowUnknownFields()
				if err := decoder.Decode(&envelope); err != nil {
					return DocumentContextReceipt{}, err
				}
				if envelope.Attempt.RequestID != request.RequestID || envelope.Attempt.WorkflowID != request.WorkflowID || envelope.Attempt.RunID != request.TemporalRunID || envelope.Attempt.ActivityID != request.TemporalActivityID {
					return DocumentContextReceipt{}, fmt.Errorf("producer changed current attempt coordinates")
				}
				receipt := envelope.DocumentContextReceipt
				if loseVerifyAck && stage == "verified" {
					return DocumentContextReceipt{}, temporal.NewNonRetryableApplicationError("synthetic lost verification acknowledgement", "FixtureAckLost", nil)
				}
				completed = append(completed, receipt)
				return receipt, nil
			}, activity.RegisterOptions{Name: string(descriptor.ID)})
		}
	}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.SetTestTimeout(5 * time.Minute)
	env.SetStartWorkflowOptions(client.StartWorkflowOptions{ID: "context-source:python-bridge-original"})
	env.RegisterActivityWithOptions(func(context.Context, ContextSourceRegistrationRequest) (ContextSourceRegistrationResult, error) {
		return ContextSourceRegistrationResult{Status: "registered", SourceVersionRef: "3d267a43-2427-451d-9514-00d3543cab36", ReceiptRef: "synthetic-registration"}, nil
	}, activity.RegisterOptions{Name: contextRegisterActivityName})
	register(env, true)
	env.ExecuteWorkflow(contextFirstWorkflow, WorkflowInput{ContextContract: ContextContractVersion, RequestID: "context-source:python-bridge", ActorSubjectUID: "synthetic-owner", SourceRef: Ref(source), SourceKind: "narrative", DeclaredFormat: "markdown", DocumentTitle: "Synthetic complete account", DocumentAttribution: "owner_account"})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var first WorkflowResult
	if err := env.GetWorkflowResult(&first); err != nil {
		t.Fatal(err)
	}
	if first.Context.Status != "partial" || first.Context.Reason != "document_verified_failed" || len(completed) != 7 || !reflect.DeepEqual(order, stages) {
		t.Fatalf("unexpected first result: order=%v receipts=%d context=%+v", order, len(completed), first.Context)
	}
	original := requests[0]
	resume := DocumentContextResumeInput{ParentWorkflowID: original.WorkflowID, ParentRunID: original.TemporalRunID, Request: original, Prior: *first.Context, Completed: append([]DocumentContextReceipt(nil), completed...)}
	if err := resume.Validate(); err != nil {
		t.Fatal(err)
	}
	before := documentBridgeDurableSnapshot(t, root)
	continued := suite.NewTestWorkflowEnvironment()
	continued.SetTestTimeout(2 * time.Minute)
	continued.SetStartWorkflowOptions(client.StartWorkflowOptions{ID: "context-source:python-bridge-resume"})
	register(continued, false)
	continued.ExecuteWorkflow(DocumentContextResumeWorkflow, resume)
	if err := continued.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var final WorkflowResult
	if err := continued.GetWorkflowResult(&final); err != nil {
		t.Fatal(err)
	}
	if final.Context.Status != "complete" || len(requests) != 9 || order[8] != "verified" {
		t.Fatalf("continuation reran completed work: %v %+v", order, final.Context)
	}
	last := requests[8]
	if last.SourceWorkflowID != original.WorkflowID || last.WorkflowID == original.WorkflowID || last.GenerationRef != first.Context.GenerationRef || final.Context.BodyRef != first.Context.BodyRef || final.Context.SourceVersionRef != first.Context.SourceVersionRef || final.Context.SourceWorkflowID != original.WorkflowID {
		t.Fatalf("continuation changed source identity: %+v %+v", last, final.Context)
	}
	if !reflect.DeepEqual(before, documentBridgeDurableSnapshot(t, root)) {
		t.Fatal("continuation repeated provider calls or changed published objects")
	}
	bodyURI, err := url.Parse(final.Context.BodyRef)
	if err != nil || bodyURI.Scheme != "file" || bodyURI.Host != "" {
		t.Fatal("expected exact retained fixture body URI")
	}
	bodyPath, err := url.PathUnescape(bodyURI.EscapedPath())
	if err != nil {
		t.Fatal(err)
	}
	body, err := os.ReadFile(bodyPath)
	if err != nil || string(body) != story {
		t.Fatalf("complete Unicode source was not retained: %v", err)
	}
	result, err := json.MarshalIndent(map[string]any{"initial": first, "resumed": final, "durable_provider_and_objects": before, "external_calls": 0, "activity_order": order}, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err = os.WriteFile(filepath.Join(root, "bridge-result.json"), result, 0600); err != nil {
		t.Fatal(err)
	}
}

// documentBridgeDurableSnapshot pins the synthetic paid-call ledger and exact publication objects.
// Inputs: retained fixture root. Output: path-to-SHA256 map. Effects: bounded local reads only.
func documentBridgeDurableSnapshot(t *testing.T, root string) map[string]string {
	t.Helper()
	paths, err := filepath.Glob(filepath.Join(root, "derived", "fixture-store", "*.json"))
	if err != nil || len(paths) == 0 {
		t.Fatalf("missing synthetic publication: %v", err)
	}
	paths = append(paths, filepath.Join(root, "provider-fixture-calls.jsonl"))
	result := map[string]string{}
	for _, path := range paths {
		value, err := os.ReadFile(path)
		if err != nil {
			t.Fatal(err)
		}
		relative, err := filepath.Rel(root, path)
		if err != nil {
			t.Fatal(err)
		}
		result[relative] = fmt.Sprintf("%x", sha256.Sum256(value))
	}
	return result
}

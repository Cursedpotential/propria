// Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C).

package smsraw

import (
	"context"
	"errors"
	"io"
	"os"
	"path/filepath"
	"testing"

	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/lowcarbdev/sbv/pkg/rawcopy"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"
)

// TestPrepareNotFoundKeepsItsType: an unknown backup fails the start with the not-found type the API turns into 404.
func TestPrepareNotFoundKeepsItsType(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	env.RegisterActivityWithOptions(func(context.Context, StartRequest) (*Prepared, error) { return nil, wrap(ErrNotFound) },
		activity.RegisterOptions{Name: Names.PrepareActivity})
	env.ExecuteWorkflow(StartFlow, StartRequest{SourceID: "bad", ThreadKeys: []string{"t"}}, 60)
	var appErr *temporal.ApplicationError
	if err := env.GetWorkflowError(); !errors.As(err, &appErr) || appErr.Type() != Names.NotFoundType {
		t.Fatalf("error = %v, want type %s", err, Names.NotFoundType)
	}
}

// TestStartFlowAnswersThePreparedRun: the start prepares, starts the copy workflow and answers the run.
func TestStartFlowAnswersThePreparedRun(t *testing.T) {
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	prepared := Prepared{Key: "k", Started: Started{RunID: "run_0123456789ab", Status: "running"}}
	env.RegisterActivityWithOptions(func(context.Context, StartRequest) (*Prepared, error) { return &prepared, nil },
		activity.RegisterOptions{Name: Names.PrepareActivity})
	env.RegisterActivityWithOptions(func(context.Context, Prepared) error { return nil }, activity.RegisterOptions{Name: Names.CopyActivity})
	env.RegisterWorkflowWithOptions(CopyFlow, workflow.RegisterOptions{Name: Names.CopyWorkflow})
	env.ExecuteWorkflow(StartFlow, StartRequest{SourceID: "s", ThreadKeys: []string{"t"}}, 60)
	var out Started
	if err := env.GetWorkflowResult(&out); err != nil || out.RunID != "run_0123456789ab" {
		t.Fatalf("started = %+v, %v", out, err)
	}
}

// TestNewKeepsOnlyTheSurrealHost: the shared websocket URL (ws://host:port/rpc) becomes the HTTP root.
func TestNewKeepsOnlyTheSurrealHost(t *testing.T) {
	svc, err := New(Config{Bucket: "b", Surreal: rawcopy.Target{URL: "ws://100.0.0.1:8479/rpc", User: "u", Pass: "p"}}, &fakeS3{})
	if err != nil || svc.cfg.Surreal.URL != "http://100.0.0.1:8479" {
		t.Fatalf("url = %q, %v", svc.cfg.Surreal.URL, err)
	}
}

// TestAttachmentStorePutsIntoThePackageFolder: an attachment goes to <package folder>/attachments/<run_id>/<name> in the
// bucket, and the answer (the row's stored_path) is that key.
func TestAttachmentStorePutsIntoThePackageFolder(t *testing.T) {
	store := &fakeS3{}
	svc, _ := New(Config{Bucket: "b", Surreal: rawcopy.Target{URL: "http://h:1", User: "u", Pass: "p"}}, store)
	local := filepath.Join(t.TempDir(), "x.jpg")
	if err := os.WriteFile(local, []byte("img"), 0o600); err != nil {
		t.Fatal(err)
	}
	key, err := svc.attachmentStore(context.Background(), "vault/c/ctr_1/pkg/attachments/run_0123456789ab/")(local, "3_x.jpg")
	if err != nil || key != "vault/c/ctr_1/pkg/attachments/run_0123456789ab/3_x.jpg" || len(store.put) != 1 || store.put[0] != "b/"+key {
		t.Fatalf("key = %q, put = %v, %v", key, store.put, err)
	}
}

type fakeS3 struct{ put []string }

func (f *fakeS3) GetObject(context.Context, *s3.GetObjectInput, ...func(*s3.Options)) (*s3.GetObjectOutput, error) {
	return nil, errors.New("not used")
}

func (f *fakeS3) PutObject(_ context.Context, in *s3.PutObjectInput, _ ...func(*s3.Options)) (*s3.PutObjectOutput, error) {
	_, _ = io.Copy(io.Discard, in.Body)
	f.put = append(f.put, *in.Bucket+"/"+*in.Key)
	return &s3.PutObjectOutput{}, nil
}

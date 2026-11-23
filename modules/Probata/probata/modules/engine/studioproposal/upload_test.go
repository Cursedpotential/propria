// Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload).
//
// The upload workflow in Temporal's test environment with recording stand-ins registered under the Activities' names
// (the seams the worker registers): hash then adopt; a failed hash fails visibly and adopts nothing; a refused
// placement fails the run; a full page continues as new. The hash Activity and acquisition.HashObjectVersion are tested
// with a stand-in S3 getter. The Container Studio side (records, observations, the real create/adopt) is tested in
// Container Studio's own suite (tests/test_uploads.py).
package studioproposal

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"strings"
	"testing"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/stretchr/testify/mock"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
	"go.temporal.io/sdk/workflow"

	"github.com/Cursedpotential/probata/engine/acquisition"
)

const testBatch = "upl_0123456789abcdef0123456789abcdef"

func fileID(n string) string { return "upf_" + strings.Repeat(n, 32) }

type uploadRecorder struct {
	page     uploadFilesPage
	hashFail map[string]error
	place    uploadPlaceResult
	hashed   []string
	recorded []UploadHash
	placed   int
	failed   []map[string]any
	indexErr error
	order    []string
}

func (r *uploadRecorder) register(env *testsuite.TestWorkflowEnvironment) {
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]any) (uploadFilesPage, error) {
		if in["batch_id"] != testBatch {
			return uploadFilesPage{}, errors.New("wrong batch")
		}
		return r.page, nil
	}, activity.RegisterOptions{Name: UploadFilesActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, file UploadFile) (UploadHash, error) {
		r.hashed = append(r.hashed, file.FileID)
		if err := r.hashFail[file.FileID]; err != nil {
			return UploadHash{}, err
		}
		return UploadHash{FileID: file.FileID, SHA256: strings.Repeat("ab", 32), Size: file.Size, VersionID: file.VersionID}, nil
	}, activity.RegisterOptions{Name: UploadHashActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in struct {
		BatchID string       `json:"batch_id"`
		Hashes  []UploadHash `json:"hashes"`
	}) (map[string]any, error) {
		r.recorded = append(r.recorded, in.Hashes...)
		return map[string]any{"recorded": len(in.Hashes)}, nil
	}, activity.RegisterOptions{Name: UploadHashesActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]string) (uploadPlaceResult, error) {
		r.placed++
		r.order = append(r.order, "place")
		return r.place, nil
	}, activity.RegisterOptions{Name: UploadPlaceActivity})
	// The real child workflow under its fixed ID, with its Activity stood in (the step is tested in Python).
	env.RegisterWorkflowWithOptions(UnityIndexWorkflow, workflow.RegisterOptions{Name: UnityIndexWorkflowName})
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]string) (map[string]any, error) {
		r.order = append(r.order, "index "+in["batch_id"])
		if r.indexErr != nil {
			return nil, r.indexErr
		}
		return map[string]any{"prefix": "uploads/2026-11-23/" + in["batch_id"] + "/", "written": true}, nil
	}, activity.RegisterOptions{Name: UploadIndexActivity})
	env.RegisterActivityWithOptions(func(_ context.Context, in map[string]any) (map[string]any, error) {
		r.failed = append(r.failed, in)
		return map[string]any{"state": "failed"}, nil
	}, activity.RegisterOptions{Name: UploadFailedActivity})
}

func twoFiles() []UploadFile {
	return []UploadFile{
		{FileID: fileID("a"), Bucket: "salem-data", Key: "uploads/2026-11-23/" + testBatch + "/Export/a.json", VersionID: "v1", Size: 10},
		{FileID: fileID("b"), Bucket: "salem-data", Key: "uploads/2026-11-23/" + testBatch + "/archive.zip", VersionID: "v2", Size: 0},
	}
}

func runUpload(t *testing.T, r *uploadRecorder) (*testsuite.TestWorkflowEnvironment, UploadProgress, error) {
	t.Helper()
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	r.register(env)
	env.ExecuteWorkflow(UploadWorkflow, UploadRequest{BatchID: testBatch})
	if !env.IsWorkflowCompleted() {
		t.Fatal("workflow did not complete")
	}
	var progress UploadProgress
	err := env.GetWorkflowError()
	if err == nil {
		if decodeErr := env.GetWorkflowResult(&progress); decodeErr != nil {
			t.Fatal(decodeErr)
		}
	}
	return env, progress, err
}

func TestUploadHashesEveryFileThenPlacesTheBatch(t *testing.T) {
	r := &uploadRecorder{page: uploadFilesPage{BatchID: testBatch, Files: twoFiles()},
		place: uploadPlaceResult{Status: 200, Body: map[string]any{"container_id": "ctr_x", "package_id": "pkg_y"}}}
	_, progress, err := runUpload(t, r)
	if err != nil {
		t.Fatal(err)
	}
	if len(r.hashed) != 2 || len(r.recorded) != 2 || r.placed != 1 || len(r.failed) != 0 {
		t.Fatalf("hashed %v recorded %v placed %d failed %v", r.hashed, r.recorded, r.placed, r.failed)
	}
	if progress.Stage != "placed" || progress.FilesHashed != 2 || progress.ContainerID != "ctr_x" || progress.PackageID != "pkg_y" {
		t.Fatalf("progress %+v", progress)
	}
	if strings.Join(r.order, ",") != "index "+testBatch+",place" {
		t.Fatalf("Unity's index is refreshed for the batch before placing: %v", r.order)
	}
}

func TestAFailedIndexRefreshFailsVisiblyAndPlacesNothing(t *testing.T) {
	r := &uploadRecorder{page: uploadFilesPage{BatchID: testBatch, Files: twoFiles()},
		indexErr: temporal.NewNonRetryableApplicationError("the table changed while the listing ran", ErrorFailed, nil),
		place:    uploadPlaceResult{Status: 200}}
	_, _, err := runUpload(t, r)
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != "unity_index_failed" || r.placed != 0 || len(r.failed) != 1 {
		t.Fatalf("want unity_index_failed, nothing placed, batch marked failed: %v placed %d failed %v", err, r.placed, r.failed)
	}
}

func TestUploadWaitsWhileAnotherIndexRefreshHoldsTheWriterID(t *testing.T) {
	r := &uploadRecorder{page: uploadFilesPage{BatchID: testBatch, Files: twoFiles()},
		place: uploadPlaceResult{Status: 200, Body: map[string]any{"container_id": "ctr_x"}}}
	var suite testsuite.WorkflowTestSuite
	env := suite.NewTestWorkflowEnvironment()
	r.register(env)
	calls := 0
	env.OnWorkflow(UnityIndexWorkflowName, mock.Anything, mock.Anything).Return(
		func(ctx workflow.Context, in UnityIndexRequest) (map[string]any, error) {
			calls++
			if calls == 1 {
				return nil, &temporal.ChildWorkflowExecutionAlreadyStartedError{}
			}
			return map[string]any{"written": true}, nil
		})
	env.ExecuteWorkflow(UploadWorkflow, UploadRequest{BatchID: testBatch})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	if calls != 2 || r.placed != 1 {
		t.Fatalf("the busy writer ID is waited for, then the refresh runs once and the batch is placed: calls %d placed %d", calls, r.placed)
	}
}

func TestAFailedHashFailsVisiblyAndAdoptsNothing(t *testing.T) {
	r := &uploadRecorder{page: uploadFilesPage{BatchID: testBatch, Files: twoFiles()},
		hashFail: map[string]error{fileID("b"): temporal.NewNonRetryableApplicationError("B2 holds 3 bytes", ErrorUploadHash, nil)},
		place:    uploadPlaceResult{Status: 200}}
	_, _, err := runUpload(t, r)
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != ErrorUploadHash || !strings.Contains(app.Error(), "archive.zip") {
		t.Fatalf("want a visible UploadHashFailed naming the file, got %v", err)
	}
	if r.placed != 0 || len(r.recorded) != 0 {
		t.Fatalf("nothing may be recorded or placed after a failed hash: recorded %v placed %d", r.recorded, r.placed)
	}
	if len(r.failed) != 1 || r.failed[0]["batch_id"] != testBatch {
		t.Fatalf("the batch must be marked failed once, got %v", r.failed)
	}
}

func TestARefusedPlacementFailsTheRun(t *testing.T) {
	r := &uploadRecorder{page: uploadFilesPage{BatchID: testBatch, Files: twoFiles()},
		place: uploadPlaceResult{Status: 409, Body: map[string]any{"error": map[string]any{"code": "name_taken"}}}}
	_, _, err := runUpload(t, r)
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != ErrorUploadPlacement || !strings.Contains(app.Error(), "name_taken") {
		t.Fatalf("want UploadPlacementFailed with the reason, got %v", err)
	}
}

func TestAFullPageContinuesAsNewBeforePlacing(t *testing.T) {
	next := fileID("b")
	r := &uploadRecorder{page: uploadFilesPage{BatchID: testBatch, Files: twoFiles()[:1], Next: &next}}
	_, _, err := runUpload(t, r)
	var cont *workflow.ContinueAsNewError
	if !errors.As(err, &cont) {
		t.Fatalf("want continue-as-new, got %v", err)
	}
	if r.placed != 0 || len(r.recorded) != 1 {
		t.Fatalf("a page is recorded before continuing and nothing is placed: %v %d", r.recorded, r.placed)
	}
}

func TestUploadRequestsAndFileReferencesAreChecked(t *testing.T) {
	if (UploadRequest{BatchID: "upl_x"}).validate(false) == nil {
		t.Fatal("a malformed batch ID must be refused")
	}
	if (UploadRequest{BatchID: testBatch, After: fileID("a")}).validate(false) == nil {
		t.Fatal("an outside start may not carry a cursor")
	}
	if err := (UploadRequest{BatchID: testBatch, After: fileID("a"), Hashed: 100}).validate(true); err != nil {
		t.Fatal(err)
	}
	good := twoFiles()[0]
	if err := good.Validate(); err != nil {
		t.Fatal(err)
	}
	dots := good
	dots.Key = "uploads/2026-11-23/" + testBatch + "/notes..txt"
	if err := dots.Validate(); err != nil {
		t.Fatalf("'..' inside a file name is allowed, as the Platform API allows it: %v", err)
	}
	for _, bad := range []UploadFile{
		{FileID: good.FileID, Bucket: "other", Key: good.Key, VersionID: "v", Size: 1},
		{FileID: good.FileID, Bucket: "salem-data", Key: "vault/x", VersionID: "v", Size: 1},
		{FileID: good.FileID, Bucket: "salem-data", Key: "uploads/../vault/x", VersionID: "v", Size: 1},
		{FileID: good.FileID, Bucket: "salem-data", Key: good.Key, VersionID: "null", Size: 1},
		{FileID: good.FileID, Bucket: "salem-data", Key: good.Key, VersionID: "v", Size: -1},
	} {
		if bad.Validate() == nil {
			t.Fatalf("file reference %+v must be refused", bad)
		}
	}
	if _, err := uploadStepInput(json.RawMessage(`{"batch_id":"`+testBatch+`","extra":1}`), "batch_id"); err == nil {
		t.Fatal("an extra key must be refused")
	}
}

// fakeGetter serves one object version from memory.
type fakeGetter struct {
	body            []byte
	version, served string
	announced       *int64
	asked           *s3.GetObjectInput
}

func (f *fakeGetter) GetObject(_ context.Context, in *s3.GetObjectInput, _ ...func(*s3.Options)) (*s3.GetObjectOutput, error) {
	f.asked = in
	length := int64(len(f.body))
	if f.announced != nil {
		length = *f.announced
	}
	return &s3.GetObjectOutput{Body: io.NopCloser(bytes.NewReader(f.body)), VersionId: aws.String(f.served), ContentLength: aws.Int64(length)}, nil
}

func TestHashObjectVersionStreamsTheExactVersion(t *testing.T) {
	body := bytes.Repeat([]byte("propria"), 1<<20) // 7 MiB, several reads
	getter := &fakeGetter{body: body, served: "v9"}
	var beats []int64
	digest, length, err := acquisition.HashObjectVersion(context.Background(), getter, "salem-data", "uploads/k", "v9",
		func(read int64) { beats = append(beats, read) })
	want := sha256.Sum256(body)
	if err != nil || length != int64(len(body)) || hex.EncodeToString(digest) != hex.EncodeToString(want[:]) {
		t.Fatalf("digest %x length %d err %v", digest, length, err)
	}
	if aws.ToString(getter.asked.VersionId) != "v9" || len(beats) == 0 || beats[len(beats)-1] != length {
		t.Fatalf("asked %+v beats %v", getter.asked, beats)
	}
	empty := sha256.Sum256(nil)
	digest, length, err = acquisition.HashObjectVersion(context.Background(), &fakeGetter{served: "v0"}, "salem-data", "uploads/e", "v0", nil)
	if err != nil || length != 0 || hex.EncodeToString(digest) != hex.EncodeToString(empty[:]) {
		t.Fatalf("an empty object is hashed too: %x %d %v", digest, length, err)
	}
	if _, _, err := acquisition.HashObjectVersion(context.Background(), &fakeGetter{body: body, served: "other"}, "salem-data", "uploads/k", "v9", nil); err == nil {
		t.Fatal("a different served version must be refused")
	}
	short := int64(3)
	if _, _, err := acquisition.HashObjectVersion(context.Background(), &fakeGetter{body: body, served: "v9", announced: &short}, "salem-data", "uploads/k", "v9", nil); err == nil {
		t.Fatal("a length other than announced must be refused")
	}
}

func TestUploadStepActivitiesRunTheirStepsWithTheReferenceOnly(t *testing.T) {
	stub := &stepStub{answer: `{"status":200,"body":{"batch_id":"` + testBatch + `"}}`}
	a := &Activities{Runner: stub}
	ctx := context.Background()
	if _, err := a.PlaceUpload(ctx, json.RawMessage(`{"batch_id":"`+testBatch+`"}`)); err != nil {
		t.Fatal(err)
	}
	if _, err := a.ReadUploadFiles(ctx, json.RawMessage(`{"batch_id":"`+testBatch+`","after":"","limit":100}`)); err != nil {
		t.Fatal(err)
	}
	if len(stub.calls) != 2 || !strings.HasPrefix(stub.calls[0], UploadPlaceStep+" ") || !strings.HasPrefix(stub.calls[1], UploadFilesStep+" ") {
		t.Fatalf("calls %v", stub.calls)
	}
	_, err := a.RecordUploadFailed(ctx, json.RawMessage(`{"batch_id":"upl_bad","error":{}}`))
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != ErrorInvalid || len(stub.calls) != 2 {
		t.Fatalf("a bad reference never reaches the step: %v %v", err, stub.calls)
	}
}

func TestHashUploadObjectRefusesASizeOtherThanUploaded(t *testing.T) {
	body := []byte("0123456789")
	a := &Activities{Hasher: func(ctx context.Context, bucket, key, version string, beat func(int64)) ([]byte, int64, error) {
		return acquisition.HashObjectVersion(ctx, &fakeGetter{body: body, served: version}, bucket, key, version, beat)
	}}
	file := twoFiles()[0]
	got, err := a.HashUploadObject(context.Background(), file)
	want := sha256.Sum256(body)
	if err != nil || got.SHA256 != hex.EncodeToString(want[:]) || got.Size != 10 || got.FileID != file.FileID || got.VersionID != "v1" {
		t.Fatalf("got %+v err %v", got, err)
	}
	file.Size = 11
	_, err = a.HashUploadObject(context.Background(), file)
	var app *temporal.ApplicationError
	if !errors.As(err, &app) || app.Type() != ErrorUploadHash || !app.NonRetryable() {
		t.Fatalf("a size mismatch is a final UploadHashFailed, got %v", err)
	}
	var none *Activities
	if _, err := none.HashUploadObject(context.Background(), twoFiles()[0]); !errors.As(err, &app) || app.Type() != ErrorConfiguration {
		t.Fatalf("no hasher is a configuration error, got %v", err)
	}
}

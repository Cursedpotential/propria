package studioproposal

// Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload). Matt's upload button, finished in Temporal: Matt
// 2026-11-23 09:00 "shouldn't all of that be handled [by] temporal?"; 10:24 skip "the detection process and the
// candidate process and just allow me to place it in the in the container and select what it is".
//
// The browser has already put every file of the batch into B2 under salem-data/uploads/<date>/<batch>/ (the Platform
// API's /api/studio/api/uploads routes, server/studio/uploads.py), and Matt chose the container, the package type and
// the package name when he created the batch. This workflow:
//
//  1. reads one page of the batch's complete files (container_studio_upload_files_step, references only);
//  2. takes each file's original-file initial hash: SHA-256, streamed back from its exact B2 version by the Go Activity
//     hash_upload_object (acquisition.HashObjectVersion), one Activity per file, a few at a time;
//  3. records that page's hashes (container_studio_upload_hashes_step: each file becomes one saved observation with
//     its b2:// locator, version, size and sha256);
//  4. continues as new for the next page, so a folder of any size keeps a short history; a file whose hash an earlier
//     attempt recorded is not read again;
//  5. refreshes Unity's casevault.index.files for the batch's landing prefix only (UnityIndexWorkflow, a child under one
//     fixed workflow ID, so the table keeps one writer), so the move and processing find the members in the catalog;
//  6. places the batch (container_studio_upload_place_step: Container Studio's own create/adopt
//     code creates the new container with its Name+ID home, or uses the chosen one, and adopts every file as one
//     package of Matt's type; no detector, no candidate);
//  7. records the outcome on the batch. A hash that cannot be taken fails the run visibly (the batch is marked failed
//     with the reason) and nothing is adopted. ZIPs are files like any other: never opened, never extracted.
//
// Moving the package into the container's home folder is the normal placement move, which Matt starts; this workflow
// never starts it. Progress and failures are Temporal state (the progress query and the run's result or error).

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"strings"
	"time"

	enumspb "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/objectstores"
)

const (
	// UploadWorkflowName is the registered type the Platform API starts, one run per sealed batch.
	UploadWorkflowName = "ContainerStudioUploadPlaceWorkflow"
	// UploadProgressQuery reads where the run is.
	UploadProgressQuery = "progress"
	// UploadHashActivity streams one uploaded object's exact version through SHA-256 (Activities.HashUploadObject).
	UploadHashActivity = "hash_upload_object"
	// UploadFilesActivity, UploadHashesActivity, UploadPlaceActivity and UploadFailedActivity run the four steps.
	UploadFilesActivity  = "read_container_studio_upload_files"
	UploadHashesActivity = "record_container_studio_upload_hashes"
	UploadPlaceActivity  = "place_container_studio_upload"
	UploadFailedActivity = "record_container_studio_upload_failed"
	// The four child steps (server/studio/upload_steps.py).
	UploadFilesStep  = "container_studio_upload_files_step"
	UploadHashesStep = "container_studio_upload_hashes_step"
	UploadPlaceStep  = "container_studio_upload_place_step"
	UploadFailedStep = "container_studio_upload_failed_step"
	// ErrorUploadHash is a hash that could not be taken or did not match its file (final for a mismatch).
	ErrorUploadHash = "UploadHashFailed"
	// ErrorUploadPlacement is a placement Container Studio refused; the run fails with its reason.
	ErrorUploadPlacement = "UploadPlacementFailed"
	// uploadFilesPerRun is the page size and the number of files one run hashes before it continues as new.
	uploadFilesPerRun = 100
	// uploadHashParallel is how many files are hashed at once.
	uploadHashParallel = 4
	// UnityIndexWorkflowName refreshes Unity's casevault.index.files for one batch's landing prefix (coordinator
	// 2026-11-23: Unity stays the one catalog). It always runs under UnityIndexWorkflowID, so Temporal allows one at a
	// time: the Delta table has exactly one writer (B2 refuses Delta's conditional PUT; two writers lose commits).
	UnityIndexWorkflowName = "UnityFilesIndexRefreshWorkflow"
	UnityIndexWorkflowID   = "unity-files-index-writer"
	// UploadIndexActivity runs UploadIndexStep (Activities.RefreshUnityForUpload).
	UploadIndexActivity = "refresh_unity_files_for_upload"
	UploadIndexStep     = "unity_files_refresh_upload_step"
	// unityIndexWaits is how many minutes an upload waits for another refresh to finish before it fails visibly.
	unityIndexWaits = 240
	// uploadPrefix is the only key prefix an uploaded object can occupy (Matt's landing).
	uploadPrefix = "uploads/"
)

var (
	uploadBatchPattern = regexp.MustCompile(`^upl_[0-9a-f]{32}$`)
	uploadFilePattern  = regexp.MustCompile(`^upf_[0-9a-f]{32}$`)
)

// UploadRequest starts the run for one sealed batch. After and Hashed are the continue-as-new cursor and count; a run
// started from outside carries only BatchID.
type UploadRequest struct {
	BatchID string `json:"batch_id"`
	After   string `json:"after,omitempty"`
	Hashed  int    `json:"hashed,omitempty"`
}

// UploadProgress is the queryable state of the run. Stage is "hashing", "indexing" (Unity's file index for the
// batch's prefix), "placing", "placed" or "failed".
type UploadProgress struct {
	BatchID     string `json:"batch_id"`
	Stage       string `json:"stage"`
	FilesHashed int    `json:"files_hashed"`
	ContainerID string `json:"container_id,omitempty"`
	PackageID   string `json:"package_id,omitempty"`
	LastError   string `json:"last_error,omitempty"`
}

// UploadFile is one complete file of a batch as the files step lists it (references only).
type UploadFile struct {
	FileID    string `json:"file_id"`
	Bucket    string `json:"bucket"`
	Key       string `json:"key"`
	VersionID string `json:"version_id"`
	Size      int64  `json:"size"`
}

// UploadHash is one file's original-file hash, as the hash Activity returns and the hashes step records it.
type UploadHash struct {
	FileID    string `json:"file_id"`
	SHA256    string `json:"sha256"`
	Size      int64  `json:"size"`
	VersionID string `json:"version_id"`
}

type uploadFilesPage struct {
	BatchID string       `json:"batch_id"`
	Files   []UploadFile `json:"files"`
	Next    *string      `json:"next"`
}

type uploadPlaceResult struct {
	Status int            `json:"status"`
	Body   map[string]any `json:"body"`
}

func (in UploadRequest) validate(continued bool) error {
	if !uploadBatchPattern.MatchString(in.BatchID) {
		return errors.New("batch_id must be an upload batch ID")
	}
	if in.Hashed < 0 || (in.After != "" && !uploadFilePattern.MatchString(in.After)) {
		return errors.New("after must be a file ID and hashed not negative")
	}
	if !continued && (in.After != "" || in.Hashed != 0) {
		return errors.New("a new run starts at the first file: send only batch_id")
	}
	return nil
}

// Validate checks a file reference before its object is read: the landing bucket and prefix, an exact version and a
// size. Pure.
func (f UploadFile) Validate() error {
	bucket := objectstores.UploadBucket()
	if !uploadFilePattern.MatchString(f.FileID) || f.Bucket != bucket || !strings.HasPrefix(f.Key, uploadPrefix) ||
		len(f.Key) > 1024 || f.VersionID == "" || f.VersionID == "null" || f.Size < 0 {
		return fmt.Errorf("an uploaded file is a file ID, %s, a key under uploads/, an exact version and a size", bucket)
	}
	// The same rule as the Platform API's key check: a '..', '.' or empty path segment, never '..' inside a name.
	for _, segment := range strings.Split(f.Key, "/") {
		if segment == ".." || segment == "." || segment == "" {
			return errors.New("an uploaded file's key has a '.', '..' or empty path segment")
		}
	}
	return nil
}

// UploadWorkflow hashes and places one sealed upload batch (see the package comment above for the stages).
//
// Inputs: UploadRequest (the batch ID; the cursor only on continue-as-new). Output: the final UploadProgress, with the
// container and package IDs once placed. Errors: a failed hash or a refused placement ends the run failed, with the
// reason, after the batch is marked failed; nothing is adopted when any hash is missing.
func UploadWorkflow(ctx workflow.Context, request UploadRequest) (UploadProgress, error) {
	progress := UploadProgress{BatchID: request.BatchID, Stage: "hashing", FilesHashed: request.Hashed}
	if err := workflow.SetQueryHandler(ctx, UploadProgressQuery, func() (UploadProgress, error) { return progress, nil }); err != nil {
		return progress, err
	}
	continued := workflow.GetInfo(ctx).ContinuedExecutionRunID != ""
	if err := request.validate(continued); err != nil {
		progress.Stage = "failed"
		return progress, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	stepCtx := workflow.WithActivityOptions(ctx, detectionActivityOptions(10*time.Minute))
	hashCtx := workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		ScheduleToStartTimeout: activityScheduleToStart,
		// A 10 TB object read at 100 MB/s takes about 28 hours; the heartbeat catches a stalled read in two minutes.
		StartToCloseTimeout: 48 * time.Hour, HeartbeatTimeout: 2 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 10 * time.Second, MaximumInterval: 2 * time.Minute,
			MaximumAttempts: 5, NonRetryableErrorTypes: []string{ErrorInvalid, ErrorConfiguration, ErrorUploadHash}},
	})
	fail := func(code, message string) (UploadProgress, error) {
		progress.Stage, progress.LastError = "failed", message
		reason := map[string]any{"batch_id": request.BatchID, "error": map[string]string{"code": code, "message": message}}
		if err := workflow.ExecuteActivity(stepCtx, UploadFailedActivity, reason).Get(ctx, nil); err != nil {
			message += " (the batch could not be marked failed: " + err.Error() + ")"
		}
		return progress, temporal.NewNonRetryableApplicationError(message, code, nil)
	}

	var page uploadFilesPage
	if err := workflow.ExecuteActivity(stepCtx, UploadFilesActivity,
		map[string]any{"batch_id": request.BatchID, "after": request.After, "limit": uploadFilesPerRun}).Get(ctx, &page); err != nil {
		return fail("upload_files_unreadable", "the batch's files could not be read: "+err.Error())
	}
	hashes := make([]UploadHash, len(page.Files))
	for start := 0; start < len(page.Files); start += uploadHashParallel {
		end := min(start+uploadHashParallel, len(page.Files))
		futures := make([]workflow.Future, 0, end-start)
		for _, file := range page.Files[start:end] {
			futures = append(futures, workflow.ExecuteActivity(hashCtx, UploadHashActivity, file))
		}
		for i, future := range futures {
			if err := future.Get(ctx, &hashes[start+i]); err != nil {
				file := page.Files[start+i]
				return fail(ErrorUploadHash, fmt.Sprintf("the hash of %s could not be taken: %v", file.Key, err))
			}
		}
	}
	if len(hashes) > 0 {
		if err := workflow.ExecuteActivity(stepCtx, UploadHashesActivity,
			map[string]any{"batch_id": request.BatchID, "hashes": hashes}).Get(ctx, nil); err != nil {
			return fail("upload_hashes_unrecorded", "the hashes could not be recorded: "+err.Error())
		}
	}
	progress.FilesHashed += len(hashes)
	if page.Next != nil {
		next := UploadRequest{BatchID: request.BatchID, After: *page.Next, Hashed: progress.FilesHashed}
		return progress, workflow.NewContinueAsNewError(ctx, UploadWorkflowName, next)
	}

	// Unity stays the one catalog: the batch's objects are indexed before they are placed, so the move into the
	// container home and package processing find every member in casevault.index.files.
	progress.Stage = "indexing"
	if err := indexUpload(ctx, request.BatchID); err != nil {
		return fail("unity_index_failed", "Unity's file index could not be refreshed for this batch: "+err.Error())
	}

	progress.Stage = "placing"
	placeCtx := workflow.WithActivityOptions(ctx, detectionActivityOptions(time.Hour))
	var placed uploadPlaceResult
	if err := workflow.ExecuteActivity(placeCtx, UploadPlaceActivity,
		map[string]string{"batch_id": request.BatchID}).Get(ctx, &placed); err != nil {
		return fail(ErrorUploadPlacement, "the batch could not be placed: "+err.Error())
	}
	if placed.Status != 200 {
		progress.Stage = "failed"
		detail, _ := json.Marshal(placed.Body["error"])
		progress.LastError = fmt.Sprintf("Container Studio refused the placement (%d): %s", placed.Status, detail)
		return progress, temporal.NewNonRetryableApplicationError(progress.LastError, ErrorUploadPlacement, nil)
	}
	progress.Stage = "placed"
	progress.ContainerID, _ = placed.Body["container_id"].(string)
	progress.PackageID, _ = placed.Body["package_id"].(string)
	return progress, nil
}

// indexUpload runs UnityIndexWorkflow for the batch as a child under the fixed UnityIndexWorkflowID. While another
// refresh holds that ID (another batch, or the ID's own run), it waits a minute and tries again, up to
// unityIndexWaits times, then returns the error. The child is abandoned, never cancelled, if this run closes: a refresh
// is never stopped half-way through its commit.
func indexUpload(ctx workflow.Context, batchID string) error {
	for wait := 0; ; wait++ {
		cctx := workflow.WithChildOptions(ctx, workflow.ChildWorkflowOptions{
			WorkflowID:               UnityIndexWorkflowID,
			WorkflowIDReusePolicy:    enumspb.WORKFLOW_ID_REUSE_POLICY_ALLOW_DUPLICATE,
			ParentClosePolicy:        enumspb.PARENT_CLOSE_POLICY_ABANDON,
			WorkflowExecutionTimeout: 6 * time.Hour,
		})
		err := workflow.ExecuteChildWorkflow(cctx, UnityIndexWorkflowName, UnityIndexRequest{BatchID: batchID}).Get(ctx, nil)
		var busy *temporal.ChildWorkflowExecutionAlreadyStartedError
		if errors.As(err, &busy) && wait < unityIndexWaits {
			if sleepErr := workflow.Sleep(ctx, time.Minute); sleepErr != nil {
				return sleepErr
			}
			continue
		}
		return err
	}
}

// UnityIndexRequest names the batch whose landing prefix is indexed.
type UnityIndexRequest struct {
	BatchID string `json:"batch_id"`
}

// UnityIndexWorkflow refreshes Unity's casevault.index.files for one upload batch's landing prefix
// (uploads/<date>/<batch_id>/), never the whole bucket.
//
// Inputs: UnityIndexRequest. Output: the refresh summary (prefix, version_read, version_written, listed, replaced, kept,
// written). Effects: one Activity, refresh_unity_files_for_upload, which runs unity_files_refresh_upload_step: the one
// writer of that Delta table (modules/Consignatio/casebible/tools/unity_files_refresh_b2.py) with the batch's prefix.
// Started only as UploadWorkflow's child under UnityIndexWorkflowID, so one refresh runs at a time; a hand run of the
// script on ovh-files is not under that ID, and the script's own version check refuses the write if one committed
// meanwhile (retried here).
func UnityIndexWorkflow(ctx workflow.Context, request UnityIndexRequest) (map[string]any, error) {
	if !uploadBatchPattern.MatchString(request.BatchID) {
		return nil, temporal.NewNonRetryableApplicationError("batch_id must be an upload batch ID", ErrorInvalid, nil)
	}
	actx := workflow.WithActivityOptions(ctx, detectionActivityOptions(2*time.Hour))
	var summary map[string]any
	err := workflow.ExecuteActivity(actx, UploadIndexActivity, map[string]string{"batch_id": request.BatchID}).Get(ctx, &summary)
	return summary, err
}

// RefreshUnityForUpload refreshes the index for one batch's landing prefix (Activity refresh_unity_files_for_upload).
// Inputs: {batch_id}. Output: the refresh summary.
func (a *Activities) RefreshUnityForUpload(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	return a.uploadStep(ctx, UploadIndexStep, raw, "batch_id")
}

// UploadObjectHasher hashes one exact object version (acquisition.HashObjectVersion over the b2 store's client).
type UploadObjectHasher func(ctx context.Context, bucket, key, versionID string, onProgress func(int64)) ([]byte, int64, error)

// UploadHasherFromEnv builds the hasher over the configured upload store (PROPRIA_UPLOAD_STORAGE_SCHEME /
// PROPRIA_PRIMARY_STORAGE_SCHEME in OBJECT_STORES_JSON, defaulting to b2), its credential file read on
// first use. Outputs: the hasher, or nil and the reason (no configured upload store).
func UploadHasherFromEnv() (UploadObjectHasher, string) {
	stores, err := objectstores.StoresFromEnv()
	if err != nil {
		return nil, err.Error()
	}
	scheme := objectstores.UploadScheme()
	if !stores.Has(scheme) && scheme != "b2" && stores.Has("b2") {
		scheme = "b2"
	}
	if !stores.Has(scheme) {
		return nil, fmt.Sprintf("OBJECT_STORES_JSON has no %s store", scheme)
	}
	client := acquisition.NewLazyObjectClient(scheme, stores[strings.ToLower(scheme)])
	return func(ctx context.Context, bucket, key, versionID string, onProgress func(int64)) ([]byte, int64, error) {
		return acquisition.HashObjectVersion(ctx, client, bucket, key, versionID, onProgress)
	}, ""
}

// HashUploadObject takes one uploaded file's original-file initial hash (Activity hash_upload_object).
// Inputs: UploadFile (validated: configured upload bucket, uploads/, exact version). Output: UploadHash. Effects: one
// GET of that version, streamed through SHA-256 and discarded, heartbeating the bytes read. Errors: ProposalInvalid for
// a bad reference, ProposalConfiguration when no upload store is configured, UploadHashFailed (final) when the store
// holds a different size than the batch recorded; a read failure is retried.
func (a *Activities) HashUploadObject(ctx context.Context, file UploadFile) (UploadHash, error) {
	if err := file.Validate(); err != nil {
		return UploadHash{}, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	if a == nil || a.Hasher == nil {
		reason := fmt.Sprintf("no %s object store is configured on this worker", objectstores.UploadScheme())
		if a != nil && a.HasherReason != "" {
			reason += ": " + a.HasherReason
		}
		return UploadHash{}, temporal.NewNonRetryableApplicationError(reason, ErrorConfiguration, nil)
	}
	var beat func(int64)
	if activity.IsActivity(ctx) {
		beat = func(read int64) { activity.RecordHeartbeat(ctx, read) }
	}
	digest, length, err := a.Hasher(ctx, file.Bucket, file.Key, file.VersionID, beat)
	if err != nil {
		return UploadHash{}, temporal.NewApplicationError(err.Error(), "UploadHashRead")
	}
	if length != file.Size {
		return UploadHash{}, temporal.NewNonRetryableApplicationError(
			fmt.Sprintf("B2 holds %d bytes for %s; the upload recorded %d", length, file.Key, file.Size), ErrorUploadHash, nil)
	}
	return UploadHash{FileID: file.FileID, SHA256: hex.EncodeToString(digest), Size: length, VersionID: file.VersionID}, nil
}

// uploadStepInput checks one step Activity's input: an object holding exactly keys, with an upload batch ID. Pure.
func uploadStepInput(raw json.RawMessage, keys ...string) (map[string]any, error) {
	var command map[string]any
	if err := json.Unmarshal(raw, &command); err != nil || command == nil || len(command) != len(keys) {
		return nil, fmt.Errorf("this upload Activity takes exactly %v", keys)
	}
	for _, key := range keys {
		if _, ok := command[key]; !ok {
			return nil, fmt.Errorf("this upload Activity takes exactly %v", keys)
		}
	}
	if id, _ := command["batch_id"].(string); !uploadBatchPattern.MatchString(id) {
		return nil, errors.New("batch_id must be an upload batch ID")
	}
	return command, nil
}

func (a *Activities) uploadStep(ctx context.Context, step string, raw json.RawMessage, keys ...string) (map[string]any, error) {
	command, err := uploadStepInput(raw, keys...)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.run(ctx, step, command)
}

// ReadUploadFiles reads one page of a sealed batch's complete files (Activity read_container_studio_upload_files).
// Inputs: {batch_id, after, limit}. Output: {batch_id, files, next}. Read-only.
func (a *Activities) ReadUploadFiles(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	return a.uploadStep(ctx, UploadFilesStep, raw, "batch_id", "after", "limit")
}

// RecordUploadHashes records a page of hashes as the files' observations (Activity record_container_studio_upload_hashes).
// Inputs: {batch_id, hashes}. Output: {recorded, already}.
func (a *Activities) RecordUploadHashes(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	return a.uploadStep(ctx, UploadHashesStep, raw, "batch_id", "hashes")
}

// PlaceUpload places the hashed batch as one package (Activity place_container_studio_upload).
// Inputs: {batch_id}. Output: {status, body}; a refused placement is an outcome, not an error.
func (a *Activities) PlaceUpload(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	return a.uploadStep(ctx, UploadPlaceStep, raw, "batch_id")
}

// RecordUploadFailed marks the batch failed with the run's reason (Activity record_container_studio_upload_failed).
// Inputs: {batch_id, error: {code, message}}. Output: {batch_id, state}.
func (a *Activities) RecordUploadFailed(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	return a.uploadStep(ctx, UploadFailedStep, raw, "batch_id", "error")
}

// registerUploadActivities registers the five upload Activities (called by RegisterActivities).
func registerUploadActivities(registrar Registrar, a *Activities) {
	registrar.RegisterActivityWithOptions(a.HashUploadObject, activity.RegisterOptions{Name: UploadHashActivity})
	registrar.RegisterActivityWithOptions(a.ReadUploadFiles, activity.RegisterOptions{Name: UploadFilesActivity})
	registrar.RegisterActivityWithOptions(a.RecordUploadHashes, activity.RegisterOptions{Name: UploadHashesActivity})
	registrar.RegisterActivityWithOptions(a.PlaceUpload, activity.RegisterOptions{Name: UploadPlaceActivity})
	registrar.RegisterActivityWithOptions(a.RecordUploadFailed, activity.RegisterOptions{Name: UploadFailedActivity})
	registrar.RegisterActivityWithOptions(a.RefreshUnityForUpload, activity.RegisterOptions{Name: UploadIndexActivity})
}

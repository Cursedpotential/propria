package profferworker

// Byline: Claude Code · Sonnet 5.5 · 2026-11-29 (Stele TASK-259, owner ruling 2026-11-16 09:32: one engine, Go wraps the
// Python processes; no Python worker). These are the Activities the Python Temporal worker (server.temporal.worker, task
// queue evidence-pipeline) served for Go workflows. Each now runs here as a capped child process
// (`python -m server.pystep <name>`, engine/steprunner) under the same Activity name, so the workflows that schedule
// them keep their Activity names and only lost the evidence-pipeline task queue.

import (
	"context"
	"encoding/json"
	"time"

	"github.com/Cursedpotential/probata/engine/contextgraphflow"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/Cursedpotential/probata/engine/steprunner"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

// The steps behind the two Go Activities that send their own Temporal identity (server/pystep.py STEPS). The Activity
// names are humancontext.ChunkActivity and contextgraphflow.PrepareActivityName, defined once where their workflows are.
const (
	chunkContextHumanSourceStep = "chunk_context_human_source_step"
	prepareContextGraphStep     = "ai_prepare_context_graph_step"
)

// The settings each step may see, by the names the Python code reads. The values come from the worker's own
// environment (deploy/proffer-worker.yaml); a name the worker does not set is simply not passed.
var (
	// platformDatabaseEnv is the platform PostgreSQL login: server/core/url.py reads the secret file named by
	// PLATFORM_DB_URL_FILE, a name only the steps get (other services keep their own database settings).
	platformDatabaseEnv = []steprunner.EnvBinding{{Child: "PLATFORM_DB_URL_FILE", Parent: "PLATFORM_DATABASE_URL_FILE"}}
	// modelEnv is the model and embedding endpoints and the key files of the steps that call a model or the embedder.
	modelEnv = []steprunner.EnvBinding{
		{Child: "LITELLM_BASE_URL"}, {Child: "LITELLM_API_KEY_FILE"},
		{Child: "ENTITY_MODEL_BASE_URL"}, {Child: "ENTITY_MODEL_ID"}, {Child: "ENTITY_MODEL_API_KEY_FILE"}, {Child: "ENTITY_MODEL_MAX_TOKENS"},
		{Child: "NVIDIA_API_KEY_FILE"}, {Child: "CONTEXT_CHUNKS_EMBED_API_KEY_FILE"},
	}
	aiContentEnv = []steprunner.EnvBinding{
		{Child: "AI_CONTENT_ROOT"}, {Child: "AI_CONTENT_SOURCE_ROOT"}, {Child: "AI_CONTENT_MODEL"},
		{Child: "AI_CONTENT_CLOUD_BASE_URL"}, {Child: "AI_CONTENT_CLOUD_MODEL"}, {Child: "AI_CONTENT_CLOUD_API_KEY_FILE"},
	}
	aiContextEnv = steprunner.WithStorage([]steprunner.EnvBinding{
		{Child: "AI_CONTEXT_ROOT"}, {Child: "AI_CONTEXT_SOURCE_ROOT"}, {Child: "AI_CONTEXT_MASTER_ROOT"},
		{Child: "AI_CONTEXT_MODEL_BASE_URL"}, {Child: "AI_CONTEXT_MODEL_ID"}, {Child: "AI_CONTEXT_MODEL_API_KEY_FILE"},
		{Child: "AI_CONTEXT_SEGMENT_BASE_URL"}, {Child: "AI_CONTEXT_SEGMENT_MODEL_ID"}, {Child: "AI_CONTEXT_SEGMENT_API_KEY_FILE"},
	})
	documentContextEnv = []steprunner.EnvBinding{{Child: "DOCUMENT_CONTEXT_ROOT"}, {Child: "UPLOAD_ORIGIN_URL"}}
	retainedEnv        = []steprunner.EnvBinding{
		{Child: "AI_CONTENT_ROOT"}, {Child: "AI_MASTER_ROOT"}, {Child: "NATIVE_REVIEW_MASTER_ROOT"}, {Child: "NATIVE_REVIEW_ORIGINAL_ROOT"},
	}
	contextGraphEnv = []steprunner.EnvBinding{
		{Child: "ANALYSIS_GRAPH_ROOT"}, {Child: "ANALYSIS_GRAPH_MATTER_ID"}, {Child: "ANALYSIS_GRAPH_CASE_ID"},
		{Child: "ANALYSIS_GRAPH_ACCESS_POLICY_ID"}, {Child: "ANALYSIS_GRAPH_CREATED_BY_SERVICE"},
	}
	humanContextEnv = []steprunner.EnvBinding{{Child: "HUMAN_CONTEXT_BUNDLE_ROOT"}}
	discoveryEnv    = []steprunner.EnvBinding{
		{Child: "ADAPTIVE_DISCOVERY_ROOT"}, {Child: "ADAPTIVE_DISCOVERY_MODEL_CONFIG_JSON"},
		{Child: "ADAPTIVE_DISCOVERY_MODEL_BACKEND"}, {Child: "ADAPTIVE_DISCOVERY_MODEL_PATH"}, {Child: "ADAPTIVE_DISCOVERY_MODEL_REVISION"},
	}
)

// joinEnv builds one step's bindings from groups, without sharing a backing array between steps.
func joinEnv(groups ...[]steprunner.EnvBinding) []steprunner.EnvBinding {
	var out []steprunner.EnvBinding
	for _, group := range groups {
		out = append(out, group...)
	}
	return out
}

// neuralThreads keeps the parallel children of the neural chunker from oversubscribing the CPUs (the same setting the
// package chunk plan uses, packageprocess.PythonSteps).
var neuralThreads = map[string]string{"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "TOKENIZERS_PARALLELISM": "false"}

// platformSteps is every Activity of the former Python platform worker, as a step this worker registers under the
// Activity's own name. Caps are MiB of RLIMIT_DATA (steprunner.ConfigFromEnv) and each can be changed with
// STEP_<NAME>_MEMORY_MB and _MAX_PARALLEL. NOT MEASURED: the caps below are carried from the nearest measured step (the
// package chunk plan, 1536 MiB with the neural chunker loaded in the child, packageprocess.PythonSteps) or guessed;
// none of these steps was run under a cap on real data when it moved. Parallelism is the old worker's thread count
// (TEMPORAL_ACTIVITY_THREADS=4) cut to what each step can usefully share.
func platformSteps() []steprunner.Step {
	claimEnv := []steprunner.EnvBinding{
		{Child: "PLATFORM_API_URL"}, {Child: "PACKAGE_ANALYSIS_SURREAL_URL"},
		{Child: "PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL"}, {Child: "PACKAGE_ANALYSIS_SURREAL_USER_FILE"},
		{Child: "PACKAGE_ANALYSIS_SURREAL_PASSWORD_FILE"},
	}
	return []steprunner.Step{
		// AI content (historical ai-content-v1 requests; prepare cuts Neural topic chunks).
		{Name: "ai_prepare_content_activity", MemoryMB: 1536, MaxParallel: 2, Fixed: neuralThreads,
			Env: joinEnv(platformDatabaseEnv, modelEnv, aiContentEnv)},
		{Name: "ai_extract_work_products_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, aiContentEnv)},
		{Name: "ai_extract_candidates_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, modelEnv, aiContentEnv)},
		{Name: "ai_embed_content_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, modelEnv, aiContentEnv)},
		// AI context (ai-context-v1): decode, Neural topic chunks, work products, optional candidates, embeddings.
		{Name: "ai_context_decode_activity", MemoryMB: 1536, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, aiContextEnv)},
		{Name: "ai_context_prepare_activity", MemoryMB: 1536, MaxParallel: 2, Fixed: neuralThreads,
			Env: joinEnv(platformDatabaseEnv, modelEnv, aiContextEnv)},
		{Name: "ai_context_extract_work_products_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, aiContextEnv)},
		{Name: "ai_context_extract_candidates_activity", MemoryMB: 1024, MaxParallel: 2,
			Env: joinEnv(platformDatabaseEnv, modelEnv, aiContextEnv)},
		{Name: "ai_context_embed_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, modelEnv, aiContextEnv)},
		// Document context.
		{Name: "document_context_retain_activity", MemoryMB: 1024, MaxParallel: 2,
			Env: joinEnv(platformDatabaseEnv, aiContextEnv, documentContextEnv)},
		{Name: "document_context_decode_activity", MemoryMB: 1024, MaxParallel: 2,
			Env: joinEnv(platformDatabaseEnv, aiContextEnv, documentContextEnv)},
		{Name: "document_context_scan_tag_activity", MemoryMB: 1024, MaxParallel: 2,
			Env: joinEnv(platformDatabaseEnv, modelEnv, aiContextEnv, documentContextEnv)},
		{Name: "document_context_split_activity", MemoryMB: 1024, MaxParallel: 2,
			Env: joinEnv(platformDatabaseEnv, aiContextEnv, documentContextEnv)},
		{Name: "document_context_chunk_activity", MemoryMB: 1536, MaxParallel: 2, Fixed: neuralThreads,
			Env: joinEnv(platformDatabaseEnv, aiContextEnv, documentContextEnv)},
		{Name: "document_context_embed_activity", MemoryMB: 1024, MaxParallel: 2,
			Env: joinEnv(platformDatabaseEnv, modelEnv, aiContextEnv, documentContextEnv)},
		// Portable AI (scan/tag, split, Chonkie sentence chunks).
		{Name: "portable_ai_scan_tag_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, modelEnv, aiContextEnv)},
		{Name: "portable_ai_split_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, aiContextEnv)},
		{Name: "portable_ai_chunk_activity", MemoryMB: 1536, MaxParallel: 2, Fixed: neuralThreads, Env: joinEnv(platformDatabaseEnv, aiContextEnv)},
		// Entity and event extraction (compare-only external extractors) and the timeline projection.
		{Name: "extract_entities_events_semantica_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv)},
		{Name: "extract_entities_events_langextract_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, modelEnv)},
		{Name: "extract_retained_semantica_activity", MemoryMB: 1024, MaxParallel: 2, Env: joinEnv(platformDatabaseEnv, retainedEnv)},
		{Name: initialMessageSentimentActivity, MemoryMB: 512, MaxParallel: 1, Env: joinEnv(claimEnv, modelEnv)},
		{Name: planMessageDiscourseActivity, MemoryMB: 512, MaxParallel: 1, Env: claimEnv},
		{Name: segmentMessageDiscourseActivity, MemoryMB: 512, MaxParallel: 1, Env: joinEnv(claimEnv, modelEnv)},
		{Name: classifyMessageDiscourseActivity, MemoryMB: 512, MaxParallel: 1, Env: joinEnv(claimEnv, modelEnv)},
		{Name: "read_chat_units", MemoryMB: 512, MaxParallel: 2, Env: claimEnv},
		{Name: "find_chat_omissions", MemoryMB: 1024, MaxParallel: 1, Fixed: neuralThreads, Env: claimEnv},
		{Name: "extract_approved_chat_claims", MemoryMB: 512, MaxParallel: 2, Env: claimEnv},
		{Name: "resolve_claim_review", MemoryMB: 512, MaxParallel: 2, Env: claimEnv},
		{Name: "verify_claim_source", MemoryMB: 512, MaxParallel: 2, Env: claimEnv},
		{Name: "save_claim_assessment", MemoryMB: 512, MaxParallel: 2, Env: claimEnv},
		{Name: "build_timeline_generation_activity", MemoryMB: 512, MaxParallel: 1, Env: joinEnv(platformDatabaseEnv)},
		// Optional adaptive discovery scoring (its Go workflow registers only with ADAPTIVE_DISCOVERY_ENABLED); one
		// local CPU model per call, as the old worker's single CPU slot.
		{Name: "score_discovery_batch_activity", MemoryMB: 2048, MaxParallel: 1, Env: joinEnv(discoveryEnv)},
	}
}

// platformInternalSteps are the two steps a Go Activity of this worker calls through the shared runner, so that the
// Activity can send its own Temporal identity (the child has no Temporal context): the human chunk receipt records
// the attempt, start time and activity ID, and the graph preparation receipt names the workflow and run.
func platformInternalSteps() []steprunner.Step {
	return []steprunner.Step{
		{Name: chunkContextHumanSourceStep, MemoryMB: 1536, MaxParallel: 2, Fixed: neuralThreads,
			Env: joinEnv(platformDatabaseEnv, humanContextEnv)},
		{Name: prepareContextGraphStep, MemoryMB: 1024, MaxParallel: 1, Env: joinEnv(platformDatabaseEnv, contextGraphEnv)},
	}
}

// identityActivities registers the two Go Activities that run an identity-bound step.
type identityActivities struct {
	runner *steprunner.Runner
	reason string
}

// run adds the Activity's real Temporal identity to the request object as `temporal` and runs the step.
// Inputs: the step and the Activity's JSON input (one object). Outputs: the step's JSON result or its classified
// error. Effects: those of steprunner.Runner.Run. The Python step refuses a request without the identity.
func (a identityActivities) run(ctx context.Context, step string, in json.RawMessage) (json.RawMessage, error) {
	if a.runner == nil {
		return nil, temporal.NewNonRetryableApplicationError("step "+step+" is not available on this worker: "+a.reason, steprunner.ErrTypeUnconfigured, nil)
	}
	var object map[string]json.RawMessage
	if err := json.Unmarshal(in, &object); err != nil || object == nil {
		return nil, temporal.NewNonRetryableApplicationError("step "+step+" takes one JSON object", steprunner.ErrTypeInvalid, nil)
	}
	info := activity.GetInfo(ctx)
	identity, err := json.Marshal(map[string]any{
		"workflow_id":     info.WorkflowExecution.ID,
		"workflow_run_id": info.WorkflowExecution.RunID,
		"activity_id":     info.ActivityID,
		"attempt":         info.Attempt,
		"started_time":    info.StartedTime.UTC().Format(time.RFC3339Nano),
	})
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError("step "+step+": identity encoding failed", steprunner.ErrTypeInvalid, err)
	}
	object["temporal"] = identity
	body, err := json.Marshal(object)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError("step "+step+": request encoding failed", steprunner.ErrTypeInvalid, err)
	}
	out, _, runErr := a.runner.Run(ctx, step, body, func(details any) { activity.RecordHeartbeat(ctx, details) })
	return out, runErr
}

// ChunkContextHumanSource is the Activity humancontext.ChunkActivity.
func (a identityActivities) ChunkContextHumanSource(ctx context.Context, in json.RawMessage) (json.RawMessage, error) {
	return a.run(ctx, chunkContextHumanSourceStep, in)
}

// PrepareContextGraph is the Activity contextgraphflow.PrepareActivityName.
func (a identityActivities) PrepareContextGraph(ctx context.Context, in json.RawMessage) (json.RawMessage, error) {
	return a.run(ctx, prepareContextGraphStep, in)
}

// registerIdentitySteps registers the two identity-bound Activities. Inputs: the registrar. Effects: registry only.
func registerIdentitySteps(registrar steprunner.Registrar) {
	runner, reason := stepRunner()
	a := identityActivities{runner: runner, reason: reason}
	registrar.RegisterActivityWithOptions(a.ChunkContextHumanSource, activity.RegisterOptions{Name: humancontext.ChunkActivity})
	registrar.RegisterActivityWithOptions(a.PrepareContextGraph, activity.RegisterOptions{Name: contextgraphflow.PrepareActivityName})
}

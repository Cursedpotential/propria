package packageprocess

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task pymove). Matt, 09:25-09:36: one engine per need; "Go is supposed to
// work in concert and wrap the Python processes to keep it memory safe"; parallel Python children, not one at a time.
//
// The Python steps of PackageProcessWorkflow and MemberExtractWorkflow run on the Go worker that runs the workflows,
// each call as a capped child process (engine/steprunner). They used to be scheduled on the retired Superindex worker's
// "superindex" and "evidence-pipeline" queues, which no longer exist.

import (
	"time"

	"github.com/Cursedpotential/probata/engine/steprunner"
)

// Timing of the short Python steps (resolve, register, enrich). A call may wait, heartbeating, for room in the worker's
// Python memory budget before its child starts, so it gets a longer ceiling than shortActivityBudget; the runner's
// heartbeat every 10 seconds lets a lost worker show within pythonStepHeartbeat instead.
const (
	pythonStepBudget    = 30 * time.Minute
	pythonStepHeartbeat = 2 * time.Minute
)

// The two Python steps that had no named constant (workflow.go called them by literal).
const (
	MaterializeArchiveActivityName     = "package_materialize_archive_activity"
	RecoverContextProductsActivityName = "package_recover_context_products_activity"
)

// Settings the Go worker holds for the DuckDB steps under its own names, so setting them does not also switch on the
// Go worker's dedicated structured ELT client, which reads PROPRIA_DUCKDB_ELT_URL / _TOKEN_FILE itself.
const (
	StepDuckDBURLEnv       = "PACKAGE_STEP_DUCKDB_ELT_URL"
	StepDuckDBTokenFileEnv = "PACKAGE_STEP_DUCKDB_ELT_TOKEN_FILE"
)

// platformStoreEnv is the login every step that opens SurrealDB gets: the propria/platform login
// (PROPRIA_PLATFORM_SURREAL_*). Intake's platform_connection() reads these first and always pins propria/platform; no
// step is given PROPRIA_WORKSPACE_* or SEARCH_SURREAL_*, so no step can fall back to another login.
var platformStoreEnv = []steprunner.EnvBinding{
	{Child: "PROPRIA_PLATFORM_SURREAL_URL"},
	{Child: "PROPRIA_PLATFORM_SURREAL_USER_FILE"},
	{Child: "PROPRIA_PLATFORM_SURREAL_PASSWORD_FILE"},
	{Child: "PROPRIA_PLATFORM_SURREAL_AUTH_LEVEL"},
}

// intakeEnv is what the Intake steps read besides the store: B2 credentials (OBJECT_STORES_JSON), the readable roots
// (SOURCE_ROOTS_JSON) and the Platform origin for Container Studio membership and context products, which Intake
// calls PROPRIA_PLACEMENT_PLATFORM_URL and the Go worker already holds as PLATFORM_API_URL.
var intakeEnv = append([]steprunner.EnvBinding{
	{Child: "OBJECT_STORES_JSON"},
	{Child: "SOURCE_ROOTS_JSON"},
	{Child: "PROPRIA_PLACEMENT_PLATFORM_URL", Parent: ReviewAPIURLEnv},
}, platformStoreEnv...)

// duckdbEnv adds the dedicated DuckDB extraction server for the two DuckDB steps.
var duckdbEnv = append([]steprunner.EnvBinding{
	{Child: "PROPRIA_DUCKDB_ELT_URL", Parent: StepDuckDBURLEnv},
	{Child: "PROPRIA_DUCKDB_ELT_TOKEN_FILE", Parent: StepDuckDBTokenFileEnv},
}, intakeEnv...)

// Settings the Brain steps read (task brainwire). PACKAGE_BRAIN_KEY_FILE is the package run's own Brain key
// (brain:read and brain:write; the hold keeps everything it sends pending), separate from the agent's read-only
// BRAIN_API_KEY_FILE. PACKAGE_BRAIN_INGEST_PER_MINUTE paces the posts under the Brain's throttle (default 10).
const (
	BrainBaseURLEnv        = "BRAIN_BASE_URL"
	PackageBrainKeyFileEnv = "PACKAGE_BRAIN_KEY_FILE"
	PackageBrainPaceEnv    = "PACKAGE_BRAIN_INGEST_PER_MINUTE"
)

// brainStepEnv is what S3c and S4 see: the Brain origin and key, the Platform API (generation rows), the chunk
// plan's input cap, and the store login (the pinned plan).
var brainStepEnv = append([]steprunner.EnvBinding{
	{Child: BrainBaseURLEnv}, {Child: PackageBrainKeyFileEnv}, {Child: PackageBrainPaceEnv},
	{Child: ReviewAPIURLEnv}, {Child: "PACKAGE_CHUNK_PLAN_MAX_CHARS"},
}, platformStoreEnv...)

// S5 reads the applied P3 decision and the pinned layout. Its destination login
// is separate from the older ANALYSIS_SURREAL_* platform-store login.
var analysisPublishEnv = append([]steprunner.EnvBinding{
	{Child: "PLATFORM_DATABASE_URL_FILE"},
	{Child: "PLATFORM_STORE"},
	{Child: ReviewAPIURLEnv},
	{Child: BrainBaseURLEnv},
	{Child: "BRAIN_REVIEW_KEY_FILE"},
	{Child: "PACKAGE_CHUNK_PLAN_MAX_CHARS"},
	{Child: "PACKAGE_ANALYSIS_SURREAL_URL"},
	{Child: "PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL"},
	{Child: "PACKAGE_ANALYSIS_SURREAL_USER_FILE"},
	{Child: "PACKAGE_ANALYSIS_SURREAL_PASSWORD_FILE"},
}, platformStoreEnv...)

// Schema setup once (Matt, 2026-11-16 11:15, "Stop." to the DDL every store step ran on each call; task steps,
// Claude Code · Opus 5.5 · 2026-11-16). Each step is a fresh child process, so Intake's once-per-process schema cache
// never held: every graph_session re-ran every DEFINE and REMOVE INDEX statement, and the chunk plan its DEFINE TABLE.
// Now SchemaSetupStepName (server/temporal/platform_schema.py) runs once per worker, at worker start
// (profferworker.prepareStepSetups) or before the first store step, applies each schema part only when its version is
// not yet recorded in the store's ledger (schema_migrations:[part, digest]; renamed from platform_schema_setup in task
// surrealfix, Claude Code · Opus 5.5 · 2026-11-16), refreshes schema_catalog, and every store step gets its marker as
// SchemaReadyEnv and runs no DDL (steprunner.Step.Setup).
const (
	SchemaSetupStepName = "platform_schema_setup_activity"
	SchemaReadyEnv      = "PROPRIA_SCHEMA_READY"
)

// SchemaSetupStep is the platform store's schema setup as a step: it needs only the store login.
var SchemaSetupStep = steprunner.Step{Name: SchemaSetupStepName, MemoryMB: 512, MaxParallel: 1, Env: platformStoreEnv, ReadyEnv: SchemaReadyEnv}

// PythonSteps is every Python step these workflows call, with its default cap and parallel limit. Caps are MiB of
// RLIMIT_DATA (heap and private writable memory; steprunner.ConfigFromEnv) and each can be changed with
// STEP_<NAME>_MEMORY_MB and _MAX_PARALLEL. Measured on the devbox, 2026-11-16 (task pymove): the chunk plan on
// the real chatgpt generation (153 turns, 4 conversations, 63 chunks) peaked at 916 MiB data / 842 MiB RSS, so its cap
// is 1536; every Intake step imports in under 90 MiB RSS but was not run on real data (that writes the live store), so
// those caps are generous guesses: they stream in 16 MiB batches and spool to disk. Every step that opens the platform
// store names SchemaSetupStepName as its Setup; context-products recovery only calls the Platform API.
var PythonSteps = []steprunner.Step{
	SchemaSetupStep,
	{Name: ResolveMembersActivityName, MemoryMB: 1024, MaxParallel: 4, Env: intakeEnv, Setup: SchemaSetupStepName},
	{Name: RegisterMemberSourceActivityName, MemoryMB: 1024, MaxParallel: 4, Env: intakeEnv, Setup: SchemaSetupStepName},
	{Name: EnrichUnitMetadataActivityName, MemoryMB: 1024, MaxParallel: 4, Env: intakeEnv, Setup: SchemaSetupStepName},
	{Name: SBVVerifyActivityName, MemoryMB: 1024, MaxParallel: 2, Env: intakeEnv, Setup: SchemaSetupStepName},
	{Name: MaterializeArchiveActivityName, MemoryMB: 1024, MaxParallel: 2, Env: intakeEnv, Setup: SchemaSetupStepName},
	{Name: RecoverContextProductsActivityName, MemoryMB: 512, MaxParallel: 2, Env: intakeEnv},
	// The DuckDB server has two extraction slots; a third call would only wait there.
	{Name: DuckDBExtractActivity, MemoryMB: 1536, MaxParallel: 2, Env: duckdbEnv, Setup: SchemaSetupStepName},
	{Name: DuckDBVerifyActivity, MemoryMB: 1024, MaxParallel: 2, Env: duckdbEnv, Setup: SchemaSetupStepName},
	// The chunk plan loads the neural chunker in each child; two threads per child keep parallel children from
	// oversubscribing the CPUs.
	{Name: ChunkPlanActivityName, MemoryMB: 1536, MaxParallel: 2, Setup: SchemaSetupStepName,
		Env:   append([]steprunner.EnvBinding{{Child: ReviewAPIURLEnv}, {Child: "PACKAGE_CHUNK_PLAN_MAX_CHARS"}}, platformStoreEnv...),
		Fixed: map[string]string{"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "TOKENIZERS_PARALLELISM": "false"}},
	// S3c and S4 (task brainwire, Claude Code · Opus 5.5 · 2026-11-22): the approved AI-chat plan posted to the Brain
	// held, then the held batch named for P3 (server/temporal/package_brain_activities.py). They read the pinned plan
	// (store login), the generation rows (Platform API) and call the Brain with the package run's own key. Caps not
	// measured: S3c holds one generation's slim rows (at most PACKAGE_CHUNK_PLAN_MAX_CHARS of text) and no model; S4
	// reads the plan only. One S3c per worker at a time: the Brain throttles ingest per key, so parallel files would
	// only wait on each other's 429s.
	{Name: BrainDocumentsActivityName, MemoryMB: 1024, MaxParallel: 1, Setup: SchemaSetupStepName, Env: brainStepEnv},
	{Name: HeldCandidatesActivityName, MemoryMB: 512, MaxParallel: 2, Setup: SchemaSetupStepName, Env: brainStepEnv},
	{Name: CommitCandidatesActivityName, MemoryMB: 1024, MaxParallel: 1, Env: analysisPublishEnv},
	{Name: DeviceRecordActivityName, MemoryMB: 512, MaxParallel: 2, Env: analysisPublishEnv},
	{Name: StoreMessageSelectionActivityName, MemoryMB: 512, MaxParallel: 2, Env: analysisPublishEnv},
	{Name: SelectedMessagesActivityName, MemoryMB: 1024, MaxParallel: 1, Env: analysisPublishEnv},
	// The run clear (clear.go; task runclear, 2026-11-21): SELECTs and one DELETE transaction in the platform store,
	// one PostgreSQL DELETE of the receipt. Its Setup makes sure the tables it deletes from are defined (a DELETE on an
	// undefined table fails the transaction). Cap not measured (no rows are loaded: counts and IDs only), the short
	// Intake steps' 1024.
	{Name: RunClearStepName, MemoryMB: 1024, MaxParallel: 1, Setup: SchemaSetupStepName,
		Env: append([]steprunner.EnvBinding{{Child: "PLATFORM_DATABASE_URL_FILE"}}, platformStoreEnv...)},
}

// PythonStepNames lists the step names in table order (registration and tests read it).
func PythonStepNames() []string {
	names := make([]string, len(PythonSteps))
	for i, s := range PythonSteps {
		names[i] = s.Name
	}
	return names
}

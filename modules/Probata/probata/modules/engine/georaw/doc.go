// Package georaw owns only Go/Temporal sequencing for the original-file raw stage.
//
// The Platform API allocates a numeric receipt and a source-bound authorized command.
// It starts GeoRawFlattenWorkflow on the existing configured Go task queue with ID
// geo-raw-<ingest_id>. Original adapters may resolve Unity, an existing package,
// landing/upload or another authorized source to the same pinned file contract.
// No catalog/adoption/container operation is a prerequisite invented by this package.
//
// Independent Python Activities poll the trusted server-configured ActivityTaskQueue,
// defaulting to evidence-pipeline. Browsers cannot override it. Resolve, hash,
// inspect, parse, persist and verify remain separate operations. Parser output
// is a pinned B2 artifact, not an array in Temporal history. Raw rows and cursors live
// in SurrealDB/B2 under the service contract, with no source staging on server disk.
//
// Persist stores rows and a pending next cursor. Verify compares original ranges
// with stored rows, then atomically advances the verified cursor and clears pending
// work. Resume verifies a saved pending batch before parsing. Continue-as-new occurs
// only between verified batches and reconstructs state through Resolve.
//
// Inspect is a terminal first mode. Starting ingest after inspection requires a new
// explicit server-authorized command for the same receipt/workflow ID. The API must
// permit that new run deliberately; USE_EXISTING must not silently join a changed
// request to a running inspection. There is no automatic derived successor.
//
// Raw rows preserve literal segment/point/top-metadata entries, source JSON pointers,
// byte ranges, exact metadata text and lossless flat cell lexemes. This package
// derives no times, geometry, place groups, graph edges, corrections or jitter flags.
//
// Root owns API and worker registration and all VPS execution/live verification.
// These source definitions do not establish deployed registration or workflow health.
package georaw

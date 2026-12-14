package georaw

import "github.com/Cursedpotential/probata/engine/stagegraph"

// InspectStages inventories the independent original-inspection branch.
// Inputs: allocated numeric receipt and authorized inspect command.
// Outputs: hash and structural-inspection receipt references. Effects: descriptors only.
// Keep separate from the historical Proffer graph and its custody/normalization order.
var InspectStages = []stagegraph.Descriptor{
	{ID: ResolveSourceActivity, Responsibility: stagegraph.RespRegisterIdentity, Result: "pinned original receipt and fenced lease"},
	{ID: HashOriginalActivity, Responsibility: stagegraph.RespComputeHash, Result: "complete logical original digest receipt", DependsOn: []stagegraph.StageID{ResolveSourceActivity}},
	{ID: InspectSourceActivity, Responsibility: stagegraph.RespCaptureMetadata, Result: "bounded structural-inspection artifact reference", DependsOn: []stagegraph.StageID{HashOriginalActivity}},
	{ID: CompleteReceiptActivity, Responsibility: stagegraph.RespPublish, Result: "inspected receipt; zero raw-row writes", DependsOn: []stagegraph.StageID{InspectSourceActivity}},
}

// IngestStages inventories one bounded raw batch and terminal Stage 1 receipt.
// Inputs: an explicitly authorized ingest command referencing the inspected original.
// Outputs: immutable parser artifact, pending write, independent verified cursor and raw receipt.
// Effects: descriptors only; previous durable batch references serve resume dependencies.
var IngestStages = []stagegraph.Descriptor{
	{ID: ResolveSourceActivity, Responsibility: stagegraph.RespRegisterIdentity, Result: "pinned original, fenced lease and pending batch"},
	{ID: HashOriginalActivity, Responsibility: stagegraph.RespComputeHash, Result: "same complete original digest receipt", DependsOn: []stagegraph.StageID{ResolveSourceActivity}},
	{ID: ParseBatchActivity, Responsibility: stagegraph.RespParse, Result: "immutable bounded B2 raw-page artifact reference", DependsOn: []stagegraph.StageID{HashOriginalActivity}},
	{ID: PersistBatchActivity, Responsibility: stagegraph.RespPersist, Result: "pending raw rows and uncommitted next cursor", DependsOn: []stagegraph.StageID{ParseBatchActivity}},
	{ID: VerifyBatchActivity, Responsibility: stagegraph.RespVerify, Result: "independent original readback and committed cursor", DependsOn: []stagegraph.StageID{PersistBatchActivity}},
	{ID: CompleteReceiptActivity, Responsibility: stagegraph.RespPublish, Result: "verified raw receipt; no derived successor", DependsOn: []stagegraph.StageID{VerifyBatchActivity}},
}

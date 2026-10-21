package stagegraph

// DocumentContextStages describes the independent context-only branch of ProfferWorkflow.
// Inputs: a registered source reference. Outputs: retained, decoded, chunked, embedded and verified references.
// Effects: descriptors only; do not append to the legacy custody/normalization graph or change its replay order.
var DocumentContextStages = []Descriptor{
	{ID: "document_context_retain_activity", Responsibility: RespRetain, Result: "durable body and retention receipt"},
	{ID: "document_context_decode_activity", Responsibility: RespParse, Result: "complete UTF-8 document reference", DependsOn: []StageID{"document_context_retain_activity"}},
	{ID: "document_context_chunk_activity", Responsibility: RespChunk, Result: "Chonkie source-offset chunk bundle", DependsOn: []StageID{"document_context_decode_activity"}},
	{ID: "document_context_embed_activity", Responsibility: RespDerive, Result: "complete named-model embedding bundle", DependsOn: []StageID{"document_context_chunk_activity"}},
	{ID: "document_context_publish_activity", Responsibility: RespPublish, Result: "document collection publication receipt", DependsOn: []StageID{"document_context_embed_activity"}},
	{ID: "document_context_verify_activity", Responsibility: RespVerify, Result: "independent document/vector readback receipt", DependsOn: []StageID{"document_context_publish_activity"}},
}

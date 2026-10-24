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

// DocumentContextV2Stages separates document scan, split and Chonkie operations for fresh histories.
// Inputs: retained generation and recipe pins. Outputs: eight bounded stage references.
// Effects: descriptors only; legacy six-stage histories retain DocumentContextStages unchanged.
var DocumentContextV2Stages = []Descriptor{
	{ID: "document_context_retain_activity", Responsibility: RespRetain, Result: "durable body and immutable generation recipe"},
	{ID: "document_context_decode_activity", Responsibility: RespParse, Result: "complete UTF-8 document reference", DependsOn: []StageID{"document_context_retain_activity"}},
	{ID: "document_context_scan_tag_activity", Responsibility: RespDerive, Result: "document scan and tag receipt", DependsOn: []StageID{"document_context_decode_activity"}},
	{ID: "document_context_split_activity", Responsibility: RespDerive, Result: "document source-span partition receipt", DependsOn: []StageID{"document_context_decode_activity", "document_context_scan_tag_activity"}},
	{ID: "document_context_chunk_activity", Responsibility: RespChunk, Result: "Chonkie source-offset chunk bundle", DependsOn: []StageID{"document_context_decode_activity", "document_context_scan_tag_activity", "document_context_split_activity"}},
	{ID: "document_context_embed_activity", Responsibility: RespDerive, Result: "complete named-model embedding bundle", DependsOn: []StageID{"document_context_chunk_activity"}},
	{ID: "document_context_publish_activity", Responsibility: RespPublish, Result: "pinned document collection publication receipt", DependsOn: []StageID{"document_context_embed_activity"}},
	{ID: "document_context_verify_activity", Responsibility: RespVerify, Result: "independent document/vector readback receipt", DependsOn: []StageID{"document_context_publish_activity"}},
}

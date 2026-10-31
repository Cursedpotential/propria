package humancontext

import "encoding/json"

// NativeChunk carries one bounded externally planned conversation slice with original locators.
// Inputs: Python Neural plan JSONL. Outputs: native references only; never legacy normalized IDs.
type NativeChunk struct {
	ThreadID        string              `json:"thread_id"`
	ChunkIndex      int64               `json:"chunk_index"`
	WindowIndex     int64               `json:"window_index"`
	Text            string              `json:"text"`
	MessageRefs     []string            `json:"message_refs"`
	Members         []NativeChunkMember `json:"members"`
	Chunker         string              `json:"chunker"`
	ChunkerVersion  string              `json:"chunker_version"`
	BoundaryVersion string              `json:"boundary_version"`
	Overlap         int64               `json:"overlap"`
}

// NativeChunkMember retains the decoded body segment and original XML record coordinate.
// Inputs: bounded chunk plan. Outputs: exact viewer locations, not invented message identities.
type NativeChunkMember struct {
	Ordinal   int64 `json:"ordinal"`
	Segment   int64 `json:"segment"`
	BodyStart int64 `json:"body_start"`
	BodyEnd   int64 `json:"body_end"`
	Locator   struct {
		SourceRef        string `json:"source_ref"`
		SourceVersionRef string `json:"source_version_ref"`
		Ordinal          int64  `json:"record_ordinal"`
		Start            int64  `json:"start"`
		End              int64  `json:"end"`
	} `json:"locator"`
	At           *string  `json:"at"`
	Participants []string `json:"participants"`
}

// EncodeNativeChunk is the bounded fixture/adapter serialization contract used outside Temporal payloads.
// Input: one chunk. Output: JSON bytes. Effects: none.
func EncodeNativeChunk(chunk NativeChunk) ([]byte, error) { return json.Marshal(chunk) }

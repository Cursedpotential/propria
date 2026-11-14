package superindex

// DuckDBContextRequest selects the existing extraction format and exact original refs.
// Inputs: trusted actor/source selection and explicit generation. Output: Activity refs;
// effects: none. Choose dedicated DuckDB ELT, preserving the existing parser templates.
type DuckDBContextRequest struct {
	SynapseRequest
	Format          string           `json:"format"`
	PreparedArchive *PreparedArchive `json:"prepared_archive,omitempty"`
}

// B2ReadRef pins a processed representation without changing its original source identity.
// Inputs: completed provider write/readback. Output: exact locator, version and size.
// Effects: none; only references, never source bodies, belong in Temporal history.
type B2ReadRef struct {
	SourceRef         string `json:"source_ref"`
	Bucket            string `json:"bucket"`
	Key               string `json:"key"`
	ProviderVersionID string `json:"provider_version_id"`
	ByteLength        int64  `json:"byte_length"`
	SHA256            string `json:"sha256"`
	ContentType       string `json:"content_type,omitempty"`
}

// PreparedArchive identifies selected-package extraction retained in its B2 container.
// Inputs: the archive materialization Activity. Output: native input and manifest refs.
// Effects: none; ZIP membership remains one adopted package, independent of these outputs.
type PreparedArchive struct {
	Contract      string    `json:"contract"`
	ManifestRef   B2ReadRef `json:"manifest_ref"`
	InputRef      B2ReadRef `json:"input_ref"`
	ArchiveMember string    `json:"archive_member"`
	FileCount     int       `json:"file_count"`
	DiskStaging   bool      `json:"disk_staging"`
}

// DuckDBContextReceipt identifies native rows independently reopened from hosted SurrealDB.
// Inputs: actual database readback. Output: bounded generation/count/digest reference.
// Effects: none; never interpret it as evidence promotion or full parser migration.
type DuckDBContextReceipt struct {
	Status        string `json:"status"`
	GenerationKey string `json:"generation_key"`
	RecordCount   int    `json:"record_count"`
	SHA256        string `json:"sha256"`
	DuckDBVersion string `json:"duckdb_version"`
	// Message explains a "mismatch" status: the verify Activity returns it instead of raising.
	Message string `json:"message,omitempty"`
}

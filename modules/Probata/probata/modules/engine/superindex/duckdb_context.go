package superindex

// DuckDBContextRequest selects the existing extraction format and exact original refs.
// Inputs: trusted actor/source selection and explicit generation. Output: Activity refs;
// effects: none. Choose dedicated DuckDB ELT, preserving the existing parser templates.
type DuckDBContextRequest struct {
	SynapseRequest
	Format string `json:"format"`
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

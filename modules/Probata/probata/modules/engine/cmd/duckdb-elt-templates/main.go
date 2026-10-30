// Command duckdb-elt-templates exports the retained extraction SQL for standalone DuckDB.
// Inputs: checked-in Go templates. Outputs: JSON on stdout. Effects: no database, source,
// schema or parser mutation; choose when building the dedicated extraction server.
package main

import (
	"encoding/json"
	"github.com/Cursedpotential/probata/engine/postgres"
	"os"
)

func main() {
	templates, err := postgres.DedicatedELTTemplates()
	if err != nil {
		panic(err)
	}
	if err = json.NewEncoder(os.Stdout).Encode(templates); err != nil {
		panic(err)
	}
}

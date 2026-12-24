package internal

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"path/filepath"
	"strings"
	"testing"
)

func TestCallerIDPrefixSQLiteCachePreservesRawAddressesAndHashes(t *testing.T) {
	addresses := []string{"*678105550101", "*6718105550101", "+18105550101"}
	var records []string
	for _, address := range addresses {
		records = append(records, fmt.Sprintf(`<sms protocol="0" address="%s" date="1500000000000" type="2" body="fixture" read="1" status="0" />`, address))
	}
	backup := `<?xml version="1.0" encoding="UTF-8"?><smses count="3">` + strings.Join(records, "\n") + `</smses>`
	cache := filepath.Join(t.TempDir(), "fixture.sqlite")
	summary, err := BuildSMSCache(strings.NewReader(backup), cache, SMSCacheOptions{Filename: "fixture.xml", Source: "synthetic"})
	if err != nil {
		t.Fatal(err)
	}
	if summary.Records != 3 || summary.Threads != 1 {
		t.Fatalf("unexpected grouping: %+v", summary)
	}
	keys, err := SMSCacheThreadKeys(cache)
	if err != nil {
		t.Fatal(err)
	}
	if len(keys) != 1 || keys[0] != "+18105550101" {
		t.Fatalf("thread keys = %v", keys)
	}

	db, err := sql.Open("sqlite3", cache)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	rows, err := db.Query(`SELECT thread_key, row_data FROM cache_row WHERE kind='import_records' ORDER BY ordinal`)
	if err != nil {
		t.Fatal(err)
	}
	defer rows.Close()
	i := 0
	for rows.Next() {
		var key string
		var encoded []byte
		if err := rows.Scan(&key, &encoded); err != nil {
			t.Fatal(err)
		}
		if i >= len(records) || key != "+18105550101" {
			t.Fatalf("unexpected raw record %d, key %q", i, key)
		}
		var record map[string]interface{}
		if err := json.Unmarshal(encoded, &record); err != nil {
			t.Fatal(err)
		}
		projected := map[string]interface{}{}
		if _, err := fillRawRow(projected, record); err != nil {
			t.Fatal(err)
		}
		if projected["address"] != addresses[i] {
			t.Fatalf("raw address was changed: %v", projected["address"])
		}
		if record["record_hash"] != HashRecordH2([]byte(records[i])) {
			t.Fatalf("raw H2 changed for source row %d: %v", i, record["record_hash"])
		}
		i++
	}
	if err := rows.Err(); err != nil {
		t.Fatal(err)
	}
	if i != len(addresses) {
		t.Fatalf("read %d raw records, want %d", i, len(addresses))
	}
	if err := rows.Close(); err != nil {
		t.Fatal(err)
	}
	// Only the synthetic derived cache is edited to simulate its prior format.
	if _, err := db.Exec("UPDATE cache_meta SET value='3' WHERE key='build'"); err != nil {
		t.Fatal(err)
	}
	if source, err := SMSCacheSource(cache); err != nil || source != "" {
		t.Fatalf("old cache build should be stale, got %q (%v)", source, err)
	}
}

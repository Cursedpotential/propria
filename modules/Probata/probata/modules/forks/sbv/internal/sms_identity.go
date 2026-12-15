package internal

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"strings"
)

func rawMessageID(element, thread, date string, row map[string]interface{}) string {
	box, _ := row["type"].(string)
	extra := ""
	if element == "mms" {
		box, _ = row["msg_box"].(string)
	} else {
		extra, _ = row["body"].(string)
	}
	sum := sha256.Sum256([]byte(strings.Join([]string{element, thread, date, box, extra}, "\x00")))
	return hex.EncodeToString(sum[:])
}

// WalkSMSIdentities emits the same raw identity used in publication, plus the
// source element hash. A single MMS identity can contain several elements.
func WalkSMSIdentities(path string, visit func(key, id, element, date, hash string)) error {
	db, _, err := openSMSCache(path)
	if err != nil {
		return err
	}
	defer db.Close()
	rows, err := db.Query("SELECT thread_key, kind, row_data FROM cache_row WHERE kind IN ('messages','import_records') ORDER BY ordinal")
	if err != nil {
		return err
	}
	defer rows.Close()
	var element, key, hash string
	for rows.Next() {
		var thread, kind string
		var data []byte
		if err := rows.Scan(&thread, &kind, &data); err != nil {
			return err
		}
		if kind == "messages" {
			if hash != "" {
				return fmt.Errorf("missing previous SMS source record")
			}
			var m struct {
				Type int    `json:"record_type"`
				Hash string `json:"content_hash"`
			}
			if err := json.Unmarshal(data, &m); err != nil {
				return err
			}
			key, hash = thread, m.Hash
			element = "sms"
			if m.Type == 2 {
				element = "mms"
			}
			continue
		}
		var rec map[string]interface{}
		if err := json.Unmarshal(data, &rec); err != nil {
			return err
		}
		row := map[string]interface{}{}
		if _, err := fillRawRow(row, rec); err != nil {
			return err
		}
		date, _ := row["date"].(string)
		if key != thread || hash == "" || rec["record_hash"] != hash || date == "" {
			return fmt.Errorf("inconsistent SMS cache record")
		}
		visit(key, rawMessageID(element, thread, date, row), element, date, hash)
		hash = ""
	}
	if err := rows.Err(); err != nil {
		return err
	}
	if hash != "" {
		return fmt.Errorf("missing final SMS source record")
	}
	return nil
}

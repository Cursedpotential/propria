package chatshistory

import (
	"context"
	"errors"

	surrealdb "github.com/surrealdb/surrealdb.go/v2"
)

const rawMessagePassageTable = "raw_message_passage"
const rawMessageRecipe = "raw-thread-24-rune-2400-overlap-240-v1"

func isRawMessageTable(table string) bool {
	switch table {
	case "sms_raw", "katrina_sms_raw", "imessage_raw", "google_voice_raw", "textnow_raw", "facebook_raw":
		return true
	default:
		return false
	}
}

func (r MessageIndexRequest) anchorTable() string {
	if r.SourceTable != "" {
		return r.SourceTable
	}
	return "message"
}
func (r MessageIndexRequest) passageTable() string {
	if r.SourceTable != "" {
		return rawMessagePassageTable
	}
	return messagePassageTable
}
func (r MessageIndexRequest) recipe() string {
	if r.SourceTable != "" {
		return rawMessageRecipe
	}
	return messageRecipe
}

// A fixed allowlist is compile-time schema metadata, not an endpoint registry.
// The exact source rows remain unchanged. No raw binary parts are sent to the
// embedding provider; MMS visible text follows fn::raw_to_message's recipe.
type rawMessageProjection struct {
	date, direction, body, version, status, pin, eligible string
}

func rawProjection(table string) (rawMessageProjection, error) {
	if !isRawMessageTable(table) {
		return rawMessageProjection{}, errors.New("unknown raw message source")
	}
	p := rawMessageProjection{
		date:      "time::from_millis(<int>date_sort)",
		direction: "IF direction INSIDE ['sent','outbound'] THEN 'sent' ELSE IF direction INSIDE ['received','inbound'] THEN 'received' ELSE 'unknown' END",
		body:      "body ?? ''",
		version:   "source_b2_version_id ?? b2_version_id ?? type::record('run',run).source_b2_version_id ?? ''",
		status:    "time_status ?? 'unknown'",
		eligible:  "date_sort != NONE",
	}
	switch table {
	case "sms_raw", "katrina_sms_raw":
		code := "(IF element='mms' THEN msg_box ELSE type END)"
		p.date = "time::from_millis(<int>date)"
		p.direction = "IF " + code + "='1' THEN 'received' ELSE IF " + code + " INSIDE ['2','3','4','5','6'] THEN 'sent' ELSE 'unknown' END"
		p.body = "IF element='mms' THEN string::trim(array::join(array::sort((parts ?? []).filter(|$p:any| string::starts_with(string::lowercase(string::trim($p.ct ?? '')), 'text/plain') AND $p.text != NONE AND $p.text != '' AND string::lowercase(string::trim($p.text)) != 'null').map(|$p:any| [<int>$p.seq,$p.text])).map(|$p:any| $p[1]),' ')) ELSE body ?? '' END"
		p.status = "'source_epoch'"
		p.eligible = "date != NONE AND date NOTINSIDE ['', '0', 'null']"
	case "facebook_raw":
		p.date = "time::from_millis(<int>(date_ms ?? date_sort ?? date))"
		p.direction = "IF <string>type='1' THEN 'received' ELSE IF <string>type='2' THEN 'sent' ELSE 'unknown' END"
		p.status = "'source_epoch'"
		p.eligible = "record_status='parsed' AND record_kind='message' AND (date_ms ?? date_sort ?? date) != NONE"
	}
	p.pin = "crypto::sha256(encoding::json::encode([id, thread_key, (" + p.date + "), (" + p.direction + "), (" + p.body + "), (" + p.version + "), (" + p.status + "), source_b2_address, source_ref, source_sha256, record_hash, record_sha256, record_hashes, source_position, source_pos, archive_member, occurrence, version_id,generation_key,context_ordinal,byte_start,byte_end,source.pos, source.record_hash, date_local,source_zone,sender_name,address,ordinal]))"
	return p, nil
}

func (s *Store) readRawMessagePage(ctx context.Context, req MessageIndexRequest) ([]messagePassage, MessageIndexReceipt, error) {
	p, err := rawProjection(req.SourceTable)
	if err != nil {
		return nil, MessageIndexReceipt{}, err
	}
	vars := map[string]any{"thread": req.Thread, "before": req.BeforeDate, "limit": messagePageSize}
	projection := "id, (" + p.date + ") AS date_cmp, <string>id AS mid, <string>id AS raw_id, <string>(" + p.date + ") AS date_text, (" + p.direction + ") AS direction, (" + p.body + ") AS text, <string>(" + p.version + ") AS source_version, <string>(" + p.status + ") AS time_status, " + p.pin + " AS pin"
	query := "SELECT " + projection + " FROM " + req.SourceTable + " WHERE thread_key=$thread AND " + p.eligible + " AND (" + p.date + ")<=<datetime>$before"
	if req.AfterID != "" {
		query += " AND ((" + p.date + ")><datetime>$after_date OR ((" + p.date + ")=<datetime>$after_date AND id>type::record($after_id)))"
		vars["after_date"] = req.AfterDate
		vars["after_id"] = req.AfterID
	}
	if req.PartitionStart != "" {
		query += " AND (" + p.date + ")>=<datetime>$partition AND (" + p.date + ")< <datetime>$before"
		vars["partition"] = req.PartitionStart
	}
	query += " ORDER BY date_cmp ASC, id ASC LIMIT $limit"
	result, err := surrealdb.Query[[]messageRow](ctx, s.db, query, vars)
	if err != nil || result == nil || len(*result) != 1 || (*result)[0].Status != "OK" {
		return nil, MessageIndexReceipt{}, errors.New("raw message page read failed")
	}
	rows := (*result)[0].Result
	for i := range rows {
		rows[i].RawOnly = true
	}
	passages, receipt := messagePassages(rows)
	receipt.Done = len(rows) < messagePageSize
	receipt.NextDate, receipt.NextID = req.AfterDate, req.AfterID
	if len(rows) > 0 {
		last := rows[len(rows)-1]
		receipt.NextDate, receipt.NextID = last.Date, last.ID
	}
	receipt.PageHash = messageDigest(rows)
	return passages, receipt, nil
}

package smsraw

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
)

// normalizeNative projects eligible messages from an approved native run. The
// count includes existing projections so a retry returns the same receipt.
func (s *Service) normalizeNative(ctx context.Context, table, runID, thread string) (int, error) {
	return s.projectNative(ctx, table, runID, thread, nil)
}

func (s *Service) projectNative(ctx context.Context, table, runID, thread string, review *NativeInput) (int, error) {
	var platform, kind string
	switch table {
	case "imessage_raw":
		platform, kind = "imessage", "chat"
	case "google_voice_raw":
		platform, kind = "google_voice", "sms"
	case "textnow_raw":
		platform, kind = "textnow", "sms"
	default:
		return 0, errors.New("unsupported native normalization table")
	}
	if !nativeDirectThread.MatchString(thread) {
		return 0, errors.New("native normalization requires an exact direct thread")
	}
	// The offset-less importer keeps the original wall clock in date_sort
	// as UTC milliseconds. A UTC confirmation needs no second conversion.
	source, resolve := table, ""
	for first := 1; ; {
		if review != nil {
			if first > review.ExpectedCount {
				break
			}
			last := min(first+511, review.ExpectedCount)
			ordinals := make([]int, last-first+1)
			for i := range ordinals {
				ordinals[i] = first + i
			}
			source = "$ids"
			resolve = fmt.Sprintf(`
LET $ids = %s.map(|$n| type::record('imessage_raw', %s + <string>$n));
LET $valid = SELECT VALUE id FROM $ids WHERE runs CONTAINS $runID
    AND thread_key = $key AND source_sha256 = $run.native_input.sha256
    AND date_sort != NONE AND (time_status = 'local_zone_unconfirmed'
        OR (time_status = 'local_zone_confirmed' AND source_zone = 'UTC'));
IF array::len($valid) != array::len($ids) { THROW 'Incomplete or inconsistent UTC review batch'; };
UPDATE $ids SET date = <string>date_sort, time_status = 'local_zone_confirmed',
    source_zone = 'UTC' WHERE time_status = 'local_zone_unconfirmed' RETURN NONE;
`, lit(ordinals), lit(review.SHA256+"_"))
			first = last + 1
		}
		_, err := s.query(ctx, fmt.Sprintf(`
BEGIN TRANSACTION;
LET $key = %[1]s;
LET $runID = %[2]s;
LET $platform = %[3]s;
LET $run = SELECT * FROM ONLY type::record('run', $runID);
LET $keep = SELECT VALUE decision FROM sms_thread_decision WHERE thread_key = $key;
IF $run.backup_holder != 'matt' OR $run.selected_threads != [$key]
    OR $run.tables != [%[4]s] OR $keep != ['keep'] {
    THROW 'Native normalization requires the approved Matt run and saved Keep decision';
};
%[7]s
LET $owners = array::distinct(SELECT VALUE in FROM holder_of
    WHERE out.third_party_device = false AND in.retired != true);
`+trackedSMS+`
LET $known = array::distinct(array::flatten($tracked.counterparts));
LET $thread = type::record('thread', [$platform, $key]);
-- The owner reviewed this direct iMessage export and confirmed its clock.
-- It does not enroll the SMS conversation in ongoing tracking.
LET $reviewed_export = $platform = 'imessage' AND $run.native_input.zone = 'UTC';
IF array::len($owners) = 1 {
    LET $owner = $owners[0];
    FOR $row IN (SELECT id, date, raw_timestamp, direction, body FROM %[5]s
        WHERE runs CONTAINS $runID AND thread_key = $key AND platform = $platform
        AND native_record.Status = 'parsed' AND native_record.Kind = 'message'
        AND direction IN ['inbound', 'outbound'] AND date != NONE
        AND !record::exists(type::record('message', [$platform, record::id(id)]))
        AND (time_status IN ['source_offset', 'source_epoch']
            OR (time_status = 'local_zone_confirmed' AND string::matches(raw_timestamp, /[0-9]:[0-9]{2}/)))) {
        LET $date = time::from_millis(<int>$row.date);
        LET $person = fn::sbr_who($key, [], $owner, $date);
        IF $person != $owner AND ($reviewed_export OR $key IN $tracked.conversation_key OR $person IN $known) {
            UPSERT ONLY $thread MERGE { conversation_key: $key, platform: $platform,
                is_group: false, counterparts: [$person] } RETURN NONE;
            LET $id = type::record('message', [$platform, record::id($row.id)]);
            LET $sent = $row.direction = 'outbound';
            INSERT IGNORE INTO message {
                id: $id, thread: $thread, platform: $platform, kind: %[6]s,
                date: $date, date_raw: $row.raw_timestamp, raw: $row.id, body: $row.body,
                direction: IF $sent { 'sent' } ELSE { 'received' },
                sender: IF $sent { $owner } ELSE { $person },
                recipients: IF $sent { [$person] } ELSE { [$owner] }
            } RETURN NONE;
        };
    };
};
COMMIT TRANSACTION;
`, lit(thread), lit(runID), lit(platform), lit(table), source, lit(kind), resolve))
		if err != nil {
			return 0, fmt.Errorf("normalize native SMS run: %w", err)
		}
		if review == nil {
			break
		}
	}
	result, err := s.query(ctx, fmt.Sprintf(`
RETURN (SELECT VALUE count() FROM message WHERE thread = type::record('thread', [%s, %s])
    AND raw.runs CONTAINS %s GROUP ALL)[0] ?? 0;
`, lit(platform), lit(thread), lit(runID)))
	if err != nil {
		return 0, fmt.Errorf("normalize native SMS run: %w", err)
	}
	if len(result) == 0 {
		return 0, errors.New("native normalization count query returned an unexpected result")
	}
	var count int
	if err := json.Unmarshal(result[len(result)-1], &count); err != nil {
		return 0, fmt.Errorf("decode native normalization count: %w", err)
	}
	return count, nil
}

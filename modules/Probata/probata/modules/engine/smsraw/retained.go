package smsraw

import (
	"context"
	"encoding/json"
	"errors"

	"go.temporal.io/sdk/workflow"
)

// Only the completed XML pin and a reviewed digest travel through Temporal.
// The worker obtains the private attachment list from Studio for each attempt.
type retainedRequest struct {
	Pin   VaultPin `json:"pin"`
	Scope string   `json:"scope"`
}

type retainedResult struct {
	Scope         string `json:"scope"`
	Messages      int    `json:"messages"`
	Attachments   int    `json:"attachments"`
	Conversations int    `json:"conversations"`
	Published     bool   `json:"published"`
}

func retainedFlow(ctx workflow.Context, req retainedRequest) (retainedResult, error) {
	var result retainedResult
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: seconds(Names.PrepareSeconds), RetryPolicy: once,
	})
	err := workflow.ExecuteActivity(ctx, Names.RetainedActivity, req).Get(ctx, &result)
	return result, err
}

// This is deliberately separate from Copy. It never reopens SQLite or starts a raw import.
func (a Activities) normalizeRetained(ctx context.Context, req retainedRequest) (retainedResult, error) {
	var result retainedResult
	pin := &req.Pin
	if pin.Holder != "matt" || pin.Operation == "" || pin.Size <= 0 {
		return result, errors.New("retained normalization requires Matt's completed move")
	}
	store := SourceStore{Scheme: "seafile", Bucket: pin.Library, Pin: pin}
	svc, err := a.service(ctx, &store)
	if err != nil {
		return result, err
	}
	defer svc.closeSource()
	media, err := (vaultRequest{Action: "retained", Pin: pin}).metadata(ctx)
	if err != nil {
		return result, err
	}
	var batch struct {
		RunID    string          `json:"run_id"`
		Folder   string          `json:"folder"`
		Parts    json.RawMessage `json:"parts"`
		RawTable string          `json:"raw_table"`
		Cell     string          `json:"cell"`
		Package  string          `json:"package"`
		Size     int64           `json:"size"`
		Move     string          `json:"move"`
		Scope    string          `json:"scope"`
	}
	if json.Unmarshal(media, &batch) != nil || batch.RunID == "" || batch.Folder == "" || len(batch.Parts) == 0 {
		return result, errors.New("missing retained inventory")
	}
	batch.RawTable, batch.Cell, batch.Package = Names.RawTable, pin.Cell, pin.Package
	batch.Size, batch.Move, batch.Scope = pin.Size, pin.Operation, req.Scope
	plan := "LET $batch = " + lit(batch) + ";\n" + retainedPlan
	if req.Scope != "" {
		// Recompute the reviewed set in the same transaction as the inserts.
		// A duplicate delivery verifies the existing receipt without changing rows.
		if _, err := svc.query(ctx, "BEGIN TRANSACTION;\n"+plan+retainedPublish+"COMMIT TRANSACTION;"); err != nil {
			return result, errors.New("retained publication failed, check the current selection and saved receipt")
		}
	}
	// Read back through a separate query, including on a retry after a lost response.
	out, err := svc.query(ctx, plan+"IF $prior != NONE {"+retainedCheck+"}; RETURN $result;")
	if err != nil || len(out) == 0 || json.Unmarshal(out[len(out)-1], &result) != nil ||
		len(result.Scope) != 64 || result.Messages == 0 || result.Attachments == 0 ||
		(req.Scope != "" && (!result.Published || result.Scope != req.Scope)) {
		return retainedResult{}, errors.New("could not verify retained attachment parents")
	}
	return result, nil
}

// fn::normalize_run selects the entire conversation. Use its existing per-row
// converter and the same typed thread identity for the missing media parents only.
const retainedPlan = `
LET $run = type::record('run', $batch.run_id);
LET $prior = $run.retained_media;
IF $run.status != 'completed' OR $run.cell_id != $batch.cell OR $run.tables != [$batch.raw_table]
    OR $run.package_dir != $batch.folder OR $run.source_file_size != $batch.size
    OR ($run.backup_holder ?? 'matt') != 'matt' OR $run.run_id != $batch.run_id {
    THROW 'Source run changed';
};
LET $who = fn::run_device_owner($run);
IF $who.owner = NONE { THROW 'Missing device owner' };
LET $rows = SELECT id, thread_key, record_hashes, parts FROM sms_raw
    WHERE run = $batch.run_id AND runs CONTAINS $batch.run_id AND element = 'mms'
    AND array::len(parts[WHERE path != NONE AND path != NULL]) > 0 ORDER BY id;
LET $inventory = array::flatten($rows.map(|$r| $r.parts.filter(|$p| $p.path != NONE AND $p.path != NULL)
    .map(|$p| [$p.path, $p.record_hash, $p.sha256, $p.bytes])));
IF array::len($inventory) != array::len($batch.parts) OR array::len(array::difference($inventory, $batch.parts)) > 0 {
    THROW 'The verified Package and RAW attachments differ';
};
LET $existing = SELECT VALUE raw FROM message WHERE raw IN $rows.id;
LET $targets = $rows.filter(|$r| $r.id NOTINSIDE $existing OR $r.id IN ($prior.parents ?? []));
LET $keys = array::distinct($targets.thread_key);
LET $kept = SELECT VALUE thread_key FROM sms_thread_decision WHERE decision = 'keep';
IF array::len(array::difference($keys, array::intersect($keys, $kept))) > 0
    OR array::len(array::difference($keys, array::intersect($keys, $run.selected_threads))) > 0 {
    THROW 'Unapproved conversation';
};
` + trackedSMS + `
IF array::len($keys.filter(|$key| !$eligible($key))) > 0 {
    THROW 'The retained messages are outside the tracked conversation';
};
LET $messages = $targets.map(|$row| fn::raw_to_message($row.id, $who.lines, $who.owner, $who.device));
LET $files = array::flatten($targets.map(|$r| $r.parts.filter(|$p| $p.path != NONE AND $p.path != NULL).map(|$p| {
    IF $p.record_hash NOTINSIDE $r.record_hashes { THROW 'Missing record hash' };
    [$p.path, $p.record_hash, $p.sha256, $p.bytes]
})));
LET $expected = array::flatten($targets.map(|$r| $r.parts.filter(|$p| $p.path != NONE AND $p.path != NULL)
    .map(|$p| [$run.package_dir + $p.path, $p.sha256, $p.bytes, $p.ct])));
LET $actual = array::flatten($messages.map(|$m| $m.attachments.map(|$a| [$a.path, $a.sha256, $a.bytes, $a.mime])));
IF array::len($files) = 0 OR array::len($actual) != array::len($files)
    OR array::len(array::distinct($files)) != array::len($files)
    OR array::len(array::difference($expected, $actual)) > 0
    OR array::len($messages.filter(|$m| $m.sender = NONE OR $m.date = NONE OR $m.raw NOTINSIDE $targets.id)) > 0 {
    THROW 'Unmatched attachment parent';
};
LET $threads = $keys.map(|$key| {
    LET $others = IF $key = 'self' { [] } ELSE {
        array::distinct(string::split($key, ',').map(|$x| fn::sbr_who($x, $who.lines, $who.owner, NONE)))
            .filter(|$x| $x != $who.owner)
    };
    {id: type::record('thread', ['sms', $key]), conversation_key: $key, platform: 'sms',
     is_group: array::len($others) > 1, device: $who.device, counterparts: $others}
});
LET $digest = crypto::sha256(encoding::json::encode([$batch.cell, $batch.package, $run, $run.source_b2_version_id,
    $run.source_file_size, $run.package_dir, $who.owner, $threads, $messages, $files]));
LET $receipt = {scope: $digest, move: $batch.move, parents: $targets.id, threads: $threads.id,
    attachments: array::len($files)};
IF $prior != NONE AND $prior != $receipt { THROW 'Scope changed since normalization' };
IF $prior = NONE AND (array::len($threads.filter(|$t| record::exists($t.id))) > 0
    OR array::len($messages.filter(|$m| record::exists($m.id))) > 0) {
    THROW 'Message or conversation already exists';
};
LET $result = {scope: $digest, messages: array::len($messages), attachments: array::len($files),
    conversations: array::len($threads), published: $prior != NONE};
`

const retainedCheck = `
IF array::len($messages.filter(|$m| !record::exists($m.id) OR $m.id.raw != $m.raw
    OR $m.id.thread != $m.thread OR $m.id.attachments != $m.attachments)) > 0
    OR array::len($threads.filter(|$t| !record::exists($t.id)
    OR $t.id.conversation_key != $t.conversation_key OR $t.id.counterparts != $t.counterparts)) > 0 {
    THROW 'Normalized messages did not match the retained set';
};
`

const retainedPublish = `
IF $digest != $batch.scope { THROW 'Retained selection changed' };
IF $prior = NONE {
    INSERT INTO thread $threads RETURN NONE;
    INSERT INTO message $messages RETURN NONE;
    UPDATE $run SET retained_media = $receipt RETURN NONE;
};
` + retainedCheck + `
IF $run.retained_media != $receipt { THROW 'Missing normalization receipt' };
`

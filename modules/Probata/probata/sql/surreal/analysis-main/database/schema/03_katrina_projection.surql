DEFINE FUNCTION OVERWRITE fn::katrina_run_context($run: record<run>, $expected_version: string) -> object {
    IF $run.status != 'completed' OR $run.backup_holder != 'katrina' OR $run.tables != ['katrina_sms_raw'] OR $run.source_b2_version_id != $expected_version OR $run.cell_id = NONE OR $run.own_lines_used_for_key = NONE OR array::len($run.own_lines_used_for_key) = 0 { THROW 'Katrina normalization requires a completed exact selected holder run'; };
    LET $t = record::id($run);
    LET $sent_from = array::distinct(array::flatten((SELECT VALUE addrs[WHERE type = '137'].address FROM katrina_sms_raw WHERE runs CONTAINS $t AND msg_box = '2')));
    LET $numbers = array::distinct(($sent_from + $run.own_lines_used_for_key).filter(|$a| $a != NONE AND $a != '' AND $a != 'insert-address-token').map(|$a| fn::sbr_party($a)));
    LET $lines = $numbers.map(|$a| fn::sbr_identifier($a));
    LET $hits = $lines.map(|$a| fn::resolve_identifier($a, NONE));
    LET $people = array::distinct(array::flatten($hits.persons));
    IF array::len($lines) = 0 OR array::len($people) != 1 OR array::len($hits.filter(|$h| $h.status != 'resolved')) > 0 { THROW 'Katrina holder lines must resolve to one approved person'; };
    LET $owner = $people[0];
    LET $confirmed_lines = array::distinct(SELECT VALUE in FROM identifies WHERE in INSIDE $lines AND state = 'confirmed' AND (out = $owner OR out.merged_into = $owner));
    IF array::len(array::intersect($confirmed_lines, $lines)) != array::len($lines) { THROW 'Katrina device lines require confirmed registry identity edges'; };
    LET $matt_owners = array::distinct(SELECT VALUE in FROM holder_of WHERE out.third_party_device = false AND in.retired != true);
    IF $owner IN $matt_owners OR $owner.review_status != 'approved' OR $owner.requires_human_review != false OR $owner.retired = true OR $owner.ref_rev = NONE { THROW 'Katrina holder identity is not approved or conflicts with primary owner'; };
    LET $devices = array::distinct(SELECT VALUE out FROM holder_of WHERE in = $owner AND out.third_party_device = true AND out.line INSIDE $lines AND decision != NONE AND valid_from = NONE AND valid_to = NONE);
    LET $device = IF array::len($devices) = 1 { $devices[0] } ELSE { NONE };
    RETURN { owner: $owner, owner_revision: $owner.ref_rev, lines: $lines, device: $device, device_revision: IF $device != NONE { $device.ref_rev } ELSE { NONE } };
} COMMENT 'Resolve only exact source holder lines and an explicitly reviewed third-party device if unambiguous and not time-limited; otherwise device stays unknown' PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::normalize_katrina_message_page($run: record<run>, $expected_version: string, $threads: array<string>, $after: none | record<katrina_sms_raw>, $limit: int) -> object {
    LET $current = fn::katrina_run_context($run, $expected_version);
    LET $run_id = record::id($run);
    IF array::len($threads) = 0 OR array::len(array::distinct($threads)) != array::len($threads) OR array::len($threads.filter(|$key| $key NOTINSIDE ($run.selected_threads ?? []))) > 0 OR $limit < 1 OR $limit > 512 { THROW 'Katrina normalization requires explicit selected native thread keys and bounded page'; };
    LET $rows = SELECT id, run, runs, thread_key, source_b2_version_id FROM katrina_sms_raw WHERE runs CONTAINS $run_id AND thread_key IN $threads AND ($after = NONE OR id > $after) ORDER BY id LIMIT $limit;
    LET $ids = $rows.id;
    LET $existing_count = count((SELECT VALUE id FROM katrina_message WHERE raw INSIDE $ids));
    LET $first_runs = array::distinct($rows.run);
    FOR $first IN $first_runs {
        LET $origin_run = type::record('run', $first);
        LET $origin = fn::katrina_run_context($origin_run, $origin_run.source_b2_version_id);
        IF $origin.owner != $current.owner { THROW 'Katrina original run holder differs from selected run'; };
        LET $members = $rows.filter(|$row| $row.run = $first);
        FOR $row IN $members {
            IF $first NOTINSIDE ($row.runs ?? []) OR $row.thread_key NOTINSIDE ($origin_run.selected_threads ?? []) OR ($row.source_b2_version_id != NONE AND $row.source_b2_version_id != $origin_run.source_b2_version_id) { THROW 'Katrina native raw source provenance conflict'; };
            LET $native = fn::raw_to_message($row.id, $origin.lines, $origin.owner, $origin.device);
            IF $native.date = NONE OR $native.sender = NONE OR $native.direction = NONE { THROW 'Katrina native message has unresolved source timestamp, sender or direction'; };
            LET $others = IF $row.thread_key = 'self' { [] } ELSE { array::distinct(string::split(string::replace($row.thread_key, '~', ','), ',').filter(|$a| $a != '').map(|$a| fn::sbr_who($a, $origin.lines, $origin.owner, $native.date))).filter(|$a| $a != $origin.owner) };
            LET $thread = type::record('katrina_thread', ['sms', $row.thread_key]);
            IF record::exists($thread) AND $thread.source_holder != $origin.owner { THROW 'Katrina thread holder conflict'; };
            UPSERT ONLY $thread MERGE { platform: 'sms', conversation_key: $row.thread_key, source_holder: $origin.owner, source_holder_revision: $origin.owner_revision, device: $origin.device, counterparts: $others, is_group: string::contains($row.thread_key, ',') OR string::contains($row.thread_key, '~') OR array::len($others) > 1 } RETURN NONE;
            LET $target = type::record('katrina_message', [$native.kind, record::id($row.id)]);
            IF record::exists($target) AND ($target.raw != $row.id OR $target.source_run != $origin_run OR $target.source_version != $origin_run.source_b2_version_id OR $target.source_holder != $origin.owner) { THROW 'Katrina normalized record conflicts with original custody'; };
            LET $projection = object::extend($native, { id: $target, thread: $thread, source_kind: 'native_sms', source_holder: $origin.owner, source_holder_revision: $origin.owner_revision, own_lines: $origin.lines, device_revision: $origin.device_revision, source_run: $origin_run, source_cell: $origin_run.cell_id, source_version: $origin_run.source_b2_version_id, source_time_status: 'native_epoch' });
            INSERT IGNORE INTO katrina_message $projection RETURN NONE;
        };
    };
    LET $after_count = count((SELECT VALUE id FROM katrina_message WHERE raw INSIDE $ids));
    RETURN { run: $run, rows_seen: array::len($ids), messages_added: $after_count - $existing_count, messages_present: $after_count, next_after: IF array::len($ids) = $limit { array::last($ids) } ELSE { NONE } };
} COMMENT 'Explicit bounded separate Katrina raw-to-normalized projection, reuses canonical native parser projection and identity resolution; no writes to raw, message or thread' PERMISSIONS FULL;

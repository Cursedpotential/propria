-- Runs in the selected-thread completion transaction after the native copy.
-- The existing review decision, source and generation checks remain in force.
LET $source_id = type::record('source_file', $source_digest);
LET $projection_source = SELECT discovered_at, tz_source FROM ONLY $source_id;
LET $line = $device_row.line;
LET $sms_ids = SELECT VALUE id FROM sms_backup_sms
  WHERE device = $device AND conversation_key = $conversation
    AND kept_in.*.generation_key CONTAINS $generation_key
    AND array::len(kept_in.filter(|$group|
      $group.file = $source_id AND $group.package_id = $package AND $group.generation = $generation
      AND $group.generation_key = $generation_key AND $group.b2_version_id = $b2_version)) = 1;
LET $mms_ids = SELECT VALUE id FROM sms_backup_mms
  WHERE device = $device AND conversation_key = $conversation
    AND kept_in.*.generation_key CONTAINS $generation_key
    AND array::len(kept_in.filter(|$group|
      $group.file = $source_id AND $group.package_id = $package AND $group.generation = $generation
      AND $group.generation_key = $generation_key AND $group.b2_version_id = $b2_version)) = 1;
LET $native_ids = array::concat($sms_ids, $mms_ids);
IF $projection_source = NONE OR $line = NONE OR array::len($native_ids) = 0 {
  THROW 'message_source_missing';
};
LET $occurrence_counts = SELECT VALUE array::len(kept_in.filter(|$group|
    $group.file = $source_id AND $group.package_id = $package AND $group.generation = $generation
    AND $group.generation_key = $generation_key AND $group.b2_version_id = $b2_version)[0].occurrences)
  FROM $native_ids;
IF math::sum($occurrence_counts) != $expected_occurrences { THROW 'occurrence_conflict'; };

LET $delivery_receipts = SELECT VALUE id FROM $mms_ids WHERE m_type = '134';
LET $message_raw_ids = array::concat($sms_ids, $mms_ids.filter(|$id| $id NOTINSIDE $delivery_receipts));
LET $counterpart = fn::sbr_counterpart($conversation);
LET $rcs_group = string::ends_with($conversation, '@rcs.google.com')
  AND !string::ends_with($conversation, '@bot.rcs.google.com');
LET $counterparts = IF $counterpart != NONE { [$counterpart] } ELSE {
  array::distinct($participants.map(|$address| fn::sbr_party($address))
    .filter(|$address| $address NOTINSIDE ['', 'null', 'insert-address-token'] AND $address NOTINSIDE $own_lines
      AND (!$rcs_group OR $address != $conversation))
    .map(|$address| fn::sbr_identifier($address)))
};

FOR $party IN $counterparts {
  LET $stored_party = SELECT VALUE id FROM ONLY $party;
  IF $stored_party = NONE {
    LET $party_key = record::id($party);
    CREATE $party CONTENT {kind: $party_key[0], normalized_value: $party_key[1],
      created_by: 'message_projection', first_seen: $source_digest} RETURN NONE;
  };
};
UPDATE $thread SET counterparts = array::union(counterparts, $counterparts),
  is_group = is_group OR $rcs_group RETURN NONE;
LET $thread_identities = SELECT VALUE counterparts FROM ONLY $thread;
UPDATE $thread SET counterpart_label = IF array::len($thread_identities) > 0 {
  fn::sbr_label($thread_identities)
} ELSE { NONE } RETURN NONE;

FOR $raw_id IN $message_raw_ids {
  LET $raw = SELECT * FROM ONLY $raw_id;
  LET $is_mms = record::tb($raw_id) = 'sms_backup_mms';
  LET $kind = IF $is_mms { 'mms' } ELSE { 'sms' };
  LET $box_code = IF $is_mms { $raw.msg_box } ELSE { $raw.type };
  LET $direction = fn::sbr_direction($box_code);
  LET $occurred_at = fn::sbr_ms($raw.date);
  LET $address_values = string::split($raw.address ?? '', '~')
    .map(|$address| fn::sbr_party($address)).filter(|$address| $address NOTINSIDE ['', 'null']);
  LET $mms_from = array::distinct(($raw.addrs ?? []).filter(|$addr| $addr.type = '137')
    .map(|$addr| fn::sbr_party($addr.address ?? '')).filter(|$address| $address NOTINSIDE ['', 'null']));

  LET $sender_address = IF !$is_mms AND $direction = 'received' AND array::len($address_values) = 1 {
    $address_values[0]
  } ELSE IF $is_mms AND array::len($mms_from) = 1 {
    $mms_from[0]
  } ELSE { NONE };
  LET $sender = IF $sender_address = $device_row.line_value OR $sender_address = 'insert-address-token' {
    $line
  } ELSE IF $sender_address != NONE {
    fn::sbr_identifier($sender_address)
  } ELSE IF $box_code INSIDE ['2', '3', '4', '5', '6'] AND array::len($mms_from) = 0 {
    $line
  } ELSE { NONE };
  IF $sender = NONE { THROW 'message_sender_missing'; };

  LET $recipient_addresses = IF $is_mms {
    ($raw.addrs ?? []).filter(|$addr| $addr.type INSIDE ['151', '130', '129'])
      .map(|$addr| fn::sbr_party($addr.address ?? '')).filter(|$address| $address NOTINSIDE ['', 'null'])
  } ELSE IF $direction = 'received' { ['insert-address-token'] } ELSE { $address_values };
  LET $recipients = array::distinct($recipient_addresses.map(|$address|
    IF $address = $device_row.line_value OR $address = 'insert-address-token' { $line } ELSE { fn::sbr_identifier($address) }));
  FOR $party IN array::distinct(array::append($recipients, $sender)) {
    LET $stored_party = SELECT VALUE id FROM ONLY $party;
    IF $stored_party = NONE {
      LET $party_key = record::id($party);
      CREATE $party CONTENT {kind: $party_key[0], normalized_value: $party_key[1],
        created_by: 'message_projection', first_seen: $source_digest} RETURN NONE;
    };
  };
  LET $holders = SELECT VALUE in FROM holder_of WHERE out = $device
    AND (valid_from = NONE OR ($occurred_at != NONE AND valid_from <= $occurred_at))
    AND (valid_to = NONE OR ($occurred_at != NONE AND valid_to > $occurred_at)) LIMIT 2;
  LET $holder = IF array::len($holders) = 1 { $holders[0] } ELSE { NONE };

  -- Exact native hashes identify records. A body/time match is only a
  -- comparison candidate. All repeated source positions stay in kept_in.
  LET $message_id = $raw.message ?? type::record('message', [$device, [$kind, $raw.record_sha256]]);
  LET $stored_message = SELECT device, thread, platform, kind FROM ONLY $message_id;
  IF $stored_message = NONE {
    IF $raw.message != NONE { THROW 'message_link_conflict'; };
    LET $body = IF $is_mms {
      array::join(($raw.parts ?? []).filter(|$part| $part.ct = 'text/plain' AND $part.text != NONE)
        .map(|$part| $part.text), '\n')
    } ELSE { $raw.body };
    LET $attachments = IF $is_mms { $raw.attachment_files } ELSE { [] };
    CREATE $message_id CONTENT {
      device: $device, thread: $thread, platform: 'sms', kind: $kind, projection_run: $projection_run ?? NONE,
      occurred_at: $occurred_at, occurred_native: $raw.date, sent_at: fn::sbr_ms($raw.date_sent),
      sent_native: $raw.date_sent, discovered_at: $projection_source.discovered_at, tz_source: $projection_source.tz_source,
      holder: $holder, direction: $direction, box: fn::sbr_box($box_code), sender: $sender, recipients: $recipients,
      counterpart: $counterpart, counterpart_label: IF $counterpart != NONE { fn::sbr_label([$counterpart]) } ELSE { NONE },
      body: $body, attachments: $attachments, copies: 1
    } RETURN NONE;
  } ELSE IF $stored_message.device != $device OR $stored_message.thread != $thread
    OR $stored_message.platform != 'sms' OR $stored_message.kind != $kind {
    THROW 'message_link_conflict';
  };
  IF $raw.message = NONE { UPDATE $raw_id SET message = $message_id RETURN NONE; };
};
LET $links = SELECT VALUE message FROM $message_raw_ids WHERE message != NONE;
IF array::len($links) != array::len($message_raw_ids) { THROW 'message_link_conflict'; };
-- Resolved sender/recipient person and display name on the normalized rows (DDL 10, owner 2026-11-30 12:17).
LET $named = fn::refresh_names(array::distinct($links));
RETURN {normalized_messages: array::len(array::distinct($links)),
  raw_mms_delivery_receipts: array::len($delivery_receipts)};

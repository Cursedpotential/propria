DEFINE FUNCTION OVERWRITE fn::alias_display($id: none | record<identifier>, $at: none | datetime) -> object { LET $hit = fn::resolve_identifier($id, $at); LET $person = (IF $hit.status = 'resolved' { $hit.persons[0] } ELSE { NONE }); RETURN { person: $person, name: $person.name ?? $hit.label ?? (IF $id != NONE { record::id($id)[1] } ELSE { NONE }) }; } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::alias_norm($kind: string, $value: string) -> string { IF $kind INSIDE ['phone', 'short_code'] { RETURN fn::sbr_party($value) }; IF $kind INSIDE ['email', 'handle', 'screen_name'] { RETURN string::lowercase(string::trim($value)) }; RETURN string::lowercase(string::trim(string::replace($value, <regex> '[ ]+', ' '))); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::raw_to_message($row: record) -> object { LET $run = record::tb($row); IF !string::starts_with($run, 'run_') { THROW 'raw_to_message: not a raw run row: ' + <string> $row }; LET $msg = $row.*; IF $msg = NONE { THROW 'raw_to_message: no such raw row: ' + <string> $row }; LET $rec = type::record($run + '_import_records', record::id($row)).*; LET $own = type::record('run', $run).own_lines_used_for_key ?? []; LET $line = (IF array::len($own) > 0 { fn::sbr_identifier($own[0]) } ELSE { NONE }); LET $a = $rec.metadata.Attributes ?? {  }; LET $addrs = ($rec.metadata.Addrs ?? []).map(|$x: any| ($x.Attributes)); LET $mms = $msg.record_type = 2; LET $code = (IF $mms { $a.msg_box } ELSE { $a.type }); LET $kind = (IF $mms { 'mms' } ELSE { 'sms' }); LET $key = fn::sbr_conversation_key($msg.address, string::split($msg.addresses ?? '', ',').filter(|$x: any| $x != ''), $own); RETURN { id: type::record('message', [$kind, $msg.content_hash]), raw: $row, raw_run: type::record('run', $run), platform: 'sms', kind: $kind, thread: type::record('thread', ['sms', $key]), body: $msg.body, occurred_native: $a.date, occurred_at: fn::sbr_ms($a.date), sent_native: $a.date_sent, sent_at: fn::sbr_ms($a.date_sent), box: fn::sbr_box($code), direction: fn::sbr_direction($code), sender: (IF $mms { fn::sbr_mms_sender($addrs, $line) } ELSE { fn::sbr_sms_sender($code, $msg.address, $line) }), recipients: (IF $mms { fn::sbr_mms_recipients($addrs, $line) } ELSE { fn::sbr_sms_recipients($code, $msg.address, $line) }), counterpart: fn::sbr_counterpart($key) }; } COMMENT 'Builds one message from a raw run row (run_<id>:<index>). Reads the row, its import_records row and the run row itself; the phone line comes from the run row (own_lines_used_for_key), so no device or holder is needed first (Matt 2026-12-02, Q12). Returns the message content; writes nothing' PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::refresh_names($rows: array<record>) -> int { FOR $row IN $rows { LET $r = (SELECT sender, recipients, holder, occurred_at FROM ONLY $row); IF $r != NONE {
LET $s = fn::alias_display($r.sender, $r.occurred_at);
LET $to = ($r.recipients ?? []).map(|$i: any| fn::alias_display($i, $r.occurred_at)) ?? [];
UPDATE $row SET sender_person = $s.person, sender_name = $s.name, recipient_person = array::distinct($to.filter(|$d: any| ($d.person != NONE)).map(|$d: any| ($d.person))), recipient_name = array::join($to.map(|$d: any| ($d.name ?? '')), ', ') RETURN NONE;
}; }; RETURN array::len($rows); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::resolve_alias($kind: string, $value: string, $at: none | datetime) -> object { RETURN fn::resolve_identifier(type::record('identifier', [$kind, fn::alias_norm($kind, $value)]), $at) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::resolve_any($value: string, $at: none | datetime) -> object { LET $p = fn::sbr_party($value); LET $kind = fn::sbr_party_kind($p); IF $kind != 'phone' OR string::len(string::replace($p, <regex> '[^0-9]', '')) >= 7 {
LET $hit = fn::resolve_alias($kind, $value, $at);
IF $hit.status != 'unknown' { RETURN $hit };
}; LET $named = (SELECT VALUE id FROM identifier WHERE kind INSIDE ['name', 'legal', 'nickname', 'screen_name'] AND normalized_value = fn::alias_norm('name', $value)); IF array::len($named) = 0 { RETURN { identifier: NONE, class: NONE, label: NONE, persons: [], status: 'unknown' } }; LET $hit = fn::resolve_identifier($named[0], $at); RETURN (IF array::len(string::split(string::trim($value), ' ')) = 1 { $hit + { status: 'ambiguous' } } ELSE { $hit }); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::resolve_identifier($id: none | record<identifier>, $at: none | datetime) -> object { IF $id = NONE { RETURN { identifier: NONE, class: NONE, label: NONE, persons: [], status: 'unknown' } }; LET $row = (SELECT label, class, normalized_value FROM ONLY $id); IF $row = NONE { RETURN { identifier: $id, class: NONE, label: NONE, persons: [], status: 'unknown' } }; IF $row.class = 'system' { RETURN { identifier: $id, class: 'system', label: $row.label, persons: [], status: 'system' } }; LET $edges = (SELECT out, valid_from, valid_to FROM identifies WHERE in = $id AND state NOTINSIDE ['retired'] AND ($at = NONE OR valid_from = NONE OR valid_from <= $at) AND ($at = NONE OR valid_to = NONE OR valid_to > $at)); LET $persons = array::distinct($edges.map(|$e: any| ($e.out.merged_into ?? $e.out))); RETURN { identifier: $id, class: $row.class, label: $row.label, persons: $persons, status: (IF array::len($persons) = 1 { 'resolved' } ELSE IF array::len($persons) > 1 { 'ambiguous' } ELSE { 'unlinked' }) }; } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_addr($a: string, $line: none | record<identifier>) -> none | record<identifier> { IF $a = 'insert-address-token' { RETURN $line }; RETURN fn::sbr_identifier($a); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_box($code: none | string) -> string { IF $code = '1' { RETURN 'received' }; IF $code = '2' { RETURN 'sent' }; IF $code = '3' { RETURN 'draft' }; IF $code = '4' { RETURN 'outbox' }; IF $code = '5' { RETURN 'failed' }; IF $code = '6' { RETURN 'queued' }; RETURN 'other'; } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_conversation_key($address: none | string, $addrs: array<string>, $own: array<string>) -> string { LET $a = string::trim($address ?? ''); IF string::ends_with(string::lowercase($a), 'rcs.google.com') { RETURN string::lowercase($a) }; IF $a != '' AND $a != 'null' AND $a != 'insert-address-token' { RETURN fn::sbr_join_parties(string::split($a, '~'), $own) }; RETURN fn::sbr_join_parties($addrs, $own); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_counterpart($key: string) -> none | record<identifier> { IF $key = 'self' OR string::contains($key, '~') { RETURN NONE }; IF string::ends_with($key, '@rcs.google.com') AND !string::ends_with($key, '@bot.rcs.google.com') { RETURN NONE }; RETURN type::record('identifier', [fn::sbr_party_kind($key), $key]); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_direction($code: none | string) -> string { IF $code = '1' { RETURN 'received' }; RETURN 'sent'; } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_identifier($a: string) -> record<identifier> { LET $p = fn::sbr_party($a); RETURN type::record('identifier', [fn::sbr_party_kind($p), $p]); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_join_parties($list: array<string>, $own: array<string>) -> string { LET $p = array::sort(array::distinct($list.filter(|$x: any| $x != '' AND $x != 'null' AND $x != 'insert-address-token').map(|$x: any| fn::sbr_party($x)).filter(|$x: any| $x NOTINSIDE $own))); IF array::len($p) = 0 { RETURN 'self' }; RETURN array::join($p, '~'); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_label($ids: array<record<identifier>>) -> string { RETURN array::join($ids.map(|$i: any| (($i->(identifies WHERE state != 'proposed')->person.name)[0] ?? record::id($i)[1])), ', ') } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_mms_recipients($addrs: array<object>, $line: none | record<identifier>) -> array { RETURN $addrs.filter(|$x: any| ($x.type INSIDE ['151', '130', '129'])).map(|$x: any| fn::sbr_addr($x.address, $line)) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_mms_sender($addrs: array<object>, $line: none | record<identifier>) -> none | record<identifier> { LET $f = $addrs.filter(|$x: any| ($x.type = '137')); IF array::len($f) = 0 { RETURN NONE }; RETURN fn::sbr_addr($f[0].address, $line); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_ms($v: none | string) -> none | datetime { IF $v = NONE OR $v = '' OR $v = '0' OR $v = 'null' { RETURN NONE }; RETURN time::from_millis(<int> $v); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_party($a: string) -> string { LET $t = string::lowercase(string::trim($a)); IF string::contains($t, '@') { RETURN $t }; LET $d = string::replace($t, <regex> '[^0-9]', ''); IF string::len($d) = 0 { RETURN $t }; IF string::len($d) = 10 { RETURN '+1' + $d }; IF string::len($d) = 11 AND string::starts_with($d, '1') { RETURN '+' + $d }; IF string::starts_with($t, '+') { RETURN '+' + $d }; RETURN $d; } COMMENT 'Normalized party value for identifier ids; the verbatim address is always kept on the raw row' PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_party_kind($p: string) -> string { IF string::ends_with($p, 'rcs.google.com') { RETURN 'handle' }; IF string::contains($p, '@') { RETURN 'email' }; IF string::len($p) <= 6 { RETURN 'short_code' }; RETURN 'phone'; } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_sms_recipients($code: none | string, $address: none | string, $line: none | record<identifier>) -> array { IF $code = '1' { RETURN [$line] }; RETURN string::split($address ?? '', '~').filter(|$x: any| $x != '').map(|$x: any| fn::sbr_identifier($x)); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sbr_sms_sender($code: none | string, $address: none | string, $line: none | record<identifier>) -> none | record<identifier> { IF $code = '1' { RETURN fn::sbr_identifier($address ?? '') }; RETURN $line; } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_bits($owner: string, $mode: int, $me: none | string) { RETURN (IF $owner = $me THEN math::floor($mode / 64) % 8 ELSE $mode % 8 END) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_can_enter($parent: none | record<file>, $me: none | string) { RETURN (IF $me = NONE THEN false ELSE IF $parent = NONE THEN true ELSE fn::sfs_reachable($parent.gate, $me) AND fn::sfs_bits($parent.owner, $parent.mode, $me) % 4 = 3 END) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_can_read($gate: none | string, $owner: string, $mode: int, $me: none | string) { RETURN fn::sfs_reachable($gate, $me) AND fn::sfs_bits($owner, $mode, $me) >= 4 } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_can_write($gate: none | string, $owner: string, $mode: int, $me: none | string) { RETURN fn::sfs_reachable($gate, $me) AND fn::sfs_w($owner, $mode, $me) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_gate($parent: none | record<file>) { LET $own = (IF $parent = NONE THEN NONE ELSE IF $parent.mode % 2 = 0 THEN $parent.owner ELSE NONE END); RETURN (IF $own = NONE THEN $parent.gate ELSE IF $parent.gate = NONE OR $parent.gate = $own THEN $own ELSE '!closed' END); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_has_children($row: record<file>) { RETURN (SELECT VALUE id FROM ONLY file WHERE parent_key = <string> $row LIMIT 1) != NONE } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_home_ok($parent: none | record<file>, $filename: string, $me: none | string) { RETURN (IF $parent = NONE THEN $filename != 'home' ELSE IF $parent.parent = NONE AND $parent.filename = 'home' THEN $filename = $me ELSE true END) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_hybrid_search($q: string, $qvec: none | array<float>, $k: none | int, $match: none | string, $me: none | string) { LET $lim = $k ?? 20; LET $text = fn::sfs_search_text($q, $lim, $match, $me); RETURN (IF $qvec = NONE THEN search::rrf([$text], $lim, 60) ELSE search::rrf([$text, fn::sfs_search_semantic($qvec, $lim, $me)], $lim, 60) END); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_me() { RETURN (IF $auth = NONE THEN NONE ELSE record::id($auth) END) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_reachable($gate: none | string, $me: none | string) { RETURN $me != NONE AND ($gate = NONE OR $gate = $me) } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_search_semantic($qvec: array<float>, $k: none | int, $me: none | string) { LET $who = fn::sfs_searcher($me); RETURN (SELECT id, filename, path, content_type, is_folder, owner, mode, gate, hash, created_at, updated_at, content, (IF content != NONE THEN string::len(content) ELSE IF file != NONE THEN bytes::len(file) ELSE 0 END) AS size, vector::distance::knn() AS distance FROM file WHERE embedding <|80,160|> $qvec AND ($who = 'root' OR fn::sfs_can_read(gate, owner, mode, $who)) ORDER BY distance LIMIT $k ?? 20); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_search_text($q: string, $k: none | int, $match: none | string, $me: none | string) { LET $who = fn::sfs_searcher($me); LET $terms = array::distinct(search::analyze('fts_simple', $q)); RETURN (SELECT id, filename, path, content_type, is_folder, owner, mode, gate, hash, created_at, updated_at, content, (IF content != NONE THEN string::len(content) ELSE IF file != NONE THEN bytes::len(file) ELSE 0 END) AS size, search::score(1) AS score FROM file WHERE content @1,OR@ $q AND ($match != 'all' OR array::len(array::intersect($terms, search::analyze('fts_simple', content))) = array::len($terms)) AND ($who = 'root' OR fn::sfs_can_read(gate, owner, mode, $who)) ORDER BY score DESC, path LIMIT $k ?? 20); } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_searcher($me: none | string) { LET $who = fn::sfs_me() ?? $me; IF $who = NONE { THROW 'search needs an identity: pass $me, or connect as a record user' }; RETURN $who; } PERMISSIONS FULL;

DEFINE FUNCTION OVERWRITE fn::sfs_w($owner: string, $mode: int, $me: none | string) { RETURN math::floor(fn::sfs_bits($owner, $mode, $me) / 2) % 2 = 1 } PERMISSIONS FULL;


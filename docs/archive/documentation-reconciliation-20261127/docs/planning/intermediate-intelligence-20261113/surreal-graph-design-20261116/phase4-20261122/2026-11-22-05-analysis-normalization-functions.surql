-- Phase 4 review draft. Separate exact-statement approval is required before live use.
-- Source: 07 B0 helpers. Only the Analysis-side definitions are in this draft.
-- Schema only. Runtime roles, data copies, and package execution are separate.

USE NS analysis DB main;

BEGIN TRANSACTION;

-- [DOC: define/function (typed args, -> type, IF { } inside a body); fn_string (lowercase, trim, replace with <regex>, len,
--  starts_with, ends_with, contains, split); fn_array (filter, map, distinct, sort, join, len); casting (<int> "42"); fn_time (from_millis)]
DEFINE FUNCTION OVERWRITE fn::sbr_party($a: string) -> string {
	LET $t = string::lowercase(string::trim($a));
	IF string::contains($t, '@') { RETURN $t; };                     -- email or RCS address, kept as written (lowercased)
	LET $d = string::replace($t, <regex>'[^0-9]', '');
	IF string::len($d) = 0 { RETURN $t; };                           -- an alphanumeric sender stays as written
	IF string::len($d) = 10 { RETURN '+1' + $d; };                   -- [Claude] North-American default (E1)
	IF string::len($d) = 11 AND string::starts_with($d, '1') { RETURN '+' + $d; };
	IF string::starts_with($t, '+') { RETURN '+' + $d; };
	RETURN $d;                                                       -- short codes and anything else: digits only
} COMMENT 'Normalized party value for identifier ids; the verbatim address is always kept on the raw row';

DEFINE FUNCTION OVERWRITE fn::sbr_party_kind($p: string) -> string {
	IF string::ends_with($p, 'rcs.google.com') { RETURN 'handle'; };
	IF string::contains($p, '@') { RETURN 'email'; };
	IF string::len($p) <= 6 { RETURN 'short_code'; };
	RETURN 'phone';
};

DEFINE FUNCTION OVERWRITE fn::sbr_identifier($a: string) -> record<identifier> {
	LET $p = fn::sbr_party($a);
	RETURN type::record('identifier', [fn::sbr_party_kind($p), $p]);
};

DEFINE FUNCTION OVERWRITE fn::sbr_join_parties($list: array<string>, $own: array<string>) -> string {
	LET $p = array::sort(array::distinct($list
		.filter(|$x| $x != '' AND $x != 'null' AND $x != 'insert-address-token')
		.map(|$x| fn::sbr_party($x))
		.filter(|$x| $x NOTINSIDE $own)));                             -- [UNVERIFIED: custom fn inside a closure]
	IF array::len($p) = 0 { RETURN 'self'; };
	RETURN array::join($p, '~');
};

-- The conversation key, from SyncTech's own rules (synctech-xml-fields.md:55, 83, 87-90):
--   `address` is the ~-joined participant list; fall back to <addr> when it is missing;
--   an @rcs.google.com address is the RCS chat itself; insert-address-token is the phone's own number.
--   thread_id is not on SyncTech's page and is never a key (E3).
DEFINE FUNCTION OVERWRITE fn::sbr_conversation_key($address: option<string>, $addrs: array<string>, $own: array<string>) -> string {
	LET $a = string::trim($address ?? '');
	IF string::ends_with(string::lowercase($a), 'rcs.google.com') { RETURN string::lowercase($a); };
	IF $a != '' AND $a != 'null' AND $a != 'insert-address-token' { RETURN fn::sbr_join_parties(string::split($a, '~'), $own); };
	RETURN fn::sbr_join_parties($addrs, $own);
};

DEFINE FUNCTION OVERWRITE fn::sbr_ms($v: option<string>) -> option<datetime> {
	IF $v = NONE OR $v = '' OR $v = '0' OR $v = 'null' { RETURN NONE; };
	RETURN time::from_millis(<int> $v);                              -- the server converts; no SDK datetimes (known 4.0.1/SDK 3.0.0b10 gotcha)
};

DEFINE FUNCTION OVERWRITE fn::sbr_box($code: option<string>) -> string {      -- SMS `type` / MMS `msg_box` (synctech :34, :57)
	IF $code = '1' { RETURN 'received'; }; IF $code = '2' { RETURN 'sent'; };  IF $code = '3' { RETURN 'draft'; };
	IF $code = '4' { RETURN 'outbox'; };   IF $code = '5' { RETURN 'failed'; }; IF $code = '6' { RETURN 'queued'; };
	RETURN 'other';
};
DEFINE FUNCTION OVERWRITE fn::sbr_direction($code: option<string>) -> string {
	IF $code = '1' { RETURN 'received'; }; RETURN 'sent';            -- 'sent' = written on this device; `box` says whether it went (E8)
};

DEFINE FUNCTION OVERWRITE fn::sbr_counterpart($key: string) -> option<record<identifier>> {   -- one-to-one only
	IF $key = 'self' OR string::contains($key, '~') { RETURN NONE; };
	IF string::ends_with($key, '@rcs.google.com') AND !string::ends_with($key, '@bot.rcs.google.com') { RETURN NONE; };  -- RCS group chat
	RETURN type::record('identifier', [fn::sbr_party_kind($key), $key]);
};

DEFINE FUNCTION OVERWRITE fn::sbr_label($ids: array<record<identifier>>) -> string {          -- name when known, else the number (Matt 19:41)
	RETURN array::join($ids.map(|$i| ($i->(identifies WHERE state != 'proposed')->person.name)[0] ?? record::id($i)[1]), ', ');
};   -- [UNVERIFIED: graph read inside a closure; record::id on an array id]

DEFINE FUNCTION OVERWRITE fn::sbr_sms_sender($code: option<string>, $address: option<string>, $line: option<record<identifier>>) -> option<record<identifier>> {
	IF $code = '1' { RETURN fn::sbr_identifier($address ?? ''); }; RETURN $line;
};
DEFINE FUNCTION OVERWRITE fn::sbr_sms_recipients($code: option<string>, $address: option<string>, $line: option<record<identifier>>) -> array {
	IF $code = '1' { RETURN [$line]; };
	RETURN string::split($address ?? '', '~').filter(|$x| $x != '').map(|$x| fn::sbr_identifier($x));
};
-- MMS: <addr type> 137 = from, 151 = to, 130 = cc, 129 = bcc (synctech :84); insert-address-token = this phone's line
DEFINE FUNCTION OVERWRITE fn::sbr_addr($a: string, $line: option<record<identifier>>) -> option<record<identifier>> {
	IF $a = 'insert-address-token' { RETURN $line; }; RETURN fn::sbr_identifier($a);
};
DEFINE FUNCTION OVERWRITE fn::sbr_mms_sender($addrs: array<object>, $line: option<record<identifier>>) -> option<record<identifier>> {
	LET $f = $addrs.filter(|$x| $x.type = '137');
	IF array::len($f) = 0 { RETURN NONE; }; RETURN fn::sbr_addr($f[0].address, $line);
};
DEFINE FUNCTION OVERWRITE fn::sbr_mms_recipients($addrs: array<object>, $line: option<record<identifier>>) -> array {
	RETURN $addrs.filter(|$x| $x.type INSIDE ['151', '130', '129']).map(|$x| fn::sbr_addr($x.address, $line));
};

COMMIT TRANSACTION;

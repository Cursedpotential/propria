// Package intakeview lets the SBV viewer open message records that package processing
// stored in Intake (propria/platform), read through the Platform API's existing
// canonical context reader, next to the viewer's own SQLite imports.
//
// The request picks the source by explicit pins (unit = Studio package, occurrence,
// version, generation); a request without pins keeps the SQLite path unchanged.
// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader, MVP Phase 3).
package intakeview

import "github.com/lowcarbdev/sbv/pkg/smsaddress"

// ConversationKeyRule names the rule the keys below follow, so a reader of a stored
// selection can tell which key function produced its anchor.conversation.
const ConversationKeyRule = "07-B0 fn::sbr_conversation_key"

// Party normalizes one address exactly as 07 B0 fn::sbr_party does.
// Inputs: one address as written. Output: the normalized party. Effects: none.
// Emails and RCS addresses are lowercased and kept; an alphanumeric sender stays as
// written (lowercased); 10 digits get +1, 11 digits starting with 1 get +, a leading +
// keeps its +; anything else is digits only. The verbatim address stays on the record.
func Party(address string) string { return smsaddress.Party(address) }

// JoinParties is 07 B0 fn::sbr_join_parties: drop empty, "null" and
// insert-address-token values, normalize, drop the phone's own lines, then sort the
// distinct parties and join them with ",". No party left gives "self".
func JoinParties(list []string, own []string) string { return smsaddress.JoinParties(list, own) }

// ConversationKey is 07 B0 fn::sbr_conversation_key over SyncTech's own fields: the
// record's address (the ~-joined participant list), falling back to the MMS <addr>
// addresses when it is missing; an @rcs.google.com address is the RCS chat itself.
// thread_id is never a key (07 E3). own holds the phone's own normalized lines.
func ConversationKey(address string, addrs []string, own []string) string {
	return smsaddress.ConversationKey(address, addrs, own)
}

// Box is 07 B0 fn::sbr_box over SMS `type` / MMS `msg_box` (both stored as Metadata.Type).
func Box(code string) string {
	switch code {
	case "1":
		return "received"
	case "2":
		return "sent"
	case "3":
		return "draft"
	case "4":
		return "outbox"
	case "5":
		return "failed"
	case "6":
		return "queued"
	}
	return "other"
}

// Direction is 07 B0 fn::sbr_direction: "received" for code 1, otherwise "sent"
// (written on this device; Box says whether it went).
func Direction(code string) string {
	if code == "1" {
		return "received"
	}
	return "sent"
}

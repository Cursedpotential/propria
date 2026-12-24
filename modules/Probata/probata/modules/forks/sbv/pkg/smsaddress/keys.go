// Package smsaddress groups SMS Backup & Restore records using the B0 address rule.
package smsaddress

import (
	"sort"
	"strings"
	"unicode"
)

// StripNANPCallerIDPrefix canonicalizes an explicitly dialed *67 followed by
// a complete NANP number, optionally including country code 1. Never infer
// a prefix from bare digits or collapse other dial strings/group addresses.
// This is a derived address only; callers retain raw source bytes/attributes.
func StripNANPCallerIDPrefix(address string) string {
	if !strings.HasPrefix(strings.TrimSpace(address), "*") {
		return address
	}
	var b strings.Builder
	for _, r := range strings.TrimSpace(address) {
		switch {
		case r >= '0' && r <= '9', r == '*', r == '+':
			b.WriteRune(r)
		case unicode.IsSpace(r), r == '(', r == ')', r == '.', r == '-':
			// Formatting is allowed, but unrelated dial controls are not.
		default:
			return address
		}
	}
	dial := b.String()
	if !strings.HasPrefix(dial, "*67") {
		return address
	}
	number := strings.TrimPrefix(dial, "*67")
	if strings.HasPrefix(number, "+") {
		if !strings.HasPrefix(number, "+1") {
			return address
		}
		number = number[1:]
	}
	if len(number) == 11 && strings.HasPrefix(number, "1") {
		number = number[1:]
	}
	if len(number) != 10 || number[0] < '2' || number[0] > '9' || number[3] < '2' || number[3] > '9' {
		return address
	}
	for _, r := range number {
		if r < '0' || r > '9' {
			return address
		}
	}
	return "+1" + number
}

// Party normalizes one address as fn::sbr_party does. The raw address stays on the record.
func Party(address string) string {
	t := strings.ToLower(strings.TrimSpace(StripNANPCallerIDPrefix(address)))
	if strings.Contains(t, "@") {
		return t
	}
	var b strings.Builder
	for _, r := range t {
		if r >= '0' && r <= '9' {
			b.WriteRune(r)
		}
	}
	d := b.String()
	switch {
	case len(d) == 0:
		return t
	case len(d) == 10:
		return "+1" + d
	case len(d) == 11 && strings.HasPrefix(d, "1"):
		return "+" + d
	case strings.HasPrefix(t, "+"):
		return "+" + d
	}
	return d
}

// JoinParties drops missing and own addresses, then sorts and joins distinct parties with ",", so a group key reads as its numbers.
func JoinParties(list []string, own []string) string {
	ownSet := make(map[string]bool, len(own))
	for _, line := range own {
		ownSet[line] = true
	}
	seen := map[string]bool{}
	parties := []string{}
	for _, raw := range list {
		if raw == "" || raw == "null" || raw == "insert-address-token" {
			continue
		}
		p := Party(raw)
		if ownSet[p] || seen[p] {
			continue
		}
		seen[p] = true
		parties = append(parties, p)
	}
	if len(parties) == 0 {
		return "self"
	}
	sort.Strings(parties)
	return strings.Join(parties, ",")
}

// ConversationKey uses the export's address or its MMS addrs, and preserves RCS chat addresses.
func ConversationKey(address string, addrs []string, own []string) string {
	a := strings.TrimSpace(address)
	if strings.HasSuffix(strings.ToLower(a), "rcs.google.com") {
		return strings.ToLower(a)
	}
	if a != "" && a != "null" && a != "insert-address-token" {
		return JoinParties(strings.FieldsFunc(a, func(r rune) bool { return r == '~' || r == ',' }), own)
	}
	return JoinParties(addrs, own)
}

package smsaddress

import "testing"

func TestExplicitNANPCallerIDPrefix(t *testing.T) {
	const want = "+18105550101"
	for _, input := range []string{
		"8105550101", "+1 (810) 555-0101", "*678105550101",
		"*6718105550101", "*67 +1 (810) 555-0101", "* 6 7 (810) 555-0101",
		"*67\u00a0(810) 555-0101",
	} {
		if got := Party(input); got != want || Party(got) != got {
			t.Errorf("Party(%q) = %q, want idempotent %q", input, got, want)
		}
		if got := ConversationKey(input, nil, nil); got != want {
			t.Errorf("ConversationKey(%q) = %q", input, got)
		}
	}
	for _, input := range []string{
		"678105550101", "6718105550101", "*67 +442012345678",
		"*67123", "*67 1105550101", "*67 8101550101",
		"*678105550101,+18105550102", "*67foo@rcs.google.com",
	} {
		if got := StripNANPCallerIDPrefix(input); got != input {
			t.Errorf("must not infer or alter non-NANP/group dial string %q; got %q", input, got)
		}
	}
	if got := Party("678105550101"); got != "678105550101" {
		t.Fatalf("bare digit key was reclassified: %q", got)
	}
	if got := ConversationKey("*678105550101,+18105550101,+18105550102", nil, nil); got != "+18105550101,+18105550102" {
		t.Fatalf("group parties did not normalize independently: %q", got)
	}
}

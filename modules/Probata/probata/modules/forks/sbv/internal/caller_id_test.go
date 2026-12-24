package internal

import "testing"

func TestNormalizePhoneNumberExplicitCallerIDPrefix(t *testing.T) {
	for _, value := range []string{"*678105550101", "*6718105550101", "*67 +1 (810) 555-0101", "8105550101", "+18105550101"} {
		if got := normalizePhoneNumber(value); got != "+18105550101" || normalizePhoneNumber(got) != got {
			t.Errorf("normalizePhoneNumber(%q) = %q", value, got)
		}
	}
	for input, want := range map[string]string{
		"678105550101":     "678105550101",
		"*67+442012345678": "67442012345678",
		"*67 123":          "67123",
		"*67 8101550101":   "678101550101",
	} {
		if got := normalizePhoneNumber(input); got != want {
			t.Errorf("existing non-NANP behavior changed for %q: %q", input, got)
		}
	}
}

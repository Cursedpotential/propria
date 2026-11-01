package superindex

import "testing"

// TestAssignedIntakeUnitIDMatchesIntakeAPI pins vectors shared with tests/test_unit_process.py.
func TestAssignedIntakeUnitIDMatchesIntakeAPI(t *testing.T) {
	for _, c := range []struct{ subject, matter, key, want string }{
		{"owner", "m1", "k", "ee3a6b67-18c5-5d65-92a1-1eade3fa0110"},
		{"o<w>&ner", "mé ", "k\"\\ ü", "0b9ed1d5-003b-54d1-883c-e4c5424390ab"},
	} {
		if got := AssignedIntakeUnitID(c.subject, c.matter, c.key); got != c.want {
			t.Fatalf("%q: got %s want %s", c.key, got, c.want)
		}
	}
}

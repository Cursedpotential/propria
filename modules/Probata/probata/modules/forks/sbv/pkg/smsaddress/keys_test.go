package smsaddress

import "testing"

// Vectors shared with server/api/sms_threads.py's tests (tests/test_sms_threads.py); change one, change both.
func TestConversationKeyVectors(t *testing.T) {
	for _, c := range []struct {
		address string
		addrs   []string
		own     []string
		want    string
	}{
		{"+18103086773", nil, nil, "+18103086773"},
		{"(810) 308-6773", nil, nil, "+18103086773"},
		{"+18104295349,+18103086773,+18104932840,+18108695919", nil, nil, "+18103086773,+18104295349,+18104932840,+18108695919"},
		{"+18104295349~+18103086773", nil, nil, "+18103086773,+18104295349"},
		{"+18103086773~+18108695919", nil, []string{"+18108695919"}, "+18103086773"},
		{"", []string{"8104295349", "+18103086773", "null"}, nil, "+18103086773,+18104295349"},
		{"Group-1@RCS.Google.com", nil, nil, "group-1@rcs.google.com"},
		{"+18108695919", nil, []string{"+18108695919"}, "self"},
	} {
		if got := ConversationKey(c.address, c.addrs, c.own); got != c.want {
			t.Errorf("ConversationKey(%q, %v, %v) = %q, want %q", c.address, c.addrs, c.own, got, c.want)
		}
	}
}

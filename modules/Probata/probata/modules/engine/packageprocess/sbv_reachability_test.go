package packageprocess

// Reachability of the SBV-routed formats through today's byte detection (report for task sbvroutes,
// Claude Code · Opus 5.5 · 2026-11-21). Detection belongs to Container Studio (owner 2026-11-21 01:06); this test
// only records what DetectMember emits for each importer fixture today, with its real name and with no name.

import (
	"os"
	"testing"
)

func TestSBVFormatReachabilityReport(t *testing.T) {
	for _, c := range []struct{ path, name string }{
		{"../superindex/testdata/sbv_completeness/imessage_thread.txt", "thread.txt"},
		{"../superindex/testdata/sbv_completeness/imessage_stock.html", "thread.html"},
		{"../superindex/testdata/sbv_completeness/imessage_bubbles.html", "thread.html"},
		{"../../forks/sbv/internal/testdata/google_voice_messages.html", "Alex Example - Text - 2024-01-02T14_30_00Z.html"},
		{"../../forks/sbv/internal/testdata/google_voice_voicemail.html", "Alex Example - Voicemail - 2024-01-03T09_45_00Z.html"},
		{"../../forks/sbv/internal/testdata/google_chat_messages.json", "messages.json"},
	} {
		data, err := os.ReadFile(c.path)
		if err != nil {
			t.Fatal(err)
		}
		for _, name := range []string{c.name, ""} {
			d := DetectMember(data, name)
			t.Logf("REACH %s name=%q -> detected=%s signature=%s sbv=%s route=%s template=%s", c.path, name, d.DetectedFormat, d.Signature, d.SBVFormat, d.Route, d.Template)
		}
	}
}

package packageprocess

// Reachability of the SBV-routed formats through today's byte detection (report for task sbvroutes,
// Claude Code · Opus 5.5 · 2026-11-21). Detection belongs to Container Studio (owner 2026-11-21 01:06); this test
// pins what DetectMember emits for each importer fixture today, with its real name and with no name (devbox run
// 2026-11-21): iMessage HTML reaches the SBV route; iMessage TXT is taken by the byte detector as a messages
// transcript (DuckDB); Google Voice HTML is a generic HTML document (DuckDB); Google Chat JSON is generic json.
// When Container Studio's detected format reaches the engine these rows change on purpose.

import (
	"os"
	"testing"
)

func TestSBVFormatReachabilityReport(t *testing.T) {
	for _, c := range []struct{ path, name, format, route string }{
		{"../superindex/testdata/sbv_completeness/imessage_thread.txt", "thread.txt", "messages_transcript", RouteDuckDB},
		{"../superindex/testdata/sbv_completeness/imessage_stock.html", "thread.html", "imessage_html", RouteSBV},
		{"../superindex/testdata/sbv_completeness/imessage_bubbles.html", "thread.html", "imessage_html", RouteSBV},
		{"../../forks/sbv/internal/testdata/google_voice_messages.html", "Alex Example - Text - 2024-01-02T14_30_00Z.html", "generic_html_document", RouteDuckDB},
		{"../../forks/sbv/internal/testdata/google_voice_voicemail.html", "Alex Example - Voicemail - 2024-01-03T09_45_00Z.html", "generic_html_document", RouteDuckDB},
		{"../../forks/sbv/internal/testdata/google_chat_messages.json", "messages.json", "json", RouteNeedsParser},
	} {
		data, err := os.ReadFile(c.path)
		if err != nil {
			t.Fatal(err)
		}
		for _, name := range []string{c.name, ""} {
			d := DetectMember(data, name)
			t.Logf("REACH %s name=%q -> detected=%s signature=%s sbv=%s route=%s template=%s", c.path, name, d.DetectedFormat, d.Signature, d.SBVFormat, d.Route, d.Template)
			if d.DetectedFormat != c.format || d.Route != c.route {
				t.Errorf("%s name=%q: detected %s/%s, pinned %s/%s", c.path, name, d.DetectedFormat, d.Route, c.format, c.route)
			}
		}
	}
}

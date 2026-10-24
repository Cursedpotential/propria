package postgres

import (
	"encoding/json"
	"testing"

	"github.com/Cursedpotential/probata/engine/aicontextsource"
	"github.com/Cursedpotential/probata/engine/extraction/service"
	"github.com/stretchr/testify/require"
)

// TestNativeCandidateReadReplacementKeepsCurrentEntity proves anchor hydration never restores the old assertion.
// Inputs: retained external entity fixture and a revised saved entity. Output: current fields, digest, decision and quote.
// Effects: bounded synthetic reads only; also proves cached support still checks each replacement independently.
func TestNativeCandidateReadReplacementKeepsCurrentEntity(t *testing.T) {
	saved, anchor, _ := NativeReadFixtureForTest(t)
	current := saved
	current.Name, current.EntityType, current.Confidence = "Owner corrected organization", "org", 0.4
	row := nativeReadRow(t, current)
	row.ID = "33333333-3333-4333-8333-333333333333"
	row.ReviewState, row.DecisionID = "approved", "decision-current"
	row.ReviewDecision = json.RawMessage(`{"revision":2}`)
	itemID := "candidate_entity:" + anchor.ID
	page := newNativeCandidateReadPage()
	reads := 0
	page.readFile = func(ref, base string) ([]byte, string, error) { reads++; return aicontextsource.ReadFile(ref, base) }
	for i := 0; i < 20; i++ {
		result, err := page.hydrateReplacement(current.SourceVersionID, row, itemID, anchor)
		require.NoError(t, err)
		var response service.AICandidate
		require.NoError(t, json.Unmarshal(result.Candidate, &response))
		require.Equal(t, "🧭", response.EvidenceQuote)
		projected, err := aiCandidateForPersistence(response)
		require.NoError(t, err)
		require.Equal(t, current, projected)
		result.Candidate = row.Candidate
		require.Equal(t, row, result)
	}
	require.Equal(t, 1, reads)
	for _, scenario := range []string{"current-digest", "current-pin", "anchor-digest", "anchor-kind", "inline-quote"} {
		t.Run(scenario, func(t *testing.T) {
			bad, root := row, anchor
			switch scenario {
			case "current-digest":
				bad.ContentSHA256 = anchor.ContentSHA256
			case "current-pin":
				changed := current
				changed.NativeJSONPointer = "/turns/1/text"
				bad = nativeReadRow(t, changed)
			case "anchor-digest":
				root.ContentSHA256 = row.ContentSHA256
			case "anchor-kind":
				root.Kind = "event"
			case "inline-quote":
				changed := current
				changed.EvidenceQuote = "🧭"
				bad = nativeReadRow(t, changed)
			}
			_, err := page.hydrateReplacement(current.SourceVersionID, bad, itemID, root)
			require.Error(t, err)
		})
	}
}

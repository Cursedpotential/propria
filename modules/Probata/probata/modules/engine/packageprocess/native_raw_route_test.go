package packageprocess

import (
	"context"
	"strings"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/testsuite"
	"testing"
)

func TestStructuredNativeDetectionHasExplicitRawApprovalRoute(t *testing.T) {
	fi := "User phone number\tUsage Type\tStart Date/Time\tEnd Date/Time\tDirection\tDirectional Usage\tUser country\tRemote Country\tRemote phone number\tEquipment ID\tCarrier\tNetwork Carrier\tNetwork Carrier Start Date/Time\tIs WiFi\tIs Hosted Voice\tIs Hangouts\tIs Voicemail\n"
	csv := "\"Date (-04:00)\",\"Time (-04:00)\",\"Phone #\",\"Type\",\"Duration\",\"Rate\",\"Cost\"\n"
	for _, fixture := range []struct{ format, data string }{
		{"google_fi_records_tsv", fi},
		{"google_fi_history_csv", csv},
		{"google_photos_comments_json", "{\"sharedAlbumComments\":[{\"contentUrl\":\"https://example.invalid/source\"}]}"},
	} {
		d := DetectMember([]byte(fixture.data), "irrelevant.file")
		if d.DetectedFormat != fixture.format || d.Route != RouteDuckDBNativeRaw || d.Template != fixture.format {
			t.Fatalf("source detection: %+v", d)
		}
		if SourceKindFor(d) != "document" {
			t.Fatal("native usage/comments cannot enter messaging/Brain source routing")
		}
	}
	for _, data := range []string{strings.Replace(csv, "Time (-04:00)", "Time (-05:00)", 1), "{\"name\":\"sharedAlbumComments\"}"} {
		if d := DetectMember([]byte(data), "google_fi"); d.Route == RouteDuckDBNativeRaw {
			t.Fatalf("unexpected native approval route: %+v", d)
		}
	}
}

// Generic detection may not confer native raw approval. In both legacy and
// E1 child paths, only detection is registered: any context/Brain/raw write
// would fail this synthetic workflow rather than yield a deferred handoff.
func TestNativeRawGenericWorkflowDefersToOwnerApproval(t *testing.T) {
	for _, pipeline := range []string{"", PipelineReviewsV1} {
		t.Run(pipeline, func(t *testing.T) {
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			detection := Detection{DetectedFormat: "google_fi_records_tsv", Route: RouteDuckDBNativeRaw, Template: "google_fi_records_tsv", SourceType: "document"}
			env.RegisterActivityWithOptions(func(_ context.Context, _ DetectRequest) (Detection, error) { return detection, nil }, activity.RegisterOptions{Name: DetectActivityName})
			env.RegisterActivityWithOptions(func(_ context.Context, _ RegistryDetectRequest) (Detection, error) { return detection, nil }, activity.RegisterOptions{Name: RegistryDetectActivityName})
			env.ExecuteWorkflow(MemberExtractWorkflow, MemberRequest{Subject: "owner", MatterID: "matter", PackageID: "pkg", Member: containerMember("fi"), Pipeline: pipeline, HoldDrafts: pipeline != "", RegistryVersion: "fixture"})
			if err := env.GetWorkflowError(); err != nil {
				t.Fatal(err)
			}
			var result MemberUpdate
			if err := env.GetWorkflowResult(&result); err != nil {
				t.Fatal(err)
			}
			if result.Step != StepDeferred || result.Route != RouteDuckDBNativeRaw || result.Template != detection.Template || !strings.Contains(result.Error, "Owner-approved native raw processing required") || result.GenerationID != "" {
				t.Fatalf("approval handoff lost: %+v", result)
			}
		})
	}
}

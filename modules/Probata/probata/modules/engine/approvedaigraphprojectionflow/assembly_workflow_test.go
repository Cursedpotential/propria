package approvedaigraphprojectionflow

import (
	"context"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/activities"
	"github.com/Cursedpotential/probata/engine/approvedgraphai"
	"github.com/Cursedpotential/probata/engine/caseidentity"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/testsuite"
)

// TestAssemblyApprovedAIWorkflow exercises the preserved production workflow through the real SDK.
// Inputs: synthetic exact decision scope and recorded Activity transport outcomes.
// Outputs: completed verified pins or explicit failure. Effects: SDK memory only, no approval or graph writes.
// Choose to validate the enabled approved-AI worker path independently of registry names.
func TestAssemblyApprovedAIWorkflow(t *testing.T) {
	for _, failure := range []string{"", "count", "decision", "digest", "control", "claims", "activity", "scope"} {
		t.Run("failure_"+failure, func(t *testing.T) {
			var suite testsuite.WorkflowTestSuite
			env := suite.NewTestWorkflowEnvironment()
			scope := approvedgraphai.Scope{MatterID: caseidentity.AuthoritativeMatterID, CourtCaseID: caseidentity.AuthoritativeCourtCaseID, SourceVersionID: "11111111-1111-4111-8111-111111111111", CandidateID: "22222222-2222-4222-8222-222222222222", DecisionID: "33333333-3333-4333-8333-333333333333", RequestDigest: strings.Repeat("a", 64)}
			if failure == "scope" {
				scope.MatterID = "synthetic-unadmitted-scope"
			}
			calls := 0
			env.RegisterActivityWithOptions(func(_ context.Context, got approvedgraphai.Scope) (activities.ApprovedProjectionResult, error) {
				calls++
				if got != scope {
					t.Fatalf("decision coordinates changed: %+v", got)
				}
				if failure == "activity" {
					return activities.ApprovedProjectionResult{}, temporal.NewNonRetryableApplicationError("synthetic transport failure", "fixture", nil)
				}
				result := activities.ApprovedProjectionResult{Count: 1, ApprovedRevisionID: scope.DecisionID, ApprovalDigest: scope.RequestDigest, ControlGenerationID: "synthetic-control", ClaimsHash: strings.Repeat("b", 64)}
				switch failure {
				case "count":
					result.Count = 0
				case "decision":
					result.ApprovedRevisionID = "different-decision"
				case "digest":
					result.ApprovalDigest = strings.Repeat("c", 64)
				case "control":
					result.ControlGenerationID = ""
				case "claims":
					result.ClaimsHash = ""
				}
				return result, nil
			}, activity.RegisterOptions{Name: ActivityName})
			env.ExecuteWorkflow(Workflow, scope)
			if failure != "" {
				if env.GetWorkflowError() == nil {
					t.Fatal("unverified projection completed")
				}
			} else {
				var result Progress
				if err := env.GetWorkflowResult(&result); err != nil {
					t.Fatal(err)
				}
				if result.Outcome != "completed" || result.Result == nil || result.Result.ApprovedRevisionID != scope.DecisionID {
					t.Fatalf("lost verified projection: %+v", result)
				}
			}
			want := 1
			if failure == "scope" {
				want = 0
			}
			if calls != want {
				t.Fatalf("transport calls%d want%d", calls, want)
			}
		})
	}
}

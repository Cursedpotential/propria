package studioproposal

// Byline: Claude Code · Opus 5.5 · 2026-11-16 (task s4move: the two approval Activities moved from the Intake Python
// worker to this Go package on the proffer worker; owner 2026-11-16 09:18-09:20: "Kill the Super index. It needs to
// just go."; Container Studio does the work, the orchestration belongs in Proffer).

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"strings"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
)

// PlatformURLEnv names the proffer worker's setting for the private Platform API, where Container Studio is mounted
// (deploy/proffer-worker.yaml; the same setting the package workflow's review-decision lookup reads).
const PlatformURLEnv = "PLATFORM_API_URL"

// Error types the Activities return. ProposalInvalid and ProposalConfiguration are always final;
// ProposalActivityFailed is final for 400/403/404/409/422 and retried otherwise; ProposalConnection is retried.
const (
	ErrorInvalid       = "ProposalInvalid"
	ErrorConfiguration = "ProposalConfiguration"
	ErrorFailed        = "ProposalActivityFailed"
	ErrorConnection    = "ProposalConnection"
)

// heartbeatEvery keeps a long create/adopt alive under the workflow's two-minute HeartbeatTimeout.
const heartbeatEvery = 15 * time.Second

// finalStatuses are the Platform answers no retry can change: the decision is unknown, not Matt's, malformed or
// already decided.
var finalStatuses = map[int]bool{400: true, 403: true, 404: true, 409: true, 422: true}

// Activities carries out Container Studio approvals for the workflow by calling the Platform API.
//
// PlatformURL is the Platform API base (PLATFORM_API_URL); HTTP is the client (nil means one with a 20-second dial
// timeout and no overall timeout, so a long create/adopt is bounded only by the Activity's StartToCloseTimeout and
// heartbeat). A nil *Activities is valid: every call fails non-retryably naming PLATFORM_API_URL.
type Activities struct {
	PlatformURL string
	HTTP        *http.Client
}

// ActivitiesFromEnvironment builds the Activities from PLATFORM_API_URL.
// Inputs: the process environment. Outputs: the Activities (an empty URL is kept and refused at call time, so the
// worker still starts and the failure names the setting). Effects: none.
func ActivitiesFromEnvironment() *Activities {
	return &Activities{PlatformURL: strings.TrimSpace(os.Getenv(PlatformURLEnv))}
}

// Registrar is the part of a Temporal worker registry the Activities need.
type Registrar interface {
	RegisterActivityWithOptions(interface{}, activity.RegisterOptions)
}

// RegisterActivities registers execute_container_studio_proposal and remind_container_studio_proposal.
// Inputs: the worker registry and the Activities (nil registers fail-closed Activities). Outputs: none. Effects:
// registration only. Choose it on the worker that runs ContainerStudioProposalWorkflow, so the Activities are
// served on the workflow's own task queue.
func RegisterActivities(registrar Registrar, a *Activities) {
	registrar.RegisterActivityWithOptions(a.Execute, activity.RegisterOptions{Name: ExecuteActivity})
	registrar.RegisterActivityWithOptions(a.Remind, activity.RegisterOptions{Name: RemindActivity})
}

// ProposalReference checks a workflow's reference and returns the proposal ID and, when decision is true, the
// decision ID.
// Inputs: the Activity's JSON input: {"proposal_id"} or {"proposal_id", "decision_id"}, nothing else, both exact IDs
// (prop_ or dec_ plus 32 lowercase hex). Outputs: the IDs. Errors for any other shape, key or value, so nothing can
// be interpolated into the route. Pure.
func ProposalReference(raw json.RawMessage, decision bool) (string, string, error) {
	var command map[string]any
	if err := json.Unmarshal(raw, &command); err != nil || command == nil {
		return "", "", errors.New("proposal Activities accept only a proposal ID and, to carry one out, a decision ID")
	}
	for key := range command {
		if key != "proposal_id" && !(decision && key == "decision_id") {
			return "", "", errors.New("proposal Activities accept only a proposal ID and, to carry one out, a decision ID")
		}
	}
	proposal, ok := command["proposal_id"].(string)
	if !ok || !proposalPattern.MatchString(proposal) {
		return "", "", errors.New("an exact proposal ID is required")
	}
	if !decision {
		return proposal, "", nil
	}
	chosen, ok := command["decision_id"].(string)
	if !ok || !decisionPattern.MatchString(chosen) {
		return "", "", errors.New("an exact stored decision ID is required")
	}
	return proposal, chosen, nil
}

// Execute carries out Matt's stored decision once (Activity execute_container_studio_proposal).
// Inputs: {"proposal_id", "decision_id"}. Outputs: the Platform route's JSON, {"status", "body"} with references
// only. Effects: one POST {PLATFORM_API_URL}/v1/studio/proposals/{id}/decisions/{decision}/execute over the tailnet;
// the Platform API runs the approved create/adopt and records the outcome on the proposal, and a repeat returns the
// recorded outcome. A failed command is an outcome (status in the body), not an error. Choose it only from the
// approval workflow after Matt's decision is stored.
func (a *Activities) Execute(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	proposal, decision, err := ProposalReference(raw, true)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.post(ctx, "/v1/studio/proposals/"+proposal+"/decisions/"+decision+"/execute",
		map[string]string{"proposal_id": proposal, "decision_id": decision})
}

// Remind counts one 24-hour reminder on a waiting proposal (Activity remind_container_studio_proposal).
// Inputs: {"proposal_id"}. Outputs: the Platform route's JSON; "waiting" false tells the workflow the proposal was
// decided elsewhere. Effects: one POST {PLATFORM_API_URL}/v1/studio/proposals/{id}/reminders, which updates the
// proposal row's reminder count. Push notifications are later (owner, 2026-11-16 C6: "send links for now"). Choose it
// only from the approval workflow's reminder timer.
func (a *Activities) Remind(ctx context.Context, raw json.RawMessage) (map[string]any, error) {
	proposal, _, err := ProposalReference(raw, false)
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError(err.Error(), ErrorInvalid, nil)
	}
	return a.post(ctx, "/v1/studio/proposals/"+proposal+"/reminders", map[string]string{"proposal_id": proposal})
}

// post sends one empty-JSON POST to a private Platform route while heartbeating and classifies the answer.
// Output: the route's JSON object (an unreadable 200 body is an empty map). Exactly 200 succeeds; 400/403/404/409/422
// are final ProposalActivityFailed errors carrying the route's error.message; other statuses are retryable
// ProposalActivityFailed; transport failures are retryable ProposalConnection (the retry replays the stored decision).
func (a *Activities) post(ctx context.Context, path string, heartbeat map[string]string) (map[string]any, error) {
	if a == nil || strings.TrimSpace(a.PlatformURL) == "" {
		return nil, temporal.NewNonRetryableApplicationError("set "+PlatformURLEnv+" on the proffer worker to the existing private Platform API", ErrorConfiguration, nil)
	}
	stop := make(chan struct{})
	defer close(stop)
	if activity.IsActivity(ctx) {
		activity.RecordHeartbeat(ctx, heartbeat)
		go func() {
			ticker := time.NewTicker(heartbeatEvery)
			defer ticker.Stop()
			for {
				select {
				case <-stop:
					return
				case <-ctx.Done():
					return
				case <-ticker.C:
					activity.RecordHeartbeat(ctx, heartbeat)
				}
			}
		}()
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodPost, strings.TrimRight(strings.TrimSpace(a.PlatformURL), "/")+path, bytes.NewReader([]byte("{}")))
	if err != nil {
		return nil, temporal.NewNonRetryableApplicationError("the "+PlatformURLEnv+" value is not a valid URL", ErrorConfiguration, nil)
	}
	request.Header.Set("Content-Type", "application/json")
	response, err := a.client().Do(request)
	if err != nil {
		return nil, temporal.NewApplicationError("Platform connection failed; the retry replays the stored decision", ErrorConnection)
	}
	defer response.Body.Close()
	data := map[string]any{}
	if body, readErr := io.ReadAll(response.Body); readErr == nil {
		if json.Unmarshal(body, &data) != nil || data == nil {
			data = map[string]any{}
		}
	} else if response.StatusCode == http.StatusOK {
		return nil, temporal.NewApplicationError("Platform connection failed while reading the answer; the retry replays the stored decision", ErrorConnection)
	}
	if response.StatusCode != http.StatusOK {
		message := fmt.Sprintf("Platform returned HTTP %d", response.StatusCode)
		if detail, ok := data["error"].(map[string]any); ok {
			if text, ok := detail["message"].(string); ok && text != "" {
				message = text
			}
		}
		if finalStatuses[response.StatusCode] {
			return nil, temporal.NewNonRetryableApplicationError(message, ErrorFailed, nil)
		}
		return nil, temporal.NewApplicationError(message, ErrorFailed)
	}
	return data, nil
}

// client returns the configured HTTP client or one with a 20-second dial timeout and no overall timeout.
func (a *Activities) client() *http.Client {
	if a.HTTP != nil {
		return a.HTTP
	}
	return &http.Client{Transport: &http.Transport{
		Proxy:                 http.ProxyFromEnvironment,
		DialContext:           (&net.Dialer{Timeout: 20 * time.Second}).DialContext,
		TLSHandshakeTimeout:   20 * time.Second,
		ResponseHeaderTimeout: 0,
	}}
}

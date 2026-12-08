package chatshistory

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const WorkflowName = "IndexApprovedChatPassages"
const IndexActivityName = "IndexApprovedChatPassageSet"

// Only the approved immutable pin and coverage receipt enter Temporal history.
func IndexWorkflow(ctx workflow.Context, pin PlanPin) (Coverage, error) {
	if err := pin.Validate(); err != nil {
		return Coverage{}, err
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 2 * time.Hour, HeartbeatTimeout: 5 * time.Minute,
		RetryPolicy: &temporal.RetryPolicy{InitialInterval: 10 * time.Second, MaximumInterval: time.Minute, MaximumAttempts: 3},
	})
	var result Coverage
	err := workflow.ExecuteActivity(ctx, IndexActivityName, pin).Get(ctx, &result)
	return result, err
}

type IndexSource struct {
	Pin      PlanPin           `json:"pin"`
	Expected []string          `json:"expected"`
	Excluded map[string]string `json:"excluded"`
	Passages []IndexedPassage  `json:"passages"`
}

func IndexActivity(ctx context.Context, pin PlanPin) (Coverage, error) {
	if err := pin.Validate(); err != nil {
		return Coverage{}, err
	}
	base := strings.TrimRight(os.Getenv("PLATFORM_API_URL"), "/")
	raw, err := json.Marshal(pin)
	if err != nil {
		return Coverage{}, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, base+"/v1/ai-chats/"+url.PathEscape(pin.PackageID)+"/index-input", bytes.NewReader(raw))
	if err != nil {
		return Coverage{}, err
	}
	req.Header.Set("Content-Type", "application/json")
	activity.RecordHeartbeat(ctx, "resolving approved source")
	client := &http.Client{Timeout: 4 * time.Minute}
	resp, err := client.Do(req)
	if err != nil {
		return Coverage{}, errors.New("approved source unavailable")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return Coverage{}, fmt.Errorf("approved source returned HTTP %d", resp.StatusCode)
	}
	var source IndexSource
	if err := json.NewDecoder(io.LimitReader(resp.Body, 256<<20)).Decode(&source); err != nil {
		return Coverage{}, errors.New("invalid approved source response")
	}
	if source.Pin != pin || source.Expected == nil {
		return Coverage{}, errors.New("approved source has changed")
	}
	wanted := make(map[string]bool, len(source.Expected))
	for _, id := range source.Expected {
		if id == "" || wanted[id] {
			return Coverage{}, errors.New("invalid approved chunk manifest")
		}
		wanted[id] = true
	}
	for id := range source.Excluded {
		if !wanted[id] {
			return Coverage{}, errors.New("unexpected exclusion")
		}
		delete(wanted, id)
	}
	for _, p := range source.Passages {
		if !wanted[p.ChunkID] || p.PlanPin != pin {
			return Coverage{}, errors.New("passage differs from the approved manifest")
		}
		delete(wanted, p.ChunkID)
	}
	if len(wanted) > 0 {
		return Coverage{}, errors.New("approved manifest includes unaccounted chunks")
	}
	store, close, err := OpenRuntime(ctx, true)
	if err != nil {
		return Coverage{}, err
	}
	defer close()
	failed := make(map[string]string)
	for i, p := range source.Passages {
		if err := ctx.Err(); err != nil {
			return Coverage{}, err
		}
		activity.RecordHeartbeat(ctx, i, len(source.Passages))
		if err := store.Index(ctx, p); err != nil {
			failed[p.ChunkID] = "passage index write failed"
		}
	}
	result, err := store.Coverage(ctx, pin, source.Expected, failed, source.Excluded)
	if err != nil {
		return Coverage{}, err
	}
	if result.Failed > 0 && activity.GetInfo(ctx).Attempt < 3 {
		return result, errors.New("retrying failed passage writes")
	}
	return result, nil
}

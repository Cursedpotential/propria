package sourcepreview

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

const HoldingsRangeWorkflowName = "HoldingsSourceRangeWorkflow"
const HoldingsRangeActivityName = "read_holdings_source_range_activity"
const maxHoldingsRange = 65536

type holdingsRangeTask struct {
	fileStashPin
	Version string `json:"version"`
	Size    int64  `json:"size"`
	Offset  int64  `json:"offset"`
	Length  int64  `json:"length"`
}

// HoldingsRangeWorkflow passes an opaque request ID. Source bytes stay on the authenticated callback.
func HoldingsRangeWorkflow(ctx workflow.Context, id string) (int, error) {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 12 * time.Second, ScheduleToCloseTimeout: 16 * time.Second,
		RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 1},
	})
	var count int
	err := workflow.ExecuteActivity(ctx, HoldingsRangeActivityName, id).Get(ctx, &count)
	return count, err
}

// ReadHoldingsRange reopens one small verified source range through the file host's Filestash.
func (a *FileStashPreview) ReadHoldingsRange(ctx context.Context, id string) (int, error) {
	if !previewPageID.MatchString(id) {
		return 0, ErrInvalid
	}
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	job := a.platform + "/reference-import/source-preview/holdings/" + id
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, job+"/task", nil)
	if err != nil {
		return 0, ErrUnavailable
	}
	request.Header.Set("Authorization", "Bearer "+a.token)
	reply, err := a.client.Do(request)
	if err != nil {
		return 0, ErrUnavailable
	}
	var task holdingsRangeTask
	err = json.NewDecoder(io.LimitReader(reply.Body, maxHoldingsRange)).Decode(&task)
	reply.Body.Close()
	if err != nil || reply.StatusCode != http.StatusOK {
		return 0, ErrUnavailable
	}
	activity.RecordHeartbeat(ctx)
	payload, contentRange, problem := a.openHoldingsRange(ctx, task)
	result, err := http.NewRequestWithContext(ctx, http.MethodPost, job+"/result", bytes.NewReader(payload))
	if err != nil {
		return 0, ErrUnavailable
	}
	result.Header.Set("Authorization", "Bearer "+a.token)
	if problem != "" {
		result.Header.Set("X-Propria-Source-Error", problem)
	} else {
		result.Header.Set("Content-Range", contentRange)
		result.Header.Set("X-Propria-Source-Version", task.Version)
		result.Header.Set("X-Propria-SHA256", task.SHA256)
	}
	response, err := a.client.Do(result)
	if err != nil {
		return 0, ErrUnavailable
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		return 0, ErrUnavailable
	}
	return len(payload), nil
}

func (a *FileStashPreview) openHoldingsRange(ctx context.Context, t holdingsRangeTask) ([]byte, string, string) {
	if t.Size <= 0 || t.Offset < 0 || t.Length < 1 || t.Length > maxHoldingsRange ||
		t.Offset > t.Size-t.Length || !sourceProfile.MatchString(t.Profile) ||
		!sourceVersionID.MatchString(t.Version) || !sourceSHA256.MatchString(t.SHA256) ||
		strings.ContainsAny(t.Key, "\\\x00\r\n") {
		return nil, "", "unavailable"
	}
	for _, part := range strings.Split(t.Key, "/") {
		if part == "" || part == "." || part == ".." {
			return nil, "", "unavailable"
		}
	}
	uri := a.storage
	uri.Path = "/source/" + t.Profile + "/" + t.Key
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, uri.String(), nil)
	if err != nil {
		return nil, "", "unavailable"
	}
	end := t.Offset + t.Length - 1
	contentRange := fmt.Sprintf("bytes %d-%d/%d", t.Offset, end, t.Size)
	req.SetBasicAuth(a.accessKey, a.secret)
	req.Header.Set("X-Propria-Source-Version", t.Version)
	req.Header.Set("X-Propria-SHA256", t.SHA256)
	req.Header.Set("Range", fmt.Sprintf("bytes=%d-%d", t.Offset, end))
	req.Header.Set("Accept-Encoding", "identity")
	res, err := a.client.Do(req)
	if err != nil {
		return nil, "", "unavailable"
	}
	defer res.Body.Close()
	if res.StatusCode == http.StatusConflict || res.StatusCode == http.StatusGone {
		return nil, "", "stale_version"
	}
	fullResponse := res.StatusCode == http.StatusOK && t.Offset == 0 && t.Length == t.Size
	if !fullResponse && res.StatusCode != http.StatusPartialContent {
		return nil, "", "unavailable"
	}
	if res.Header.Get("X-Propria-Source-Version") != t.Version || res.Header.Get("X-Propria-SHA256") != t.SHA256 ||
		(!fullResponse && res.Header.Get("Content-Range") != contentRange) ||
		(res.ContentLength >= 0 && res.ContentLength != t.Length) {
		return nil, "", "stale_version"
	}
	data, err := io.ReadAll(io.LimitReader(res.Body, t.Length+1))
	if err != nil || int64(len(data)) != t.Length {
		return nil, "", "unavailable"
	}
	return data, contentRange, ""
}

package sourcepreview

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"time"

	"github.com/Cursedpotential/probata/engine/sbvsummary"
	"github.com/Cursedpotential/probata/engine/sourceformat"
	"go.temporal.io/sdk/activity"
)

type fileStashPin struct {
	Profile    string `json:"profile"`
	Key        string `json:"key"`
	SHA256     string `json:"sha256"`
	ByteLength int64  `json:"byte_length"`
}

type fileStashTask struct {
	Request   Request      `json:"request"`
	FileStash fileStashPin `json:"filestash"`
}

var (
	previewPageID   = regexp.MustCompile("^[A-Za-z0-9_-]{43}$")
	sourceProfile   = regexp.MustCompile("^[a-z0-9][a-z0-9.-]*$")
	sourceVersionID = regexp.MustCompile("^[A-Za-z0-9_-]+:[A-Za-z0-9_-]+$")
	sourceSHA256    = regexp.MustCompile("^[a-f0-9]{64}$")
)

// FileStashPreview reads a first page at the file host and keeps message text
// out of workflow history. Google credentials stay in the Filestash gateway.
type FileStashPreview struct {
	platform  string
	storage   url.URL
	token     string
	accessKey string
	secret    string
	client    *http.Client
}

func NewFileStashPreview(platform, storage, token, accessKey, secret string) (*FileStashPreview, error) {
	platformURL, err := previewOrigin(platform)
	if err != nil || token == "" || accessKey == "" || secret == "" {
		return nil, errors.New("invalid raw preview callback or credentials")
	}
	storageURL, err := previewOrigin(storage)
	if err != nil {
		return nil, errors.New("invalid raw preview Filestash origin")
	}
	return &FileStashPreview{
		platform: strings.TrimRight(platformURL.String(), "/"), storage: *storageURL,
		token: token, accessKey: accessKey, secret: secret,
		client: &http.Client{CheckRedirect: func(*http.Request, []*http.Request) error {
			return http.ErrUseLastResponse
		}},
	}, nil
}

func previewOrigin(origin string) (*url.URL, error) {
	u, err := url.Parse(origin)
	if err != nil || u.Host == "" || (u.Scheme != "http" && u.Scheme != "https") ||
		u.User != nil || u.Opaque != "" || u.RawQuery != "" || u.Fragment != "" ||
		(u.Path != "" && u.Path != "/") {
		return nil, ErrInvalid
	}
	return u, nil
}

// Read exchanges a bounded page with the authenticated Platform cache.
// The Activity input and receipt contain only an opaque page ID and counts.
func (a *FileStashPreview) Read(ctx context.Context, pageID string) (Receipt, error) {
	if !previewPageID.MatchString(pageID) {
		return Receipt{}, ErrInvalid
	}
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	go func() {
		ticker := time.NewTicker(time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-ticker.C:
				activity.RecordHeartbeat(ctx)
			}
		}
	}()

	endpoint := a.platform + "/reference-import/source-preview/" + pageID
	var task fileStashTask
	if err := a.callback(ctx, http.MethodGet, endpoint+"/task", nil, &task); err != nil {
		return Receipt{}, err
	}
	page, err := a.firstPage(ctx, task)
	completion := Completion{Page: page}
	if err != nil {
		completion = Completion{ErrorCode: err.Error()}
	}
	completion.Page.PageID = pageID
	if err := a.callback(ctx, http.MethodPost, endpoint+"/result", &completion, nil); err != nil {
		return Receipt{}, err
	}
	return Receipt{
		PageID: pageID, Rows: len(completion.Page.Messages), ScannedBytes: completion.Page.ScannedBytes,
	}, nil
}

func (a *FileStashPreview) firstPage(ctx context.Context, task fileStashTask) (Page, error) {
	request, pin := task.Request, task.FileStash
	if request.SourceRef == "" || request.ExpectedETag == "" || request.Cursor != "" ||
		request.Limit < 1 || request.Limit > MaxRows || pin.ByteLength <= 0 ||
		!sourceProfile.MatchString(pin.Profile) || !sourceSHA256.MatchString(pin.SHA256) ||
		!sourceVersionID.MatchString(request.VersionID) || strings.ContainsAny(pin.Key, "\\\x00\r\n") {
		return Page{}, ErrInvalid
	}
	for _, segment := range strings.Split(pin.Key, "/") {
		if segment == "" || segment == "." || segment == ".." {
			return Page{}, ErrInvalid
		}
	}

	uri := a.storage
	uri.Path = "/source/" + pin.Profile + "/" + pin.Key
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, uri.String(), nil)
	if err != nil {
		return Page{}, ErrInvalid
	}
	req.SetBasicAuth(a.accessKey, a.secret)
	req.Header.Set("X-Propria-Source-Version", request.VersionID)
	req.Header.Set("X-Propria-SHA256", pin.SHA256)
	req.Header.Set("Accept-Encoding", "identity")
	response, err := a.client.Do(req)
	if err != nil {
		return Page{}, ErrUnavailable
	}
	defer response.Body.Close()
	switch response.StatusCode {
	case http.StatusOK:
	case http.StatusConflict, http.StatusGone:
		return Page{}, ErrChanged
	default:
		return Page{}, ErrUnavailable
	}
	if response.Header.Get("X-Propria-Source-Version") != request.VersionID ||
		response.Header.Get("X-Propria-SHA256") != pin.SHA256 ||
		(response.ContentLength >= 0 && response.ContentLength != pin.ByteLength) {
		return Page{}, ErrChanged
	}
	parsed, err := sbvsummary.FirstPage(ctx, response.Body, sourceformat.SMSBackupRestoreSMSXML, request.Limit, MaxReadBytes, "")
	if errors.Is(err, sbvsummary.ErrFormat) {
		return Page{}, ErrInvalid
	}
	if err != nil {
		return Page{}, ErrUnavailable
	}
	if parsed.BytesRead > pin.ByteLength {
		return Page{}, ErrChanged
	}
	return Page{
		Status: "ready",
		Source: Source{SourceRef: request.SourceRef, ETag: request.ExpectedETag,
			VersionID: request.VersionID, ByteLength: pin.ByteLength},
		Messages: parsed.Messages, ScannedBytes: parsed.BytesRead,
		TruncationReason: parsed.TruncationReason, PreviewOnly: true,
	}, nil
}

func (a *FileStashPreview) callback(ctx context.Context, method, endpoint string, completion *Completion, task *fileStashTask) error {
	var body []byte
	if completion != nil {
		var err error
		body, err = json.Marshal(completion)
		if err != nil || len(body) > MaxPayloadBytes {
			return ErrInvalid
		}
	}
	req, err := http.NewRequestWithContext(ctx, method, endpoint, bytes.NewReader(body))
	if err != nil {
		return ErrUnavailable
	}
	req.Header.Set("Authorization", "Bearer "+a.token)
	req.Header.Set("Content-Type", "application/json")
	res, err := a.client.Do(req)
	if err != nil {
		return ErrUnavailable
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return ErrUnavailable
	}
	if task != nil {
		encoded, err := io.ReadAll(io.LimitReader(res.Body, MaxPayloadBytes+1))
		if err != nil || len(encoded) > MaxPayloadBytes || json.Unmarshal(encoded, task) != nil {
			return ErrUnavailable
		}
	}
	return nil
}

package acquisition

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
)

// PutObject sends a bounded derived file to Drive and returns its retained revision.
func (c *GDriveClient) PutObject(ctx context.Context, key, mime string, body io.Reader, size int64) (string, error) {
	return c.writeObject(ctx, key, mime, body, size, false)
}

// Recovery is create-only even if another client creates the name after preflight.
func (c *GDriveClient) writeObject(ctx context.Context, key, mime string, body io.Reader, size int64, createOnly bool) (string, error) {
	segments, err := splitDriveKey(key)
	if err != nil {
		return "", err
	}
	parent := c.cfg.RootFolderID
	for _, name := range segments[:len(segments)-1] {
		folder, err := c.lookupChild(ctx, parent, name, true)
		if errors.Is(err, errGDriveNotFound) {
			folder, err = c.createObjectFolder(ctx, parent, name)
		}
		if err != nil {
			return "", err
		}
		parent = folder.ID
	}
	name := segments[len(segments)-1]
	method := http.MethodPost
	resource := "/upload/drive/v3/files"
	metadata := map[string]any{"mimeType": mime, "name": name, "parents": []string{parent}}
	current, err := c.lookupChild(ctx, parent, name, false)
	switch {
	case err == nil:
		if createOnly {
			return "", errors.New("recovery target already exists")
		}
		method = http.MethodPatch
		resource += "/" + url.PathEscape(current.ID)
		delete(metadata, "name")
		delete(metadata, "parents")
	case !errors.Is(err, errGDriveNotFound):
		return "", err
	}
	params := url.Values{
		"uploadType": {"resumable"}, "fields": {gdriveFileFields},
		"supportsAllDrives": {"true"}, "keepRevisionForever": {"true"},
	}
	data, err := json.Marshal(metadata)
	if err != nil {
		return "", err
	}
	req, err := http.NewRequestWithContext(ctx, method, c.cfg.APIBase+resource+"?"+params.Encode(), bytes.NewReader(data))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-Upload-Content-Type", mime)
	req.Header.Set("X-Upload-Content-Length", strconv.FormatInt(size, 10))
	resp, err := c.doWriteRequest(req)
	if err != nil {
		return "", err
	}
	location := resp.Header.Get("Location")
	resp.Body.Close()
	uploadURL, err := url.Parse(location)
	if err != nil || uploadURL.Host == "" || uploadURL.User != nil {
		return "", errors.New("acquisition: Google Drive did not return a usable upload session")
	}
	apiURL, err := url.Parse(c.cfg.APIBase)
	if err != nil || uploadURL.Scheme != apiURL.Scheme || uploadURL.Host != apiURL.Host {
		return "", errors.New("acquisition: Google Drive upload session returned a different origin")
	}
	req, err = http.NewRequestWithContext(ctx, http.MethodPut, location, body)
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", mime)
	req.ContentLength = size
	resp, err = c.doWriteRequest(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	var file gdriveFileMeta
	if err := json.NewDecoder(resp.Body).Decode(&file); err != nil {
		return "", fmt.Errorf("acquisition: decode uploaded Google Drive file: %w", err)
	}
	if file.ID == "" || file.HeadRevisionID == "" || (current.ID != "" && file.ID != current.ID) {
		return "", errors.New("acquisition: Google Drive did not confirm the expected file and revision")
	}
	return file.ID + ":" + file.HeadRevisionID, nil
}

func (c *GDriveClient) createObjectFolder(ctx context.Context, parent, name string) (gdriveFileMeta, error) {
	var folder gdriveFileMeta
	data, err := json.Marshal(map[string]any{"mimeType": gdriveFolderMimeType, "name": name, "parents": []string{parent}})
	if err != nil {
		return folder, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost,
		c.cfg.APIBase+"/drive/v3/files?supportsAllDrives=true&fields=id,mimeType", bytes.NewReader(data))
	if err != nil {
		return folder, err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := c.doWriteRequest(req)
	if err != nil {
		return folder, err
	}
	defer resp.Body.Close()
	if err := json.NewDecoder(resp.Body).Decode(&folder); err != nil {
		return folder, err
	}
	if folder.ID == "" || folder.MimeType != gdriveFolderMimeType {
		return folder, errors.New("acquisition: Google Drive did not confirm the new folder")
	}
	return folder, nil
}

func (c *GDriveClient) doWriteRequest(req *http.Request) (*http.Response, error) {
	token, err := c.getAccessToken(req.Context())
	if err != nil {
		return nil, err
	}
	req.Header.Set("Authorization", "Bearer "+token)
	resp, err := c.httpClient.Do(req)
	if err != nil {
		return nil, err
	}
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		defer resp.Body.Close()
		return nil, readDriveAPIError(resp)
	}
	return resp, nil
}

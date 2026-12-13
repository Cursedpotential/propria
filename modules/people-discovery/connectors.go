package main

import (
	"context"
	"crypto/md5"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"strings"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"golang.org/x/oauth2"
)

type RemoteItem struct {
	Provider string `json:"provider" jsonschema:"drive or s3"`
	Bucket   string `json:"bucket,omitempty"`
	Key      string `json:"key,omitempty"`
	FileID   string `json:"file_id,omitempty"`
	Version  string `json:"version,omitempty" jsonschema:"Drive revision ID or S3 version ID"`
}

type remoteDownload struct {
	body     io.ReadCloser
	rawSize  int64
	filename string
	source   url.URL
	md5      string
}

type remoteConnectors struct {
	drive      *http.Client
	s3         *s3.Client
	s3Endpoint *url.URL
}

func runRemoteBatch(ctx context.Context, items []RemoteItem, sink func(context.Context, LoadedSource) error) (BatchResult, error) {
	result := BatchResult{Files: []BatchFileResult{}}
	if len(items) == 0 || sink == nil {
		return result, errors.New("explicit remote selections and a source sink are required")
	}
	connectors := remoteConnectors{}
	for index, item := range items {
		if err := ctx.Err(); err != nil {
			return result, err
		}
		record, err := connectors.ingest(ctx, item, sink)
		if err != nil {
			if ctx.Err() != nil {
				return result, ctx.Err()
			}
			record.Status = "failed"
			record.Error = fmt.Sprintf("selection %d: %s", index+1, err)
		}
		result.Files = append(result.Files, record)
	}
	return result, nil
}

func (c *remoteConnectors) ingest(ctx context.Context, item RemoteItem, sink func(context.Context, LoadedSource) error) (BatchFileResult, error) {
	var download remoteDownload
	var err error
	switch item.Provider {
	case "drive", "gdrive":
		download, err = c.downloadDrive(ctx, item)
	case "s3":
		download, err = c.downloadS3(ctx, item)
	default:
		err = errors.New("provider must be drive or s3")
	}
	if err != nil {
		return BatchFileResult{}, err
	}
	defer download.body.Close()

	identity := download.source.String()
	record := BatchFileResult{Path: identity}
	dir, err := os.MkdirTemp("", "people-ingest-")
	if err != nil {
		return record, errors.New("could not create a private download directory")
	}
	defer os.RemoveAll(dir)

	// The name used by the loader consists only of a constant and a provider
	// filename's extension. The store receives the provider source identity.
	extension := strings.ToLower(path.Ext(download.filename))
	if strings.ContainsAny(extension, "/\\:\x00") {
		return record, errors.New("remote source has an unsupported file extension")
	}
	name := "source" + extension
	if err := download.save(filepath.Join(dir, name)); err != nil {
		return record, err
	}
	batch, err := runBatch(ctx, dir, []string{name}, func(ctx context.Context, source LoadedSource) error {
		source.Path = identity
		return sink(ctx, source)
	})
	if err != nil {
		return record, errors.New("could not load selected remote source")
	}
	if len(batch.Files) != 1 {
		return record, errors.New("remote source did not produce a file result")
	}
	record = batch.Files[0]
	record.Path = identity
	return record, nil
}

func (d remoteDownload) save(filename string) error {
	file, err := os.OpenFile(filename, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return errors.New("could not open a private download file")
	}
	var writer io.Writer = file
	checksum := md5.New() // Drive exposes MD5 for blob verification. The loader pins SHA-256.
	if d.md5 != "" {
		writer = io.MultiWriter(file, checksum)
	}
	size, err := io.Copy(writer, d.body)
	closeErr := file.Close()
	if err != nil || closeErr != nil {
		return errors.New("could not finish downloading selected source")
	}
	if d.rawSize >= 0 && size != d.rawSize {
		return errors.New("download length differs from provider metadata")
	}
	if d.md5 != "" && !strings.EqualFold(hex.EncodeToString(checksum.Sum(nil)), d.md5) {
		return errors.New("download checksum differs from the pinned Drive revision")
	}
	return nil
}

func (c *remoteConnectors) downloadS3(ctx context.Context, item RemoteItem) (remoteDownload, error) {
	if strings.TrimSpace(item.Bucket) == "" || item.Key == "" || strings.HasSuffix(item.Key, "/") || item.FileID != "" {
		return remoteDownload{}, errors.New("S3 requires one bucket and exact object key")
	}
	if c.s3 == nil {
		cfg, err := acquisition.LoadObjectStorageConfigFile(os.Getenv("PEOPLE_S3_CREDENTIAL_FILE"))
		if err != nil {
			return remoteDownload{}, errors.New("People Discovery S3 credentials are unavailable")
		}
		endpoint, err := url.Parse(cfg.Endpoint)
		if err != nil || endpoint.Scheme != "https" || endpoint.Host == "" || endpoint.User != nil ||
			endpoint.RawQuery != "" || endpoint.Fragment != "" {
			return remoteDownload{}, errors.New("People Discovery S3 requires a credential-free HTTPS endpoint")
		}
		c.s3, err = acquisition.NewS3Client(cfg)
		if err != nil {
			return remoteDownload{}, errors.New("People Discovery S3 configuration is invalid")
		}
		c.s3Endpoint = endpoint
	}
	request := &s3.GetObjectInput{Bucket: aws.String(item.Bucket), Key: aws.String(item.Key)}
	if item.Version != "" {
		request.VersionId = aws.String(item.Version)
	}
	object, err := c.s3.GetObject(ctx, request)
	if err != nil {
		return remoteDownload{}, errors.New("S3 could not read selected object version")
	}
	version := aws.ToString(object.VersionId)
	if item.Version != "" && version != item.Version {
		object.Body.Close()
		return remoteDownload{}, errors.New("S3 returned a different object version")
	}
	query := url.Values{"endpoint": {c.s3Endpoint.Host + c.s3Endpoint.EscapedPath()}}
	if version != "" && version != "null" {
		query.Set("versionId", version)
	} else if tag := aws.ToString(object.ETag); tag != "" {
		query.Set("etag", tag)
	} else {
		object.Body.Close()
		return remoteDownload{}, errors.New("S3 returned neither a version nor an entity tag")
	}
	size := int64(-1)
	if object.ContentLength != nil {
		size = *object.ContentLength
	}
	identity := url.URL{Scheme: "s3", Host: item.Bucket, Path: "/" + item.Key, RawQuery: query.Encode()}
	return remoteDownload{body: object.Body, rawSize: size, filename: item.Key, source: identity}, nil
}

func (c *remoteConnectors) downloadDrive(ctx context.Context, item RemoteItem) (remoteDownload, error) {
	if strings.TrimSpace(item.FileID) == "" || item.Bucket != "" || item.Key != "" {
		return remoteDownload{}, errors.New("Drive requires one exact file ID")
	}
	if c.drive == nil {
		cfg, err := acquisition.LoadGDriveConfigFile(os.Getenv("PEOPLE_DRIVE_CREDENTIAL_FILE"))
		if err != nil {
			return remoteDownload{}, errors.New("People Discovery Drive credentials are unavailable")
		}
		auth := oauth2.Config{
			ClientID: cfg.ClientID, ClientSecret: cfg.ClientSecret,
			Endpoint: oauth2.Endpoint{TokenURL: "https://oauth2.googleapis.com/token", AuthStyle: oauth2.AuthStyleInParams},
		}
		c.drive = auth.Client(ctx, &oauth2.Token{
			RefreshToken: cfg.RefreshToken, AccessToken: cfg.AccessToken, Expiry: cfg.Expiry,
		})
		c.drive.CheckRedirect = func(req *http.Request, via []*http.Request) error {
			if len(via) >= 10 || req.URL.Scheme != "https" || req.URL.Host != "www.googleapis.com" {
				return http.ErrUseLastResponse
			}
			return nil
		}
	}
	fileURL := "https://www.googleapis.com/drive/v3/files/" + url.PathEscape(item.FileID)
	metaURL := fileURL + "?" + url.Values{
		"fields":            {"id,name,mimeType,headRevisionId,md5Checksum,trashed"},
		"supportsAllDrives": {"true"},
	}.Encode()
	metadata, err := fetchDrive(ctx, c.drive, metaURL)
	if err != nil {
		return remoteDownload{}, err
	}
	var file struct {
		ID             string `json:"id"`
		Name           string `json:"name"`
		MIMEType       string `json:"mimeType"`
		HeadRevisionID string `json:"headRevisionId"`
		Checksum       string `json:"md5Checksum"`
		Trashed        bool   `json:"trashed"`
	}
	decodeErr := json.NewDecoder(io.LimitReader(metadata.Body, 1<<20)).Decode(&file)
	metadata.Body.Close()
	if decodeErr != nil || file.ID != item.FileID {
		return remoteDownload{}, errors.New("Drive did not confirm the selected file identity")
	}
	if file.Trashed || strings.HasPrefix(file.MIMEType, "application/vnd.google-apps.") || file.HeadRevisionID == "" {
		return remoteDownload{}, errors.New("Drive selection must be a downloadable binary file with a head revision")
	}
	version := item.Version
	if version == "" {
		version = file.HeadRevisionID
	}
	downloadURL := fileURL + "/revisions/" + url.PathEscape(version) + "?alt=media"
	checksum := ""
	if version == file.HeadRevisionID && file.Checksum != "" {
		// Download the head using files.get and compare against its metadata.
		// This also supports current blobs whose revisions are not kept forever.
		downloadURL = fileURL + "?alt=media&supportsAllDrives=true"
		checksum = file.Checksum
	}
	response, err := fetchDrive(ctx, c.drive, downloadURL)
	if err != nil {
		return remoteDownload{}, err
	}
	query := url.Values{"revisionId": {version}}
	identity := url.URL{Scheme: "gdrive", Host: "drive", Path: "/" + item.FileID, RawQuery: query.Encode()}
	return remoteDownload{body: response.Body, rawSize: response.ContentLength, filename: file.Name,
		source: identity, md5: checksum}, nil
}

func fetchDrive(ctx context.Context, client *http.Client, endpoint string) (*http.Response, error) {
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, endpoint, nil)
	if err != nil {
		return nil, errors.New("Drive selection is invalid")
	}
	response, err := client.Do(request)
	if err != nil {
		return nil, errors.New("Drive could not read selected file or revision")
	}
	if response.StatusCode != http.StatusOK {
		response.Body.Close()
		return nil, fmt.Errorf("Drive could not read selected file or revision (HTTP %d)", response.StatusCode)
	}
	return response, nil
}

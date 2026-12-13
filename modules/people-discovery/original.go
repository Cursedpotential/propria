package main

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"mime"
	"net/url"
	"os"
	"path"
	"strings"
)

const maxInlineOriginal = 8 << 20

type originalPin struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
	Size   int64  `json:"size"`
}

func original(ctx context.Context, s *workspace, input pageInput) (any, error) {
	raw, err := s.call(ctx, "read", input)
	if err != nil {
		return nil, err
	}
	var page struct {
		Source originalPin `json:"source"`
	}
	if err := json.Unmarshal(raw, &page); err != nil {
		return nil, err
	}
	pin := page.Source
	if pin.Size > maxInlineOriginal {
		return nil, errors.New("original is too large for the app download; use the displayed source reference")
	}
	body, name, err := openOriginal(ctx, pin.Path)
	if err != nil {
		return nil, err
	}
	defer body.Close()
	data, err := io.ReadAll(io.LimitReader(body, maxInlineOriginal+1))
	if err != nil {
		return nil, errors.New("could not read original file")
	}
	if int64(len(data)) != pin.Size || fmt.Sprintf("%x", sha256.Sum256(data)) != pin.SHA256 {
		return nil, errors.New("original bytes do not match the stored source version")
	}
	mediaType := mime.TypeByExtension(path.Ext(name))
	if mediaType == "" {
		mediaType = "application/octet-stream"
	}
	return map[string]any{"name": name, "data": data, "media_type": mediaType}, nil
}

func openOriginal(ctx context.Context, source string) (io.ReadCloser, string, error) {
	first, relative, _ := strings.Cut(source, "/")
	roots := map[string]string{
		"mount": "PEOPLE_SOURCE_ROOT", "watch": "PEOPLE_WATCH_DIR", "upload": "PEOPLE_UPLOADS_DIR",
	}
	if variable := roots[first]; variable != "" {
		root, err := os.OpenRoot(os.Getenv(variable))
		if err != nil {
			return nil, "", errors.New("original source folder is unavailable")
		}
		defer root.Close()
		if err := checkBatchPath(root, relative); err != nil {
			return nil, "", err
		}
		file, err := root.Open(relative)
		if err != nil {
			return nil, "", errors.New("original file is unavailable")
		}
		info, err := file.Stat()
		if err != nil || !info.Mode().IsRegular() {
			file.Close()
			return nil, "", errors.New("original path must be a regular file")
		}
		return file, path.Base(relative), nil
	}
	address, err := url.Parse(source)
	if err != nil {
		return nil, "", errors.New("original source reference is invalid")
	}
	connector := &remoteConnectors{}
	var download remoteDownload
	switch address.Scheme {
	case "gdrive":
		download, err = connector.downloadDrive(ctx, RemoteItem{FileID: strings.TrimPrefix(address.Path, "/"), Version: address.Query().Get("revisionId")})
	case "s3":
		download, err = connector.downloadS3(ctx, RemoteItem{Bucket: address.Host, Key: strings.TrimPrefix(address.Path, "/"), Version: address.Query().Get("versionId")})
	default:
		return nil, "", errors.New("original source provider is unsupported")
	}
	if err != nil {
		return nil, "", err
	}
	if download.source.String() != source {
		download.body.Close()
		return nil, "", errors.New("provider returned a different source version")
	}
	return download.body, path.Base(download.filename), nil
}

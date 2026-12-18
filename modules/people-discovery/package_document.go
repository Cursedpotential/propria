package main

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"net/url"
	"path"
	"strconv"
	"strings"
)

type packageDocumentInput struct {
	Cell               string `json:"cell"`
	Package            string `json:"package"`
	Association        string `json:"association"`
	Version            string `json:"version"`
	Name               string `json:"name"`
	SHA256             string `json:"sha256"`
	Data               string `json:"data"`
	ReceiptID          string `json:"receipt_id,omitempty"`
	Locator            string `json:"locator,omitempty"`
	MembershipRevision string `json:"membership_revision,omitempty"`
	Provider           string `json:"provider,omitempty"`
}

type packageDocumentFile struct {
	BatchFileResult
	SourceID         string `json:"source_id,omitempty"`
	ExtractionID     string `json:"extraction_id,omitempty"`
	ExtractionStatus string `json:"extraction_status,omitempty"`
}

type packageDocumentResult struct {
	Files []packageDocumentFile `json:"files"`
}

type reviewerKey struct{}

type packageReviewInput struct {
	PackageID        string `json:"package_id"`
	MentionID        string `json:"mention_id"`
	Decision         string `json:"decision"`
	ExpectedRevision int    `json:"expected_revision,omitempty"`
	Rationale        string `json:"rationale,omitempty"`
}

type mentionRevision struct {
	MentionID      string `json:"mention_id"`
	ReviewRevision int    `json:"review_revision"`
}

type packageExportInput struct {
	PackageID  string            `json:"package_id"`
	Selections []mentionRevision `json:"selections"`
}

func (s *workspace) reviewMention(ctx context.Context, input packageReviewInput) (any, error) {
	reviewer, ok := ctx.Value(reviewerKey{}).(string)
	if !ok || reviewer == "" {
		return nil, errors.New("review requires the authenticated People Discovery owner")
	}
	args := struct {
		packageReviewInput
		Actor string `json:"actor"`
	}{input, reviewer}
	return s.call(ctx, "review_mention", args)
}

type packageGraphInput struct {
	PackageID    string `json:"package_id"`
	SourceID     string `json:"source_id,omitempty"`
	ExtractionID string `json:"extraction_id,omitempty"`
	Offset       int    `json:"offset,omitempty"`
	Limit        int    `json:"limit,omitempty"`
}

func (input packageDocumentInput) sourcePath() (string, error) {
	parts := []string{input.Cell, input.Package, input.Association, input.Version, input.Name}
	for i, part := range parts {
		if strings.TrimSpace(part) == "" || part == "." || part == ".." || strings.ContainsAny(part, "\x00\r\n") {
			return "", errors.New("supply the exact Cell, Package, association, published version and filename")
		}
		parts[i] = url.PathEscape(part)
	}
	if strings.ContainsAny(input.Name, "/\\") {
		return "", errors.New("the filename must be one path component")
	}
	return "studio://" + strings.Join(parts, "/"), nil
}

func (input packageDocumentInput) placement() (map[string]any, error) {
	placement := map[string]any{
		"cell_id": input.Cell, "package_id": input.Package, "member_id": input.Association, "version": input.Version,
	}
	for key, value := range map[string]string{
		"receipt_id": input.ReceiptID, "locator": input.Locator, "provider": input.Provider,
	} {
		if value != "" {
			placement[key] = value
		}
	}
	if input.MembershipRevision != "" {
		revision, err := strconv.Atoi(input.MembershipRevision)
		if err != nil || revision < 1 {
			return nil, errors.New("membership_revision must be a positive integer string")
		}
		placement["membership_revision"] = revision
	}
	return placement, nil
}

func (s *workspace) packageDocument(ctx context.Context, input packageDocumentInput) (packageDocumentResult, error) {
	sourcePath, err := input.sourcePath()
	if err != nil {
		return packageDocumentResult{}, err
	}
	placement, err := input.placement()
	if err != nil {
		return packageDocumentResult{}, err
	}
	inputHash, err := hex.DecodeString(input.SHA256)
	if err != nil || len(inputHash) != sha256.Size || hex.EncodeToString(inputHash) != input.SHA256 {
		return packageDocumentResult{}, errors.New("supply the lowercase SHA-256 recorded for the published member")
	}
	record := packageDocumentFile{BatchFileResult: BatchFileResult{
		Path: sourcePath, SHA256: input.SHA256, Status: "ingested",
	}}
	fail := func(message string) (packageDocumentResult, error) {
		record.Status, record.Error = "failed", message
		return packageDocumentResult{Files: []packageDocumentFile{record}}, nil
	}

	ext := strings.ToLower(path.Ext(input.Name))
	if !supportsBatchExtension(ext) {
		return fail("unsupported document format")
	}
	if len(input.Data) > base64.StdEncoding.EncodedLen(int(maxBatchDecodeBytes)) {
		return fail("published member exceeds the 128 MiB decode limit")
	}
	data, err := base64.StdEncoding.Strict().DecodeString(input.Data)
	if err != nil {
		return fail("published member bytes are not valid base64")
	}
	if int64(len(data)) > maxBatchDecodeBytes {
		return fail("published member exceeds the 128 MiB decode limit")
	}
	actual := sha256.Sum256(data)
	if hex.EncodeToString(actual[:]) != input.SHA256 {
		return fail("published member bytes do not match the pinned SHA-256")
	}
	if len(data) == 0 {
		return fail("empty file")
	}
	if err := ctx.Err(); err != nil {
		return packageDocumentResult{}, err
	}
	source := LoadedSource{Path: sourcePath, SHA256: input.SHA256, Size: int64(len(data))}
	if err := decodeBatchSource(ctx, &source, ext, data); err != nil {
		if ctxErr := ctx.Err(); ctxErr != nil {
			return packageDocumentResult{}, ctxErr
		}
		return fail(err.Error())
	}

	args := sourceArguments(source)
	args["placement"] = placement
	raw, err := s.call(ctx, "ingest_placed", args)
	if err != nil {
		if ctxErr := ctx.Err(); ctxErr != nil {
			return packageDocumentResult{}, ctxErr
		}
		return fail("could not save the placed source and extraction")
	}
	var saved struct {
		ID               string `json:"id"`
		Unchanged        bool   `json:"unchanged"`
		ExtractionID     string `json:"extraction_id"`
		ExtractionStatus string `json:"extraction_status"`
	}
	if err := json.Unmarshal(raw, &saved); err != nil || saved.ID == "" {
		return packageDocumentResult{}, errors.New("invalid placed source receipt")
	}
	if saved.Unchanged {
		record.Status = "unchanged"
	}
	record.SourceID = saved.ID
	record.ExtractionID = saved.ExtractionID
	record.ExtractionStatus = saved.ExtractionStatus
	return packageDocumentResult{Files: []packageDocumentFile{record}}, nil
}

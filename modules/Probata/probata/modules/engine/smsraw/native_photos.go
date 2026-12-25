package smsraw

import (
	"crypto/sha256"
	"errors"
	"fmt"
	"strconv"
	"time"

	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// nativePhotosRow persists the source's own interaction fields. The content
// owner is the owner of the referenced photo, not the author of the comment.
// Takeout's shared-album interaction records have no explicit sender or
// recipient identifiers; do not manufacture either from account or album names.
func nativePhotosRow(n NativeInput, r ProcessRequest, source, member string, _ *time.Location, ordinal int, rec parseonly.Record) (map[string]any, error) {
	if n.Format != parseonly.FormatGooglePhotosComments || n.ThreadKey != "" || rec.Status != parseonly.StatusParsed ||
		len(rec.Raw) == 0 || ordinal < 1 || rec.SourcePos != fmt.Sprintf("sharedAlbumComments[%d]", ordinal-1) ||
		rec.OccurredAt == nil || rec.Sender != "" || len(rec.Recipients) != 0 || len(rec.Participants) != 0 {
		return nil, errors.New("Google Photos interaction has invalid source provenance or invented participants")
	}
	if rec.Metadata["platform"] != "google_photos" || rec.Metadata["identity_resolution"] != "unresolved_missing_author_and_recipients" {
		return nil, errors.New("Google Photos interaction has inconsistent source metadata")
	}
	stamp, _ := rec.Metadata["creationTime"].(map[string]any)
	rawTimestamp, _ := stamp["timestamp"].(string)
	seconds, err := strconv.ParseInt(rawTimestamp, 10, 64)
	if err != nil || !rec.OccurredAt.Equal(time.Unix(seconds, 0)) {
		return nil, errors.New("Google Photos interaction has inconsistent source timestamp")
	}
	contentURL, _ := rec.Metadata["contentUrl"].(string)
	if contentURL == "" {
		return nil, errors.New("Google Photos interaction is missing the source content reference")
	}
	event, _ := rec.Metadata["event_type"].(string)
	liked, hasLiked := rec.Metadata["liked"].(bool)
	switch event {
	case "comment":
		if rec.Kind != "message" || rec.Content == "" {
			return nil, errors.New("Google Photos comment is missing source text")
		}
	case "reaction":
		if rec.Kind != "object" || rec.Content != "" || !hasLiked {
			return nil, errors.New("Google Photos reaction lacks a source flag")
		}
	default:
		return nil, errors.New("unknown Google Photos interaction")
	}
	row := map[string]any{
		"record_id": n.SHA256 + "_" + strconv.Itoa(ordinal), "record_hash": fmt.Sprintf("%x", sha256.Sum256(rec.Raw)),
		"platform": "google_photos", "format": n.Format, "element": event, "event_type": event,
		"direction": "unknown", "identity_resolution": rec.Metadata["identity_resolution"],
		"body": rec.Content, "content_url": contentURL,
		"date": strconv.FormatInt(rec.OccurredAt.UnixMilli(), 10), "date_sort": rec.OccurredAt.UnixMilli(),
		"raw_timestamp": rawTimestamp, "time_status": "source_epoch",
		"source_id": r.SourceID, "source_b2_address": source, "source_b2_version_id": r.VersionID,
		"source_sha256": n.SHA256, "source_position": rec.SourcePos, "ordinal": ordinal,
		"metadata": rec.Metadata, "native_record": rec, "attachment_references": rec.AttachmentReferences,
	}
	if owner, ok := rec.Metadata["contentOwnerName"].(string); ok {
		row["content_owner_name"] = owner
	}
	if hasLiked {
		row["liked"] = liked
	}
	if member != "" {
		row["archive_member"] = member
	}
	return row, nil
}

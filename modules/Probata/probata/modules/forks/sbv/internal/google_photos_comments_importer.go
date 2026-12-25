package internal

// Google Photos Takeout shared album interaction decoder. It is only a format
// parser: platform-owned import and custody sinks still supply all persistence.
import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const FormatGooglePhotosComments = "google-photos-comments-json"

type googlePhotosCommentsImporter struct{}

func (googlePhotosCommentsImporter) Format() string { return FormatGooglePhotosComments }
func (googlePhotosCommentsImporter) Priority() int  { return 820 }
func (googlePhotosCommentsImporter) Detect(head []byte, filename string) bool {
	if !strings.EqualFold(filepath.Ext(filename), ".json") {
		return false
	}
	return openGooglePhotosCommentsArray(bufio.NewReader(bytes.NewReader(head))) == nil
}

// The observed Takeout envelope has exactly one member, sharedAlbumComments.
// Reject a different envelope instead of looking for a similarly named nested
// key in arbitrary JSON. Each record's original bytes are retained verbatim.
func openGooglePhotosCommentsArray(r *bufio.Reader) error {
	b, err := googlePhotosNonSpace(r)
	if err != nil || b != '{' {
		return fmt.Errorf("Google Photos comments missing root object")
	}
	b, err = googlePhotosNonSpace(r)
	if err != nil || b != '"' {
		return fmt.Errorf("Google Photos comments missing root key")
	}
	key := []byte(`sharedAlbumComments"`)
	for _, want := range key {
		b, err = r.ReadByte()
		if err != nil || b != want {
			return fmt.Errorf("Google Photos comments has unexpected root key")
		}
	}
	if err := consumeJSONColonAndArray(r); err != nil {
		return fmt.Errorf("Google Photos comments malformed array: %w", err)
	}
	return nil
}

func googlePhotosNonSpace(r *bufio.Reader) (byte, error) {
	for {
		b, err := r.ReadByte()
		if err != nil || !isJSONSpace(b) {
			return b, err
		}
	}
}

func (googlePhotosCommentsImporter) Run(sink ImportSink, r *bufio.Reader) error {
	return runGooglePhotosComments(sink, r, maxRawRecordBytes)
}

func runGooglePhotosComments(sink ImportSink, r *bufio.Reader, limit int) error {
	if err := openGooglePhotosCommentsArray(r); err != nil {
		return err
	}
	first, err := googlePhotosNonSpace(r)
	if err != nil {
		return err
	}
	for index := 0; first != ']'; index++ {
		pos := fmt.Sprintf("sharedAlbumComments[%d]", index)
		if first != '{' {
			return fmt.Errorf("Google Photos comments %s must be an object", pos)
		}
		raw, h2, rawSize, overflow, err := readExactJSONObject(r, first, limit)
		if err != nil {
			return fmt.Errorf("Google Photos comments %s: %w", pos, err)
		}
		if overflow {
			if err := sink.RejectHashed(pos, "Google Photos comment exceeds record size bound", h2, RecordHashCanonRawV1, rawSize); err != nil {
				return err
			}
		} else if rec, err := projectGooglePhotosComment(raw, pos); err != nil {
			if err := sink.Reject(pos, err.Error(), raw, true); err != nil {
				return err
			}
		} else if err := sink.Record(rec); err != nil {
			return err
		}
		first, err = googlePhotosNonSpace(r)
		if err != nil {
			return err
		}
		if first == ']' {
			break
		}
		if first != ',' {
			return fmt.Errorf("Google Photos comments missing array separator")
		}
		first, err = googlePhotosNonSpace(r)
		if err != nil || first != '{' {
			return fmt.Errorf("Google Photos comments missing object after array separator")
		}
	}
	b, err := googlePhotosNonSpace(r)
	if err != nil || b != '}' {
		return fmt.Errorf("Google Photos comments missing root closure")
	}
	if _, err := googlePhotosNonSpace(r); err != io.EOF {
		return fmt.Errorf("Google Photos comments unexpected trailing bytes")
	}
	return nil
}

func projectGooglePhotosComment(raw []byte, pos string) (*SourceRecord, error) {
	var obj map[string]interface{}
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	if err := dec.Decode(&obj); err != nil {
		return nil, fmt.Errorf("invalid Google Photos interaction object")
	}
	contentURL, _ := obj["contentUrl"].(string)
	if contentURL == "" {
		return nil, fmt.Errorf("Google Photos interaction missing content URL")
	}
	stamp, _ := obj["creationTime"].(map[string]interface{})
	timestamp, _ := stamp["timestamp"].(string)
	seconds, err := strconv.ParseInt(timestamp, 10, 64)
	if err != nil {
		return nil, fmt.Errorf("Google Photos interaction missing valid epoch-second timestamp")
	}
	occurred := time.Unix(seconds, 0).UTC()
	body, textOK := obj["text"].(string)
	_, likedOK := obj["liked"].(bool)
	kind, event := KindObject, "reaction"
	if textOK && body != "" {
		kind, event = KindMessage, "comment"
	} else if !likedOK {
		return nil, fmt.Errorf("Google Photos interaction missing comment text or reaction flag")
	}
	// contentOwnerName identifies the referenced photo's owner, not the
	// commenter. Takeout does not explicitly identify the author or recipients.
	// Leave those identities unset; do not infer the owner from the account
	// that happens to hold a copy of this export.
	obj["platform"] = "google_photos"
	obj["format"] = "shared-album-comments-json"
	obj["event_type"] = event
	obj["identity_resolution"] = "unresolved_missing_author_and_recipients"
	return &SourceRecord{
		Kind: kind, SourcePos: pos, Raw: raw, RawCanon: RecordHashCanonRawV1,
		OccurredAt: &occurred, Content: body, Metadata: obj,
	}, nil
}

func init() { RegisterImporter(googlePhotosCommentsImporter{}) }

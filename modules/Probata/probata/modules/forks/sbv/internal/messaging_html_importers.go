package internal

// Byline amendment: Codex · GPT-5 · 2026-08-18 (combined-change hygiene).

import (
	"bufio"
	"bytes"
	"encoding/base64"
	"fmt"
	"io"
	"path/filepath"
	"regexp"
	"strings"
	"time"

	"golang.org/x/net/html"
)

type imessageHTMLImporter struct{}
type facebookHTMLImporter struct{}

func (imessageHTMLImporter) Format() string { return FormatIMessageHTML }
func (imessageHTMLImporter) Priority() int  { return 640 }
func (imessageHTMLImporter) Detect(head []byte, filename string) bool {
	if !htmlExtension(filename) {
		return false
	}
	s := strings.ToLower(string(head))
	stock := htmlHasClassPrefix(s, "message") &&
		(htmlHasClassPrefix(s, "sent") || htmlHasClassPrefix(s, "received")) &&
		(htmlHasClassPrefix(s, "timestamp") || htmlHasClassPrefix(s, "sender"))
	owner := htmlHasClassPrefix(s, "bubble from-me") || htmlHasClassPrefix(s, "bubble from-them")
	return stock || owner
}
func (imessageHTMLImporter) Run(sink ImportSink, r *bufio.Reader) error {
	return runHTMLRecords(sink, r, "imessage")
}

func (facebookHTMLImporter) Format() string { return FormatFacebookHTML }
func (facebookHTMLImporter) Priority() int  { return 630 }
func (facebookHTMLImporter) Detect(head []byte, filename string) bool {
	if !htmlExtension(filename) {
		return false
	}
	s := strings.ToLower(string(head))
	if strings.Contains(s, `_a6-g`) && strings.Contains(s, `_a6-h`) {
		return true
	}
	return htmlHasClassPrefix(s, "message") && htmlHasClassPrefix(s, "meta") &&
		!htmlHasClassPrefix(s, "sent") && !htmlHasClassPrefix(s, "received")
}

// htmlHasClassPrefix reports whether the head declares a class attribute whose
// value starts with prefix, under either quoting style. Real exports use single
// quotes as readily as double, and matching only `class="` made detection
// silently claim nothing for a perfectly valid export.
func htmlHasClassPrefix(lowerHead, prefix string) bool {
	return strings.Contains(lowerHead, `class="`+prefix) ||
		strings.Contains(lowerHead, `class='`+prefix) ||
		strings.Contains(lowerHead, `class=`+prefix)
}
func (facebookHTMLImporter) Run(sink ImportSink, r *bufio.Reader) error {
	return runHTMLRecords(sink, r, "facebook")
}

func htmlExtension(filename string) bool {
	ext := strings.ToLower(filepath.Ext(filename))
	return ext == ".html" || ext == ".htm"
}

type htmlCapture struct {
	raw      []byte
	pos      string
	start    int64
	end      int64
	depth    int
	linger   bool
	section  bool
	overflow bool
	unclosed bool
}

// runHTMLRecords tokenizes the document incrementally and builds at most one
// bounded logical message fragment. It never constructs a whole-file DOM and
// never resolves src/href resources. Owner-custom iMessage bubbles and Facebook
// cards linger through their following metadata/attachment sibling.
//
// Every element, text, comment and doctype the source holds outside a record
// (the page head and title, the export's container elements, text between
// records) is kept in order and attached to the next record that projects, as
// Metadata["PrecedingElements"]; content after the last record has no record
// to ride on and is only in the source bytes. Bounded by the same per-record
// limit as a record's raw span. Raw-first rule (owner 2026-11-21 00:51);
// Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes).
func runHTMLRecords(sink ImportSink, r io.Reader, platform string) error {
	z := html.NewTokenizer(r)
	var current *htmlCapture
	recordNo := 0
	var offset int64
	var pageHead []byte
	var preceding []map[string]interface{}
	precedingBytes := 0
	flush := func() error {
		if current == nil {
			return nil
		}
		recordNo++
		var source map[string]interface{}
		if platform == "facebook" {
			source = map[string]interface{}{
				"byte_start": current.start, "byte_end": current.end,
				"byte_complete": !current.overflow,
			}
			if recordNo == 1 {
				source["page_envelope"] = facebookHTMLPageEnvelope(pageHead, current.start, preceding)
				pageHead = nil
			}
		}
		if current.overflow {
			if source != nil {
				metadata := map[string]interface{}{"platform": "facebook", "format": "html", "MessengerSource": source}
				return rejectMessengerRecord(sink, current.pos, "HTML logical record exceeds size bound", current.raw, false, metadata)
			}
			return sink.Reject(current.pos, "HTML logical record exceeds size bound", current.raw, false)
		}
		rec, err := projectHTMLRecord(current.raw, current.pos, platform)
		if source != nil {
			metadata := map[string]interface{}{"platform": "facebook", "format": "html"}
			if rec != nil {
				metadata = rec.Metadata
				if writtenOffset := facebookHTMLWrittenOffset(metadata); writtenOffset != "" {
					source["written_time_offset"] = writtenOffset
					if envelope, ok := source["page_envelope"].(map[string]interface{}); ok {
						envelope["written_time_offset"] = writtenOffset
					}
				}
			}
			metadata["MessengerSource"] = source
			if current.unclosed {
				err = fmt.Errorf("unclosed Facebook HTML logical record")
			}
			if err != nil {
				return rejectMessengerRecord(sink, current.pos, err.Error(), current.raw, true, metadata)
			}
		}
		if err != nil {
			return sink.Reject(current.pos, err.Error(), current.raw, true)
		}
		if len(preceding) > 0 {
			rec.Metadata["PrecedingElements"] = preceding
			preceding, precedingBytes = nil, 0
		}
		return sink.Record(rec)
	}

	for {
		tt := z.Next()
		if tt == html.ErrorToken {
			if err := z.Err(); err != nil && err != io.EOF {
				return fmt.Errorf("tokenize HTML: %w", err)
			}
			if platform == "facebook" && current != nil {
				// The tokenizer can consume a partial final tag before EOF.
				current.addRaw(z.Raw())
				current.unclosed = current.depth > 0
			}
			return flush()
		}
		raw := append([]byte(nil), z.Raw()...)
		start := offset
		offset += int64(len(raw))
		tok := z.Token()
		isTarget, linger := htmlRecordStart(tok, tt, platform)
		// depth is signed and relative to the record's own start tag, so a new
		// target at depth <= 0 is at or above the open record's level and must
		// flush it. Exports that wrap each bubble in an unclassed <div> leave
		// depth negative after the wrapper closes; clamping it at zero used to
		// swallow every later bubble into the first record.
		newFacebookCard := platform == "facebook" && isTarget && tokenClassSet(tok)["_a6-g"]
		if current != nil && (newFacebookCard || (current.linger && current.depth <= 0 && isTarget)) {
			current.unclosed = newFacebookCard && current.depth > 0
			if err := flush(); err != nil {
				return err
			}
			current = nil
		}
		if current == nil && isTarget {
			current = &htmlCapture{
				pos: fmt.Sprintf("html-record:%d", recordNo+1), start: start, end: start,
				linger: linger, section: tok.Data == "section",
			}
		}
		if current == nil {
			if platform == "facebook" && recordNo == 0 {
				if len(pageHead)+len(raw) > maxRawRecordBytes {
					return fmt.Errorf("Facebook HTML page header exceeds %d-byte bound", maxRawRecordBytes)
				}
				pageHead = append(pageHead, raw...)
			}
			if item := htmlTokenItem(tok, tt); item != nil && precedingBytes+len(raw) <= maxRawRecordBytes {
				preceding = append(preceding, item)
				precedingBytes += len(raw)
			}
			continue
		}
		current.addRaw(raw)
		// A section has an explicit closing tag. Count nested sections only
		// so a void element inside the record cannot hide that boundary.
		if (!current.section || tok.Data == "section") && (platform != "facebook" || !isHTMLVoidElement(tok.Data)) {
			switch tt {
			case html.StartTagToken:
				current.depth++
			case html.EndTagToken:
				current.depth--
			}
		}
		if current.depth == 0 && !current.linger {
			if err := flush(); err != nil {
				return err
			}
			current = nil
		}
	}
}

func (c *htmlCapture) addRaw(raw []byte) {
	c.end += int64(len(raw))
	if c.overflow {
		return
	}
	remaining := maxRawRecordBytes - len(c.raw)
	if len(raw) > remaining {
		raw = raw[:remaining]
		c.overflow = true
	}
	c.raw = append(c.raw, raw...)
}

func facebookHTMLPageEnvelope(raw []byte, end int64, elements []map[string]interface{}) map[string]interface{} {
	envelope := map[string]interface{}{
		"byte_start": int64(0), "byte_end": end,
		"raw_base64": base64.StdEncoding.EncodeToString(raw), "elements": elements,
	}
	if root, err := html.Parse(bytes.NewReader(raw)); err == nil {
		if title := nodeText(findFirstTag(root, "title")); title != "" {
			envelope["title_original"] = title
		}
	}
	return envelope
}

func isHTMLVoidElement(tag string) bool {
	switch tag {
	case "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr":
		return true
	default:
		return false
	}
}

var facebookWrittenOffset = regexp.MustCompile(`[0-9:[:space:]](Z|[+-][0-9]{2}:?[0-9]{2})$`)

func facebookHTMLWrittenOffset(metadata map[string]interface{}) string {
	for _, field := range []string{"timestamp_datetime_original", "raw_timestamp"} {
		if timestamp, ok := metadata[field].(string); ok {
			if parts := facebookWrittenOffset.FindStringSubmatch(strings.TrimSpace(timestamp)); len(parts) > 0 {
				return parts[1]
			}
		}
	}
	return ""
}

func htmlRecordStart(tok html.Token, tt html.TokenType, platform string) (bool, bool) {
	if tt != html.StartTagToken {
		return false, false
	}
	// Newer Messenger exports put the entire record, including its footer,
	// inside a section. The older div form still needs its sibling metadata.
	if platform == "facebook" && tok.Data == "section" {
		return tokenClassSet(tok)["_a6-g"], false
	}
	if tok.Data != "div" {
		return false, false
	}
	classes := tokenClassSet(tok)
	if platform == "google-voice" {
		return classes["message"] || classes["haudio"], false
	}
	if platform == "facebook" {
		if classes["_a6-g"] {
			return true, true
		}
		return classes["message"], false
	}
	if classes["bubble"] && (classes["from-me"] || classes["from-them"]) {
		return true, true
	}
	return classes["message"] || classes["announcement"], false
}

// projectHTMLRecord parses one record's exact raw span and projects it for its
// platform. Every projection also carries Metadata["Elements"]: every element
// of the record with its tag and every attribute under its source name, and
// every text and comment, in document order (htmlSourceItems), so no field of
// the record is lost to the typed projection. Elements added by Claude Code ·
// Opus 5.5 · 2026-11-21 (task sbvroutes; owner "every goddamn field").
func projectHTMLRecord(raw []byte, pos, platform string) (*SourceRecord, error) {
	root, err := html.Parse(bytes.NewReader(raw))
	if err != nil || root == nil {
		return nil, fmt.Errorf("invalid HTML record")
	}
	var rec *SourceRecord
	switch platform {
	case "facebook":
		rec, err = projectFacebookHTML(root, raw, pos)
	case "google-voice":
		rec, err = projectGoogleVoiceHTML(root, raw, pos)
	default:
		rec, err = projectIMessageHTML(root, raw, pos)
	}
	if rec == nil {
		return nil, err
	}
	rec.Metadata["Elements"] = htmlSourceItems(root)
	return rec, err
}

// htmlSourceItems lists every source item of a parsed record in document
// order: an element as {"Tag", "Attributes"} (attribute names as the HTML
// parser reports them, which lower-cases them; a namespaced attribute is
// "namespace:name"), a non-blank text node as {"Text"} with its exact
// decoded text, and a comment as {"Comment"}. The html/head/body wrappers the
// parser adds around a fragment are not source items and are skipped.
// Inputs: the parsed record. Outputs: the items. Effects: none.
func htmlSourceItems(root *html.Node) []map[string]interface{} {
	items := make([]map[string]interface{}, 0)
	var walk func(*html.Node, bool)
	walk = func(node *html.Node, wrapper bool) {
		if !wrapper {
			if item := htmlNodeItem(node); item != nil {
				items = append(items, item)
			}
		}
		for child := node.FirstChild; child != nil; child = child.NextSibling {
			childWrapper := child.Type == html.ElementNode && (child.Data == "html" || child.Data == "head" || child.Data == "body") && child.Parent != nil && (child.Parent.Type == html.DocumentNode || (child.Parent.Type == html.ElementNode && child.Parent.Data == "html"))
			walk(child, childWrapper)
		}
	}
	walk(root, true)
	return items
}

// htmlNodeItem converts one parsed node into its source item, or nil for a
// node that carries nothing (a blank text node, the document node).
func htmlNodeItem(node *html.Node) map[string]interface{} {
	switch node.Type {
	case html.ElementNode:
		return map[string]interface{}{"Tag": node.Data, "Attributes": htmlAttributes(node.Attr)}
	case html.TextNode:
		if strings.TrimSpace(node.Data) == "" {
			return nil
		}
		return map[string]interface{}{"Text": node.Data}
	case html.CommentNode:
		return map[string]interface{}{"Comment": node.Data}
	case html.DoctypeNode:
		return map[string]interface{}{"Doctype": node.Data}
	}
	return nil
}

// htmlTokenItem converts one token seen outside any record into its source
// item, or nil for an end tag or blank text.
func htmlTokenItem(tok html.Token, tt html.TokenType) map[string]interface{} {
	switch tt {
	case html.StartTagToken, html.SelfClosingTagToken:
		return map[string]interface{}{"Tag": tok.Data, "Attributes": htmlAttributes(tok.Attr)}
	case html.TextToken:
		if strings.TrimSpace(tok.Data) == "" {
			return nil
		}
		return map[string]interface{}{"Text": tok.Data}
	case html.CommentToken:
		return map[string]interface{}{"Comment": tok.Data}
	case html.DoctypeToken:
		return map[string]interface{}{"Doctype": tok.Data}
	}
	return nil
}

// htmlAttributes maps every attribute to its value under its source name.
func htmlAttributes(attrs []html.Attribute) map[string]string {
	out := make(map[string]string, len(attrs))
	for _, attr := range attrs {
		key := attr.Key
		if attr.Namespace != "" {
			key = attr.Namespace + ":" + attr.Key
		}
		out[key] = attr.Val
	}
	return out
}

func projectFacebookHTML(root *html.Node, raw []byte, pos string) (*SourceRecord, error) {
	sender, content, timestamp, layout := "", "", "", "legacy"
	var timestampNode *html.Node
	var occurredAt *time.Time
	if card := findNodeClass(root, "_a6-g"); card != nil {
		layout = "card"
		sender = nodeText(findNodeClass(card, "_a6-h"))
		content = nodeText(findNodeClass(card, "_a6-p"))
		if card.Data == "section" {
			timestampNode = findNodeClass(card, "_a6-o")
			timestamp = nodeText(timestampNode)
			// A local display time alone cannot identify an instant. Preserve
			// the source timestamp until the export's offset is established.
			if parsed, err := time.Parse(time.RFC3339Nano, timestamp); err == nil {
				utc := parsed.UTC()
				occurredAt = &utc
			}
		} else {
			timestampNode = findNodeClass(root, "_a72d")
			timestamp = nodeText(timestampNode)
			occurredAt = parseMessagingTime(timestamp)
		}
	} else if message := findNodeClass(root, "message"); message != nil {
		timestampNode = findNodeClass(message, "meta")
		meta := nodeText(timestampNode)
		content = nodeText(findFirstTag(message, "p"))
		sender, timestamp = splitSenderTimestamp(meta)
		occurredAt = parseMessagingTime(timestamp)
	}
	attachmentMetadata, attachmentRefs := collectAttachmentLinks(root, "facebook")
	if content == "" && len(attachmentRefs) > 0 {
		content = fmt.Sprintf("[%d attachment(s)]", len(attachmentRefs))
	}
	role, direction := sender, "inbound"
	if strings.EqualFold(sender, "me") || strings.EqualFold(sender, "you") {
		direction = "outbound"
	}
	actualSender := sender
	recipients := []SourceParty{{Identity: "self", Role: "to"}}
	if direction == "outbound" {
		actualSender, recipients = "self", nil
	}
	metadata := map[string]interface{}{
		"platform": "facebook", "format": "html", "layout": layout,
		"direction": direction, "sender_label": sender, "raw_timestamp": timestamp,
		"msg_type": facebookMessageType(content), "attachments": attachmentMetadata,
	}
	if timestampNode != nil {
		if element := findFirstTag(timestampNode, "time"); element != nil {
			if datetime := htmlAttributes(element.Attr)["datetime"]; datetime != "" {
				metadata["timestamp_datetime_original"] = datetime
				if parsed, err := time.Parse(time.RFC3339Nano, datetime); err == nil {
					utc := parsed.UTC()
					occurredAt = &utc
				}
			}
		}
	}
	rec := &SourceRecord{Kind: KindMessage, SourcePos: pos, Raw: raw, RawCanon: RecordHashCanonRawV1,
		OccurredAt: occurredAt, Participants: uniqueStrings("self", role), Sender: actualSender, Recipients: recipients, Content: content,
		Metadata: metadata, AttachmentReferences: attachmentRefs}
	if sender == "" || content == "" {
		return rec, fmt.Errorf("Facebook message missing sender or content/attachment")
	}
	return rec, nil
}

func projectIMessageHTML(root *html.Node, raw []byte, pos string) (*SourceRecord, error) {
	if bubble := findNodeClass(root, "bubble"); bubble != nil && (hasNodeClass(bubble, "from-me") || hasNodeClass(bubble, "from-them")) {
		outbound := hasNodeClass(bubble, "from-me")
		content := nodeText(bubble)
		meta := nodeText(findNodeClass(root, "meta"))
		sender, timestamp := splitSenderTimestamp(meta)
		if sender == "" {
			if outbound {
				sender = "Me"
			} else {
				sender = "Unknown"
			}
		}
		attachments, attachmentRefs := collectAttachmentLinks(root, "imessage")
		if content == "" && len(attachments) > 0 {
			content = fmt.Sprintf("[%d attachment(s)]", len(attachments))
		}
		role, direction := sender, "inbound"
		if outbound {
			role, direction = ownerRole, "outbound"
		}
		actualSender := sender
		recipients := []SourceParty{{Identity: "self", Role: "to"}}
		if outbound {
			actualSender, recipients = "self", nil
		}
		return &SourceRecord{Kind: classifyMessageContent(content), SourcePos: pos, Raw: raw, RawCanon: RecordHashCanonRawV1,
			OccurredAt: parseMessagingTime(timestamp), Participants: uniqueStrings("self", role), Sender: actualSender, Recipients: recipients, Content: content,
			Metadata: map[string]interface{}{"platform": "imessage", "format": "html", "variant": "owner-custom",
				"direction": direction, "sender_label": sender, "raw_timestamp": timestamp, "attachments": attachments},
			AttachmentReferences: attachmentRefs}, nil
	}
	if ann := findNodeClass(root, "announcement"); ann != nil {
		timestamp := nodeText(findNodeClass(ann, "timestamp"))
		content := strings.TrimSpace(strings.TrimPrefix(nodeText(ann), timestamp))
		return &SourceRecord{Kind: "event", SourcePos: pos, Raw: raw, RawCanon: RecordHashCanonRawV1,
			OccurredAt: parseMessagingTime(timestamp), Content: content,
			Metadata: map[string]interface{}{"platform": "imessage", "format": "html", "kind": "announcement", "raw_timestamp": timestamp}}, nil
	}
	message := findNodeClass(root, "message")
	if message == nil {
		return nil, fmt.Errorf("iMessage record missing message container")
	}
	inner := findNodeClass(message, "sent")
	outbound := inner != nil
	if inner == nil {
		inner = findNodeClass(message, "received")
	}
	if inner == nil {
		return nil, fmt.Errorf("iMessage message missing sent/received container")
	}
	timestamp := nodeText(findNodeClass(inner, "timestamp"))
	sender := nodeText(findNodeClass(inner, "sender"))
	if sender == "" {
		if outbound {
			sender = "Me"
		} else {
			sender = "Unknown"
		}
	}
	parts := findNodesClass(inner, "bubble")
	texts := make([]string, 0, len(parts))
	for _, part := range parts {
		if text := nodeText(part); text != "" {
			texts = append(texts, text)
		}
	}
	content := strings.Join(texts, "\n")
	attachments, attachmentRefs := collectAttachmentLinks(inner, "imessage")
	if content == "" && len(attachments) > 0 {
		content = fmt.Sprintf("[%d attachment(s)]", len(attachments))
	}
	role, direction := sender, "inbound"
	if outbound {
		role, direction = ownerRole, "outbound"
	}
	actualSender := sender
	recipients := []SourceParty{{Identity: "self", Role: "to"}}
	if outbound {
		actualSender, recipients = "self", nil
	}
	return &SourceRecord{Kind: classifyMessageContent(content), SourcePos: pos, Raw: raw, RawCanon: RecordHashCanonRawV1,
		OccurredAt: parseMessagingTime(timestamp), Participants: uniqueStrings("self", role), Sender: actualSender, Recipients: recipients, Content: content,
		Metadata: map[string]interface{}{"platform": "imessage", "format": "html", "direction": direction,
			"sender_label": sender, "raw_timestamp": timestamp, "attachments": attachments},
		AttachmentReferences: attachmentRefs}, nil
}

func tokenClassSet(tok html.Token) map[string]bool {
	out := make(map[string]bool)
	for _, attr := range tok.Attr {
		if attr.Key == "class" {
			for _, class := range strings.Fields(attr.Val) {
				out[class] = true
			}
		}
	}
	return out
}

func hasNodeClass(node *html.Node, class string) bool {
	if node == nil {
		return false
	}
	for _, attr := range node.Attr {
		if attr.Key == "class" {
			for _, candidate := range strings.Fields(attr.Val) {
				if candidate == class {
					return true
				}
			}
		}
	}
	return false
}

func findNodeClass(root *html.Node, class string) *html.Node {
	if root == nil {
		return nil
	}
	if hasNodeClass(root, class) {
		return root
	}
	for child := root.FirstChild; child != nil; child = child.NextSibling {
		if found := findNodeClass(child, class); found != nil {
			return found
		}
	}
	return nil
}

func findNodesClass(root *html.Node, class string) []*html.Node {
	out := make([]*html.Node, 0)
	var walk func(*html.Node)
	walk = func(node *html.Node) {
		if hasNodeClass(node, class) {
			out = append(out, node)
		}
		for child := node.FirstChild; child != nil; child = child.NextSibling {
			walk(child)
		}
	}
	walk(root)
	return out
}

func findFirstTag(root *html.Node, tag string) *html.Node {
	if root == nil {
		return nil
	}
	if root.Type == html.ElementNode && root.Data == tag {
		return root
	}
	for child := root.FirstChild; child != nil; child = child.NextSibling {
		if found := findFirstTag(child, tag); found != nil {
			return found
		}
	}
	return nil
}

func nodeText(root *html.Node) string {
	if root == nil {
		return ""
	}
	parts := make([]string, 0)
	var walk func(*html.Node)
	walk = func(node *html.Node) {
		if node.Type == html.TextNode {
			if text := strings.TrimSpace(node.Data); text != "" {
				parts = append(parts, text)
			}
		}
		for child := node.FirstChild; child != nil; child = child.NextSibling {
			walk(child)
		}
	}
	walk(root)
	return strings.Join(parts, " ")
}

func splitSenderTimestamp(meta string) (string, string) {
	for _, sep := range []string{" - ", " – ", " — "} {
		if i := strings.LastIndex(meta, sep); i > 0 {
			return strings.TrimSpace(meta[:i]), strings.TrimSpace(meta[i+len(sep):])
		}
	}
	return "", ""
}

func collectAttachmentLinks(root *html.Node, platform string) ([]map[string]interface{}, []AttachmentReference) {
	out := make([]map[string]interface{}, 0)
	refs := make([]AttachmentReference, 0)
	var walk func(*html.Node)
	walk = func(node *html.Node) {
		if node.Type == html.ElementNode {
			uri := ""
			for _, attr := range node.Attr {
				if attr.Key == "href" || attr.Key == "src" {
					uri = attr.Val
				}
			}
			if uri != "" && (hasNodeClass(node, "attachment") || hasNodeClass(node, "attachment-link") ||
				node.Data == "img" || node.Data == "video" || node.Data == "audio") {
				ref := newAttachmentReference(node.Data, uri, nodeText(node))
				if platform == "imessage" {
					ref = newIMessageAttachmentReference(node.Data, uri, nodeText(node))
				}
				out = append(out, attachmentReferenceMetadata(ref))
				refs = append(refs, ref)
			}
		}
		for child := node.FirstChild; child != nil; child = child.NextSibling {
			walk(child)
		}
	}
	walk(root)
	return out, refs
}

func classifyMessageContent(content string) string {
	lower := strings.ToLower(content)
	if strings.Contains(lower, "call") && (strings.Contains(lower, "facetime") || strings.Contains(lower, "missed") || strings.Contains(lower, "incoming") || strings.Contains(lower, "outgoing")) {
		return KindCall
	}
	return KindMessage
}

func facebookMessageType(content string) string {
	lower := strings.ToLower(content)
	for _, marker := range []string{"sent a photo", "sent a video", "sent an attachment", "shared a file"} {
		if strings.Contains(lower, marker) {
			return "media"
		}
	}
	for _, marker := range []string{"shared a link", "sent a post", "shared a post"} {
		if strings.Contains(lower, marker) {
			return "share"
		}
	}
	return "text"
}

func init() {
	RegisterImporter(imessageHTMLImporter{})
	RegisterImporter(facebookHTMLImporter{})
}

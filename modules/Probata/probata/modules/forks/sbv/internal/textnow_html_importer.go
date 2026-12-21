package internal

import (
	"bufio"
	"bytes"
	"fmt"
	"io"
	"regexp"
	"strings"
	"time"

	"golang.org/x/net/html"
)

// TextNow exports have no record containers: double breaks separate stamped
// entries. Token raw bytes retain repeated entries and their source positions.
type textNowHTMLImporter struct{}

var textNowHeader = regexp.MustCompile(`^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC - ([^\r\n:]+):[ \t]*`)

func (textNowHTMLImporter) Format() string { return FormatTextNowHTML }
func (textNowHTMLImporter) Priority() int  { return 860 }
func (textNowHTMLImporter) Detect(head []byte, filename string) bool {
	text := strings.TrimSpace(string(head))
	return strings.HasPrefix(strings.ToLower(text), "<html>") && textNowHeader.MatchString(text[len("<html>"):])
}

func (textNowHTMLImporter) Run(sink ImportSink, r *bufio.Reader) error {
	z := html.NewTokenizer(r)
	var raw bytes.Buffer
	var stamp, label string
	var start, offset int64
	ordinal, breaks := 0, 2
	flush := func() error {
		if raw.Len() == 0 {
			return nil
		}
		ordinal++
		fragment := append([]byte(nil), raw.Bytes()...)
		match := textNowHeader.FindSubmatchIndex(fragment)
		if match == nil {
			return fmt.Errorf("TextNow record %d missing header", ordinal)
		}
		root, err := html.Parse(bytes.NewReader(fragment[match[1]:]))
		if err != nil {
			return err
		}
		occurred, err := time.Parse("2006-01-02 15:04", stamp)
		if err != nil {
			return fmt.Errorf("TextNow record %d: %w", ordinal, err)
		}
		direction, sender := "inbound", label
		if label == "You" {
			direction, sender = "outbound", "self"
		}
		refs := []AttachmentReference{}
		var walk func(*html.Node)
		walk = func(n *html.Node) {
			if n.Type == html.ElementNode && n.Data == "a" {
				for _, a := range n.Attr {
					if a.Key == "href" {
						refs = append(refs, newAttachmentReference("link", a.Val, nodeText(n)))
					}
				}
			}
			for c := n.FirstChild; c != nil; c = c.NextSibling {
				walk(c)
			}
		}
		walk(root)
		return sink.Record(&SourceRecord{
			Kind: KindMessage, SourcePos: fmt.Sprintf("record %d bytes %d-%d", ordinal, start, start+int64(len(fragment))),
			Raw: fragment, RawCanon: RecordHashCanonRawV1, RawByteStart: &start,
			OccurredAt: &occurred, Sender: sender, Content: nodeText(root),
			Metadata: map[string]interface{}{"platform": "textnow", "format": "html", "direction": direction,
				"sender_label": label, "raw_timestamp": stamp + " UTC"},
			AttachmentReferences: refs,
		})
	}
	for {
		kind := z.Next()
		if kind == html.ErrorToken {
			if z.Err() != io.EOF {
				return z.Err()
			}
			return flush()
		}
		part := append([]byte(nil), z.Raw()...)
		at := offset
		offset += int64(len(part))
		if kind == html.TextToken && breaks >= 2 {
			if h := textNowHeader.FindSubmatch(part); h != nil {
				if err := flush(); err != nil {
					return err
				}
				raw.Reset()
				start, stamp, label = at, string(h[1]), string(h[2])
			}
		}
		if stamp != "" {
			if raw.Len()+len(part) > maxRawRecordBytes {
				return fmt.Errorf("TextNow record exceeds raw record limit")
			}
			// The document close is outside the last logical message span.
			if !(kind == html.EndTagToken && strings.EqualFold(z.Token().Data, "html")) {
				raw.Write(part)
			}
		}
		if kind == html.StartTagToken || kind == html.SelfClosingTagToken {
			if z.Token().Data == "br" {
				breaks++
				continue
			}
		}
		if kind == html.TextToken && strings.TrimSpace(string(part)) != "" {
			breaks = 0
		}
	}
}

func init() { RegisterImporter(textNowHTMLImporter{}) }

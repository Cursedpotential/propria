package intakeview

import (
	"context"
	"net/http"
	"net/url"
	"path"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/lowcarbdev/sbv/pkg/smsaddress"
)

// Locator is the stored ArtifactLocator of an attachment or raw record.
type Locator struct {
	StorageClass string
	URI          string
	ContentHash  string
	RelativePath string
	VersionID    string
}

// Attachment is one stored decoded child of a record (parseonly.Attachment on the wire).
type Attachment struct {
	AttachmentOrdinal uint64
	SourceAssociation string
	ParentSourcePos   string
	OriginalName      string
	MIME              string
	DigestSHA256      string
	ByteCount         int64
	ConversionStatus  string
	ConversionError   string
	Locator           Locator
}

// wireRecord is the stored native.sbv_record (parseonly.Record JSON), minus Raw,
// which stays in Intake and is not needed to display a message.
type wireRecord struct {
	Status               string
	StatusReason         string
	Kind                 string
	SourcePos            string
	OccurredAt           *time.Time
	Participants         []string
	Sender               string
	Recipients           []map[string]any
	Content              string
	Metadata             map[string]any
	RawLocator           *Locator
	Attachments          []Attachment
	AttachmentReferences []map[string]any
	AttachmentFailures   []map[string]any
}

// Record is one stored message record held for display, with its conversation key.
type Record struct {
	Ordinal    int64
	NativeID   string
	Kind       string
	Key        string
	OccurredAt *time.Time
	Wire       wireRecord
}

// Thread is every message record of one conversation key, in display order.
type Thread struct {
	Key          string
	Records      []*Record
	ContactName  string
	Participants []string
	MMSCount     int
}

// Generation is an Intake conversation directory with source positions for its messages.
type Generation struct {
	Pins          Pins
	MatterID      string
	GenerationKey string
	B2VersionID   *string
	SourceKind    string
	SourceName    string
	ParserID      string
	ParserVersion string
	Records       int
	KindCounts    map[string]int
	OwnLines      []string
	Threads       map[string]*Thread
	byOrdinal     map[int64]*Record
	loadedAt      time.Time
}

// Thread returns one conversation by key, or nil.
func (g *Generation) Thread(key string) *Thread { return g.Threads[key] }

// Record returns one message record by ordinal, or nil.
func (g *Generation) Record(ordinal int64) *Record { return g.byOrdinal[ordinal] }

func (g *Generation) isMessenger() bool {
	return g.ParserID == "sbv_streaming:facebook_messenger_json" || g.ParserID == "sbv_streaming:facebook_messenger_html"
}

func metaString(m map[string]any, key string) string {
	if v, ok := m[key].(string); ok {
		return v
	}
	return ""
}

// load groups the source directory. The stored message page is read only when opened.
func load(ctx context.Context, c *Client, pins Pins) (*Generation, error) {
	g := &Generation{Pins: pins, KindCounts: map[string]int{}, Threads: map[string]*Thread{}, byOrdinal: map[int64]*Record{}}
	g.OwnLines = []string{}
	seenLines := make(map[string]struct{})
	var directory []StoredRecord
	after := int64(-1)
	for first := true; ; first = false {
		page, err := c.Directory(ctx, pins, after)
		if err != nil {
			return nil, err
		}
		if first {
			g.MatterID = page.Source.MatterID
			g.B2VersionID = page.Source.ProviderVersionID
			g.SourceKind = page.Source.SourceKind
			if source, err := url.Parse(page.Source.SourceRef); err == nil && source.Path != "" {
				g.SourceName = path.Base(source.Path)
			}
			g.ParserID = page.Generation.ParserID
			g.ParserVersion = page.Generation.ParserVersion
			g.GenerationKey = GenerationKey(g.MatterID, pins)
		}
		for _, item := range page.Items {
			if item.Ordinal <= after {
				return nil, &UpstreamError{Status: http.StatusConflict, Detail: "the reader returned records out of ordinal order"}
			}
			after = item.Ordinal
			g.Records++
			g.KindCounts[item.Kind]++
			if (item.Kind != "message" && !g.isMessenger()) || item.SourcePos == "" {
				continue
			}
			directory = append(directory, item)
			if item.MMS && !g.isMessenger() {
				if line := smsaddress.DeviceLine(item.Box, item.Addrs); line != "" {
					seenLines[line] = struct{}{}
				}
			}
		}
		if page.NextAfterOrdinal == nil {
			break
		}
		after = *page.NextAfterOrdinal
	}

	if !g.isMessenger() {
		for line := range seenLines {
			g.OwnLines = append(g.OwnLines, line)
		}
		if len(g.OwnLines) == 0 {
			g.OwnLines = append(g.OwnLines, c.cfg.OwnLines...)
		}
		sort.Strings(g.OwnLines)
	}
	for _, item := range directory {
		var occurredAt *time.Time
		if item.OccurredAt != nil {
			at, err := time.Parse(time.RFC3339Nano, *item.OccurredAt)
			if err == nil {
				occurredAt = &at
			}
		}
		key := "messenger-package:" + pins.UnitID
		if !g.isMessenger() {
			addrs := make([]string, 0, len(item.Addrs))
			for _, addr := range item.Addrs {
				addrs = append(addrs, addr.Address)
			}
			key = ConversationKey(item.Address, addrs, g.OwnLines)
		}
		title := item.ThreadTitle
		if title == "" {
			title = item.OriginalTitle
		}
		wire := wireRecord{
			SourcePos: item.SourcePos, Participants: item.Participants, Attachments: item.Attachments,
			Metadata: map[string]any{"Address": item.Address, "ContactName": item.ContactName,
				"Subject": item.Subject, "thread_title_display": title},
		}
		rec := &Record{
			Ordinal: item.Ordinal, NativeID: item.NativeID, Kind: item.Kind, Key: key,
			OccurredAt: occurredAt, Wire: wire,
		}
		g.byOrdinal[rec.Ordinal] = rec
		t := g.Threads[key]
		if t == nil {
			t = &Thread{Key: key}
			g.Threads[key] = t
		}
		t.Records = append(t.Records, rec)
		if item.MMS {
			t.MMSCount++
		}
	}
	for _, t := range g.Threads {
		sort.SliceStable(t.Records, func(i, j int) bool { return before(t.Records[i], t.Records[j]) })
		seen := map[string]bool{}
		for _, r := range t.Records {
			if g.isMessenger() {
				if title := metaString(r.Wire.Metadata, "thread_title_display"); title != "" {
					t.ContactName = title
				}
				if t.ContactName == "" {
					if source, ok := r.Wire.Metadata["MessengerSource"].(map[string]any); ok {
						if envelope, ok := source["page_envelope"].(map[string]any); ok {
							t.ContactName = metaString(envelope, "title_original")
						}
					}
				}
				for _, participant := range r.Wire.Participants {
					if participant != "" && !seen[participant] {
						seen[participant] = true
						t.Participants = append(t.Participants, participant)
					}
				}
				continue
			}
			if name := metaString(r.Wire.Metadata, "ContactName"); name != "" && name != "(Unknown)" && name != "null" {
				t.ContactName = name
			}
			for _, p := range strings.Split(metaString(r.Wire.Metadata, "Address"), "~") {
				if p != "" && !seen[p] {
					seen[p] = true
					t.Participants = append(t.Participants, p)
				}
			}
		}
	}
	g.loadedAt = time.Now()
	return g, nil
}

// before orders records by occurred time, then by source ordinal; a record without a
// time sorts by ordinal after the timed ones so it is never dropped.
func before(a, b *Record) bool {
	switch {
	case a.OccurredAt != nil && b.OccurredAt != nil && !a.OccurredAt.Equal(*b.OccurredAt):
		return a.OccurredAt.Before(*b.OccurredAt)
	case a.OccurredAt != nil && b.OccurredAt == nil:
		return true
	case a.OccurredAt == nil && b.OccurredAt != nil:
		return false
	}
	return a.Ordinal < b.Ordinal
}

// cache keeps a few source directories in memory. The TTL lets a changed directory be reread.
type cache struct {
	mu      sync.Mutex
	entries map[Pins]*cacheEntry
	ttl     time.Duration
	max     int
}

type cacheEntry struct {
	done chan struct{}
	gen  *Generation
	err  error
	at   time.Time
}

func newCache() *cache {
	return &cache{entries: map[Pins]*cacheEntry{}, ttl: 5 * time.Minute, max: 4}
}

func (c *cache) get(ctx context.Context, client *Client, pins Pins) (*Generation, error) {
	c.mu.Lock()
	entry := c.entries[pins]
	if entry != nil {
		select {
		case <-entry.done:
			if entry.err != nil || time.Since(entry.at) > c.ttl {
				entry = nil
			}
		default:
		}
	}
	if entry == nil {
		if len(c.entries) >= c.max {
			var oldest Pins
			var oldestAt time.Time
			for k, e := range c.entries {
				if oldestAt.IsZero() || e.at.Before(oldestAt) {
					oldest, oldestAt = k, e.at
				}
			}
			delete(c.entries, oldest)
		}
		entry = &cacheEntry{done: make(chan struct{}), at: time.Now()}
		c.entries[pins] = entry
		c.mu.Unlock()
		generation, err := load(context.WithoutCancel(ctx), client, pins)
		c.mu.Lock()
		entry.gen, entry.err, entry.at = generation, err, time.Now()
		close(entry.done)
		c.mu.Unlock()
	} else {
		c.mu.Unlock()
	}
	select {
	case <-entry.done:
		return entry.gen, entry.err
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

// mediaID names one attachment for /api/media: "<ordinal>.<attachment ordinal>".
func mediaID(ordinal int64, attachment uint64) string {
	return strconv.FormatInt(ordinal, 10) + "." + strconv.FormatUint(attachment, 10)
}

func parseMediaID(id string) (int64, uint64, bool) {
	left, right, found := strings.Cut(id, ".")
	ordinal, err := strconv.ParseInt(left, 10, 64)
	if err != nil || ordinal < 1 {
		return 0, 0, false
	}
	if !found {
		return ordinal, 0, false
	}
	attachment, err := strconv.ParseUint(right, 10, 64)
	if err != nil {
		return 0, 0, false
	}
	return ordinal, attachment, true
}

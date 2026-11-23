// Package sbvsummary reads an SMS Backup & Restore XML (messages or call log) once through SBV's streaming
// parse-only importer and returns what Container Studio's detection records on a candidate, or the first page of
// messages for the preview. It stores nothing, hashes nothing and keeps no attachment bytes.
//
// Owner, 2026-11-23 08:36 (his approved design): "A Go step in the worker streams the XML once through SBV's parser
// in constant memory and records the message count by type, the people (number and contact name) and the first and
// last dates on the candidate. Python only saves that result, and its SMS record reader is deleted. The message
// preview is SBV returning the first page of messages and stopping."
//
// Memory: the reader is consumed in fixed-size buffers; each parsed record is dropped after it is counted; inline
// MMS payloads are counted and discarded by the importer (parseonly.ParseMetadata), never decoded or kept. The only
// state that grows is the identity table, capped at MaxTrackedIdentities.
//
// Byline: Claude Code · Opus 5.5 · 2026-11-23 (task sbvsummary).
package sbvsummary

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"io"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"

	sbvadapter "github.com/Cursedpotential/probata/engine/adapters/sbv"
	"github.com/Cursedpotential/probata/engine/sourceformat"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

const (
	// MaxPeople is how many identities a Summary lists (most records first); PeopleTotal counts them all.
	MaxPeople = 200
	// MaxTrackedIdentities caps the identity table; records of identities beyond it are counted in
	// UntrackedRecords and PeopleOverflow is set.
	MaxTrackedIdentities = 20000
	// MaxContactNames is how many distinct contact names one identity keeps.
	MaxContactNames = 4
	// maxFieldRunes clips identities and contact names.
	maxFieldRunes = 128
)

// Person is one distinct identity (a normalized phone number or address) seen in the backup.
// Records counts every record the identity takes part in; Sent and Received count messages the backup's own device
// sent to the identity and received from it (SBV's "self"; whose device it is stays unknown at detection); Calls
// counts call-log records.
type Person struct {
	Identity     string   `json:"identity"`
	ContactNames []string `json:"contact_names"`
	Records      int64    `json:"records"`
	Sent         int64    `json:"sent"`
	Received     int64    `json:"received"`
	Calls        int64    `json:"calls"`
}

// Summary is what one streamed read of an SMS Backup & Restore XML found.
//
// Kinds counts accepted records by kind: "sms", "mms" and "call". DeclaredCount is the root element's count
// attribute (nil when absent); RecordsSeen is accepted plus rejected records, so the two can be compared.
// FirstAt and LastAt are the earliest and latest record dates (UTC). BytesRead is every byte the parser consumed.
type Summary struct {
	Format           string           `json:"format"`
	Root             string           `json:"root,omitempty"`
	BackupDate       string           `json:"backup_date,omitempty"`
	DeclaredCount    *int64           `json:"declared_count"`
	RecordsSeen      int64            `json:"records_seen"`
	Rejected         int64            `json:"rejected"`
	Kinds            map[string]int64 `json:"kinds"`
	FirstAt          *time.Time       `json:"first_at"`
	LastAt           *time.Time       `json:"last_at"`
	People           []Person         `json:"people"`
	PeopleTotal      int64            `json:"people_total"`
	PeopleOverflow   bool             `json:"people_overflow"`
	UntrackedRecords int64            `json:"untracked_records,omitempty"`
	Device           Device           `json:"device"`
	BytesRead        int64            `json:"bytes_read"`
	ParserID         string           `json:"parser_id"`
}

var (
	// ErrFormat is returned for a format with no SBV SMS Backup & Restore route or bytes the importer does not
	// recognise.
	ErrFormat = errors.New("not an SMS Backup & Restore XML")
	rootRE    = regexp.MustCompile(`(?is)<(smses|calls)\b([^>]*)>`)
	countRE   = regexp.MustCompile(`(?i)\bcount\s*=\s*["']([0-9]+)["']`)
	dateRE    = regexp.MustCompile(`(?i)\bbackup_date\s*=\s*["']([0-9]+)["']`)
)

// smsFormats are the registry format IDs this package reads; both are decoded by SBV's SMS Backup & Restore XML
// importer (call logs are its <call> records).
func smsFormat(format string) (string, error) {
	canonical := sourceformat.CanonicalFormatID(strings.TrimSpace(format))
	if canonical != sourceformat.SMSBackupRestoreSMSXML && canonical != sourceformat.SMSBackupRestoreCallsXML {
		return "", fmt.Errorf("%w: format %q", ErrFormat, format)
	}
	importer, _, err := sbvadapter.StreamingImporter(canonical)
	if err != nil || importer != parseonly.FormatSMSBackupXML {
		return "", fmt.Errorf("%w: format %q has no SBV SMS route", ErrFormat, format)
	}
	return canonical, nil
}

// countingReader counts the bytes the parser pulled from the source.
type countingReader struct {
	r io.Reader
	n int64
}

func (c *countingReader) Read(p []byte) (int, error) {
	n, err := c.r.Read(p)
	c.n += int64(n)
	return n, err
}

// opened is a source prepared for parsing: the format checked against the leading bytes and the root read.
type opened struct {
	format   string
	counter  *countingReader
	buffered *bufio.Reader
	importer *parseonly.Importer
	root     string
	count    *int64
	date     string
}

func open(source io.Reader, format string) (*opened, error) {
	if source == nil {
		return nil, errors.New("a source reader is required")
	}
	canonical, err := smsFormat(format)
	if err != nil {
		return nil, err
	}
	counter := &countingReader{r: source}
	buffered := bufio.NewReaderSize(counter, parseonly.DetectHeadBytes)
	head, peekErr := buffered.Peek(parseonly.DetectHeadBytes)
	if peekErr != nil && peekErr != io.EOF && !errors.Is(peekErr, bufio.ErrBufferFull) {
		return nil, fmt.Errorf("read the backup's first bytes: %w", peekErr)
	}
	if detected, ok := parseonly.DetectFormat(head, "source.xml"); !ok || detected != parseonly.FormatSMSBackupXML {
		return nil, fmt.Errorf("%w: the SBV importer does not recognise these bytes", ErrFormat)
	}
	importer, err := parseonly.New(parseonly.FormatSMSBackupXML)
	if err != nil {
		return nil, err
	}
	out := &opened{format: canonical, counter: counter, buffered: buffered, importer: importer}
	if match := rootRE.FindSubmatch(head); match != nil {
		out.root = strings.ToLower(string(match[1]))
		if c := countRE.FindSubmatch(match[2]); c != nil {
			if n, err := strconv.ParseInt(string(c[1]), 10, 64); err == nil {
				out.count = &n
			}
		}
		if d := dateRE.FindSubmatch(match[2]); d != nil {
			out.date = string(d[1])
		}
	}
	return out, nil
}

// Summarize streams one SMS Backup & Restore XML through SBV once and returns its Summary.
//
// Inputs: a context, the source reader (read to its end, never seeked), the registry format ID
// (smsbackuprestore_sms_xml or smsbackuprestore_calls_xml) and a scratch directory for the importer's per-MMS spool
// files ("" uses the system temp directory; each spool is removed as soon as its record is read). Output: the
// Summary. Effects: reads the source; writes and removes small scratch files; stores nothing. Errors: ErrFormat for a
// wrong format or unrecognised bytes, the parser's error for a stream it cannot continue, and ctx.Err().
// Choose it for detection metadata; use FirstPage for the preview.
func Summarize(ctx context.Context, source io.Reader, format, scratch string) (Summary, error) {
	return SummarizeWith(ctx, source, format, scratch, Options{})
}

// SummarizeWith is Summarize plus the inputs the stream does not carry: the backup's path (a device folder names the
// phone's number) and the number-to-person reference that turns the proven own line into a holder. Summary.Device says
// whose phone the backup came from; with no reference Device.Holder is null.
func SummarizeWith(ctx context.Context, source io.Reader, format, scratch string, opts Options) (Summary, error) {
	in, err := open(source, format)
	if err != nil {
		return Summary{}, err
	}
	acc := newAccumulator()
	emit := func(emitCtx context.Context, record parseonly.Record) error {
		if err := emitCtx.Err(); err != nil {
			return err
		}
		acc.add(record)
		return nil
	}
	if err := in.importer.ParseMetadata(ctx, in.buffered, scratch, emit); err != nil {
		return Summary{}, err
	}
	summary := acc.summary()
	summary.Device = acc.device.device(opts)
	summary.Format = in.format
	summary.Root = in.root
	summary.DeclaredCount = in.count
	summary.BackupDate = in.date
	summary.BytesRead = in.counter.n
	summary.ParserID = sbvadapter.StreamingParserID(in.format)
	return summary, nil
}

// recordKind is "sms", "mms" or "call" for an accepted record, from SBV's kind and the MMS-only Parts field.
func recordKind(record parseonly.Record) string {
	if record.Kind == "call" {
		return "call"
	}
	if _, ok := record.Metadata["Parts"]; ok {
		return "mms"
	}
	if _, ok := record.Metadata["MessageType"]; ok {
		return "mms"
	}
	if record.Kind == "message" {
		return "sms"
	}
	return record.Kind
}

// normalizeIdentity folds the spellings of one number together: digits only, a 10-digit number gets +1, an
// 11-digit number starting 1 gets +, a leading + is kept (SBV normalizePhoneNumber; Container Studio's
// normalize_phone_number). Anything that is not a number (an e-mail address) is trimmed and lower-cased. Returns ""
// for the placeholders SMS Backup & Restore writes for no address.
func normalizeIdentity(value string) string {
	value = strings.TrimSpace(value)
	lower := strings.ToLower(value)
	switch lower {
	case "", "null", "self", "insert-address-token", "-1", "-2", "unknown":
		return ""
	}
	digits, other := 0, 0
	var b strings.Builder
	for _, r := range value {
		switch {
		case r >= '0' && r <= '9':
			digits++
			b.WriteRune(r)
		case strings.ContainsRune("+-(). ", r):
		default:
			other++
		}
	}
	if other > 0 || digits == 0 {
		return clip(lower)
	}
	number := b.String()
	if strings.HasPrefix(value, "+") {
		return clip("+" + number)
	}
	if len(number) == 10 {
		return "+1" + number
	}
	if len(number) == 11 && number[0] == '1' {
		return "+" + number
	}
	return clip(number)
}

func clip(value string) string {
	if len([]rune(value)) <= maxFieldRunes {
		return value
	}
	return string([]rune(value)[:maxFieldRunes])
}

func contactName(record parseonly.Record) string {
	name, _ := record.Metadata["ContactName"].(string)
	name = strings.TrimSpace(name)
	switch strings.ToLower(name) {
	case "", "null", "(unknown)", "unknown":
		return ""
	}
	return clip(name)
}

type accumulator struct {
	kinds     map[string]int64
	people    map[string]*Person
	overflow  bool
	untracked int64
	seen      int64
	rejected  int64
	first     time.Time
	last      time.Time
	device    *deviceTally
}

func newAccumulator() *accumulator {
	return &accumulator{kinds: map[string]int64{}, people: map[string]*Person{}, device: newDeviceTally()}
}

func (a *accumulator) add(record parseonly.Record) {
	a.seen++
	if record.Status == parseonly.StatusRejected {
		a.rejected++
		return
	}
	kind := recordKind(record)
	a.kinds[kind]++
	if kind == "mms" {
		a.device.addMMS(record.Metadata)
	}
	if record.OccurredAt != nil && !record.OccurredAt.IsZero() && record.OccurredAt.Unix() > 0 {
		at := record.OccurredAt.UTC()
		if a.first.IsZero() || at.Before(a.first) {
			a.first = at
		}
		if a.last.IsZero() || at.After(a.last) {
			a.last = at
		}
	}
	identities := make([]string, 0, len(record.Participants))
	unique := map[string]bool{}
	for _, participant := range record.Participants {
		identity := normalizeIdentity(participant)
		if identity == "" || unique[identity] {
			continue
		}
		unique[identity] = true
		identities = append(identities, identity)
	}
	// A contact name belongs to an identity only when the record has exactly one other party; a group MMS names
	// several people in one string.
	name := ""
	if len(identities) == 1 {
		name = contactName(record)
	}
	outgoing := record.Sender == "self"
	for _, identity := range identities {
		person := a.people[identity]
		if person == nil {
			if len(a.people) >= MaxTrackedIdentities {
				a.overflow = true
				a.untracked++
				continue
			}
			person = &Person{Identity: identity, ContactNames: []string{}}
			a.people[identity] = person
		}
		person.Records++
		switch {
		case kind == "call":
			person.Calls++
		case outgoing:
			person.Sent++
		default:
			person.Received++
		}
		if name != "" && len(person.ContactNames) < MaxContactNames && !contains(person.ContactNames, name) {
			person.ContactNames = append(person.ContactNames, name)
		}
	}
}

func contains(values []string, value string) bool {
	for _, v := range values {
		if v == value {
			return true
		}
	}
	return false
}

func (a *accumulator) summary() Summary {
	people := make([]Person, 0, len(a.people))
	for _, person := range a.people {
		people = append(people, *person)
	}
	sort.Slice(people, func(i, j int) bool {
		if people[i].Records != people[j].Records {
			return people[i].Records > people[j].Records
		}
		return people[i].Identity < people[j].Identity
	})
	total := int64(len(people))
	if len(people) > MaxPeople {
		people = people[:MaxPeople]
	}
	out := Summary{Kinds: a.kinds, People: people, PeopleTotal: total, PeopleOverflow: a.overflow,
		UntrackedRecords: a.untracked, RecordsSeen: a.seen, Rejected: a.rejected}
	if !a.first.IsZero() {
		first, last := a.first, a.last
		out.FirstAt, out.LastAt = &first, &last
	}
	return out
}

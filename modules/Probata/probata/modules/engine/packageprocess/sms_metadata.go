package packageprocess

import (
	"context"
	"encoding/json"
	"fmt"
	"path"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/lowcarbdev/sbv/pkg/smsaddress"
)

// SMSMetadata contains read-only facts for the P1 form. An observed line is not a device ID.
type SMSMetadata struct {
	Counts        *SMSMessageCounts `json:"counts,omitempty"`
	CountsSource  string            `json:"counts_source"`
	OwnLine       string            `json:"own_line,omitempty"`
	OwnLines      []string          `json:"own_lines"`
	OwnLineSource string            `json:"own_line_source"`
}

type SMSMessageCounts struct {
	Messages      int `json:"messages"`
	Conversations int `json:"conversations"`
}

// smsMetadataRow is the subset of native SBV data needed by P1. It carries no message body or media.
type smsMetadataRow struct {
	Kind   string `json:"kind"`
	Native struct {
		Record struct {
			Metadata smsRecordMetadata
		} `json:"sbv_record"`
	} `json:"native"`
}

type smsRecordMetadata struct {
	Address      string
	Type         string
	Date         string
	ReadableDate string
	Parts        json.RawMessage
	Addrs        []smsaddress.Address
	BackupRoot   struct {
		BackupDate string
		Attributes map[string]string
	}
}

type smsClock struct {
	label  string
	offset int
}

type smsMetadataSummary struct {
	threads           map[string]struct{}
	ownLines          map[string]struct{}
	backupDates       map[string]struct{}
	clocks            map[smsClock]int
	checked           int
	easternMatches    int
	mms               int
	mmsWithSingleLine int
	messages          int
	first, last       time.Time
	eastern           *time.Location
}

func (a *Activities) proposeSMSMetadata(ctx context.Context, in MetadataProposalRequest) MetadataProposal {
	eastern, _ := time.LoadLocation("America/New_York")
	summary := smsMetadataSummary{
		threads: map[string]struct{}{}, ownLines: map[string]struct{}{}, backupDates: map[string]struct{}{},
		clocks: map[smsClock]int{}, eastern: eastern,
	}
	readErr := readMetadataRecords(ctx, a, in, summary.add)
	null := json.RawMessage("null")
	sms := &SMSMetadata{OwnLines: []string{}}
	zone, zoneSource := "", ""
	discovered, discoveredSource := null, ""
	if readErr == nil {
		sms.Counts = &SMSMessageCounts{Messages: summary.messages, Conversations: len(summary.threads)}
		sms.CountsSource = "Counted the parsed messages and grouped their addresses with SBV's conversation rule before device confirmation."
		for line := range summary.ownLines {
			sms.OwnLines = append(sms.OwnLines, line)
		}
		sort.Strings(sms.OwnLines)
		if len(sms.OwnLines) == 1 && summary.mmsWithSingleLine == summary.mms {
			sms.OwnLine = sms.OwnLines[0]
		}
		sms.OwnLineSource = summary.ownLineSource()
		zone, zoneSource = summary.timezone()
		discoveredSource = "The parsed messages carry no valid native date."
		if !summary.first.IsZero() {
			discovered, _ = json.Marshal(map[string]string{
				"from": summary.first.Format(time.RFC3339Nano), "to": summary.last.Format(time.RFC3339Nano),
			})
			discoveredSource = "Earliest and latest native message dates in this backup, shown in UTC."
		}
	} else {
		explanation := "The parsed records could not be read: " + readErr.Error()
		discoveredSource, zoneSource = explanation, explanation
		sms.CountsSource, sms.OwnLineSource = explanation, explanation
		summary.backupDates = nil
	}
	created, createdSource := summary.backupTime(in.Path, zone)
	zoneValue := null
	if zone != "" {
		zoneValue = jsonString(zone)
	}
	holderSource, deviceSource := sms.OwnLineSource, sms.OwnLineSource
	if len(sms.OwnLines) > 0 {
		holderSource = "The backup identifies device-side numbers. It does not identify the holder."
		deviceSource = "The backup does not identify the physical device."
	}
	sourceType, sourceTypeSource := p1SourceType(in.SourceType)
	return MetadataProposal{FileKey: in.FileKey, Revision: 1, SMS: sms, Fields: []ProposedField{
		{Field: "file_created_at", Value: created, Source: createdSource},
		{Field: "device_timezone", Value: zoneValue, Source: zoneSource},
		{Field: "tz_source", Value: jsonString(zoneSource), Source: "Compared the native epoch date with the readable date written on each message."},
		{Field: "discovered_at", Value: discovered, Source: discoveredSource},
		{Field: "source_type", Value: sourceType, Source: sourceTypeSource},
		{Field: "source_party", Value: null, Source: "The XML contains participants but does not say who supplied the backup."},
		{Field: "device_holder", Value: null, Source: holderSource},
		{Field: "backup_holder", Value: null, Source: "The XML does not record who held the backup."},
		{Field: "device_id", Value: null, Source: deviceSource},
		{Field: "platform", Value: jsonString("Android"), Source: "From the Android SMS Backup & Restore XML format."},
		{Field: "export_tool", Value: jsonString("SMS Backup & Restore"), Source: "Identified by the SMS Backup & Restore XML format."},
		{Field: "acquired_at", Value: null, Source: "The backup records when it was made and does not state when it was acquired."},
		{Field: "acquisition_method", Value: null, Source: "The XML does not record how you acquired this backup."},
	}}
}

func (s *smsMetadataSummary) add(row smsMetadataRow) {
	if row.Kind != "message" {
		return
	}
	record := row.Native.Record.Metadata
	s.messages++
	rootDate := strings.TrimSpace(record.BackupRoot.BackupDate)
	if rootDate == "" {
		rootDate = strings.TrimSpace(record.BackupRoot.Attributes["backup_date"])
	}
	if rootDate != "" {
		s.backupDates[rootDate] = struct{}{}
	}
	addrs := make([]string, 0, len(record.Addrs))
	for _, addr := range record.Addrs {
		addrs = append(addrs, addr.Address)
	}
	s.threads[smsaddress.ConversationKey(record.Address, addrs, nil)] = struct{}{}
	if len(record.Parts) != 0 {
		s.addMMSLine(record)
	}
	instant, ok := smsEpoch(record.Date)
	if !ok {
		return
	}
	if s.first.IsZero() || instant.Before(s.first) {
		s.first = instant
	}
	if s.last.IsZero() || instant.After(s.last) {
		s.last = instant
	}
	s.addClock(instant, record.ReadableDate)
}

func (s *smsMetadataSummary) addMMSLine(record smsRecordMetadata) {
	s.mms++
	if line := smsaddress.DeviceLine(record.Type, record.Addrs); line != "" {
		s.mmsWithSingleLine++
		s.ownLines[line] = struct{}{}
	}
}

func (s *smsMetadataSummary) ownLineSource() string {
	if len(s.ownLines) == 0 {
		return "No device-side numbers found in the MMS records."
	}
	return fmt.Sprintf("Observed in %d MMS records.", s.mmsWithSingleLine)
}

func smsEpoch(raw string) (time.Time, bool) {
	value, err := strconv.ParseInt(strings.TrimSpace(raw), 10, 64)
	if err != nil || value <= 0 {
		return time.Time{}, false
	}
	instant := time.UnixMilli(value).UTC()
	return instant, instant.Year() <= 9999
}

func (s *smsMetadataSummary) addClock(instant time.Time, readable string) {
	s.checked++
	wall, label, ok := strings.Cut(strings.TrimSpace(readable), " AM ")
	if ok {
		wall += " AM"
	} else {
		wall, label, ok = strings.Cut(strings.TrimSpace(readable), " PM ")
		wall += " PM"
	}
	if !ok || strings.TrimSpace(label) == "" {
		return
	}
	label = strings.TrimSpace(label)
	for _, layout := range []string{"January 2, 2006 3:04:05 PM", "Jan 2, 2006 3:04:05 PM"} {
		civil, err := time.Parse(layout, wall)
		if err != nil {
			continue
		}
		offset := civil.Sub(instant.Truncate(time.Second))
		if offset < -14*time.Hour || offset > 14*time.Hour || offset%time.Minute != 0 {
			return
		}
		seconds := int(offset / time.Second)
		s.clocks[smsClock{label, seconds}]++
		if s.eastern != nil {
			name, want := instant.In(s.eastern).Zone()
			if label == name && seconds == want {
				s.easternMatches++
			}
		}
		return
	}
}

func (s *smsMetadataSummary) timezone() (string, string) {
	var compared int
	var offsets []string
	for clock, count := range s.clocks {
		compared += count
		offsets = append(offsets, fmt.Sprintf("%s (%s) on %d", clock.label, smsUTCOffset(clock.offset), count))
	}
	sort.Strings(offsets)
	switch {
	case compared == 0:
		return "", "No native epoch date and readable date pair could be compared for a time-zone offset."
	case s.easternMatches == compared:
		return s.eastern.String(), fmt.Sprintf("The visible dates match Eastern time on %d of %d dated messages compared: %s. The XML does not name a device time-zone setting.",
			compared, s.checked, strings.Join(offsets, ", "))
	case len(s.clocks) == 1:
		for clock := range s.clocks {
			return smsUTCOffset(clock.offset), fmt.Sprintf("Compared native epoch and readable dates. %s of %d dated messages. The XML does not name a regional zone.", offsets[0], s.checked)
		}
	}
	return "", fmt.Sprintf("Compared %d of %d dated messages. The readable dates show offsets that do not establish one time zone: %s.",
		compared, s.checked, strings.Join(offsets, ", "))
}

func smsUTCOffset(seconds int) string {
	sign := "+"
	if seconds < 0 {
		sign, seconds = "-", -seconds
	}
	return fmt.Sprintf("UTC%s%02d:%02d", sign, seconds/3600, seconds%3600/60)
}

func (s *smsMetadataSummary) backupTime(filename, zone string) (json.RawMessage, string) {
	if len(s.backupDates) > 1 {
		return json.RawMessage("null"), "The stored XML root attributes disagree about when the backup was made."
	}
	for value := range s.backupDates {
		if instant, ok := smsEpoch(value); ok {
			return jsonString(instant.Format(time.RFC3339Nano)), "From the backup_date attribute of the original XML root retained by SBV."
		}
	}
	timestamp, ok := strings.CutPrefix(path.Base(filename), "sms-")
	if ok {
		timestamp, ok = strings.CutSuffix(timestamp, ".xml")
	}
	const layout = "20060102150405"
	if ok {
		wall, err := time.Parse(layout, timestamp)
		if err == nil {
			if s.eastern != nil && zone == s.eastern.String() {
				local, _ := time.ParseInLocation(layout, timestamp, s.eastern)
				return jsonString(local.Format(time.RFC3339)), "The XML root gives no usable backup date. The filename supplies the wall time, interpreted in the export's observed time zone."
			}
			return jsonString(wall.Format("2006-01-02T15:04:05")), "The XML root gives no usable backup date. The filename supplies a local time without a time-zone offset."
		}
	}
	return json.RawMessage("null"), "The XML root has no usable backup date and the filename has no SMS Backup & Restore timestamp."
}

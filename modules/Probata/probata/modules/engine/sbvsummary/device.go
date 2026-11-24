package sbvsummary

// Whose phone a backup came from. Owner 2026-10-03 03:27 ("device-holder-decides-the-table"): the holder is a property
// of the DEVICE; self versus other comes from the format (SMS Backup & Restore msg_box, MMS address types 137 from,
// 151 to, 130 cc), never inferred; the constant-party rule is a check, not the decision. Matt 2026-11-23 17:14: the
// summary must "figure out what phone or device or phone number it's from".
//
// Logic ported from modules/Consignatio/casebible/tools/sms_backup_own_number.py (2026-10-02: MMS addr type 137 in the
// sent box msg_box=2; fallback type 151 in the received box msg_box=1), plus the two checks the rule names. The MMS
// address list reaches this package in Record.Metadata["Addrs"] and the box in Record.Metadata["Type"] (SBV projects the
// decoded <mms> element, also in metadata-only mode), so the fork needed no change.
//
// Byline: Claude Code · Sonnet 5.5 · 2026-11-23 (task sbvdevice).

import (
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"sort"
	"strconv"
	"strings"
)

const (
	// maxDeviceNumbers caps each per-number table the device tally keeps.
	maxDeviceNumbers = 5000
	// maxCandidates is how many candidates the Device lists.
	maxCandidates = 5
	// A sent-MMS share at or above dominantShare proves the number; constantShare is the bar for the number present
	// in nearly every MMS (and for the check).
	dominantShare = 0.8
	constantShare = 0.9
	// highSentRecords is how many sent MMS make the sent-from proof "high".
	highSentRecords = 3
	// minConstantRecords is how many MMS the constant-party evidence needs before it can stand alone.
	minConstantRecords = 5
)

// Device is what the backup says about the phone it came from.
//
// Number is the phone's own line (normalized like People: "+1" and ten digits) or nil when nothing proves it. Holder is
// a person name from the number-to-person reference, or nil. Basis lists what proved the number, then what the holder
// came from or why it is null. Confidence is "high", "medium" or "low". Candidates are numbers with evidence, most
// first; EvidenceCount is the MMS records that named the number as the sending line of a sent MMS or the receiving
// line of a received MMS, or, for a number listed only because it sits in nearly every MMS, the MMS records it is in.
type Device struct {
	Number     *string           `json:"number"`
	Holder     *string           `json:"holder"`
	Basis      []string          `json:"basis"`
	Confidence string            `json:"confidence"`
	Candidates []DeviceCandidate `json:"candidates"`
}

// DeviceCandidate is one number that could be the phone's own line.
type DeviceCandidate struct {
	Number        string `json:"number"`
	EvidenceCount int64  `json:"evidence_count"`
}

// Holders maps a normalized number ("+18102689630") to the person it belongs to. It is a reference loaded from the
// owner-confirmed people file; nothing in code names a person.
type Holders struct {
	// Label names the reference in Device.Basis (the file's base name).
	Label   string
	numbers map[string][]string
}

// peopleFile is the people.json shape (modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/
// sms_backup/people.json).
type peopleFile struct {
	People map[string][]string `json:"people"`
}

// LoadHolders reads a people.json-shaped reference: {"people": {"<name>": ["<number>", ...]}}.
// Inputs: a file path. Output: the Holders. Effects: reads the file. Errors: unreadable or malformed JSON.
// A number listed under two names stays ambiguous and resolves to no holder.
func LoadHolders(path string) (*Holders, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var file peopleFile
	if err := json.Unmarshal(data, &file); err != nil {
		return nil, fmt.Errorf("people reference %s: %w", path, err)
	}
	return NewHolders(baseName(path), file.People), nil
}

// NewHolders builds a Holders from an in-memory person-to-numbers map (a reference the caller already holds).
func NewHolders(label string, people map[string][]string) *Holders {
	h := &Holders{Label: label, numbers: map[string][]string{}}
	for person, numbers := range people {
		for _, n := range numbers {
			if id := normalizeIdentity(n); isLine(id) && !contains(h.numbers[id], person) {
				h.numbers[id] = append(h.numbers[id], person)
			}
		}
	}
	return h
}

// Lookup returns the one person a number belongs to; ok is false for an unknown or ambiguous number.
func (h *Holders) Lookup(number string) (string, bool) {
	if h == nil {
		return "", false
	}
	people := h.numbers[number]
	if len(people) != 1 {
		return "", false
	}
	return people[0], true
}

func baseName(path string) string {
	path = strings.ReplaceAll(path, "\\", "/")
	if i := strings.LastIndex(path, "/"); i >= 0 {
		return path[i+1:]
	}
	return path
}

// Options are the inputs to a summary that are not in the stream.
// SourcePath is the backup's own path or object key (the casevault device folder names the phone's number).
// Holders is the number-to-person reference; nil means none is reachable and the holder stays null.
type Options struct {
	SourcePath string
	Holders    *Holders
}

var digitRunRE = regexp.MustCompile(`[0-9]+`)

// isLine is true for a normalized phone line: "+" and 11 to 15 digits.
func isLine(id string) bool {
	if len(id) < 12 || len(id) > 16 || id[0] != '+' {
		return false
	}
	for _, r := range id[1:] {
		if r < '0' || r > '9' {
			return false
		}
	}
	return true
}

// pathNumbers returns the normalized lines named by 10-digit (or 1 plus 10-digit) runs in a path.
func pathNumbers(path string) []string {
	var out []string
	for _, run := range digitRunRE.FindAllString(path, -1) {
		if len(run) == 10 || len(run) == 11 && run[0] == '1' {
			if id := normalizeIdentity(run); isLine(id) && !contains(out, id) {
				out = append(out, id)
			}
		}
	}
	return out
}

// deviceTally collects the per-MMS evidence in bounded tables.
type deviceTally struct {
	sentRecords int64            // sent MMS (msg_box 2) with at least one type-137 line
	recvRecords int64            // received MMS (msg_box 1) with at least one type-151 line
	sentFrom    map[string]int64 // number -> sent MMS naming it as 137 (from)
	recvTo      map[string]int64 // number -> received MMS naming it as 151 (to)
	appear      map[string]int64 // number -> MMS it appears in at all
	mms         int64            // every accepted MMS
}

func newDeviceTally() *deviceTally {
	return &deviceTally{sentFrom: map[string]int64{}, recvTo: map[string]int64{}, appear: map[string]int64{}}
}

func bump(m map[string]int64, key string) {
	if _, ok := m[key]; ok || len(m) < maxDeviceNumbers {
		m[key]++
	}
}

// addMMS records one MMS record's address list. Each number counts once per MMS.
func (d *deviceTally) addMMS(metadata map[string]any) {
	d.mms++
	box, _ := metadata["Type"].(string)
	addrs, _ := metadata["Addrs"].([]any)
	from, to, seen := map[string]bool{}, map[string]bool{}, map[string]bool{}
	for _, raw := range addrs {
		addr, _ := raw.(map[string]any)
		address, _ := addr["Address"].(string)
		kind, _ := addr["Type"].(string)
		id := normalizeIdentity(address)
		if !isLine(id) {
			continue
		}
		seen[id] = true
		code, _ := strconv.Atoi(strings.TrimSpace(kind))
		switch {
		case box == "2" && code == 137:
			from[id] = true
		case box == "1" && code == 151:
			to[id] = true
		}
	}
	for id := range seen {
		bump(d.appear, id)
	}
	if len(from) > 0 {
		d.sentRecords++
		for id := range from {
			bump(d.sentFrom, id)
		}
	}
	if len(to) > 0 {
		d.recvRecords++
		for id := range to {
			bump(d.recvTo, id)
		}
	}
}

// top returns the highest-count key, its count and whether no other key has that count.
func top(m map[string]int64) (string, int64, bool) {
	best, count, ties := "", int64(0), 0
	for k, v := range m {
		switch {
		case v > count:
			best, count, ties = k, v, 1
		case v == count && v > 0:
			ties++
		}
	}
	return best, count, ties == 1
}

// device decides the phone's own line from the tally and the path, then looks the holder up in the reference.
func (d *deviceTally) device(opts Options) Device {
	out := Device{Basis: []string{}, Confidence: "low", Candidates: []DeviceCandidate{}}
	counts := map[string]int64{}
	for k, v := range d.sentFrom {
		counts[k] += v
	}
	for k, v := range d.recvTo {
		counts[k] += v
	}
	constant := ""
	if d.mms >= minConstantRecords {
		if n, c, unique := top(d.appear); unique && float64(c) >= constantShare*float64(d.mms) {
			constant = n
		}
	}
	if constant != "" && counts[constant] == 0 {
		counts[constant] = d.appear[constant]
	}
	for k, v := range counts {
		out.Candidates = append(out.Candidates, DeviceCandidate{Number: k, EvidenceCount: v})
	}
	sort.Slice(out.Candidates, func(i, j int) bool {
		if out.Candidates[i].EvidenceCount != out.Candidates[j].EvidenceCount {
			return out.Candidates[i].EvidenceCount > out.Candidates[j].EvidenceCount
		}
		return out.Candidates[i].Number < out.Candidates[j].Number
	})
	if len(out.Candidates) > maxCandidates {
		out.Candidates = out.Candidates[:maxCandidates]
	}

	number := ""
	if d.sentRecords > 0 {
		n, c, unique := top(d.sentFrom)
		if unique && float64(c) >= dominantShare*float64(d.sentRecords) {
			number = n
			out.Basis = append(out.Basis, fmt.Sprintf("sent MMS from-address (type 137): %s in %d of %d sent MMS", n, c, d.sentRecords))
			out.Confidence = "medium"
			if d.sentRecords >= highSentRecords && float64(c) >= 0.9*float64(d.sentRecords) {
				out.Confidence = "high"
			}
		} else {
			out.Basis = append(out.Basis, fmt.Sprintf("sent MMS from-addresses (type 137) do not agree: most common %s in %d of %d sent MMS", n, c, d.sentRecords))
		}
	}
	if number == "" && d.recvRecords > 0 {
		n, c, unique := top(d.recvTo)
		if unique && c >= 3 && float64(c) >= dominantShare*float64(d.recvRecords) {
			number = n
			out.Basis = append(out.Basis, fmt.Sprintf("received MMS to-address (type 151): %s in %d of %d received MMS", n, c, d.recvRecords))
			out.Confidence = "medium"
		}
	}
	if number == "" && constant != "" {
		number = constant
		out.Basis = append(out.Basis, fmt.Sprintf("one number in nearly every MMS: %s in %d of %d MMS", constant, d.appear[constant], d.mms))
		out.Confidence = "medium"
	}

	// The path names the device: it can promote a lone candidate and corroborate or contradict a proof.
	pathMatches := []string{}
	for _, n := range pathNumbers(opts.SourcePath) {
		if counts[n] > 0 {
			pathMatches = append(pathMatches, n)
		}
	}
	switch {
	case number == "" && len(pathMatches) == 1:
		number = pathMatches[0]
		out.Basis = append(out.Basis, fmt.Sprintf("backup path names %s, a number with MMS evidence (%d)", number, counts[number]))
		out.Confidence = "medium"
	case number != "" && contains(pathMatches, number):
		out.Basis = append(out.Basis, "backup path names the same number")
		if out.Confidence == "medium" {
			out.Confidence = "high"
		}
	case number != "" && len(pathMatches) > 0:
		out.Basis = append(out.Basis, "backup path names a different number: "+strings.Join(pathMatches, ", "))
		out.Confidence = "low"
	}

	// The constant-party check (owner rule: a check, not the decision).
	if number != "" && d.mms > 0 {
		in := d.appear[number]
		if float64(in) >= constantShare*float64(d.mms) {
			out.Basis = append(out.Basis, fmt.Sprintf("check passed: %s is in %d of %d MMS", number, in, d.mms))
		} else {
			out.Basis = append(out.Basis, fmt.Sprintf("check failed: %s is in only %d of %d MMS", number, in, d.mms))
			if out.Confidence == "high" {
				out.Confidence = "medium"
			}
		}
	}

	if number == "" {
		if d.mms == 0 {
			out.Basis = append(out.Basis, "no MMS records: SMS addresses are the other party, so nothing in this backup names the phone's own line")
		} else {
			out.Basis = append(out.Basis, "no number is proven by the MMS address lists")
		}
		out.Confidence = "low"
		out.Basis = append(out.Basis, "holder not mapped")
		return out
	}
	out.Number = &number
	if opts.Holders == nil {
		out.Basis = append(out.Basis, "holder not mapped")
	} else if person, ok := opts.Holders.Lookup(number); ok {
		out.Holder = &person
		out.Basis = append(out.Basis, "holder from "+opts.Holders.Label)
	} else {
		out.Basis = append(out.Basis, "holder not mapped: number not in "+opts.Holders.Label)
	}
	return out
}

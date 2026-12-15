package packageprocess

import (
	"context"
	"errors"
	"io"
	"math"
	"path"
	"strings"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/humancontext"
	"github.com/Cursedpotential/probata/engine/sourceformat"
	"github.com/lowcarbdev/sbv/pkg/parseonly"
)

// detectPinned reuses byte detection and opens a native ZIP payload through ranges.
// Inputs: exact source pins and display path. Output: the native payload detection
// plus its ZIP-member locator when confirmed. Effects: bounded provider reads only.
// Membership stays the whole export; unsupported archives retain their own route.
func (a *Activities) detectPinned(ctx context.Context, source humancontext.Source, name string) (Detection, error) {
	head, err := a.readPrefix(ctx, source)
	if err != nil {
		return Detection{}, err
	}
	detected := DetectMember(head, name)
	if detected.DetectedFormat != "archive" || source.ByteLength <= 0 || len(head) < 4 || string(head[:4]) != "PK\x03\x04" {
		return detected, nil
	}
	reader := acquisition.NewPinnedArchiveReaderAt(ctx, a.Opener, source)
	nested, found, err := detectNativeZIP(ctx, reader, source.ByteLength)
	if err != nil {
		return Detection{}, err
	}
	if found {
		return nested, nil
	}
	return detected, nil
}

// detectNativeZIP classifies a native payload without unpacking an archive.
// Inputs: a ReaderAt and exact size. Output: existing ChatGPT/Claude or iMessage route,
// member path/size and whether one was found. Effects: reads only. Reuses the
// engine's ZIP structural check and DetectMember; it creates no second parser.
func detectNativeZIP(ctx context.Context, reader io.ReaderAt, size int64) (Detection, bool, error) {
	archive, err := acquisition.OpenNativeZIP(ctx, reader, size)
	if err != nil {
		return Detection{}, false, err
	}
	var selected Detection
	found := false
	indexNames := make(map[string]int)
	for _, member := range archive.File {
		base := path.Base(member.Name)
		isIndex := strings.EqualFold(base, "index.html")
		if isIndex {
			indexNames[member.Name]++
		}
		if member.FileInfo().IsDir() || (!isIndex && !strings.EqualFold(base, "conversations.json")) {
			continue
		}
		if isIndex && !member.Mode().IsRegular() {
			continue
		}
		if path.IsAbs(member.Name) || path.Clean(member.Name) != member.Name || strings.ContainsAny(member.Name, "\\\x00:") || member.Name == ".." || strings.HasPrefix(member.Name, "../") {
			return Detection{}, false, errors.New("native archive member path is not canonical")
		}
		if member.UncompressedSize64 > math.MaxInt64 {
			return Detection{}, false, errors.New("native archive member size is invalid")
		}
		content, err := member.Open()
		if err != nil {
			return Detection{}, false, errors.New("native archive member cannot be opened")
		}
		head, readErr := readUpTo(content, PrefixBytes)
		closeErr := content.Close()
		if readErr != nil || closeErr != nil {
			return Detection{}, false, errors.New("native archive member prefix is unreadable")
		}
		candidate := DetectMember(head, member.Name)
		if isIndex {
			if candidate.DetectedFormat != parseonly.FormatIMessageHTML || !sourceformat.HasOwnerIMessageLayout(head) {
				continue
			}
			format, ok := parseonly.DetectFormat(head, member.Name)
			if !ok || format != parseonly.FormatIMessageHTML {
				continue
			}
			candidate.SBVFormat = format
		} else if candidate.DetectedFormat != "chatgpt_official_json" && candidate.DetectedFormat != "claude_ai_export_json" {
			continue
		}
		if found {
			return Detection{}, false, errors.New("archive has multiple native exports; select an explicit payload before processing")
		}
		candidate.Signature = "zip_member_native_v1/" + candidate.Signature
		candidate.ArchiveMember = member.Name
		candidate.ArchiveMemberBytes = int64(member.UncompressedSize64)
		selected, found = candidate, true
	}
	if indexNames[selected.ArchiveMember] > 1 {
		return Detection{}, false, errors.New("native archive member name is duplicated")
	}
	return selected, found, nil
}

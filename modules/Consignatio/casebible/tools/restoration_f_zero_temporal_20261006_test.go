// Byline: Codex, GPT-6, 2026-10-06. Verify bounded F restoration helpers with retained VPS fixtures, never live source paths.
package main

import (
	"crypto/sha1"
	"encoding/hex"
	"io"
	"os"
	"path/filepath"
	"testing"
)

// TestFixedFSourceRoots verifies exact two-source root mapping; input labels, output assertions; no effects; choose before Windows deployment.
func TestFixedFSourceRoots(t *testing.T) {
	for source, pair := range map[string][2]string{"local/F-case": {"F:/case", "F:/_quarantine_zero_filled/case"}, "local/F-Disk-Drill": {"F:/Disk Drill", "F:/_quarantine_zero_filled/Disk Drill"}} {
		a, b, err := sourceRoots(source)
		if err != nil || a != pair[0] || b != pair[1] {
			t.Fatal("F root mapping changed")
		}
	}
	if _, _, err := sourceRoots("local/D-Backup"); err == nil {
		t.Fatal("unowned source accepted")
	}
}

// fixtureRoot creates a retained server-only fixture directory; input test, output path; new fixture writes only; choose instead of deleting TempDir cleanup.
func fixtureRoot(t *testing.T) string {
	t.Helper()
	root := os.Getenv("D_RESTORE_FIXTURE_WORK")
	if root == "" {
		t.Fatal("explicit VPS fixture root required")
	}
	dir, err := os.MkdirTemp(root, t.Name()+"-")
	if err != nil {
		t.Fatal(err)
	}
	return dir
}

// fixtureRow binds a tiny complete body to provider metadata; input bytes, output row; memory only; choose for guard tests.
func fixtureRow(body []byte) candidateRow {
	var row candidateRow
	row.Damaged.Size = int64(len(body))
	row.Expected = hashBytes(body)
	s := sha1.Sum(body)
	row.Candidate.SHA1 = hex.EncodeToString(s[:])
	row.Candidate.ID = "pinned-id"
	return row
}

// TestContainment rejects traversal and sibling-prefix escapes; input table, output assertions; memory only; choose to verify root binding.
func TestContainment(t *testing.T) {
	root := filepath.Join(string(filepath.Separator), "fixture-root")
	for _, rel := range []string{"../escape", "a/../../escape", "", "/absolute", "a\\..\\escape", "file:stream"} {
		if _, err := contained(root, rel); err == nil {
			t.Fatalf("accepted unsafe relative path %q", rel)
		}
	}
	good, err := contained(root, "a/b.png")
	if err != nil || good != filepath.Join(root, "a", "b.png") {
		t.Fatal("safe containment failed")
	}
}

// TestOccupiedOriginalPreserved refuses existing originals without overwrite; input retained fixture, output assertions; new fixture write only.
func TestOccupiedOriginalPreserved(t *testing.T) {
	dir := fixtureRoot(t)
	path := filepath.Join(dir, "occupied.bin")
	if err := writeExclusive(path, []byte("original")); err != nil {
		t.Fatal(err)
	}
	if err := writeExclusive(path, []byte("replacement")); err == nil {
		t.Fatal("occupied target accepted")
	}
	body, err := os.ReadFile(path)
	if err != nil || string(body) != "original" {
		t.Fatal("occupied target changed")
	}
}

// TestAllZeroProof checks whole-body zero/hash/size and rejects nonzero bytes; input retained fixtures, output assertions; fixture writes only.
func TestAllZeroProof(t *testing.T) {
	dir := fixtureRoot(t)
	body := make([]byte, 41)
	row := fixtureRow(body)
	row.Damaged.Zero = hashBytes(body)
	path := filepath.Join(dir, "zero.bin")
	if err := writeExclusive(path, body); err != nil {
		t.Fatal(err)
	}
	proof, err := checkZero(path, row)
	if err != nil || proof.Size != 41 || proof.Mtime == "" {
		t.Fatal("zero proof failed")
	}
	bad := append([]byte(nil), body...)
	bad[40] = 1
	badPath := filepath.Join(dir, "bad.bin")
	if err = writeExclusive(badPath, bad); err != nil {
		t.Fatal(err)
	}
	row.Damaged.Zero = hashBytes(bad)
	if _, err = checkZero(badPath, row); err == nil {
		t.Fatal("nonzero body accepted despite matching hash")
	}
}

// TestBodyAndProviderGuards rejects stale IDs and damaged bytes; input tiny bodies/stat fixtures, output assertions; no I/O.
func TestBodyAndProviderGuards(t *testing.T) {
	body := []byte("complete source body")
	row := fixtureRow(body)
	if err := checkBody(row, body); err != nil {
		t.Fatal(err)
	}
	if err := checkBody(row, append(body, 'x')); err == nil {
		t.Fatal("wrong bytes accepted")
	}
	stat := remoteStat{ID: row.Candidate.ID, Size: row.Damaged.Size, Hashes: map[string]string{"SHA-1": row.Candidate.SHA1}}
	if err := checkStat(row, stat); err != nil {
		t.Fatal(err)
	}
	stat.ID = "new-id"
	if err := checkStat(row, stat); err == nil {
		t.Fatal("changed provider ID accepted")
	}
	stat.ID = row.Candidate.ID
	stat.Hashes["SHA-1"] = "wrong"
	if err := checkStat(row, stat); err == nil {
		t.Fatal("wrong provider SHA accepted")
	}
}

// TestBoundedOutput rejects stdout exceeding allocated body size; input chunks, output assertions; memory only.
func TestBoundedOutput(t *testing.T) {
	if _, bypass := any(&boundedOutput{limit: 3}).(io.ReaderFrom); bypass {
		t.Fatal("ReaderFrom bypasses bounded Write")
	}
	out := &boundedOutput{limit: 3}
	if _, err := out.Write([]byte("abc")); err != nil {
		t.Fatal(err)
	}
	if _, err := out.Write([]byte("d")); err == nil {
		t.Fatal("output budget accepted")
	}
	if out.Len() != 3 {
		t.Fatal("overbudget bytes retained")
	}
}

// TestSymlinkComponentRejected refuses linked parents and linked files; input retained VPS fixtures, output assertions; creates links without deletion.
func TestSymlinkComponentRejected(t *testing.T) {
	dir := fixtureRoot(t)
	target := filepath.Join(dir, "real")
	if err := os.Mkdir(target, 0700); err != nil {
		t.Fatal(err)
	}
	link := filepath.Join(dir, "link")
	if err := os.Symlink(target, link); err != nil {
		t.Fatal(err)
	}
	if err := noLinks(filepath.Join(link, "absent.bin"), true); err == nil {
		t.Fatal("symlink parent accepted")
	}
	if err := noLinks(link, false); err == nil {
		t.Fatal("symlink leaf accepted")
	}
}

// TestMissingOriginalParents validates absent parents without mutation then creates required levels; input retained fixture, output assertions; fixture directories only.
func TestMissingOriginalParents(t *testing.T) {
	root := fixtureRoot(t)
	original := filepath.Join(root, "missing", "nested", "restored.bin")
	created, err := originalParents(root, original, false)
	if err != nil || len(created) != 0 {
		t.Fatal("absent-parent preflight failed")
	}
	if _, err = os.Lstat(filepath.Join(root, "missing")); !os.IsNotExist(err) {
		t.Fatal("preflight created parents")
	}
	created, err = originalParents(root, original, true)
	if err != nil || len(created) != 2 {
		t.Fatal("required parent creation failed")
	}
	if err = writeExclusive(original, []byte("restored")); err != nil {
		t.Fatal(err)
	}
	if err = writeExclusive(original, []byte("overwrite")); err == nil {
		t.Fatal("occupied original accepted")
	}
	again, err := originalParents(root, original, true)
	if err != nil || len(again) != 0 {
		t.Fatal("existing safe parents not reused")
	}
	body, err := os.ReadFile(original)
	if err != nil || string(body) != "restored" {
		t.Fatal("original changed")
	}
}

// TestMissingParentGuards rejects nondirectory and symlink ancestors and outside roots; input retained fixtures, output assertions; fixture writes only.
func TestMissingParentGuards(t *testing.T) {
	root := fixtureRoot(t)
	file := filepath.Join(root, "occupied-parent")
	if err := writeExclusive(file, []byte("keep")); err != nil {
		t.Fatal(err)
	}
	for _, create := range []bool{false, true} {
		if _, err := originalParents(root, filepath.Join(file, "nested", "target"), create); err == nil {
			t.Fatal("nondirectory ancestor accepted")
		}
	}
	target := filepath.Join(root, "real")
	if err := os.Mkdir(target, 0700); err != nil {
		t.Fatal(err)
	}
	link := filepath.Join(root, "linked-parent")
	if err := os.Symlink(target, link); err != nil {
		t.Fatal(err)
	}
	for _, create := range []bool{false, true} {
		if _, err := originalParents(root, filepath.Join(link, "absent", "target"), create); err == nil {
			t.Fatal("symlink ancestor accepted")
		}
	}
	if _, err := originalParents(root, filepath.Join(root, "..", "outside", "target"), true); err == nil {
		t.Fatal("outside root accepted")
	}
	if _, err := os.Lstat(filepath.Join(target, "absent")); !os.IsNotExist(err) {
		t.Fatal("symlink target mutated")
	}
}

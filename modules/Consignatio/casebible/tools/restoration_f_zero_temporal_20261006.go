// Byline: Codex, GPT-6, 2026-10-06. Restore thirty-five source-bound F originals through separately tracked server and desktop Activities.
package main

import (
	"bytes"
	"context"
	"crypto/md5"
	"crypto/sha1"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/worker"
	"go.temporal.io/sdk/workflow"
)

const serverWork = "/data/consignatio/restoration-audit-20261005/f-restore-20261006-run01"
const desktopWork = "E:/AI_Workspace/Projects/Propria/modules/Consignatio/docs/receipts/zero-filled-restoration-20261006/f-restore-run01"
const workflowID = "restoration-f-zero-20261006-run01"
const serverQueue = "restoration-f-zero-server-20261006"
const desktopQueue = "restoration-f-zero-desktop-20261006"
const manifestHash = "2629704220840958a5983c80393744627354c2d1dd3637cf1f1d90d200f4e8d6"
const byline = "Codex / GPT-6 / 2026-10-06"
const rclone = "C:/Users/matts/scoop/shims/rclone.exe"
const config = "C:/Users/matts/scoop/apps/rclone/current/rclone.conf"
const keyFile = "C:/Users/matts/.ssh/ovh"
const sshHost = "root@100.91.190.107"
const totalSize = 25972799

type candidateRow struct {
	Damaged struct {
		Store      string `json:"source"`
		Original   string `json:"original_path"`
		Quarantine string `json:"quarantine_path"`
		Relative   string `json:"original_relative_path"`
		Size       int64  `json:"size"`
		Zero       string `json:"computed_zero_sha256"`
	} `json:"damaged"`
	Expected  string `json:"native_good_sha256"`
	Candidate struct {
		Key     string `json:"key"`
		ID      string `json:"current_file_id"`
		SHA1    string `json:"provider_sha1"`
		Version struct {
			Info map[string]string `json:"fileInfo"`
		} `json:"provider_version"`
	} `json:"candidate"`
}
type manifest struct {
	Rows []candidateRow `json:"rows"`
}
type zeroProof struct {
	Path   string `json:"path"`
	Size   int64  `json:"size"`
	SHA256 string `json:"sha256"`
	Mtime  string `json:"mtime"`
}
type preflightProof struct {
	Byline     string      `json:"byline"`
	Manifest   string      `json:"manifest_sha256"`
	Validation string      `json:"vps_validation_sha256"`
	Rows       []zeroProof `json:"rows"`
}
type remoteStat struct {
	ID     string            `json:"ID"`
	Size   int64             `json:"Size"`
	Hashes map[string]string `json:"Hashes"`
}
type boundedOutput struct {
	buffer bytes.Buffer
	limit  int
}

// Len reports retained bounded output length; inputs none, output count, no effects; choose for capture guards.
func (b *boundedOutput) Len() int { return b.buffer.Len() }

// Bytes returns retained bounded output; inputs none, output bytes, no effects; choose after subprocess completion.
func (b *boundedOutput) Bytes() []byte { return b.buffer.Bytes() }

// Write bounds subprocess stdout before retaining bytes; input chunk, output count/error; memory only; choose for provider output caps.
func (b *boundedOutput) Write(p []byte) (int, error) {
	if b.Len()+len(p) > b.limit {
		return 0, fmt.Errorf("subprocess output budget")
	}
	return b.buffer.Write(p)
}

// outputBounded captures bounded raw stdout; inputs native command/limit, output bytes; process I/O only; choose instead of unbounded Output.
func outputBounded(ctx context.Context, program string, limit int, args ...string) ([]byte, error) {
	bounded, cancel := context.WithTimeout(ctx, 120*time.Second)
	defer cancel()
	cmd := exec.CommandContext(bounded, program, args...)
	out := &boundedOutput{limit: limit}
	stderr := &boundedOutput{limit: 64 * 1024}
	cmd.Stdout = out
	cmd.Stderr = stderr
	if err := cmd.Run(); err != nil {
		exit := -1
		if cmd.ProcessState != nil {
			exit = cmd.ProcessState.ExitCode()
		}
		return nil, fmt.Errorf("bounded command failed exit=%d stderr_sha256=%s", exit, hashBytes(stderr.Bytes()))
	}
	return out.Bytes(), nil
}

// runNative executes one native metadata transport with a 120-second limit; inputs argv, output error; bounded process I/O; choose for SCP/SSH.
func runNative(ctx context.Context, program string, args ...string) error {
	_, err := outputBounded(ctx, program, 1024*1024, args...)
	return err
}

// hashBytes fingerprints complete bytes; input body, output SHA256, no effects; choose for receipt/content identity.
func hashBytes(body []byte) string { sum := sha256.Sum256(body); return hex.EncodeToString(sum[:]) }

// readBounded reads one regular nonsymlink file through EOF within limit; returns bytes without mutation; choose for local proof.
func readBounded(path string, limit int64) ([]byte, error) {
	st, err := os.Lstat(path)
	if err != nil {
		return nil, err
	}
	if !st.Mode().IsRegular() || st.Size() > limit {
		return nil, fmt.Errorf("file type or budget")
	}
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	body, err := io.ReadAll(io.LimitReader(f, limit+1))
	if err != nil {
		return nil, err
	}
	if int64(len(body)) > limit {
		return nil, fmt.Errorf("read budget")
	}
	return body, nil
}

// writeExclusive creates and syncs a new file; inputs path/body, output error; preserves occupied/partial files; choose for originals and receipts.
func writeExclusive(path string, body []byte) error {
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return err
	}
	_, err = f.Write(body)
	if err == nil {
		err = f.Sync()
	}
	closeErr := f.Close()
	if err != nil {
		return err
	}
	return closeErr
}

// saveJSON serializes an exclusive receipt; inputs path/value, output error; new derived write only; choose for durable operation evidence.
func saveJSON(path string, value any) error {
	data, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	return writeExclusive(path, append(data, '\n'))
}

// contained resolves a relative child beneath root; inputs paths, output clean target; no effects; choose to reject traversal and sibling prefixes.
func contained(root, relative string) (string, error) {
	if relative == "" || filepath.IsAbs(relative) || filepath.VolumeName(relative) != "" {
		return "", fmt.Errorf("absolute relative path")
	}
	for _, part := range strings.FieldsFunc(relative, func(r rune) bool { return r == '/' || r == '\\' }) {
		if part == ".." || strings.Contains(part, ":") {
			return "", fmt.Errorf("traversal or alternate stream")
		}
	}
	root = filepath.Clean(root)
	path := filepath.Join(root, filepath.FromSlash(relative))
	rel, err := filepath.Rel(root, path)
	if err != nil || rel == "." || rel == ".." || strings.HasPrefix(rel, ".."+string(filepath.Separator)) {
		return "", fmt.Errorf("outside root")
	}
	return path, nil
}

// noLinks Lstats every existing component; input clean path, output error; read-only; choose before local file I/O to reject junctions/symlinks.
func noLinks(path string, absentLeaf bool) error {
	path = filepath.Clean(path)
	parent := filepath.Dir(path)
	if parent != path {
		if err := noLinks(parent, false); err != nil {
			return err
		}
		info, err := os.Lstat(parent)
		if err != nil || !info.IsDir() {
			return fmt.Errorf("parent is not directory")
		}
	}
	info, err := os.Lstat(path)
	if os.IsNotExist(err) && absentLeaf {
		return nil
	}
	if err != nil {
		return err
	}
	if info.Mode()&os.ModeSymlink != 0 {
		return fmt.Errorf("link component")
	}
	return nil
}

// originalParents validates or creates only required original parent directories beneath root.
// Inputs: root, contained original and creation flag. Outputs: newly created directories/error.
// Effects: Lstat only in preflight; copy uses one-level Mkdir with ancestor and result rechecks.
// Choose for absent original parents; quarantine parents must use strict noLinks instead.
func originalParents(root, original string, create bool) ([]string, error) {
	root = filepath.Clean(root)
	rel, err := filepath.Rel(root, filepath.Clean(original))
	if err != nil {
		return nil, fmt.Errorf("original parent binding")
	}
	bound, err := contained(root, rel)
	if err != nil || bound != filepath.Clean(original) {
		return nil, fmt.Errorf("original parent containment")
	}
	if err = noLinks(root, false); err != nil {
		return nil, err
	}
	rootInfo, err := os.Lstat(root)
	if err != nil || !rootInfo.IsDir() {
		return nil, fmt.Errorf("original root is not directory")
	}
	created := []string{}
	current := root
	parentRel := filepath.Dir(rel)
	if parentRel == "." {
		return created, nil
	}
	for _, part := range strings.Split(parentRel, string(filepath.Separator)) {
		parent := current
		current = filepath.Join(current, part)
		info, statErr := os.Lstat(current)
		if os.IsNotExist(statErr) {
			if !create {
				continue
			}
			if err = noLinks(parent, false); err != nil {
				return created, err
			}
			if err = os.Mkdir(current, 0700); err != nil {
				return created, fmt.Errorf("required parent creation failed")
			}
			created = append(created, current)
			info, statErr = os.Lstat(current)
		}
		if statErr != nil {
			return created, statErr
		}
		if info.Mode()&os.ModeSymlink != 0 || !info.IsDir() {
			return created, fmt.Errorf("original parent is link or nondirectory")
		}
		if create {
			if err = noLinks(current, false); err != nil {
				return created, err
			}
		}
	}
	return created, nil
}

// sourceRoots returns explicit F source/quarantine roots; input source, output roots/error; no effects; choose before relative path interpretation.
func sourceRoots(source string) (string, string, error) {
	switch source {
	case "local/F-case":
		return "F:/case", "F:/_quarantine_zero_filled/case", nil
	case "local/F-Disk-Drill":
		return "F:/Disk Drill", "F:/_quarantine_zero_filled/Disk Drill", nil
	default:
		return "", "", fmt.Errorf("source root not allowed")
	}
}

// rowPaths binds exact original/quarantine paths to fixed F roots; input row, output paths; read-only validation allows absent original parents only.
func rowPaths(row candidateRow) (string, string, error) {
	root, quarantineRoot, err := sourceRoots(row.Damaged.Store)
	if err != nil {
		return "", "", err
	}
	original, err := contained(root, row.Damaged.Relative)
	if err != nil {
		return "", "", err
	}
	quarantine, err := contained(quarantineRoot, row.Damaged.Relative)
	if err != nil {
		return "", "", err
	}
	rel, _ := filepath.Rel(filepath.Clean(root), original)
	first := strings.Split(rel, string(filepath.Separator))[0]
	if strings.EqualFold(first, "_quarantine_zero_filled") {
		return "", "", fmt.Errorf("original in quarantine")
	}
	if !strings.EqualFold(original, filepath.Clean(row.Damaged.Original)) || !strings.EqualFold(quarantine, filepath.Clean(row.Damaged.Quarantine)) {
		return "", "", fmt.Errorf("manifest path binding")
	}
	if _, err = originalParents(root, original, false); err != nil {
		return "", "", err
	}
	if info, leafErr := os.Lstat(original); leafErr == nil {
		if !info.Mode().IsRegular() {
			return "", "", fmt.Errorf("original leaf not regular")
		}
	} else if !os.IsNotExist(leafErr) {
		return "", "", leafErr
	}
	if err = noLinks(quarantine, false); err != nil {
		return "", "", err
	}
	return original, quarantine, nil
}

// loadManifest verifies the pinned thirty-five-row manifest; input fixed desktop work, output rows; bounded read only; choose before every desktop stage.
func loadManifest() (manifest, error) {
	var m manifest
	data, err := readBounded(filepath.Join(desktopWork, "manifest.json"), 32*1024*1024)
	if err != nil {
		return m, err
	}
	if hashBytes(data) != manifestHash {
		return m, fmt.Errorf("manifest hash")
	}
	if err = json.Unmarshal(data, &m); err != nil {
		return m, err
	}
	if len(m.Rows) != 35 {
		return m, fmt.Errorf("manifest row count")
	}
	var total int64
	paths := map[string]bool{}
	for _, row := range m.Rows {
		if _, _, err := sourceRoots(row.Damaged.Store); err != nil {
			return m, err
		}
		if row.Damaged.Size <= 0 || row.Damaged.Size > 32*1024*1024 || len(row.Expected) != 64 || row.Candidate.ID == "" || row.Candidate.Key == "" || len(row.Candidate.SHA1) != 40 {
			return m, fmt.Errorf("row identity")
		}
		total += row.Damaged.Size
		p := strings.ToLower(filepath.Clean(row.Damaged.Original))
		if paths[p] {
			return m, fmt.Errorf("duplicate original")
		}
		paths[p] = true
	}
	if total != totalSize || total > 32*1024*1024 {
		return m, fmt.Errorf("aggregate budget")
	}
	return m, nil
}

// checkZero proves full zero content and native mtime; inputs path/expected row, output proof; bounded read only; choose before and after restoration.
func checkZero(path string, row candidateRow) (zeroProof, error) {
	var proof zeroProof
	data, err := readBounded(path, row.Damaged.Size)
	if err != nil {
		return proof, err
	}
	if int64(len(data)) != row.Damaged.Size || hashBytes(data) != row.Damaged.Zero {
		return proof, fmt.Errorf("zero identity")
	}
	for _, b := range data {
		if b != 0 {
			return proof, fmt.Errorf("nonzero quarantine")
		}
	}
	st, err := os.Stat(path)
	if err != nil {
		return proof, err
	}
	return zeroProof{path, st.Size(), hashBytes(data), st.ModTime().UTC().Format(time.RFC3339Nano)}, nil
}

// checkBody verifies downloaded bytes against size/SHA256/SHA1; input row/body, output error; memory only; choose before exclusive original creation.
func checkBody(row candidateRow, data []byte) error {
	s := sha1.Sum(data)
	if int64(len(data)) != row.Damaged.Size || hashBytes(data) != row.Expected || hex.EncodeToString(s[:]) != row.Candidate.SHA1 {
		return fmt.Errorf("source body mismatch")
	}
	return nil
}

// checkStat verifies provider ID,size,SHA1; inputs row/rclone metadata, output error; no effects; choose both before and after download.
func checkStat(row candidateRow, stat remoteStat) error {
	h := ""
	for key, value := range stat.Hashes {
		if strings.ReplaceAll(strings.ToLower(key), "-", "") == "sha1" {
			h = value
		}
	}
	if stat.ID != row.Candidate.ID || stat.Size != row.Damaged.Size || h != row.Candidate.SHA1 {
		return fmt.Errorf("provider identity changed")
	}
	return nil
}

// remoteMetadata reads one exact rclone remote stat; input fixed row, output metadata; network read only; choose around one bounded cat.
func remoteMetadata(ctx context.Context, row candidateRow) (remoteStat, error) {
	var stat remoteStat
	data, err := outputBounded(ctx, rclone, 1024*1024, "--config", config, "lsjson", "b2:salem-data/"+row.Candidate.Key, "--stat", "--hash")
	if err != nil {
		return stat, fmt.Errorf("rclone metadata failed: %w", err)
	}
	err = json.Unmarshal(data, &stat)
	if err == nil {
		err = checkStat(row, stat)
	}
	return stat, err
}

// transferReceipt copies metadata only using fixed SCP endpoints; inputs direction/name, output error; derived transfer only; choose at cross-host stage boundaries.
func transferReceipt(ctx context.Context, fromServer bool, name string) error {
	if name != "vps_validation.json" && name != "desktop_readback.json" {
		return fmt.Errorf("receipt allowlist")
	}
	local := filepath.Join(desktopWork, name)
	remote := sshHost + ":" + serverWork + "/" + name
	args := []string{"-i", keyFile, "-oBatchMode=yes"}
	if fromServer {
		dir, err := os.MkdirTemp(desktopWork, "validation-transfer-")
		if err != nil {
			return err
		}
		staging := filepath.Join(dir, name)
		args = append(args, remote, staging)
		if err = runNative(ctx, "scp", args...); err != nil {
			return fmt.Errorf("receipt scp failed: %w", err)
		}
		data, err := readBounded(staging, 32*1024*1024)
		if err != nil {
			return err
		}
		return writeExclusive(local, data)
	} else {
		body, err := readBounded(local, 32*1024*1024)
		if err != nil {
			return err
		}
		dir := serverWork + "/desktop-transfer-" + hashBytes(body)
		if err = runNative(ctx, "ssh", "-i", keyFile, "-oBatchMode=yes", sshHost, "mkdir", dir); err != nil {
			return fmt.Errorf("exclusive transfer directory failed: %w", err)
		}
		args = append(args, local, sshHost+":"+dir+"/"+name)
		if err = runNative(ctx, "scp", args...); err != nil {
			return fmt.Errorf("receipt scp failed: %w", err)
		}
		if err = runNative(ctx, "ssh", "-i", keyFile, "-oBatchMode=yes", sshHost, "ln", "-T", dir+"/"+name, serverWork+"/"+name); err != nil {
			return fmt.Errorf("exclusive server receipt placement failed: %w", err)
		}
		return nil
	}
}

// preflight verifies server proof and every absent-original/zero-quarantine pair; input proof SHA, output exclusive receipt; no source writes.
func preflight(ctx context.Context, expected string) error {
	path := filepath.Join(desktopWork, "vps_validation.json")
	if _, err := os.Lstat(path); !os.IsNotExist(err) {
		return fmt.Errorf("validation destination occupied")
	}
	if err := transferReceipt(ctx, true, "vps_validation.json"); err != nil {
		return err
	}
	data, err := readBounded(path, 32*1024*1024)
	if err != nil {
		return err
	}
	if hashBytes(data) != expected {
		return fmt.Errorf("server validation hash")
	}
	var proof struct {
		Manifest string `json:"manifest_sha256"`
		Rows     []struct {
			Candidate struct {
				ID string `json:"current_file_id"`
			} `json:"candidate"`
			SHA    string `json:"sha256"`
			Status string `json:"status"`
		} `json:"rows"`
	}
	if err = json.Unmarshal(data, &proof); err != nil {
		return err
	}
	if proof.Manifest != manifestHash {
		return fmt.Errorf("server proof manifest")
	}
	verified := map[string]string{}
	for _, row := range proof.Rows {
		if row.Status != "verified_good" {
			return fmt.Errorf("server body unverified")
		}
		if old, ok := verified[row.Candidate.ID]; ok && old != row.SHA {
			return fmt.Errorf("ambiguous server proof")
		}
		verified[row.Candidate.ID] = row.SHA
	}
	m, err := loadManifest()
	if err != nil {
		return err
	}
	receipt := preflightProof{Byline: byline, Manifest: manifestHash, Validation: expected}
	for _, row := range m.Rows {
		if verified[row.Candidate.ID] != row.Expected {
			return fmt.Errorf("missing full format proof")
		}
		original, quarantine, e := rowPaths(row)
		if e != nil {
			return e
		}
		if _, e = os.Lstat(original); !os.IsNotExist(e) {
			return fmt.Errorf("original occupied")
		}
		zero, e := checkZero(quarantine, row)
		if e != nil {
			return e
		}
		receipt.Rows = append(receipt.Rows, zero)
	}
	return saveJSON(filepath.Join(desktopWork, "preflight.json"), receipt)
}

// copyOriginals downloads thirty-five pinned bodies and exclusively restores originals; input preflight, output per-file receipts; quarantine unchanged; choose after server validation.
func copyOriginals(ctx context.Context) error {
	m, err := loadManifest()
	if err != nil {
		return err
	}
	pre, err := readBounded(filepath.Join(desktopWork, "preflight.json"), 1024*1024)
	if err != nil {
		return err
	}
	var pf preflightProof
	if json.Unmarshal(pre, &pf) != nil || pf.Manifest != manifestHash {
		return fmt.Errorf("preflight identity")
	}
	var total int64
	for index, row := range m.Rows {
		original, quarantine, e := rowPaths(row)
		if e != nil {
			return e
		}
		if _, e = os.Lstat(original); !os.IsNotExist(e) {
			return fmt.Errorf("original occupied")
		}
		zero, e := checkZero(quarantine, row)
		if e != nil {
			return e
		}
		if index >= len(pf.Rows) || zero != pf.Rows[index] {
			return fmt.Errorf("quarantine changed")
		}
		if _, e = remoteMetadata(ctx, row); e != nil {
			return e
		}
		data, e := outputBounded(ctx, rclone, int(row.Damaged.Size), "--config", config, "cat", "b2:salem-data/"+row.Candidate.Key)
		if e != nil {
			return fmt.Errorf("rclone cat failed: %w", e)
		}
		total += int64(len(data))
		if total > 32*1024*1024 {
			return fmt.Errorf("transfer aggregate budget")
		}
		if e = checkBody(row, data); e != nil {
			return e
		}
		if _, e = remoteMetadata(ctx, row); e != nil {
			return e
		}
		root, _, e := sourceRoots(row.Damaged.Store)
		if e != nil {
			return e
		}
		createdParents, e := originalParents(root, original, true)
		if e != nil {
			return e
		}
		if e = noLinks(original, true); e != nil {
			return e
		}
		e = writeExclusive(original, data)
		receipt := map[string]any{"byline": byline, "index": index, "source_file_id": row.Candidate.ID, "original_path": original, "sha256": row.Expected, "size": len(data), "status": "created", "created_parent_directories": createdParents}
		if e != nil {
			receipt["status"] = "failed_partial_preserved"
			saveErr := saveJSON(filepath.Join(desktopWork, fmt.Sprintf("copy-%02d.json", index)), receipt)
			if saveErr != nil {
				return saveErr
			}
			return fmt.Errorf("original write failed")
		}
		millis, parseErr := strconv.ParseInt(row.Candidate.Version.Info["src_last_modified_millis"], 10, 64)
		if parseErr == nil && millis > 0 && millis <= time.Now().Add(24*time.Hour).UnixMilli() {
			mtime := time.UnixMilli(millis)
			if e = os.Chtimes(original, mtime, mtime); e != nil {
				receipt["status"] = "created_mtime_failed"
			}
		}
		receipt["mtime_basis"] = "vendor/source metadata when valid; no original-date winner inferred"
		if saveErr := saveJSON(filepath.Join(desktopWork, fmt.Sprintf("copy-%02d.json", index)), receipt); saveErr != nil {
			return saveErr
		}
		if e != nil {
			return fmt.Errorf("mtime preservation failed")
		}
	}
	if total != totalSize {
		return fmt.Errorf("transfer total mismatch")
	}
	return nil
}

// desktopReadback independently proves restored bytes and unchanged quarantines; input preflight, output metadata-only receipt/SHA; bounded local read and SCP effects.
func desktopReadback(ctx context.Context) (string, error) {
	m, err := loadManifest()
	if err != nil {
		return "", err
	}
	data, err := readBounded(filepath.Join(desktopWork, "preflight.json"), 1024*1024)
	if err != nil {
		return "", err
	}
	var pre preflightProof
	if json.Unmarshal(data, &pre) != nil || len(pre.Rows) != 35 || pre.Manifest != manifestHash {
		return "", fmt.Errorf("preflight proof")
	}
	rows := []map[string]any{}
	for index, row := range m.Rows {
		original, quarantine, e := rowPaths(row)
		if e != nil {
			return "", e
		}
		zero, e := checkZero(quarantine, row)
		if e != nil {
			return "", e
		}
		if zero != pre.Rows[index] {
			return "", fmt.Errorf("quarantine changed")
		}
		body, e := readBounded(original, row.Damaged.Size)
		if e != nil {
			return "", e
		}
		if e = checkBody(row, body); e != nil {
			return "", e
		}
		info, e := os.Stat(original)
		if e != nil {
			return "", e
		}
		md := md5.Sum(body)
		rows = append(rows, map[string]any{"source": row.Damaged.Store, "store": row.Damaged.Store, "scope": "", "path": row.Damaged.Relative, "source_id": workflowID, "size": len(body), "sha256": hashBytes(body), "md5": hex.EncodeToString(md[:]), "b2_key": row.Candidate.Key, "source_file_id": row.Candidate.ID, "quarantine_path": quarantine, "quarantine_zero_sha256": zero.SHA256, "quarantine_retained_all_zero": true, "quarantine_unchanged": true, "original_path": original, "restored_mtime": info.ModTime().UTC().Format(time.RFC3339Nano), "format_proof_sha256": pre.Validation})
	}
	path := filepath.Join(desktopWork, "desktop_readback.json")
	if err = saveJSON(path, map[string]any{"byline": byline, "at": time.Now().UTC().Format(time.RFC3339Nano), "count": 35, "workflow_id": workflowID, "manifest_sha256": manifestHash, "vps_validation_sha256": pre.Validation, "rows": rows, "quarantines_changed": 0}); err != nil {
		return "", err
	}
	receipt, err := readBounded(path, 32*1024*1024)
	if err != nil {
		return "", err
	}
	if err = transferReceipt(ctx, false, "desktop_readback.json"); err != nil {
		return "", err
	}
	return hashBytes(receipt), nil
}

// heartbeat emits periodic Activity liveness; input context/stage, output stop channel; Temporal heartbeat effects only; choose around bounded I/O.
func heartbeat(ctx context.Context, name string) chan struct{} {
	done := make(chan struct{})
	activity.RecordHeartbeat(ctx, name)
	go func() {
		tick := time.NewTicker(15 * time.Second)
		defer tick.Stop()
		for {
			select {
			case <-done:
				return
			case <-tick.C:
				activity.RecordHeartbeat(ctx, name)
			}
		}
	}()
	return done
}

// DesktopFRestore dispatches fixed Windows stages; inputs name/proof, output receipt SHA; bounded thirty-five-file I/O only; choose on dedicated desktop queue.
func DesktopFRestore(ctx context.Context, name, proof string) (string, error) {
	if runtime.GOOS != "windows" || filepath.Clean(os.Getenv("RESTORATION_AUDIT_WORK")) != filepath.Clean(desktopWork) {
		return "", fmt.Errorf("desktop role path or OS")
	}
	done := heartbeat(ctx, name)
	defer close(done)
	switch name {
	case "preflight":
		return "", preflight(ctx, proof)
	case "copy":
		return "", copyOriginals(ctx)
	case "readback":
		return desktopReadback(ctx)
	default:
		return "", fmt.Errorf("unknown desktop stage")
	}
}

// serverStage invokes one fixed Python validation/catalog Activity; inputs stage/receipt SHA, output proof SHA; VPS-only validation/catalog effects.
func serverStage(ctx context.Context, name, proof string) (string, error) {
	if runtime.GOOS != "linux" || os.Getenv("RESTORATION_AUDIT_WORK") != serverWork {
		return "", fmt.Errorf("server role path or OS")
	}
	if name != "validate" && name != "catalog" && name != "catalog_readback" {
		return "", fmt.Errorf("unknown server stage")
	}
	done := heartbeat(ctx, name)
	defer close(done)
	log, err := os.OpenFile(filepath.Join(serverWork, name+".activity.log"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600)
	if err != nil {
		return "", err
	}
	defer log.Close()
	args := []string{"-B", "/data/consignatio/restoration-audit-20261005/restoration_f_zero_20261006.py", name, "--work", serverWork}
	if name != "validate" {
		if len(proof) != 64 {
			return "", fmt.Errorf("desktop receipt SHA")
		}
		args = append(args, "--desktop-readback-sha256", proof)
	}
	cmd := exec.CommandContext(ctx, "python3", args...)
	cmd.Stdout = log
	cmd.Stderr = log
	if err = cmd.Run(); err != nil {
		return "", fmt.Errorf("python stage failed")
	}
	if name == "validate" {
		data, e := readBounded(filepath.Join(serverWork, "vps_validation.json"), 32*1024*1024)
		if e != nil {
			return "", e
		}
		return hashBytes(data), nil
	}
	return "", nil
}

// restore sequences VPS proof, local preflight/copy/readback and catalog readback; inputs none, output desktop SHA; separately tracked no-retry Activities.
func restore(ctx workflow.Context) (string, error) {
	options := workflow.ActivityOptions{TaskQueue: serverQueue, StartToCloseTimeout: 30 * time.Minute, ScheduleToCloseTimeout: 60 * time.Minute, HeartbeatTimeout: time.Minute, RetryPolicy: &temporal.RetryPolicy{MaximumAttempts: 1}}
	server := workflow.WithActivityOptions(ctx, options)
	var proof string
	if err := workflow.ExecuteActivity(server, "ServerFRestore", "validate", "").Get(ctx, &proof); err != nil {
		return "", err
	}
	options.TaskQueue = desktopQueue
	desktop := workflow.WithActivityOptions(ctx, options)
	for _, name := range []string{"preflight", "copy"} {
		if err := workflow.ExecuteActivity(desktop, "DesktopFRestore", name, proof).Get(ctx, nil); err != nil {
			return "", err
		}
	}
	var readback string
	if err := workflow.ExecuteActivity(desktop, "DesktopFRestore", "readback", proof).Get(ctx, &readback); err != nil {
		return "", err
	}
	for _, name := range []string{"catalog", "catalog_readback"} {
		if err := workflow.ExecuteActivity(server, "ServerFRestore", name, readback).Get(ctx, nil); err != nil {
			return "", err
		}
	}
	return readback, nil
}

// run hosts only the chosen worker and records terminal history on server; input env, output error/receipt; starts workflow only in server role.
func run() error {
	role := os.Getenv("RESTORATION_ROLE")
	if role != "server" && role != "desktop" {
		return fmt.Errorf("invalid role")
	}
	if role == "server" && (runtime.GOOS != "linux" || os.Getenv("RESTORATION_AUDIT_WORK") != serverWork) {
		return fmt.Errorf("server environment")
	}
	if role == "desktop" && (runtime.GOOS != "windows" || filepath.Clean(os.Getenv("RESTORATION_AUDIT_WORK")) != filepath.Clean(desktopWork)) {
		return fmt.Errorf("desktop environment")
	}
	c, err := client.Dial(client.Options{HostPort: os.Getenv("TEMPORAL_HOST_PORT")})
	if err != nil {
		return fmt.Errorf("temporal connection failed")
	}
	defer c.Close()
	queue := serverQueue
	if role == "desktop" {
		queue = desktopQueue
	}
	w := worker.New(c, queue, worker.Options{MaxConcurrentActivityExecutionSize: 1})
	if role == "server" {
		w.RegisterWorkflowWithOptions(restore, workflow.RegisterOptions{Name: "RestorationFZero"})
		w.RegisterActivityWithOptions(serverStage, activity.RegisterOptions{Name: "ServerFRestore"})
	} else {
		w.RegisterActivityWithOptions(DesktopFRestore, activity.RegisterOptions{Name: "DesktopFRestore"})
	}
	if err = w.Start(); err != nil {
		return fmt.Errorf("worker start failed")
	}
	defer w.Stop()
	ctx, cancel := context.WithTimeout(context.Background(), 6*time.Hour)
	defer cancel()
	var run client.WorkflowRun
	if role == "server" {
		run, err = c.ExecuteWorkflow(ctx, client.StartWorkflowOptions{ID: workflowID, TaskQueue: serverQueue, WorkflowExecutionTimeout: 6 * time.Hour}, "RestorationFZero")
		if err != nil {
			return fmt.Errorf("workflow start failed")
		}
	} else {
		run = c.GetWorkflow(ctx, workflowID, "")
	}
	var result string
	getErr := run.Get(ctx, &result)
	if role == "desktop" {
		if getErr != nil {
			return fmt.Errorf("workflow did not complete")
		}
		return nil
	}
	events := map[string]int{}
	history := c.GetWorkflowHistory(ctx, run.GetID(), run.GetRunID(), false, 0)
	for history.HasNext() {
		event, e := history.Next()
		if e != nil {
			return fmt.Errorf("history read failed")
		}
		events[event.EventType.String()]++
	}
	if err = saveJSON(filepath.Join(serverWork, "temporal_receipt.json"), map[string]any{"byline": byline, "workflow_id": run.GetID(), "run_id": run.GetRunID(), "desktop_readback_sha256": result, "completed": getErr == nil, "events": events}); err != nil {
		return err
	}
	if getErr != nil {
		return fmt.Errorf("workflow did not complete")
	}
	return nil
}

// main reports bounded runner failure without command output/credentials; input env, output exit status; choose as one-shot server/controller or desktop worker.
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

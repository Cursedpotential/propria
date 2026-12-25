// The file host binds the existing SMS activities to one completed Cell move.
// The SDK input/output types implement the existing reader interface only.
// This worker never constructs a provider client. The shared adapter owns I/O.
package smsraw

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path"
	"strings"
	"sync"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"
)

type RetainedArchiveProvider struct {
	StorageScheme string `json:"storage_scheme"`
	Bucket        string `json:"bucket"`
	Key           string `json:"key"`
	Version       string `json:"version"`
	Size          int64  `json:"size"`
	SHA256        string `json:"sha256"`
	MD5           string `json:"provider_md5"`
	RetainSource  bool   `json:"retain_source"`
}

type RetainedArchiveOriginal struct {
	Operation      string                  `json:"operation"`
	Path           string                  `json:"path"`
	Commit         string                  `json:"commit"`
	Size           int64                   `json:"size"`
	SHA256         string                  `json:"sha256"`
	ProviderSource RetainedArchiveProvider `json:"provider_source"`
}

type VaultArchiveLineage struct {
	MemberOperation string                  `json:"archive_member_operation"`
	Member          string                  `json:"archive_member"`
	CRC32           string                  `json:"archive_crc32"`
	Original        RetainedArchiveOriginal `json:"original"`
}

type VaultPin struct {
	Cell      string               `json:"cell"`
	Package   string               `json:"package"`
	Revision  int64                `json:"membership_revision"`
	Operation string               `json:"operation"`
	Member    string               `json:"member_operation"`
	Manifest  string               `json:"manifest_sha256"`
	Library   string               `json:"library"`
	Commit    string               `json:"commit"`
	Key       string               `json:"key"`
	Path      string               `json:"path"`
	Size      int64                `json:"size"`
	Digest    string               `json:"sha256"`
	Holder    string               `json:"holder"`
	Archive   *VaultArchiveLineage `json:"archive_lineage,omitempty"`
}

type vaultRequest struct {
	Actor    string    `json:"actor,omitempty"`
	Apply    bool      `json:"apply,omitempty"`
	Action   string    `json:"action"`
	Members  []string  `json:"members,omitempty"`
	Query    string    `json:"query,omitempty"`
	Limit    int       `json:"limit,omitempty"`
	Names    bool      `json:"names,omitempty"`
	Pin      *VaultPin `json:"pin,omitempty"`
	Relative string    `json:"relative,omitempty"`
	Size     int64     `json:"size,omitempty"`
	Digest   string    `json:"sha256,omitempty"`
}

func (r vaultRequest) run(ctx context.Context, input io.Reader, output io.Writer) error {
	header, err := json.Marshal(r)
	if err != nil || len(header) >= 65535 {
		return errors.New("invalid vault request")
	}
	cmd := exec.CommandContext(ctx, "python3", "-m", "server.studio.sms_vault")
	cmd.Stdin = io.MultiReader(bytes.NewReader(append(header, '\n')), input)
	cmd.Stdout = output
	var problem bytes.Buffer
	cmd.Stderr = &problem
	if err := cmd.Run(); err != nil {
		if ctx.Err() != nil {
			return ctx.Err()
		}
		reason := strings.TrimSpace(problem.String())
		if len(reason) > 120 {
			reason = "adapter failure"
		}
		return fmt.Errorf("Cell %s failed (%s): %w", r.Action, reason, err)
	}
	return nil
}

func (r vaultRequest) metadata(ctx context.Context) (json.RawMessage, error) {
	var out bytes.Buffer
	if err := r.run(ctx, strings.NewReader(""), &out); err != nil {
		return nil, err
	}
	if out.Len() == 0 {
		return json.RawMessage("null"), nil
	}
	if out.Len() > 1750000 || !json.Valid(out.Bytes()) {
		return nil, errors.New("invalid or oversized vault metadata")
	}
	return json.RawMessage(out.Bytes()), nil
}

// CheckVault verifies the configured worker against the live library and Platform.
func CheckVault(ctx context.Context) (json.RawMessage, error) {
	return (vaultRequest{Action: "check"}).metadata(ctx)
}

type vaultStore struct {
	pin VaultPin
	mu  sync.Mutex
	xml *os.File
}

func (s *vaultStore) Close() error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.xml != nil {
		return s.xml.Close()
	}
	return nil
}

func vaultActivities(config Config, session *analysisSession) Activities {
	return Activities{ResolveStore: func(ctx context.Context, store SourceStore) (*Service, error) {
		if store.Scheme != "seafile" || store.Pin == nil || store.Pin.Library != store.Bucket {
			return nil, errors.New("missing vault identity")
		}
		if _, err := (vaultRequest{Action: "verify", Pin: store.Pin}).metadata(ctx); err != nil {
			return nil, err
		}
		cfg := config
		cfg.Scheme, cfg.Bucket = store.Scheme, store.Bucket
		service, err := New(cfg, &vaultStore{pin: *store.Pin})
		if err == nil {
			service.session = session
		}
		return service, err
	}}
}

// Use an unnamed file on the worker's block mount so every MMS range comes
// from the same verified revision. Kernel cleanup also covers process death.
func (s *vaultStore) GetObject(ctx context.Context, in *s3.GetObjectInput, _ ...func(*s3.Options)) (*s3.GetObjectOutput, error) {
	p := s.pin
	if aws.ToString(in.Key) != p.Key || aws.ToString(in.VersionId) != p.Commit || aws.ToString(in.Bucket) != p.Library {
		return nil, errors.New("source does not match the approved move")
	}
	start, end := int64(0), p.Size-1
	if in.Range != nil {
		if n, err := fmt.Sscanf(*in.Range, "bytes=%d-%d", &start, &end); n != 2 || err != nil || start < 0 || end < start || end >= p.Size || *in.Range != fmt.Sprintf("bytes=%d-%d", start, end) {
			return nil, errors.New("invalid attachment range")
		}
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	if s.xml == nil {
		f, err := os.CreateTemp("", "sms-source-*")
		if err != nil {
			return nil, err
		}
		if err = os.Remove(f.Name()); err != nil {
			f.Close()
			return nil, err
		}
		if err = (vaultRequest{Action: "read", Pin: &p}).run(ctx, strings.NewReader(""), f); err != nil {
			f.Close()
			return nil, err
		}
		stat, err := f.Stat()
		if err != nil || stat.Size() != p.Size {
			f.Close()
			return nil, errors.New("vault source length mismatch")
		}
		s.xml = f
	}
	n := end - start + 1
	return &s3.GetObjectOutput{Body: io.NopCloser(io.NewSectionReader(s.xml, start, n)), VersionId: aws.String(p.Commit), ContentLength: aws.Int64(n)}, nil
}

func (s *vaultStore) PutArtifact(ctx context.Context, key, _ string, body io.Reader, size int64) (string, error) {
	relative, ok := strings.CutPrefix(key, path.Dir(s.pin.Key)+"/")
	if !ok || path.Clean(relative) != relative || size <= 0 {
		return "", errors.New("invalid Package output")
	}
	src, ok := body.(io.ReadSeeker)
	if !ok {
		return "", errors.New("Package output must be rewindable")
	}
	h := sha256.New()
	if n, err := io.Copy(h, src); err != nil || n != size {
		return "", errors.New("incomplete Package output")
	}
	if _, err := src.Seek(0, io.SeekStart); err != nil {
		return "", err
	}
	req := vaultRequest{Action: "publish", Pin: &s.pin, Relative: relative, Size: size, Digest: hex.EncodeToString(h.Sum(nil))}
	var out bytes.Buffer
	if err := req.run(ctx, src, &out); err != nil {
		return "", err
	}
	var version string
	if json.Unmarshal(out.Bytes(), &version) != nil || version == "" {
		return "", errors.New("missing verified derivative receipt")
	}
	return version, nil
}

func (a Activities) checked(ctx context.Context, store *SourceStore, cell, sourceID, readKey, version, holder string, size int64) (*Service, error) {
	if store == nil || store.Pin == nil {
		return nil, temporal.NewNonRetryableApplicationError("Completed move required", "SMSCellVaultRequired", nil)
	}
	p := store.Pin
	if p.Cell != cell || p.Commit != version || p.Size != size || size <= 0 || p.Holder != holder || (holder != "matt" && holder != "katrina") ||
		base64.RawURLEncoding.EncodeToString([]byte(p.Key)) != sourceID || (readKey != "" && readKey != p.Key) {
		return nil, temporal.NewNonRetryableApplicationError("Backup, holder or revision changed", "SMSCellVaultRequired", nil)
	}
	return a.service(ctx, store)
}

func (a Activities) checkedCopy(ctx context.Context, p Prepared) (*Service, error) {
	if archiveSource(p.SourceStore) != nil {
		return nil, errors.New("Archive derivative requires an approved whole-source native template")
	}
	holder, _ := p.Options.Extra["backup_holder"].(string)
	table := Names.RawTable
	if holder == "katrina" {
		table = Names.HolderRawTables[holder]
	}
	if p.Options.RawTable != table || p.Options.Extra["cell_id"] != p.Options.AttachmentBucket || p.Options.AttachmentDir != path.Base(path.Dir(p.Key))+"/attachments/" || p.SourceStore == nil || p.Options.B2Address != p.SourceStore.Scheme+":"+p.SourceStore.Bucket+"/"+p.Key {
		return nil, errors.New("copy target does not match the approved source")
	}
	return a.checked(ctx, p.SourceStore, p.Options.AttachmentBucket, base64.RawURLEncoding.EncodeToString([]byte(p.Key)), p.ReadKey, p.VersionID, holder, p.Options.FileSize)
}

func (s *Service) closeSource() {
	if c, ok := s.s3.(io.Closer); ok {
		_ = c.Close()
	}
}

// Only small index results travel through Temporal. File bytes stay on the file host.
func vaultInfo(ctx context.Context, r vaultRequest) (json.RawMessage, error) {
	switch r.Action {
	case "cached", "check", "search":
		r.Pin = nil
	case "retire_duplicate", "threads.json", "lint.json", "lint", "verify", "attachment", "member", "head", "vault_file":
		if r.Pin == nil {
			return nil, errors.New("missing Package pin")
		}
	default:
		return nil, errors.New("unsupported vault metadata request")
	}
	return r.metadata(ctx)
}

func vaultInfoFlow(ctx workflow.Context, r vaultRequest) (json.RawMessage, error) {
	var result json.RawMessage
	timeout := 90 * time.Second
	if r.Action == "lint" {
		timeout = seconds(Names.ProcessSeconds)
	}
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{StartToCloseTimeout: timeout, RetryPolicy: once})
	err := workflow.ExecuteActivity(ctx, "sms_vault_info", r).Get(ctx, &result)
	return result, err
}

type cellVaultPlacement struct {
	OperationID string   `json:"operation_id,omitempty"`
	Cell        string   `json:"cell"`
	Revision    int      `json:"revision"`
	Packages    []string `json:"packages"`
	Actor       string   `json:"actor"`
}

func placeCellVault(ctx context.Context, r cellVaultPlacement) error {
	request, err := json.Marshal(r)
	if err != nil {
		return err
	}
	cmd := exec.CommandContext(ctx, "python3", "-m", "server.studio.vault_placement")
	cmd.Stdin = bytes.NewReader(request)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	return cmd.Run()
}

func cellVaultPlacementFlow(ctx workflow.Context, r cellVaultPlacement) error {
	ctx = workflow.WithActivityOptions(ctx, workflow.ActivityOptions{
		StartToCloseTimeout: 24 * time.Hour, RetryPolicy: once,
	})
	return workflow.ExecuteActivity(ctx, "cell_vault_placement", r).Get(ctx, nil)
}

func RegisterVault(r Registrar, cfg Config) func() {
	r.RegisterWorkflowWithOptions(cellVaultPlacementFlow, workflow.RegisterOptions{Name: "cell_vault_placement_workflow"})
	r.RegisterActivityWithOptions(placeCellVault, activity.RegisterOptions{Name: "cell_vault_placement"})
	session := &analysisSession{target: cfg.Surreal}
	a := vaultActivities(cfg, session)
	Register(r, a)
	r.RegisterWorkflowWithOptions(retainedFlow, workflow.RegisterOptions{Name: Names.RetainedWorkflow})
	r.RegisterActivityWithOptions(a.normalizeRetained, activity.RegisterOptions{Name: Names.RetainedActivity})
	r.RegisterWorkflowWithOptions(vaultInfoFlow, workflow.RegisterOptions{Name: "sms_vault_info_workflow"})
	r.RegisterActivityWithOptions(vaultInfo, activity.RegisterOptions{Name: "sms_vault_info"})
	return func() { session.close(nil) }
}

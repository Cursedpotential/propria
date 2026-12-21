package acquisition

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/url"
	"os"
	"os/exec"
	"time"

	"github.com/Cursedpotential/probata/engine/humancontext"
	"go.temporal.io/sdk/activity"
)

// VaultMember identifies one association-backed file in a completed Cell move.
type VaultMember struct {
	Cell      string `json:"cell"`
	Package   string `json:"package"`
	Revision  int64  `json:"membership_revision"`
	Operation string `json:"operation"`
	Member    string `json:"member_operation"`
	Manifest  string `json:"manifest_sha256"`
	Library   string `json:"library"`
	Commit    string `json:"commit"`
	Path      string `json:"path"`
	Size      int64  `json:"size"`
	Digest    string `json:"sha256"`
}

// VaultSource is the read adapter for file-host Package activities.
type VaultSource struct {
	Member VaultMember
}

func (s VaultSource) Open(ctx context.Context, source humancontext.Source) (io.ReadCloser, humancontext.Source, error) {
	reader, err := s.read(ctx, source, 0, nil)
	return reader, source, err
}

func (s VaultSource) OpenRange(ctx context.Context, source humancontext.Source, start, end int64) (io.ReadCloser, error) {
	if start < 0 || end <= start || end > source.ByteLength {
		return nil, errors.New("invalid original range")
	}
	return s.read(ctx, source, start, &end)
}

func (s VaultSource) read(ctx context.Context, source humancontext.Source, start int64, end *int64) (io.ReadCloser, error) {
	pin := s.Member
	ref, err := url.Parse(source.SourceRef)
	if err != nil || ref.Scheme != "seafile" || ref.Host != pin.Library || ref.Path != pin.Path ||
		ref.User != nil || ref.Fragment != "" || ref.RawQuery != "" || ref.ForceQuery ||
		source.ProviderVersionID != pin.Commit || source.ByteLength != pin.Size {
		return nil, errors.New("registered source differs from the completed vault member")
	}
	header, err := json.Marshal(struct {
		Pin   VaultMember `json:"pin"`
		Start int64       `json:"start"`
		End   *int64      `json:"end,omitempty"`
	}{pin, start, end})
	if err != nil || len(header) >= 65535 {
		return nil, errors.New("invalid vault member request")
	}
	f, err := os.CreateTemp("", "vault-original-*")
	if err != nil {
		return nil, err
	}
	if err = os.Remove(f.Name()); err != nil {
		f.Close()
		return nil, err
	}
	cmd := exec.CommandContext(ctx, "python3", "-m", "server.studio.vault_member_read")
	cmd.Stdin = bytes.NewReader(append(header, '\n'))
	cmd.Stdout = f
	done := make(chan struct{})
	if activity.IsActivity(ctx) && end == nil {
		go func() {
			ticker := time.NewTicker(5 * time.Second)
			defer ticker.Stop()
			for {
				select {
				case <-done:
					return
				case <-ctx.Done():
					return
				case <-ticker.C:
					activity.RecordHeartbeat(ctx, "verifying original")
				}
			}
		}()
	}
	err = cmd.Run()
	close(done)
	if err != nil {
		f.Close()
		if ctx.Err() != nil {
			return nil, ctx.Err()
		}
		return nil, errors.New("completed vault member read failed")
	}
	if _, err := f.Seek(0, io.SeekStart); err != nil {
		f.Close()
		return nil, err
	}
	return f, nil
}

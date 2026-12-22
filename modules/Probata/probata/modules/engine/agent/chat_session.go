package agent

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"os"
	"os/exec"
	"sync"
	"sync/atomic"
	"time"

	"github.com/Cursedpotential/probata/engine/steprunner"
	"go.temporal.io/sdk/activity"
)

// Only framed requests cross this private pipe. A write lock protects the frame,
// not the tool execution. Replies can complete in any order.
type chatReply struct {
	ID     string         `json:"id"`
	Result map[string]any `json:"result"`
	Error  string         `json:"error"`
}
type chatSession struct {
	cmd   *exec.Cmd
	in    io.WriteCloser
	write sync.Mutex
	calls sync.Map
	done  chan struct{}
}

var chatRuntime struct {
	sync.Mutex
	current *chatSession
	seq     atomic.Uint64
}

func chatProcess() (*chatSession, error) {
	chatRuntime.Lock()
	defer chatRuntime.Unlock()
	if s := chatRuntime.current; s != nil {
		select {
		case <-s.done:
		default:
			return s, nil
		}
	}
	cfg, err := steprunner.ConfigFromEnv(os.Getenv)
	if err != nil {
		return nil, err
	}
	cmd := exec.Command(cfg.Python, "-B", "-u", "-m", "server.analysis.chat_tool_session")
	cmd.Dir = cfg.PythonRoot
	cmd.Stderr = os.Stderr
	cmd.Env = []string{"PYTHONPATH=" + cfg.PythonRoot, "OMP_NUM_THREADS=1", "MKL_NUM_THREADS=1", "OPENBLAS_NUM_THREADS=1", "TOKENIZERS_PARALLELISM=false"}
	for _, key := range []string{"PATH", "HOME", "LANG", "LC_ALL", "TZ", "SSL_CERT_FILE", "SSL_CERT_DIR", "COPY_QUALITY_REGISTRY_FILE", "PLATFORM_API_URL", "PACKAGE_ANALYSIS_SURREAL_URL", "PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL", "PACKAGE_ANALYSIS_SURREAL_USER_FILE", "PACKAGE_ANALYSIS_SURREAL_PASSWORD_FILE", "CHAT_EXTRACTION_CACHE_URL", "OPENROUTER_CHAT_API_KEY_FILE", "LITELLM_BASE_URL", "LITELLM_API_KEY_FILE", "CHAT_DIRECT_BASE_URL", "CHAT_DIRECT_OPTIONS", "CHAT_DIRECT_API_KEY_FILE", "CHAT_DIRECT_API_KEY", "DECISION_API_KEY_FILE", "DECISION_API_KEY"} {
		if value, ok := os.LookupEnv(key); ok {
			cmd.Env = append(cmd.Env, key+"="+value)
		}
	}
	in, err := cmd.StdinPipe()
	if err != nil {
		return nil, err
	}
	out, err := cmd.StdoutPipe()
	if err != nil {
		in.Close()
		return nil, err
	}
	if err = cmd.Start(); err != nil {
		in.Close()
		out.Close()
		return nil, err
	}
	s := &chatSession{cmd: cmd, in: in, done: make(chan struct{})}
	chatRuntime.current = s
	go func() {
		defer close(s.done)
		defer in.Close()
		reader := bufio.NewScanner(out)
		reader.Buffer(make([]byte, 65536), 4<<20)
		for reader.Scan() {
			var r chatReply
			if json.Unmarshal(reader.Bytes(), &r) != nil || r.ID == "" {
				break
			}
			if dst, ok := s.calls.LoadAndDelete(r.ID); ok {
				dst.(chan chatReply) <- r
			}
		}
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
	}()
	slog.Info("Started persistent extraction tools", "pid", cmd.Process.Pid)
	return s, nil
}

func CloseChatTools() {
	chatRuntime.Lock()
	s := chatRuntime.current
	chatRuntime.current = nil
	chatRuntime.Unlock()
	if s != nil {
		_ = s.in.Close()
		select {
		case <-s.done:
		case <-time.After(5 * time.Second):
			_ = s.cmd.Process.Kill()
		}
	}
}

func (s *chatSession) call(ctx context.Context, tool string, params map[string]any) (map[string]any, error) {
	id := fmt.Sprint(chatRuntime.seq.Add(1))
	frame, err := json.Marshal(map[string]any{"id": id, "tool": tool, "params": params})
	if err != nil {
		return nil, err
	}
	replies := make(chan chatReply, 1)
	s.calls.Store(id, replies)
	defer s.calls.Delete(id)
	s.write.Lock()
	err = ctx.Err()
	if err == nil {
		_, err = s.in.Write(append(frame, '\n'))
	}
	s.write.Unlock()
	if err != nil {
		return nil, err
	}
	tick := time.NewTicker(10 * time.Second)
	defer tick.Stop()
	for {
		select {
		case r := <-replies:
			if r.Error != "" || r.Result == nil {
				return nil, fmt.Errorf("chat tool %s failed", tool)
			}
			return r.Result, nil
		case <-tick.C:
			activity.RecordHeartbeat(ctx, tool)
		case <-s.done:
			return nil, errors.New("chat session ended")
		case <-ctx.Done():
			return nil, ctx.Err()
		}
	}
}

// ProcessChatWindow runs one independent LangChainGo plan per window.
// The durable activity returns only a commit receipt, never intermediate text.
func ProcessChatWindow(ctx context.Context, selection map[string]any) (map[string]any, error) {
	s, err := chatProcess()
	if err != nil {
		return nil, err
	}
	var receipt map[string]any
	step := func(name, description string) chatTool {
		return chatTool{name, description, func() error {
			start := time.Now()
			result, err := s.call(ctx, name, selection)
			if err != nil {
				return err
			}
			if name == "extract_approved_chat_claims" {
				receipt = result
				delete(receipt, "pending")
			}
			slog.Info("Extraction tool complete", "tool", name, "elapsed_ms", time.Since(start).Milliseconds(), "pid", s.cmd.Process.Pid)
			return nil
		}}
	}
	plan := chatPlan{step("read_chat_units", "Run the pinned extraction passes."), step("find_chat_omissions", "Check coverage on the same window."), step("extract_approved_chat_claims", "Commit the source-linked result.")}
	if err := plan.run(ctx); err != nil {
		return nil, err
	}
	if receipt == nil || receipt["extraction_run_id"] != selection["run_id"] {
		return nil, errors.New("missing or mismatched extraction receipt")
	}
	return receipt, nil
}

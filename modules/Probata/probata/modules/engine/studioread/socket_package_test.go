package studioread

import (
	"context"
	"encoding/json"
	"net"
	"os"
	"path/filepath"
	"runtime"
	"testing"
	"time"
)

func TestPrivateSocketDispatchesValidatedPackageTask(t *testing.T) {
	if runtime.GOOS != "linux" {
		t.Skip("private Studio socket requires Linux")
	}
	dir := t.TempDir()
	if err := os.Chmod(dir, 0o700); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(dir, "listing.sock")
	ctx, cancel := context.WithCancel(context.Background())
	called := make(chan json.RawMessage, 1)
	done, err := StartSocket(ctx, path, nil, nil, func(_ context.Context, raw json.RawMessage) (any, error) {
		called <- raw
		return map[string]string{"workflow_id": "workflow-fixture", "run_id": "run-fixture"}, nil
	})
	if err != nil {
		cancel()
		t.Fatal(err)
	}
	defer func() {
		cancel()
		if err := <-done; err != nil {
			t.Error(err)
		}
	}()
	connection, err := net.DialTimeout("unix", path, 2*time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer connection.Close()
	if err := connection.SetDeadline(time.Now().Add(5 * time.Second)); err != nil {
		t.Fatal(err)
	}
	request := `{"operation":"start_package_task","task":{"package_id":"pkg_fixture","request_key":"k"}}` + "\n"
	if _, err := connection.Write([]byte(request)); err != nil {
		t.Fatal(err)
	}
	var reply struct {
		Data  map[string]string `json:"data"`
		Error *socketError      `json:"error"`
	}
	if err := json.NewDecoder(connection).Decode(&reply); err != nil {
		t.Fatal(err)
	}
	if reply.Error != nil || reply.Data["workflow_id"] != "workflow-fixture" || reply.Data["run_id"] != "run-fixture" {
		t.Fatalf("unexpected reply: %+v", reply)
	}
	select {
	case raw := <-called:
		var task map[string]string
		if err := json.Unmarshal(raw, &task); err != nil || task["package_id"] != "pkg_fixture" || task["request_key"] != "k" {
			t.Fatalf("unexpected task %s: %v", raw, err)
		}
	default:
		t.Fatal("package command was not called")
	}
}

package studioread

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net"
	"os"
	"path/filepath"
	"runtime"
	"sync"
	"syscall"
	"time"
)

const SocketPathEnv = "PROPRIA_STUDIO_SOCKET_PATH"

const (
	maxSocketRequestBytes = 16 * 1024
	maxSocketRequests     = 16
	socketReadTimeout     = 5 * time.Second
	socketQueryTimeout    = 10 * time.Second
	socketWriteTimeout    = 10 * time.Second
	staleSocketTimeout    = time.Second
)

type socketRequest struct {
	Operation string `json:"operation"`
	After     string `json:"after"`
	Limit     int    `json:"limit"`
}

type socketError struct {
	Status  int    `json:"status"`
	Code    string `json:"code"`
	Message string `json:"message"`
}

type socketResponse struct {
	Data  *Page        `json:"data,omitempty"`
	Error *socketError `json:"error,omitempty"`
}

// StartSocket binds the provisioned private socket. The returned channel closes
// after the listener and all its connections stop, with an error if serving fails.
func StartSocket(ctx context.Context, path string, listing *Listing) (<-chan error, error) {
	if runtime.GOOS != "linux" {
		return nil, errors.New("Studio socket listener requires Linux")
	}
	if !filepath.IsAbs(path) || path != filepath.Clean(path) {
		return nil, errors.New("Studio socket path must be a clean absolute path")
	}
	directory := filepath.Dir(path)
	info, err := os.Lstat(directory)
	if err != nil {
		return nil, fmt.Errorf("inspect Studio socket directory: %w", err)
	}
	if !info.IsDir() || info.Mode().Perm()&0o027 != 0 {
		return nil, errors.New("Studio socket directory must be private and writable only by its owner")
	}
	unlock, err := lockSocketDirectory(directory)
	if err != nil {
		return nil, fmt.Errorf("lock Studio socket directory: %w", err)
	}
	listener, socketInfo, err := bindSocket(path)
	if err != nil {
		unlock()
		return nil, err
	}

	done := make(chan error, 1)
	go func() {
		defer close(done)
		defer unlock()
		defer removeOwnedSocket(path, socketInfo)
		if err := serveSocket(ctx, listener, listing); err != nil {
			done <- err
		}
	}()
	return done, nil
}

func bindSocket(path string) (*net.UnixListener, os.FileInfo, error) {
	if err := clearStaleSocket(path); err != nil {
		return nil, nil, err
	}
	listener, err := net.ListenUnix("unix", &net.UnixAddr{Name: path, Net: "unix"})
	if err != nil {
		return nil, nil, fmt.Errorf("bind Studio socket: %w", err)
	}
	// Remove the bound inode while still holding the directory lock.
	listener.SetUnlinkOnClose(false)
	info, err := os.Lstat(path)
	if err != nil {
		listener.Close()
		return nil, nil, fmt.Errorf("inspect bound Studio socket: %w", err)
	}
	if info.Mode()&os.ModeSocket == 0 {
		listener.Close()
		return nil, nil, errors.New("bound Studio socket path changed")
	}
	if err := os.Chmod(path, 0o660); err != nil {
		listener.Close()
		removeOwnedSocket(path, info)
		return nil, nil, fmt.Errorf("set Studio socket permissions: %w", err)
	}
	return listener, info, nil
}

func clearStaleSocket(path string) error {
	info, err := os.Lstat(path)
	if errors.Is(err, os.ErrNotExist) {
		return nil
	}
	if err != nil {
		return fmt.Errorf("inspect existing Studio socket path: %w", err)
	}
	if info.Mode()&os.ModeSocket == 0 {
		return errors.New("Studio socket path is occupied by a non-socket")
	}
	connection, err := net.DialTimeout("unix", path, staleSocketTimeout)
	if err == nil {
		connection.Close()
		return errors.New("Studio socket is already serving")
	}
	if !errors.Is(err, syscall.ECONNREFUSED) {
		return fmt.Errorf("check existing Studio socket: %w", err)
	}
	current, err := os.Lstat(path)
	if err != nil {
		return fmt.Errorf("recheck existing Studio socket: %w", err)
	}
	if current.Mode()&os.ModeSocket == 0 || !os.SameFile(info, current) {
		return errors.New("Studio socket path changed during stale socket check")
	}
	if err := os.Remove(path); err != nil {
		return fmt.Errorf("remove stale Studio socket: %w", err)
	}
	return nil
}

func removeOwnedSocket(path string, bound os.FileInfo) {
	current, err := os.Lstat(path)
	if err == nil && current.Mode()&os.ModeSocket != 0 && os.SameFile(bound, current) {
		if err := os.Remove(path); err != nil {
			slog.Warn("remove Studio socket", "error", err)
		}
	}
}

func serveSocket(ctx context.Context, listener *net.UnixListener, listing *Listing) error {
	ctx, cancel := context.WithCancel(ctx)
	stop := context.AfterFunc(ctx, func() { listener.Close() })
	slots := make(chan struct{}, maxSocketRequests)
	var requests sync.WaitGroup
	defer func() {
		cancel()
		stop()
		listener.Close()
		requests.Wait()
	}()

	for {
		select {
		case slots <- struct{}{}:
		case <-ctx.Done():
			return nil
		}
		connection, err := listener.AcceptUnix()
		if err != nil {
			if ctx.Err() != nil {
				return nil
			}
			return fmt.Errorf("accept Studio socket connection: %w", err)
		}
		requests.Go(func() {
			defer func() { <-slots }()
			handleSocketRequest(ctx, connection, listing)
		})
	}
}

func handleSocketRequest(ctx context.Context, connection *net.UnixConn, listing *Listing) {
	defer connection.Close()
	stop := context.AfterFunc(ctx, func() { connection.Close() })
	defer stop()
	if err := connection.SetReadDeadline(time.Now().Add(socketReadTimeout)); err != nil {
		return
	}
	line, err := bufio.NewReaderSize(connection, maxSocketRequestBytes).ReadSlice('\n')
	var request socketRequest
	var response socketResponse
	switch {
	case err != nil || json.Unmarshal(line, &request) != nil:
		response.Error = &socketError{400, "bad_request", "expected a bounded newline-terminated JSON request"}
	case request.Operation != "list_containers":
		response.Error = &socketError{400, "bad_request", "unsupported Studio socket operation"}
	default:
		queryCtx, cancel := context.WithTimeout(ctx, socketQueryTimeout)
		page, err := listing.Containers(queryCtx, request.After, request.Limit)
		cancel()
		if err == nil {
			response.Data = &page
		} else if readError, ok := errors.AsType[*Error](err); ok {
			response.Error = &socketError{readError.Status, readError.Code, readError.Message}
		} else {
			slog.Error("list Studio containers", "error", err)
			response.Error = &socketError{500, "internal_error", "Studio container listing failed"}
		}
	}
	if err := connection.SetWriteDeadline(time.Now().Add(socketWriteTimeout)); err != nil {
		return
	}
	if err := json.NewEncoder(connection).Encode(response); err != nil && ctx.Err() == nil {
		slog.Debug("write Studio socket response", "error", err)
	}
}

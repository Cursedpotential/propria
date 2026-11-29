package main

import (
	"crypto/sha256"
	"crypto/subtle"
	"encoding/hex"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"path"
	"strings"
	"sync"
	"time"

	"github.com/migadu/go-webdav"
	"golang.org/x/sys/unix"
)

const (
	desktopRoot  = "/holdings-local/desktop"
	exchangeRoot = "/holdings-local/exchange"
)

func main() {
	if len(os.Args) == 3 && os.Args[1] == "local-worker" {
		runLocalWorker(os.Args[2])
		return
	}
	if len(os.Args) != 2 || os.Args[1] == "" {
		log.Fatal("the existing owner DAV listener address is required")
	}
	localLabels := [2]string{os.Getenv("HOLDINGS_LOCAL_DAV_DESKTOP_LABEL"), os.Getenv("HOLDINGS_LOCAL_DAV_EXCHANGE_LABEL")}
	if localLabels[0] == "" || localLabels[1] == "" || strings.EqualFold(localLabels[0], localLabels[1]) {
		log.Fatal("The configured Holdings local mount labels are invalid")
	}
	ownerName := requiredFingerprint("HOLDINGS_LOCAL_DAV_OWNER_NAME_SHA256")
	ownerPassword := requiredFingerprint("HOLDINGS_LOCAL_DAV_OWNER_PASSWORD_SHA256")
	localOwnerRoutes := [2]http.Handler{
		startLocalWorker("desktop", "127.0.0.1:8333"),
		startLocalWorker("exchange", "127.0.0.1:8334"),
	}
	ownerDAV := &httputil.ReverseProxy{
		Rewrite: func(request *httputil.ProxyRequest) {
			request.SetURL(&url.URL{Scheme: "http", Host: "127.0.0.1:8330"})
			// rclone checks an absolute DAV Destination against the request Host.
			request.Out.Host = request.In.Host
		},
		ErrorHandler: func(w http.ResponseWriter, _ *http.Request, _ error) {
			http.Error(w, "Holdings storage is unavailable", http.StatusBadGateway)
		},
	}
	for _, endpoint := range []struct {
		addr    string
		handler http.Handler
	}{
		{os.Args[1], routeOwnerDAV(ownerDAV, localLabels, localOwnerRoutes, ownerName, ownerPassword)},
	} {
		listener, err := net.Listen("tcp", endpoint.addr)
		if err != nil {
			log.Fatal("could not bind a Holdings DAV listener")
		}
		server := &http.Server{
			Handler:           endpoint.handler,
			ReadHeaderTimeout: 10 * time.Second,
			IdleTimeout:       90 * time.Second,
		}
		go func() {
			if err := server.Serve(listener); err != nil && err != http.ErrServerClosed {
				log.Fatal("a Holdings DAV listener stopped")
			}
		}()
	}
	select {}
}

func startLocalWorker(kind, addr string) http.Handler {
	go func() {
		for attempt := 0; attempt < 3; attempt++ {
			start := time.Now()
			worker := exec.Command("/proc/self/exe", "local-worker", kind)
			worker.Stdout, worker.Stderr = os.Stdout, os.Stderr
			if err := worker.Run(); err != nil {
				log.Printf("Holdings %s worker unavailable: %v", kind, err)
			}
			if time.Since(start) >= time.Minute {
				attempt = -1
			}
			time.Sleep(time.Second << min(attempt+1, 3))
		}
		log.Printf("Holdings %s worker failed its recovery attempts", kind)
	}()
	return &httputil.ReverseProxy{
		Rewrite: func(request *httputil.ProxyRequest) {
			request.SetURL(&url.URL{Scheme: "http", Host: addr})
			request.Out.Host = request.In.Host
		},
		ErrorHandler: func(w http.ResponseWriter, _ *http.Request, _ error) {
			http.Error(w, "This Holdings folder is unavailable", http.StatusServiceUnavailable)
		},
	}
}

func requiredFingerprint(variable string) [sha256.Size]byte {
	encoded, err := hex.DecodeString(os.Getenv(variable))
	if err != nil || len(encoded) != sha256.Size {
		log.Fatal("A configured Holdings local mount identity is invalid")
	}
	return [sha256.Size]byte(encoded)
}

func localDAV(root string, expected [sha256.Size]byte, requireSMB bool, prefix string, locks webdav.LockSystem, stageFingerprint *[sha256.Size]byte) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if locks == nil && !readOnlyMethod(r.Method) {
			http.Error(w, "This Holdings discovery route is read-only", http.StatusMethodNotAllowed)
			return
		}
		anchor, err := os.Open(root)
		if err != nil {
			http.Error(w, "This Holdings folder is unavailable", http.StatusServiceUnavailable)
			return
		}
		defer anchor.Close()
		mount, ok := approvedMount(root, anchor.Fd(), expected, requireSMB)
		if !ok {
			http.Error(w, "This Holdings folder is unavailable", http.StatusServiceUnavailable)
			return
		}
		if !readOnlyMethod(r.Method) && unix.Faccessat2(int(anchor.Fd()), ".", unix.W_OK|unix.X_OK, unix.AT_EACCESS) != nil {
			http.Error(w, "The Holdings broker lacks write access to this folder", http.StatusForbidden)
			return
		}
		dav := webdav.Handler{
			FileSystem: mountedFS{root: int(anchor.Fd()), prefix: prefix, exactNames: requireSMB, stageFingerprint: stageFingerprint, mount: mount},
			LockSystem: locks,
		}
		dav.ServeHTTP(w, r)
	})
}

func approvedMountPresent(root string, fd uintptr, expected [sha256.Size]byte, requireSMB bool) bool {
	_, ok := approvedMount(root, fd, expected, requireSMB)
	return ok
}

type mountedIdentity struct {
	smbSource, smbUser, smbDomain string
}

func approvedMount(root string, fd uintptr, expected [sha256.Size]byte, requireSMB bool) (mountedIdentity, bool) {
	var result mountedIdentity
	info, err := os.ReadFile(fmt.Sprintf("/proc/self/fdinfo/%d", fd))
	if err != nil {
		return result, false
	}
	mountID := ""
	for _, line := range strings.Split(string(info), "\n") {
		if value, found := strings.CutPrefix(line, "mnt_id:"); found {
			mountID = strings.TrimSpace(value)
			break
		}
	}
	if mountID == "" {
		return result, false
	}
	contents, err := os.ReadFile("/proc/self/mountinfo")
	if err != nil {
		return result, false
	}
	approved := false
	for _, line := range strings.Split(string(contents), "\n") {
		left, right, found := strings.Cut(line, " - ")
		mount, fs := strings.Fields(left), strings.Fields(right)
		if !found || len(mount) < 6 || len(fs) < 3 {
			continue
		}
		// Private bind propagation prevents later host mount changes reaching
		// this namespace. Reject descendants already present in the bind.
		if strings.HasPrefix(mount[4], root+"/") {
			return result, false
		}
		if mount[0] != mountID || mount[4] != root {
			continue
		}
		if requireSMB && fs[0] != "cifs" && fs[0] != "smb3" {
			return result, false
		}
		// Kernel-escaped filesystem root, type and original mount source.
		identity := strings.Join([]string{mount[3], fs[0], fs[1]}, "\x00")
		approved = sha256.Sum256([]byte(identity)) == expected
		if requireSMB {
			result.smbSource = fs[1]
			for _, option := range strings.Split(fs[2], ",") {
				name, value, found := strings.Cut(option, "=")
				if !found {
					continue
				}
				switch name {
				case "username":
					result.smbUser = value
				case "domain":
					result.smbDomain = value
				}
			}
			approved = approved && result.smbSource != "" && result.smbUser != ""
		}
	}
	return result, approved
}

func readOnlyMethod(method string) bool {
	return method == http.MethodGet || method == http.MethodHead || method == http.MethodOptions || method == "PROPFIND"
}

func routeOwnerDAV(next http.Handler, localLabels [2]string, local [2]http.Handler, ownerName, ownerPassword [sha256.Size]byte) http.Handler {
	// Keep the DAV lock check and its effect ordered. All local mutation
	// and lock methods share this entry point and the same lock table.
	var localMutation [2]sync.Mutex
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		index := localIndex(r.URL.Path, localLabels)
		switch r.Method {
		case http.MethodGet, http.MethodHead, http.MethodOptions, "PROPFIND":
		case http.MethodPut, http.MethodDelete, "MKCOL", "PROPPATCH", "LOCK", "UNLOCK", "MOVE", "COPY":
			if !belowMount(r.URL.Path) {
				http.Error(w, "Holdings mount labels are fixed", http.StatusForbidden)
				return
			}
		default:
			http.Error(w, "Unsupported Holdings DAV method", http.StatusMethodNotAllowed)
			return
		}

		if r.Method == "MOVE" || r.Method == "COPY" {
			destinations := r.Header.Values("Destination")
			if len(destinations) != 1 {
				http.Error(w, "Invalid Holdings destination", http.StatusForbidden)
				return
			}
			destination := writableDestination(destinations[0], r.Host)
			if destination == nil {
				http.Error(w, "Invalid Holdings destination", http.StatusForbidden)
				return
			}
			destinationIndex := localIndex(destination.Path, localLabels)
			if index != destinationIndex && (index >= 0 || destinationIndex >= 0) {
				http.Error(w, "Use a destination on the same Holdings mount", http.StatusConflict)
				return
			}
		}
		if index >= 0 {
			username, password, ok := r.BasicAuth()
			givenName, givenPassword := sha256.Sum256([]byte(username)), sha256.Sum256([]byte(password))
			if !ok || subtle.ConstantTimeCompare(givenName[:], ownerName[:])&
				subtle.ConstantTimeCompare(givenPassword[:], ownerPassword[:]) != 1 {
				w.Header().Set("WWW-Authenticate", `Basic realm="Holdings"`)
				http.Error(w, "Holdings authorization required", http.StatusUnauthorized)
				return
			}
			mountLabel, _, _ := strings.Cut(strings.TrimPrefix(r.URL.Path, "/"), "/")
			if mountLabel != localLabels[index] {
				http.NotFound(w, r)
				return
			}
			if !readOnlyMethod(r.Method) {
				localMutation[index].Lock()
				defer localMutation[index].Unlock()
			}
			if r.Method == http.MethodPut {
				controller := http.NewResponseController(w)
				if err := controller.SetReadDeadline(time.Now().Add(uploadIdleTimeout)); err != nil {
					http.Error(w, "Holdings upload deadline is unavailable", http.StatusServiceUnavailable)
					return
				}
				defer controller.SetReadDeadline(time.Time{})
				r.Body = &activeUploadBody{r.Body, controller}
			}
			local[index].ServeHTTP(w, r)
			return
		}
		next.ServeHTTP(w, r)
	})
}

const uploadIdleTimeout = 30 * time.Second

type activeUploadBody struct {
	io.ReadCloser
	controller *http.ResponseController
}

func (body *activeUploadBody) Read(buffer []byte) (int, error) {
	if err := body.controller.SetReadDeadline(time.Now().Add(uploadIdleTimeout)); err != nil {
		return 0, err
	}
	return body.ReadCloser.Read(buffer)
}

func belowMount(value string) bool {
	if !strings.HasPrefix(value, "/") || strings.ContainsAny(value, "\\\x00") {
		return false
	}
	clean := path.Clean(value)
	return clean == strings.TrimSuffix(value, "/") && strings.Count(clean, "/") >= 2
}

func localIndex(value string, labels [2]string) int {
	label, _, _ := strings.Cut(strings.TrimPrefix(value, "/"), "/")
	for index, labelName := range labels {
		if strings.EqualFold(label, labelName) {
			return index
		}
	}
	return -1
}

func writableDestination(value, host string) *url.URL {
	destination, err := url.Parse(value)
	if err != nil || destination.User != nil || destination.Opaque != "" ||
		destination.RawQuery != "" || destination.ForceQuery || destination.Fragment != "" ||
		!belowMount(destination.Path) {
		return nil
	}
	if destination.Host == "" && destination.Scheme == "" ||
		(destination.Scheme == "http" || destination.Scheme == "https") && strings.EqualFold(destination.Host, host) {
		return destination
	}
	return nil
}

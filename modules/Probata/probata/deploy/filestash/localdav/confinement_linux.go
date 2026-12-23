package main

import (
	"crypto/sha256"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"runtime"
	"sync"
	"time"
	"unsafe"

	"github.com/migadu/go-webdav"
	"golang.org/x/sys/unix"
)

func runLocalWorker(kind string) {
	labels := [2]string{os.Getenv("HOLDINGS_LOCAL_DAV_DESKTOP_LABEL"), os.Getenv("HOLDINGS_LOCAL_DAV_EXCHANGE_LABEL")}
	index, root, addr, discovery, fingerprint := 0, desktopRoot, "127.0.0.1:8333", "127.0.0.1:8331", "HOLDINGS_LOCAL_DAV_DESKTOP_SHA256"
	if kind == "exchange" {
		index, root, addr, discovery, fingerprint = 1, exchangeRoot, "127.0.0.1:8334", "127.0.0.1:8332", "HOLDINGS_LOCAL_DAV_EXCHANGE_SHA256"
	} else if kind != "desktop" {
		log.Fatal("invalid Holdings local worker")
	}
	expected := requiredFingerprint(fingerprint)
	// Keep one read-only descriptor for fresh mount snapshots after confinement.
	mountinfo, err := os.Open("/proc/self/mountinfo")
	if err != nil {
		log.Fatal("Holdings local worker could not open its mount table")
	}
	defer mountinfo.Close()
	var mountinfoLock sync.Mutex
	readMounts := func() ([]byte, error) {
		mountinfoLock.Lock()
		defer mountinfoLock.Unlock()
		if _, err := mountinfo.Seek(0, io.SeekStart); err != nil {
			return nil, err
		}
		return io.ReadAll(mountinfo)
	}
	checkMount := func(fd uintptr) (mountedIdentity, bool) {
		return approvedMount(root, fd, expected, index == 0, readMounts)
	}
	anchor, err := os.Open(root)
	if err != nil {
		log.Fatal("Holdings local worker could not open its mount")
	}
	if _, ok := checkMount(anchor.Fd()); !ok {
		log.Fatal("Holdings local worker could not verify its mount")
	}
	defer anchor.Close()
	if index == 1 {
		var stat unix.Stat_t
		if err := unix.Fstat(int(anchor.Fd()), &stat); err != nil || stat.Uid != 0 || stat.Mode&unix.S_ISVTX == 0 {
			log.Fatal("Holdings Exchange requires its existing root-owned sticky directory")
		}
	}
	if err := restrictLocalAccess(anchor.Fd(), index == 0); err != nil {
		log.Fatal("could not enforce local Holdings confinement: ", err)
	}
	var stageFingerprint *[sha256.Size]byte
	if index == 0 {
		expectedStage := requiredFingerprint("HOLDINGS_LOCAL_DAV_DESKTOP_STAGE_SHA256")
		stageFingerprint = &expectedStage
		fs := mountedFS{root: int(anchor.Fd()), exactNames: true, stageFingerprint: stageFingerprint}
		stage, err := fs.stagingRoot()
		if err != nil {
			log.Fatal("Holdings Desktop protected Windows stage is missing or unverified")
		}
		stage.Close()
	}
	go func() {
		reader := &http.Server{Addr: discovery, Handler: localDAV(root, index == 0, "", nil, nil, checkMount),
			ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 90 * time.Second}
		if err := reader.ListenAndServe(); err != nil {
			log.Fatal("Holdings local discovery listener stopped: ", err)
		}
	}()
	deny := http.HandlerFunc(http.NotFound)
	routes := [2]http.Handler{deny, deny}
	routes[index] = localDAV(root, index == 0, "/"+labels[index], &webdav.MemLockSystem{}, stageFingerprint, checkMount)
	server := &http.Server{
		Addr: addr,
		Handler: routeOwnerDAV(deny, labels, routes,
			requiredFingerprint("HOLDINGS_LOCAL_DAV_OWNER_NAME_SHA256"),
			requiredFingerprint("HOLDINGS_LOCAL_DAV_OWNER_PASSWORD_SHA256")),
		ReadHeaderTimeout: 10 * time.Second,
		IdleTimeout:       90 * time.Second,
	}
	if err := server.ListenAndServe(); err != nil {
		log.Fatal("Holdings local worker stopped: ", err)
	}
}

func restrictLocalAccess(root uintptr, desktop bool) error {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()

	// Require the thread synchronization API and the disconnected-mount fix.
	abi, _, errno := unix.Syscall(unix.SYS_LANDLOCK_CREATE_RULESET, 0, 0, unix.LANDLOCK_CREATE_RULESET_VERSION)
	if errno != 0 || abi < 8 {
		return fmt.Errorf("Landlock ABI 8 is required")
	}
	errata, _, errno := unix.Syscall(unix.SYS_LANDLOCK_CREATE_RULESET, 0, 0, unix.LANDLOCK_CREATE_RULESET_ERRATA)
	if errno != 0 || errata&(1<<2) == 0 {
		return fmt.Errorf("Landlock disconnected-mount erratum 3 is required")
	}
	const readAccess = unix.LANDLOCK_ACCESS_FS_READ_FILE | unix.LANDLOCK_ACCESS_FS_READ_DIR
	allowed := uint64(readAccess | unix.LANDLOCK_ACCESS_FS_WRITE_FILE | unix.LANDLOCK_ACCESS_FS_REMOVE_DIR |
		unix.LANDLOCK_ACCESS_FS_REMOVE_FILE | unix.LANDLOCK_ACCESS_FS_MAKE_DIR |
		unix.LANDLOCK_ACCESS_FS_MAKE_REG | unix.LANDLOCK_ACCESS_FS_REFER | unix.LANDLOCK_ACCESS_FS_TRUNCATE)
	handled := allowed | unix.LANDLOCK_ACCESS_FS_MAKE_CHAR | unix.LANDLOCK_ACCESS_FS_MAKE_SOCK |
		unix.LANDLOCK_ACCESS_FS_MAKE_FIFO | unix.LANDLOCK_ACCESS_FS_MAKE_BLOCK |
		unix.LANDLOCK_ACCESS_FS_MAKE_SYM | unix.LANDLOCK_ACCESS_FS_IOCTL_DEV
	attr := unix.LandlockRulesetAttr{Access_fs: handled}
	fd, _, errno := unix.Syscall(unix.SYS_LANDLOCK_CREATE_RULESET, uintptr(unsafe.Pointer(&attr)), unsafe.Sizeof(attr), 0)
	if errno != 0 {
		return errno
	}
	defer unix.Close(int(fd))
	if err := addLocalRule(fd, root, allowed); err != nil {
		return err
	}
	// The opened directory supplies its mount ID directly. Only mountinfo
	// is needed outside the root to compare that ID with the approved mount.
	mountinfo, err := os.Open("/proc/self/mountinfo")
	if err != nil {
		return err
	}
	err = addLocalRule(fd, mountinfo.Fd(), unix.LANDLOCK_ACCESS_FS_READ_FILE)
	mountinfo.Close()
	if err != nil {
		return err
	}
	if desktop {
		// The Desktop uploader is an existing-service child process. Read
		// only its interpreter, system libraries, program and scoped profile.
		for _, path := range []string{
			"/usr/local/bin/python3.12", "/usr/local/lib/libpython3.12.so.1.0", "/usr/local/lib/python3.12", "/usr/lib",
			"/etc/ld.so.cache", "/etc/hosts", "/etc/resolv.conf", "/etc/nsswitch.conf",
			"/app/desktop_smb_put.py", os.Getenv("HOLDINGS_DESKTOP_SMB_PROFILE"),
		} {
			handle, err := os.Open(path)
			if err != nil {
				return err
			}
			info, err := handle.Stat()
			rights := uint64(unix.LANDLOCK_ACCESS_FS_READ_FILE)
			if err == nil && info.IsDir() {
				rights = readAccess
			}
			if err == nil {
				err = addLocalRule(fd, handle.Fd(), rights)
			}
			handle.Close()
			if err != nil {
				return err
			}
		}
	}
	if err := unix.Prctl(unix.PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0); err != nil {
		return err
	}
	// Linux v7.0 include/uapi/linux/landlock.h, absent in x/sys v0.41.0.
	const landlockRestrictSelfTSync = 1 << 3
	_, _, errno = unix.Syscall(unix.SYS_LANDLOCK_RESTRICT_SELF, fd, landlockRestrictSelfTSync, 0)
	if errno != 0 {
		return errno
	}
	return nil
}

func addLocalRule(rules, dir uintptr, rights uint64) error {
	rule := unix.LandlockPathBeneathAttr{Allowed_access: rights, Parent_fd: int32(dir)}
	_, _, errno := unix.Syscall6(unix.SYS_LANDLOCK_ADD_RULE, rules, unix.LANDLOCK_RULE_PATH_BENEATH, uintptr(unsafe.Pointer(&rule)), 0, 0, 0)
	if errno != 0 {
		return errno
	}
	return nil
}

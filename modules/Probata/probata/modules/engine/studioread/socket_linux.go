package studioread

import (
	"os"
	"syscall"
)

// Hold the lock across stale detection, listening and cleanup so two worker
// starts cannot remove each other's sockets.
func lockSocketDirectory(path string) (func(), error) {
	directory, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	if err := syscall.Flock(int(directory.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		directory.Close()
		return nil, err
	}
	return func() { directory.Close() }, nil
}

package main

import (
	"bytes"
	"fmt"
	"os"
	"strings"

	"golang.org/x/sys/unix"
)

func preserveReplacementMetadata(existing, stage *os.File, smb bool) error {
	var before, after unix.Stat_t
	if err := unix.Fstat(int(existing.Fd()), &before); err != nil {
		return err
	}
	if err := unix.Fstat(int(stage.Fd()), &after); err != nil {
		return err
	}
	if before.Nlink != 1 {
		return fmt.Errorf("replacement would break existing hard links: %w", os.ErrPermission)
	}
	info, err := existing.Stat()
	if err != nil {
		return err
	}
	source, err := readPinned(davEntry{fd: existing, info: info})
	if err != nil {
		return err
	}
	defer source.Close()

	if smb {
		// Client-side uid, gid and mode on this mount are synthetic. Compare the
		// complete server owner/DACL/SACL instead of guessing from those fields.
		const descriptor = "system.smb3_ntsd_full"
		a, err := readXattr(int(source.Fd()), descriptor)
		if err != nil {
			return fmt.Errorf("cannot verify the existing SMB security descriptor: %w", os.ErrPermission)
		}
		b, err := readXattr(int(stage.Fd()), descriptor)
		if err != nil || !bytes.Equal(a, b) {
			return fmt.Errorf("cannot preserve the existing SMB security descriptor: %w", os.ErrPermission)
		}
	} else {
		if before.Uid != after.Uid || before.Gid != after.Gid {
			if err := stage.Chown(int(before.Uid), int(before.Gid)); err != nil {
				return err
			}
		}
		if err := unix.Fchmod(int(stage.Fd()), before.Mode&07777); err != nil {
			return err
		}
	}
	if err := copyReplacementXattrs(int(source.Fd()), int(stage.Fd())); err != nil {
		return err
	}
	if !smb {
		if err := unix.Fstat(int(stage.Fd()), &after); err != nil {
			return err
		}
		if before.Uid != after.Uid || before.Gid != after.Gid || before.Mode&07777 != after.Mode&07777 {
			return fmt.Errorf("cannot preserve existing file ownership or mode: %w", os.ErrPermission)
		}
	}
	return nil
}

const maxAttributeBytes = 64 * 1024

func readXattr(fd int, name string) ([]byte, error) {
	b := make([]byte, maxAttributeBytes)
	n, err := unix.Fgetxattr(fd, name, b)
	if err != nil {
		return nil, err
	}
	return b[:n], nil
}

func listXattrs(fd int) ([]string, error) {
	b := make([]byte, maxAttributeBytes)
	n, err := unix.Flistxattr(fd, b)
	if err != nil {
		return nil, err
	}
	if n == 0 {
		return nil, nil
	}
	return strings.Split(strings.TrimSuffix(string(b[:n]), "\x00"), "\x00"), nil
}

func copyReplacementXattrs(source, stage int) error {
	names, err := listXattrs(source)
	if err != nil {
		return err
	}
	wanted := make(map[string]bool, len(names))
	for _, name := range names {
		value, err := readXattr(source, name)
		if err != nil {
			return err
		}
		wanted[name] = true
		current, err := readXattr(stage, name)
		if err == nil && bytes.Equal(value, current) {
			continue
		}
		if err := unix.Fsetxattr(stage, name, value, 0); err != nil {
			return err
		}
		current, err = readXattr(stage, name)
		if err != nil || !bytes.Equal(value, current) {
			return fmt.Errorf("cannot preserve an existing file attribute: %w", os.ErrPermission)
		}
	}
	stageNames, err := listXattrs(stage)
	if err != nil {
		return err
	}
	for _, name := range stageNames {
		if !wanted[name] {
			return fmt.Errorf("staging inherited an attribute absent from the existing file: %w", os.ErrPermission)
		}
	}
	return nil
}

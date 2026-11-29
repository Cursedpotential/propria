"""Exclusive Linux spool allocation for the existing Holdings broker."""

from contextlib import contextmanager
import fcntl
from io import FileIO
import os
import stat
import sys
from threading import Lock, current_thread
from typing import BinaryIO, Iterator

from holdings_access import AccessError


def _byte_count(value) -> bool:
    return type(value) is int and value >= 0


def _open_directory(directory):
    parts = directory.split("/")
    if parts[0] or any(not part or part in (".", "..") for part in parts[1:]):
        raise AccessError("invalid_request")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    descriptor = os.open("/", flags)
    try:
        for part in parts[1:]:
            next_descriptor = os.open(part, flags, dir_fd=descriptor)
            previous, descriptor = descriptor, next_descriptor
            os.close(previous)
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


class _SpoolFile(FileIO):
    """Bound writes made through this handle without owning its descriptor."""

    def __init__(self, descriptor, maximum):
        super().__init__(descriptor, mode="r+b", closefd=False)
        self._maximum = maximum
        self._pid = os.getpid()
        self._thread = current_thread()

    def _check_owner(self):
        if os.getpid() != self._pid or current_thread() is not self._thread:
            raise AccessError("spool_owner_mismatch")

    def write(self, data):
        self._check_owner()
        if super().tell() + memoryview(data).nbytes > self._maximum:
            raise AccessError("spool_quota_unavailable")
        return super().write(data)

    def truncate(self, size=None):
        self._check_owner()
        size = super().tell() if size is None else size
        if not _byte_count(size) or size > self._maximum:
            raise AccessError("spool_quota_unavailable")
        return super().truncate(size)

    def seek(self, offset, whence=os.SEEK_SET):
        self._check_owner()
        return super().seek(offset, whence)

    def tell(self):
        self._check_owner()
        return super().tell()

    def read(self, size=-1):
        self._check_owner()
        return super().read(size)

    def readall(self):
        self._check_owner()
        return super().readall()

    def readinto(self, buffer):
        self._check_owner()
        return super().readinto(buffer)

    def readline(self, size=-1):
        self._check_owner()
        return super().readline(size)


class HoldingsSpoolQuota:
    """Own one spool-directory lease and reserve bytes across broker threads.

    Construct after the broker's final fork. Trusted composition supplies the
    dedicated local directory, its provisioned device/inode identity, the
    aggregate byte and open-file limits, and verified single-process,
    no-fork and no-descriptor-sharing policies.
    A competing allocator on the same inode is refused by an exclusive
    nonblocking kernel lock. The directory descriptor also anchors all opens.
    Process exit releases the lease and anonymous spools under that policy.

    This quota applies to the requested ceilings for this broker. Filesystem
    free space and unrelated writers can still affect physical allocation.
    Different request threads may own separate files. Every cursor operation
    and write on a file belongs to its original thread. fileno is for
    inspection. Trusted callers must keep descriptor operations inside the
    lease and avoid direct I/O, duplication or passing descriptors. The
    wrapper's byte check does not constrain independent descriptor access.
    Call close when the broker is quiesced.
    """

    def __init__(
        self, *, directory: str, directory_identity: tuple[int, int],
        quota_bytes: int, max_open_spools: int, single_process: bool,
        no_fork_or_fd_passing: bool,
    ):
        if (
            single_process is not True or no_fork_or_fd_passing is not True
            or sys.platform != "linux" or not hasattr(os, "O_TMPFILE")
        ):
            raise AccessError("unsupported_capability")
        if (
            not isinstance(directory, str) or not directory.startswith("/") or "\x00" in directory
            or not isinstance(directory_identity, tuple) or len(directory_identity) != 2
            or any(not _byte_count(value) for value in directory_identity) or directory_identity[1] == 0
            or not _byte_count(quota_bytes) or not _byte_count(max_open_spools) or max_open_spools == 0
        ):
            raise AccessError("invalid_request")
        self._pid = os.getpid()
        self._owner = os.geteuid()
        self._identity = directory_identity
        self._quota = quota_bytes
        self._max_open_spools = max_open_spools
        self._mutex = Lock()
        self._reserved = 0
        self._active = 0
        descriptor = None
        try:
            descriptor = _open_directory(directory)
            self._check_directory(descriptor)
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if descriptor is not None:
                os.close(descriptor)
            raise AccessError("spool_busy") from None
        except BaseException as error:
            if descriptor is not None:
                os.close(descriptor)
            if isinstance(error, OSError):
                raise AccessError("unavailable") from None
            raise
        self._descriptor = descriptor

    def _check_process(self):
        if os.getpid() != self._pid or os.geteuid() != self._owner:
            raise AccessError("unsupported_capability")

    def _check_directory(self, descriptor):
        info = os.fstat(descriptor)
        if (
            (info.st_dev, info.st_ino) != self._identity or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != self._owner or info.st_mode & 0o077
        ):
            raise AccessError("forbidden")

    def _reserve(self, maximum):
        self._check_process()
        if not _byte_count(maximum):
            raise AccessError("invalid_request")
        with self._mutex:
            descriptor = self._descriptor
            if descriptor is None:
                raise AccessError("unavailable")
            if self._active >= self._max_open_spools or maximum > self._quota - self._reserved:
                raise AccessError("spool_quota_unavailable")
            try:
                self._check_directory(descriptor)
            except OSError:
                raise AccessError("unavailable") from None
            self._reserved += maximum
            self._active += 1
            return descriptor

    @contextmanager
    def __call__(self, max_upload_bytes: int) -> Iterator[BinaryIO]:
        """Reserve the declared ceiling before yielding one empty private file."""
        directory = self._reserve(max_upload_bytes)
        descriptor = None
        file = None
        prior_failure = False
        try:
            try:
                flags = os.O_RDWR | os.O_TMPFILE | os.O_EXCL | os.O_CLOEXEC
                descriptor = os.open(".", flags, 0o600, dir_fd=directory)
                os.fchmod(descriptor, 0o600)
                info = os.fstat(descriptor)
                if (
                    not stat.S_ISREG(info.st_mode) or info.st_uid != self._owner
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 0 or info.st_size != 0
                ):
                    raise AccessError("unavailable")
                file = _SpoolFile(descriptor, max_upload_bytes)
            except OSError:
                raise AccessError("retryable_io") from None
            yield file
        except BaseException:
            prior_failure = True
            raise
        finally:
            try:
                try:
                    if file is not None:
                        file.close()
                finally:
                    if descriptor is not None:
                        # Linux releases the descriptor before returning a close error.
                        os.close(descriptor)
            except OSError:
                if not prior_failure:
                    raise AccessError("spool_cleanup_failed") from None
            finally:
                with self._mutex:
                    self._reserved -= max_upload_bytes
                    self._active -= 1

    def close(self) -> None:
        """Release the directory lease when no spool contexts remain active."""
        self._check_process()
        with self._mutex:
            if self._active:
                raise AccessError("spool_busy")
            descriptor = self._descriptor
            self._descriptor = None
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                raise AccessError("spool_cleanup_failed") from None

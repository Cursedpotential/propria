"""Write a prepared Desktop upload through its existing encrypted SMB share."""

import json
import os
import secrets
import struct
import sys
from contextlib import ExitStack
from hashlib import sha256
from uuid import uuid4

from smbprotocol import Dialects
from smbprotocol.connection import Connection
from smbprotocol.file_info import (
    FileDispositionInformation,
    FileEndOfFileInformation,
    FileInformationClass,
    InfoType,
    FileRenameInformation,
    FileStreamInformation,
)
from smbprotocol.open import (
    CreateDisposition,
    CreateOptions,
    FilePipePrinterAccessMask as Access,
    ImpersonationLevel,
    Open,
    SMB2QueryInfoRequest,
    SMB2QueryInfoResponse,
    SMB2SetInfoRequest,
)
from smbprotocol.session import Session
from smbprotocol.tree import TreeConnect


PROFILE_FILE = "/run/secrets/provider-readonly/desktop-smb.json"
REPARSE_POINT = 0x400
DIRECTORY = 0x10
NORMAL = 0x80
SHARE_READ_WRITE = 0x3
SHARE_READ = 0x1
COLLISION = 0xC0000035
NO_MORE_FILES = 0x80000006
CHUNK_BYTES = 256 * 1024


class WriteRejected(Exception):
    pass


class WriteUncertain(Exception):
    pass


def safe_components(value):
    parts = value.split("/")
    if any(
        not part or part in (".", "..") or part.casefold().startswith(".holdings-dav-inflight-")
        or part.endswith((".", " ")) or any(c in part for c in "\\:\x00")
        for part in parts
    ):
        raise WriteRejected()
    return parts


def set_info(file, info):
    request = SMB2SetInfoRequest()
    request["info_type"] = info.INFO_TYPE
    request["file_info_class"] = info.INFO_CLASS
    request["file_id"] = file.file_id
    request["buffer"] = info
    tree = file.tree_connect
    sent = file.connection.send(request, sid=tree.session.session_id, tid=tree.tree_connect_id)
    file.connection.receive(sent, timeout=30)


def open_file(tree, path, access, sharing, disposition, options, attributes=NORMAL):
    file = Open(tree, "\\".join(path))
    file.create(ImpersonationLevel.Impersonation, access, attributes, sharing,
                disposition, options | CreateOptions.FILE_OPEN_REPARSE_POINT)
    if file.file_attributes & REPARSE_POINT:
        file.close()
        raise WriteRejected()
    return file


def pin_parent(tree, parts, held):
    for depth in range(1, len(parts)):
        directory = open_file(
            tree, parts[:depth], Access.FILE_READ_ATTRIBUTES, SHARE_READ_WRITE,
            CreateDisposition.FILE_OPEN, CreateOptions.FILE_DIRECTORY_FILE, DIRECTORY,
        )
        held.callback(directory.close)


def consume(file, source):
    offset = 0
    for chunk in iter(lambda: source.read(CHUNK_BYTES), b""):
        limit = min(CHUNK_BYTES, file.connection.max_write_size)
        for start in range(0, len(chunk), limit):
            data = chunk[start:start + limit]
            count = file.write(data, offset)
            if count != len(data):
                raise WriteUncertain()
            offset += count
    end = FileEndOfFileInformation()
    end["end_of_file"] = offset
    set_info(file, end)
    file.flush()


def open_data(tree, parts, access, sharing, disposition):
    return open_file(tree, parts, access, sharing, disposition, CreateOptions.FILE_NON_DIRECTORY_FILE)


def rename_file(file, parts):
    rename = FileRenameInformation()
    rename["replace_if_exists"] = False
    rename["root_directory"] = 0
    rename["file_name"] = "\\".join(parts)
    set_info(file, rename)


def query_info(file, info_class):
    request = SMB2QueryInfoRequest()
    request["info_type"] = InfoType.SMB2_0_INFO_FILE
    request["file_info_class"] = info_class
    request["file_id"] = file.file_id
    request["output_buffer_length"] = 65536
    tree = file.tree_connect
    sent = file.connection.send(request, sid=tree.session.session_id, tid=tree.tree_connect_id)
    response = SMB2QueryInfoResponse()
    response.unpack(file.connection.receive(sent, timeout=30)["data"].get_value())
    return response["buffer"].get_value()


def stream_names(file):
    remaining = query_info(file, FileStreamInformation.INFO_CLASS)
    names = []
    while remaining:
        item = FileStreamInformation()
        item.unpack(remaining)
        name = item["stream_name"].get_value()
        if name != "::$DATA":
            raw = name.removeprefix(":").removesuffix(":$DATA")
            if not raw or name != ":" + raw + ":$DATA" or any(c in raw for c in "/\\:\x00"):
                raise WriteRejected()
            names.append(name)
        step = item["next_entry_offset"].get_value()
        if step == 0:
            break
        if step >= len(remaining) or len(names) > 64:
            raise WriteRejected()
        remaining = remaining[step:]
    return sorted(names)


def stream_path(parts, suffix):
    return parts[:-1] + [parts[-1] + suffix]


def hash_bytes(file, destination=None):
    digest = sha256()
    offset = 0
    size = file.end_of_file
    while offset < size:
        limit = min(CHUNK_BYTES, file.connection.max_read_size)
        if destination is not None:
            limit = min(limit, destination.connection.max_write_size)
        chunk = file.read(offset, min(limit, size - offset))
        if not chunk:
            raise WriteUncertain()
        digest.update(chunk)
        if destination is not None and destination.write(chunk, offset) != len(chunk):
            raise WriteUncertain()
        offset += len(chunk)
    if destination is not None:
        destination.flush()
    return size, digest.digest()


def verify_copy(tree, parts, read, expected, names):
    verified = open_data(tree, parts, read, SHARE_READ, CreateDisposition.FILE_OPEN)
    try:
        if hash_bytes(verified) != expected[""] or stream_names(verified) != names:
            raise WriteUncertain()
        for name in names:
            extra = open_data(tree, stream_path(parts, name), read, SHARE_READ, CreateDisposition.FILE_OPEN)
            try:
                if hash_bytes(extra) != expected[name]:
                    raise WriteUncertain()
            finally:
                extra.close()
    finally:
        verified.close()


def object_id(file):
    identity, = struct.unpack("<Q", query_info(file, FileInformationClass.FILE_INTERNAL_INFORMATION))
    return identity


def copy_file(tree, source, parts, source_id=None):
    temporary = parts[:-1] + [".holdings-dav-inflight-" + secrets.token_hex(16)]
    read = Access.FILE_READ_DATA | Access.FILE_READ_ATTRIBUTES | Access.SYNCHRONIZE
    write = Access.FILE_WRITE_DATA | Access.FILE_READ_ATTRIBUTES | Access.SYNCHRONIZE
    prior = open_data(tree, source, read, SHARE_READ, CreateDisposition.FILE_OPEN)
    expected = {}
    stage = None
    try:
        if source_id is not None and object_id(prior) != source_id:
            raise WriteRejected()
        names = stream_names(prior)
        stage = open_data(tree, temporary, write | Access.DELETE, SHARE_READ_WRITE, CreateDisposition.FILE_CREATE)
        expected[""] = hash_bytes(prior, stage)
        for name in names:
            extra = open_data(tree, stream_path(source, name), read, SHARE_READ, CreateDisposition.FILE_OPEN)
            try:
                copied = open_data(tree, stream_path(temporary, name), write, SHARE_READ_WRITE | 0x4,
                                   CreateDisposition.FILE_CREATE)
                try:
                    expected[name] = hash_bytes(extra, copied)
                finally:
                    copied.close()
            finally:
                extra.close()
        if stream_names(prior) != names:
            raise WriteUncertain()
        stage.close()
    except Exception:
        if stage is not None and stage.connected:
            try:
                discard(stage)
            except Exception:
                pass
        raise WriteUncertain() from None
    finally:
        prior.close()
        if stage is not None and stage.connected:
            stage.close()
    verify_copy(tree, temporary, read, expected, names)
    candidate = open_data(tree, temporary, read | Access.DELETE, 0, CreateDisposition.FILE_OPEN)
    try:
        if hash_bytes(candidate) != expected[""] or stream_names(candidate) != names:
            discard(candidate)
            raise WriteUncertain()
        rename_file(candidate, parts)
    except Exception as exc:
        if getattr(exc, "status", None) == COLLISION and candidate.connected:
            discard(candidate)
            raise WriteRejected() from None
        raise WriteUncertain() from None
    finally:
        if candidate.connected:
            try:
                candidate.close()
            except Exception:
                raise WriteUncertain() from None
    try:
        verify_copy(tree, parts, read, expected, names)
    except Exception:
        raise WriteUncertain() from None
    return expected, names


def directory_entries(directory):
    entries = {}
    while True:
        try:
            rows = directory.query_directory("*", FileInformationClass.FILE_ID_FULL_DIRECTORY_INFORMATION)
        except Exception as exc:
            if getattr(exc, "status", None) == NO_MORE_FILES:
                return entries
            raise
        if not rows:
            raise WriteUncertain()
        for row in rows:
            name = row["file_name"].get_value()
            if isinstance(name, bytes):
                name = name.decode("utf-16-le")
            if name in (".", "..") or name.casefold().startswith(".holdings-dav-inflight-"):
                continue
            safe_components(name)
            attributes = row["file_attributes"].get_value()
            if "/" in name or attributes & REPARSE_POINT or name in entries:
                raise WriteRejected()
            entries[name] = (bool(attributes & DIRECTORY), row["file_id"].get_value())


def open_directory(tree, parts, disposition, delete=False):
    access = Access.FILE_READ_DATA | Access.FILE_READ_ATTRIBUTES | Access.SYNCHRONIZE
    if delete:
        access |= Access.DELETE
    return open_file(tree, parts, access, SHARE_READ_WRITE, disposition,
                     CreateOptions.FILE_DIRECTORY_FILE, DIRECTORY)


def copy_tree_entries(tree, source, stage, prior, recursive, held):
    pending = [(source, stage, prior, directory_entries(prior))]
    directories, files = [], []
    while pending:
        src, dst, anchor, entries = pending.pop()
        directories.append((src, dst, anchor, entries))
        if recursive:
            for name, (is_directory, source_id) in entries.items():
                src_child, dst_child = src + [name], dst + [name]
                if is_directory:
                    reader = open_directory(tree, src_child, CreateDisposition.FILE_OPEN)
                    held.callback(reader.close)
                    if object_id(reader) != source_id:
                        raise WriteUncertain()
                    nested = directory_entries(reader)
                    child = open_directory(tree, dst_child, CreateDisposition.FILE_CREATE)
                    child.close()
                    pending.append((src_child, dst_child, reader, nested))
                else:
                    expected, streams = copy_file(tree, src_child, dst_child, source_id=source_id)
                    files.append((dst_child, expected, streams))
    return directories, files


def verify_tree(tree, stage, temporary, directories, files, recursive):
    read = Access.FILE_READ_DATA | Access.FILE_READ_ATTRIBUTES | Access.SYNCHRONIZE
    for src, dst, anchor, entries in directories:
        check = open_directory(tree, src, CreateDisposition.FILE_OPEN)
        try:
            if object_id(check) != object_id(anchor) or directory_entries(check) != entries:
                raise WriteUncertain()
        finally:
            check.close()
        directory = stage if dst == temporary else open_directory(tree, dst, CreateDisposition.FILE_OPEN)
        try:
            actual = {name: fields[0] for name, fields in directory_entries(directory).items()}
            expected = {name: fields[0] for name, fields in entries.items()} if recursive else {}
            if actual != expected:
                raise WriteUncertain()
        finally:
            if directory is not stage:
                directory.close()
    for path, expected, names in files:
        verify_copy(tree, path, read, expected, names)


def note_tree_stage(receipt_fd, name, temporary, destination, identity):
    path = f"{name}.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=receipt_fd)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        json.dump({"phase": "building", "temporary": temporary, "destination": destination, "identity": identity}, output)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    return path


def mark_tree_stage(receipt_fd, path, phase):
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW, dir_fd=receipt_fd)
    with os.fdopen(fd, "a", encoding="utf-8") as output:
        json.dump({"phase": phase}, output)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def copy_directory(tree, source, parts, recursive, receipt_fd):
    identifier = secrets.token_hex(16)
    temporary = parts[:-1] + [".holdings-dav-inflight-" + identifier]
    prior = open_directory(tree, source, CreateDisposition.FILE_OPEN)
    try:
        stage = open_directory(tree, temporary, CreateDisposition.FILE_CREATE, delete=True)
        dispatched = False
        rejected = False
        try:
            receipt = note_tree_stage(receipt_fd, identifier, temporary, parts, object_id(stage))
            with ExitStack() as held:
                directories, files = copy_tree_entries(tree, source, temporary, prior, recursive, held)
                verify_tree(tree, stage, temporary, directories, files, recursive)
                mark_tree_stage(receipt_fd, receipt, "dispatching")
                dispatched = True
                try:
                    rename_file(stage, parts)
                except Exception as exc:
                    if getattr(exc, "status", None) == COLLISION:
                        mark_tree_stage(receipt_fd, receipt, "rejected")
                        rejected = True
                        raise WriteRejected() from None
                    raise
                mark_tree_stage(receipt_fd, receipt, "acknowledged")
                stage.close()
                n = len(temporary)
                published = [(src, parts + dst[n:], anchor, entries) for src, dst, anchor, entries in directories]
                published_files = [(parts + path[n:], expected, names) for path, expected, names in files]
                verify_tree(tree, None, [], published, published_files, recursive)
            os.unlink(receipt, dir_fd=receipt_fd)
        except WriteRejected:
            if dispatched and not rejected:
                raise WriteUncertain() from None
            raise
        except Exception:
            # A populated temporary folder cannot be safely removed with
            # FileDisposition. Leave its reserved name for reconciliation.
            raise WriteUncertain() from None
        finally:
            if stage.connected:
                try:
                    stage.close()
                except Exception:
                    pass
    finally:
        try:
            prior.close()
        except Exception:
            raise WriteUncertain() from None


def replace_contents(tree, parts, source, expected_inode):
    file = open_file(
        tree, parts, Access.FILE_WRITE_DATA | Access.FILE_READ_ATTRIBUTES | Access.SYNCHRONIZE,
        0, CreateDisposition.FILE_OPEN, CreateOptions.FILE_NON_DIRECTORY_FILE,
    )
    # OPEN neither truncates nor replaces the directory entry. SMB holds the
    # existing inode exclusively and preserves its other data streams.
    try:
        identity = object_id(file)
        if identity != expected_inode:
            raise WriteRejected()
    except Exception:
        file.close()
        raise WriteRejected() from None
    try:
        consume(file, source)
        file.close()
    except Exception:
        try:
            file.close()
        except Exception:
            pass
        raise WriteUncertain() from None


def create_file(tree, parts, source):
    temporary = parts[:-1] + [".holdings-dav-inflight-" + secrets.token_hex(16)]
    file = open_file(
        tree, temporary,
        Access.FILE_WRITE_DATA | Access.FILE_READ_ATTRIBUTES | Access.SYNCHRONIZE | Access.DELETE,
        0, CreateDisposition.FILE_CREATE, CreateOptions.FILE_NON_DIRECTORY_FILE,
    )
    try:
        consume(file, source)
    except Exception:
        try:
            discard(file)
        except Exception:
            pass
        raise WriteUncertain() from None
    try:
        rename_file(file, parts)
    except Exception as exc:
        if getattr(exc, "status", None) == COLLISION:
            discard(file)
            raise WriteRejected() from None
        # An unanswered rename may already point this handle at the final
        # name. Closing is safe but deleting by this handle is not.
        try:
            file.close()
        except Exception:
            pass
        raise WriteUncertain() from None
    try:
        file.close()
    except Exception:
        raise WriteUncertain() from None


def discard(file):
    remove = FileDispositionInformation()
    remove["delete_pending"] = True
    try:
        set_info(file, remove)
    finally:
        file.close()


def run():
    if len(sys.argv) not in (3, 4) or sys.argv[1] not in ("create", "edit", "copy", "copy-tree", "copy-directory"):
        raise WriteRejected()
    action = sys.argv[1]
    if (action != "create") != (len(sys.argv) == 4):
        raise WriteRejected()
    parts = safe_components(sys.argv[-1])
    with open(PROFILE_FILE, encoding="utf-8") as profile_file:
        profile = json.load(profile_file)
    server, share = profile["server"], profile["share"]
    if not server or not share or any(c in server + share for c in "/\\:\x00"):
        raise WriteRejected()
    username = profile["username"]
    domain = profile.get("domain", "")
    expected = (f"//{server}/{share}", username, domain)
    verified = tuple(os.getenv("HOLDINGS_DESKTOP_VERIFIED_" + key, "") for key in ("SOURCE", "USER", "DOMAIN"))
    if tuple(value.casefold() for value in expected) != tuple(value.casefold() for value in verified):
        raise WriteRejected()
    if domain and "\\" not in username and "@" not in username:
        username = domain + "\\" + username
    connection = Connection(uuid4(), server, require_signing=True)
    connection.connect(dialect=Dialects.SMB_3_1_1, timeout=10)
    try:
        session = Session(connection, username=username, password=profile["password"],
                          require_encryption=True, auth_protocol="ntlm")
        session.connect()
        tree = TreeConnect(session, f"\\\\{server}\\{share}")
        tree.connect()
        with ExitStack() as held:
            pin_parent(tree, parts, held)
            if action == "edit":
                replace_contents(tree, parts, sys.stdin.buffer, int(sys.argv[2]))
            elif action in ("copy", "copy-tree", "copy-directory"):
                source = safe_components(sys.argv[2])
                pin_parent(tree, source, held)
                if action == "copy":
                    copy_file(tree, source, parts)
                else:
                    copy_directory(tree, source, parts, recursive=action == "copy-tree", receipt_fd=3)
            else:
                create_file(tree, parts, sys.stdin.buffer)
    finally:
        # A failed disconnect does not change an acknowledged write result.
        try:
            connection.disconnect(close=False)
        except Exception:
            pass


if __name__ == "__main__":
    try:
        run()
    except WriteUncertain:
        sys.exit(26)
    except (WriteRejected, OSError, ValueError):
        sys.exit(25)
    except Exception:
        # SMB protocol errors must not emit usernames, paths or credentials.
        sys.exit(27)

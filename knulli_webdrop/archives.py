"""Listing the file names inside .zip and .7z archives, without extracting them."""

import os
import select
import shutil
import struct
import subprocess
import time
import zipfile
from collections.abc import Iterable
from pathlib import Path

MAX_ARCHIVE_ENTRIES = 5000
MAX_ZIP_ENTRIES = MAX_ARCHIVE_ENTRIES
MAX_ENTRY_NAME_BYTES = 4096
MAX_TOTAL_NAME_BYTES = 2 * 1024 * 1024
ZIP_ENCRYPTED_FLAGS = 0x1 | 0x40 | 0x2000
MAX_ZIP_DIRECTORY_BYTES = 8 * 1024 * 1024
MAX_7Z_LISTING_BYTES = 4 * 1024 * 1024
SEVEN_ZIP_TIMEOUT = 30
METADATA_NAMES = frozenset({".ds_store", "thumbs.db", "desktop.ini"})

ZIP_READ_ERRORS = (
    zipfile.BadZipFile,
    zipfile.LargeZipFile,
    OSError,
    UnicodeDecodeError,
    NotImplementedError,
    EOFError,
    ValueError,
    struct.error,
)

_ARCHIVE_ERRORS = {
    "zip": {
        "corrupt": ("archive.zip.corrupt", "El .zip está corrupto."),
        "encrypted": ("archive.zip.encrypted", "El .zip está cifrado."),
        "empty": ("archive.zip.empty", "El .zip está vacío."),
        "too_many": ("archive.zip.too_many", "El .zip tiene demasiados archivos."),
        "too_large": (
            "archive.zip.too_large",
            "El .zip tiene nombres demasiado largos.",
        ),
    },
    "7z": {
        "corrupt_or_encrypted": (
            "archive.7z.corrupt_or_encrypted",
            "El .7z está corrupto o cifrado.",
        ),
        "encrypted": ("archive.7z.encrypted", "El .7z está cifrado."),
        "empty": ("archive.7z.empty", "El .7z está vacío."),
        "too_many": ("archive.7z.too_many", "El .7z tiene demasiados archivos."),
        "too_large": (
            "archive.7z.too_large",
            "El .7z tiene nombres demasiado largos.",
        ),
        "unavailable": (
            "archive.7z.unavailable",
            "No se puede inspeccionar .7z en esta consola.",
        ),
    },
}
_NOT_ARCHIVE = ("archive.not_archive", "No es un archivo comprimido.")


class ArchiveError(Exception):
    """The archive cannot be listed; its message is shown to the user, in Spanish."""

    def __init__(self, message: str, code: str = "archive.error"):
        super().__init__(message)
        self.code = code


def archive_error(container: str, short_code: str) -> tuple[str, str]:
    """Return the stable full code and Spanish fallback message for an archive error."""
    if short_code == "not_archive":
        return _NOT_ARCHIVE
    name = container.lower().lstrip(".")
    if name == "7z" and short_code == "corrupt":
        short_code = "corrupt_or_encrypted"
    return _ARCHIVE_ERRORS[name][short_code]


def message_for(container: str, short_code: str) -> str:
    """Return the Spanish fallback message for an archive error."""
    return archive_error(container, short_code)[1]


def _archive_failure(container: str, short_code: str) -> ArchiveError:
    code, message = archive_error(container, short_code)
    return ArchiveError(message, code)


def inner_names(path: Path, kind: str | None = None) -> list[str]:
    """Return the base names of the files inside a .zip or .7z archive.

    `kind` names the container ("zip" or "7z", with or without a leading dot)
    when `path` has no telling suffix, as with a staging temp file; without it
    the container is taken from the suffix of `path`.
    """
    source = path.suffix if kind is None else kind
    container = source.lower().lstrip(".")
    if container == "zip":
        return _zip_names(path)
    if container == "7z":
        return _seven_zip_names(path)
    raise ArchiveError(_NOT_ARCHIVE[1], _NOT_ARCHIVE[0])


def parse_7z_list(text: str) -> list[str]:
    """Return the entry paths of a `7zr l -slt` listing, without the folders."""
    names, _paths, _encrypted = _parse_7z_listing(text)
    return names


def _marks_a_folder(line: str) -> bool:
    """Tell whether a line of an entry block marks the entry as a folder."""
    if line == "Folder = +":
        return True
    # 7-Zip 26.x drops the Folder line and says so in the attributes instead.
    return line.startswith("Attributes = D")


def _parse_7z_listing(
    text: str, max_entries: int | None = None
) -> tuple[list[str], list[str], bool]:
    """Parse a `7zr l -slt` listing into file names, all paths and encryption."""
    lines = text.splitlines()
    start = next((i + 1 for i, line in enumerate(lines) if line == "----------"), None)
    if start is None:
        return [], [], False
    encrypted = any(line == "Encrypted = +" for line in lines[:start])
    names: list[str] = []
    paths: list[str] = []
    current: str | None = None
    is_folder = False

    def flush() -> None:
        nonlocal current, is_folder
        if current is not None and not is_folder:
            names.append(current)
        current = None
        is_folder = False

    for line in lines[start:]:
        if line == "----------":
            break
        if line.startswith("Path = "):
            flush()
            current = line[len("Path = "):]
            paths.append(current)
            if max_entries is not None and len(paths) > max_entries:
                raise _archive_failure("7z", "too_many")
            is_folder = False
        elif current is not None:
            if _marks_a_folder(line):
                is_folder = True
            elif line == "Encrypted = +":
                encrypted = True
        elif line == "Encrypted = +":
            encrypted = True
    flush()
    return names, paths, encrypted


def base_names(entries: Iterable[str]) -> list[str]:
    """Keep the file entries as base names, in order and without duplicates."""
    names: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        entry = entry.split("\0", 1)[0]
        entry = entry.replace("\\", "/")
        if entry.endswith("/") or "__MACOSX/" in entry:
            continue
        base = entry.rpartition("/")[2]
        if base.startswith("._") or base.lower() in METADATA_NAMES:
            continue
        if base not in seen:
            seen.add(base)
            names.append(base)
    return names


_base_names = base_names


def _check_zip_directory_size(path: Path) -> None:
    """Reject a ZIP whose declared central directory is too large, before allocating it."""
    try:
        size = path.stat().st_size
        if size < 22:
            return
        tail_len = min(size, 65557 + 76)
        with path.open("rb") as handle:
            handle.seek(size - tail_len)
            tail = handle.read(tail_len)
        index = -1
        if len(tail) >= 22 and tail[-22:-18] == b"PK\x05\x06":
            comment_len = struct.unpack_from("<H", tail, len(tail) - 2)[0]
            if comment_len == 0:
                index = len(tail) - 22
        if index < 0:
            max_comment_start = max(0, size - 65557)
            rel_start = max_comment_start - (size - tail_len)
            index = tail.rfind(b"PK\x05\x06", rel_start)
        if index < 0 or len(tail) - index < 22:
            return
        cd_size = struct.unpack_from("<I", tail, index + 12)[0]
        eocd_abs = size - tail_len + index
        if cd_size == 0xFFFFFFFF and eocd_abs >= 20:
            locator_abs = eocd_abs - 20
            locator_rel = locator_abs - (size - tail_len)
            if (
                locator_rel >= 0
                and tail[locator_rel:locator_rel + 4] == b"PK\x06\x07"
            ):
                reloff = struct.unpack_from("<Q", tail, locator_rel + 8)[0]
                if reloff + 56 <= size:
                    with path.open("rb") as handle:
                        handle.seek(reloff)
                        record = handle.read(56)
                    if len(record) == 56 and record[:4] == b"PK\x06\x06":
                        cd_size = struct.unpack_from("<Q", record, 40)[0]
        if cd_size > MAX_ZIP_DIRECTORY_BYTES:
            raise _archive_failure("zip", "too_large")
    except ArchiveError:
        raise
    except (OSError, struct.error, ValueError):
        return


def _zip_names(path: Path) -> list[str]:
    _check_zip_directory_size(path)
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
    except ZIP_READ_ERRORS as exc:
        raise _archive_failure("zip", "corrupt") from exc
    try:
        encoded = [info.filename.encode("utf-8") for info in infos]
    except UnicodeEncodeError as exc:
        raise _archive_failure("zip", "corrupt") from exc
    if len(infos) > MAX_ARCHIVE_ENTRIES:
        raise _archive_failure("zip", "too_many")
    if any(info.flag_bits & ZIP_ENCRYPTED_FLAGS for info in infos):
        raise _archive_failure("zip", "encrypted")
    if any(len(name) > MAX_ENTRY_NAME_BYTES for name in encoded) or (
        sum(len(name) for name in encoded) > MAX_TOTAL_NAME_BYTES
    ):
        raise _archive_failure("zip", "too_large")
    names = base_names(info.filename for info in infos)
    if not names:
        raise _archive_failure("zip", "empty")
    return names


class _ListingTooLarge(Exception):
    """The 7z listing output exceeded the configured cap."""


class _ListingTimeout(Exception):
    """The 7z listing process exceeded its deadline."""


def _read_bounded_output(process, deadline: float) -> bytes:
    """Read a process' stdout in bounded chunks until EOF, cap or deadline."""
    stdout = process.stdout
    if stdout is None:
        return b""
    try:
        fd = stdout.fileno()
    except (AttributeError, OSError, ValueError):
        fd = None
    chunks: list[bytes] = []
    total = 0
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise _ListingTimeout()
        if fd is not None:
            ready, _, _ = select.select([fd], [], [], min(remaining, 0.5))
            if not ready:
                continue
            chunk = os.read(fd, 65536)
        else:
            chunk = stdout.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_7Z_LISTING_BYTES:
            raise _ListingTooLarge()
        chunks.append(chunk)
    return b"".join(chunks)


def _stop_process(process) -> None:
    """Kill a 7z listing process and reap it."""
    try:
        process.kill()
    except OSError:
        pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        try:
            process.wait()
        except subprocess.TimeoutExpired:
            pass
    except TypeError:
        try:
            process.wait()
        except Exception:
            pass
    _close_stdout(process)


def _close_stdout(process) -> None:
    stdout = getattr(process, "stdout", None)
    if stdout is None:
        return
    try:
        stdout.close()
    except (AttributeError, OSError, ValueError):
        pass


def _run_7z_listing(binary: str, path: Path) -> bytes:
    deadline = time.monotonic() + SEVEN_ZIP_TIMEOUT
    try:
        process = subprocess.Popen(
            [binary, "l", "-slt", "-sccUTF-8", str(path)],
            cwd="/usr/bin",
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError as exc:
        raise _archive_failure("7z", "corrupt_or_encrypted") from exc
    try:
        output = _read_bounded_output(process, deadline)
    except _ListingTooLarge:
        _stop_process(process)
        raise _archive_failure("7z", "too_many") from None
    except _ListingTimeout:
        _stop_process(process)
        raise _archive_failure("7z", "corrupt_or_encrypted") from None
    remaining = max(0.0, deadline - time.monotonic())
    try:
        try:
            returncode = process.wait(timeout=remaining)
        except TypeError:
            returncode = process.wait()
    except subprocess.TimeoutExpired:
        _stop_process(process)
        raise _archive_failure("7z", "corrupt_or_encrypted") from None
    _close_stdout(process)
    if returncode != 0:
        raise _archive_failure("7z", "corrupt_or_encrypted")
    return output


def _seven_zip_names(path: Path) -> list[str]:
    binary = shutil.which("7zr") or shutil.which("7z")
    if binary is None:
        raise _archive_failure("7z", "unavailable")
    output = _run_7z_listing(binary, path)
    listing = output.decode("utf-8", errors="replace")
    names, paths, encrypted = _parse_7z_listing(
        listing, max_entries=MAX_ARCHIVE_ENTRIES
    )
    if encrypted:
        raise _archive_failure("7z", "encrypted")
    total = 0
    for entry in paths:
        try:
            size = len(entry.encode("utf-8"))
        except UnicodeEncodeError:
            raise _archive_failure("7z", "too_large") from None
        if size > MAX_ENTRY_NAME_BYTES:
            raise _archive_failure("7z", "too_large")
        total += size
        if total > MAX_TOTAL_NAME_BYTES:
            raise _archive_failure("7z", "too_large")
    base = base_names(names)
    if not base:
        raise _archive_failure("7z", "empty")
    return base

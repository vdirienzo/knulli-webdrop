"""Listing the file names inside .zip and .7z archives, without extracting them."""

import shutil
import subprocess
import zipfile
from collections.abc import Iterable
from pathlib import Path

MAX_ZIP_ENTRIES = 5000
SEVEN_ZIP_TIMEOUT = 30
METADATA_NAMES = frozenset({".ds_store", "thumbs.db", "desktop.ini"})


class ArchiveError(Exception):
    """The archive cannot be listed; its message is shown to the user, in Spanish."""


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
    raise ArchiveError("No es un archivo comprimido.")


def parse_7z_list(text: str) -> list[str]:
    """Return the entry paths of a `7zr l -slt` listing, without the folders."""
    lines = text.splitlines()
    start = next((i + 1 for i, line in enumerate(lines) if line == "----------"), None)
    if start is None:
        return []
    names: list[str] = []
    current: str | None = None
    is_folder = False
    for line in lines[start:]:
        if line == "----------":
            break
        if line.startswith("Path = "):
            if current is not None and not is_folder:
                names.append(current)
            current = line[len("Path = "):]
            is_folder = False
        elif current is not None and _marks_a_folder(line):
            is_folder = True
    if current is not None and not is_folder:
        names.append(current)
    return names


def _marks_a_folder(line: str) -> bool:
    """Tell whether a line of an entry block marks the entry as a folder."""
    if line == "Folder = +":
        return True
    # 7-Zip 26.x drops the Folder line and says so in the attributes instead.
    return line.startswith("Attributes = D")


def _base_names(entries: Iterable[str]) -> list[str]:
    """Keep the file entries as base names, in order and without duplicates."""
    names: list[str] = []
    seen: set[str] = set()
    for entry in entries:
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


def _zip_names(path: Path) -> list[str]:
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise ArchiveError("El .zip tiene demasiados archivos.")
            if any(info.flag_bits & 0x1 for info in infos):
                raise ArchiveError("El .zip está cifrado.")
            names = _base_names(info.filename for info in infos)
    except (zipfile.BadZipFile, OSError) as exc:
        raise ArchiveError("El .zip está corrupto.") from exc
    if not names:
        raise ArchiveError("El .zip está vacío.")
    return names


def _seven_zip_names(path: Path) -> list[str]:
    binary = shutil.which("7zr") or shutil.which("7z")
    if binary is None:
        raise ArchiveError("No se puede inspeccionar .7z en esta consola.")
    try:
        result = subprocess.run(
            [binary, "l", "-slt", "-sccUTF-8", str(path)],
            cwd="/usr/bin",
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=SEVEN_ZIP_TIMEOUT,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise ArchiveError("El .7z está corrupto o cifrado.") from exc
    if result.returncode != 0:
        raise ArchiveError("El .7z está corrupto o cifrado.")
    listing = result.stdout.decode("utf-8", errors="replace")
    names = _base_names(parse_7z_list(listing))
    if not names:
        raise ArchiveError("El .7z está vacío.")
    return names

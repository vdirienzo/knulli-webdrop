"""Safe disk names, the staging area and atomic placement of ROM files.

The console keeps its ROMs on an exFAT volume that rejects some characters,
does not distinguish case and does not normalise Unicode. This module turns a
name from a browser into one the disk accepts, keeps uploads in a staging
directory while they are received, and renames a finished upload into its system
folder so that a reader never sees a half-written ROM.
"""

import errno
import os
import unicodedata
from pathlib import Path
from uuid import uuid4

MAX_NAME_BYTES = 200
INVALID_CHARACTERS = '"*:<>?|'


class StorageError(Exception):
    """A failure with an HTTP status and a message to show the user."""

    def __init__(
        self,
        status: int,
        message: str,
        *,
        code: str = "storage.error",
        params: dict | None = None,
        **extra,
    ):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code
        self.params = {} if params is None else params
        self.extra = extra


def safe_name(name: str) -> str:
    """Return the NFC form of `name`, or raise StorageError(400) if exFAT rejects it."""
    name = unicodedata.normalize("NFC", name)
    if not name:
        raise StorageError(400, "El nombre está vacío.", code="storage.empty_name")
    try:
        encoded = name.encode("utf-8")
    except UnicodeEncodeError:
        raise StorageError(
            400, "El nombre no es UTF-8 válido.", code="storage.invalid_utf8"
        ) from None
    if len(encoded) > MAX_NAME_BYTES:
        raise StorageError(
            400, "El nombre es demasiado largo.", code="storage.name_too_long"
        )
    if (
        "/" in name
        or "\\" in name
        # Control characters, NUL among them.
        or any(ord(char) < 32 or char in INVALID_CHARACTERS for char in name)
        or name.startswith(".")
        or name.endswith((".", " "))
    ):
        raise StorageError(
            400, "El nombre tiene caracteres no válidos.", code="storage.invalid_chars"
        )
    return name


def free_bytes(path: Path) -> int:
    """Bytes still available on the filesystem that holds `path`.

    When ``path`` (or some of its parents) does not exist yet, fall back to the
    nearest existing ancestor directory. Other OS errors propagate.
    """
    candidate = Path(path)
    while True:
        try:
            stats = os.statvfs(candidate)
            return stats.f_bavail * stats.f_frsize
        except (FileNotFoundError, NotADirectoryError):
            parent = candidate.parent
            if parent == candidate:
                raise
            candidate = parent


def find_existing(directory: Path, name: str) -> str | None:
    """The entry of `directory` that is `name` the way exFAT compares names.

    exFAT folds through a one-to-one up-case table, so two names are one file
    only when their upcased forms are equal and neither upcasing changed the
    length: `ı.png` and `I.png` match, `Straße.sfc` and `STRASSE.SFC` do not,
    because `str.upper()` maps `ß` to `SS` and the table does not.
    """
    try:
        entries = os.listdir(directory)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        raise StorageError(
            500, "No se pudo leer la carpeta.", code="storage.dir_unreadable"
        ) from error
    wanted = name.upper()
    for entry in entries:
        if len(entry) == len(name) and entry.upper() == wanted:
            return entry
    return None


class Storage:
    """The roms tree plus the staging directory where uploads are assembled."""

    def __init__(self, roms_root: Path, staging: Path):
        self.roms_root = Path(roms_root)
        self.staging = Path(staging)

    def system_dir(self, system_id: str) -> Path:
        """The folder that holds the ROMs of one system."""
        return self.roms_root / system_id

    def new_temp(self) -> Path:
        """A fresh path in staging for one upload; the file itself is not created."""
        self.staging.mkdir(parents=True, exist_ok=True)
        return self.staging / f"{uuid4().hex}.part"

    def place(
        self, temp: Path, system_id: str, name: str, overwrite: bool = False
    ) -> Path:
        """Move a staged upload into its system folder and return the final path."""
        name = safe_name(name)
        target_dir = self.system_dir(system_id)
        target = target_dir / name
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            existing = find_existing(target_dir, name)
            if existing and not overwrite:
                raise StorageError(
                    409,
                    "Ya existe un archivo con ese nombre.",
                    code="storage.exists_file",
                    exists=True,
                )
            if existing and os.path.isdir(target_dir / existing):
                raise StorageError(
                    409,
                    "Ya existe una carpeta con ese nombre.",
                    code="storage.exists_dir",
                    exists=True,
                )
            if existing and existing != name:
                # A case variant on a disk that tells cases apart: drop it so the
                # file ends up under the name the user asked for. When the names
                # are equal the rename below replaces the file atomically, which
                # keeps the old ROM if the rename fails.
                os.remove(target_dir / existing)
            os.replace(temp, target)
        except OSError as error:
            if error.errno == errno.EXDEV:
                # A copy to the final name would not be atomic.
                raise StorageError(
                    500,
                    "No se pudo guardar el archivo: "
                    "la carpeta temporal está en otro disco.",
                    code="storage.cross_device",
                ) from error
            raise StorageError(
                500, "No se pudo guardar el archivo.", code="storage.save_failed"
            ) from error
        return target

    def move(self, name: str, src_system: str, dst_system: str) -> Path:
        """Move a placed ROM to another system folder and return the final path."""
        name = safe_name(name)
        source = self.system_dir(src_system) / name
        if not os.path.isfile(source) or os.path.islink(source):
            raise StorageError(
                404, "El archivo ya no está en ese sistema.", code="storage.not_in_source"
            )
        target_dir = self.system_dir(dst_system)
        target = target_dir / name
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            if find_existing(target_dir, name):
                raise StorageError(
                    409,
                    "Ya existe un archivo con ese nombre en el sistema destino.",
                    code="storage.exists_dest",
                    exists=True,
                )
            os.replace(source, target)
        except OSError as error:
            raise StorageError(
                500, "No se pudo mover el archivo.", code="storage.move_failed"
            ) from error
        return target

    def cleanup_staging(self) -> int:
        """Delete the temp files left by interrupted uploads; return how many."""
        if not self.staging.is_dir():
            return 0
        removed = 0
        for entry in self.staging.iterdir():
            if entry.is_file():
                entry.unlink()
                removed += 1
        return removed

"""Classification of an uploaded file: by name first, then by content."""

import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import NamedTuple

from . import archives
from .systems import SystemTable

CONFIDENCES = ("certain", "probable", "ambiguous", "unknown")

ARCHIVE_EXTENSIONS = ("zip", "7z")
HEADER_BYTES = 0x9400
ISO_EXTENSIONS = ("iso", "bin", "img")
ISO_OFFSETS = (0x8001, 0x9311, 0x9319)

DEFAULTS = {
    "sfc": "snes", "smc": "snes", "gb": "gb", "gbc": "gbc", "pce": "pcengine",
    "pbp": "psx", "dim": "x68000", "st": "atarist", "a0": "c20", "mx2": "msx2",
    "gdi": "dreamcast", "d64": "c64", "prg": "c64", "lha": "amiga1200",
    "n64": "n64", "z64": "n64", "v64": "n64",
}

# (extensions, offset, magic bytes, system, confidence)
SIGNATURES = (
    (("bin", "md", "gen", "smd", "sg"), 0x100, b"SEGA MEGA DRIVE", "megadrive", "certain"),
    (("bin", "md", "gen", "smd", "sg"), 0x100, b"SEGA GENESIS", "megadrive", "certain"),
    (("bin", "md", "32x"), 0x100, b"SEGA 32X", "sega32x", "certain"),
    (("bin", "iso"), 0x0000, b"SEGADISCSYSTEM", "segacd", "certain"),
    (("bin", "iso"), 0x0000, b"SEGA SEGASATURN", "saturn", "certain"),
    (("bin", "iso"), 0x0000, b"SEGA SEGAKATANA", "dreamcast", "certain"),
    (("rom", "mx1"), 0x0000, b"AB", "msx1", "probable"),
    (("mx2",), 0x0000, b"AB", "msx2", "probable"),
    (("rom",), 0x0000, b"CART", "atari800", "certain"),
    (("dsk",), 0x0000, b"MV - CPC", "amstradcpc", "certain"),
    (("dsk",), 0x0000, b"EXTENDED CPC DSK", "amstradcpc", "certain"),
    (("col",), 0x0000, b"\xaa\x55", "colecovision", "probable"),
    (("col",), 0x0000, b"\x55\xaa", "colecovision", "probable"),
    (("ipf",), 0x0000, b"CAPS", "atarist", "probable"),
    (("t64",), 0x0000, b"C64 tape image file", "c64", "certain"),
    (("crt",), 0x0000, b"C64 CARTRIDGE", "c64", "certain"),
    (("tzx",), 0x0000, b"ZXTape!", "zxspectrum", "certain"),
    (("lnx",), 0x0000, b"LYNX", "lynx", "certain"),
    (("lha",), 0x0002, b"-lh", "amiga1200", "probable"),
)

# Reads the first HEADER_BYTES of an entry of an archive, by base name.
HeaderReader = Callable[[str], bytes | None]


def extension(name: str) -> str:
    """Return the lowercase text after the last dot of the base name, or ""."""
    base = name.rpartition("/")[2]
    dot = base.rfind(".")
    if dot <= 0:
        return ""
    return base[dot + 1:].lower()


@dataclass(frozen=True)
class Decision:
    """The outcome of classifying one file.

    `reason` and `warnings` are shown to the user, so they are in Spanish.
    `ext` is the extension of the classified name; it only tells whether the
    file is an archive that is looked into (`inspect` in `to_json`).
    """

    system: str | None
    confidence: str
    reason: str
    candidates: tuple[str, ...]
    warnings: tuple[str, ...] = ()
    ext: str = field(default="", kw_only=True)

    def to_json(self) -> dict:
        return {
            "system": self.system,
            "confidence": self.confidence,
            "reason": self.reason,
            "candidates": list(self.candidates),
            "warnings": list(self.warnings),
            "inspect": self.ext in ARCHIVE_EXTENSIONS,
        }


class _Hit(NamedTuple):
    """A system named by a file header, and how sure that signature is."""

    system: str
    confidence: str


def _entry_headers(archive: zipfile.ZipFile) -> HeaderReader:
    """Return a reader of the first HEADER_BYTES of a zip entry, by base name."""
    entries: dict[str, zipfile.ZipInfo] = {}
    for info in archive.infolist():
        entries.setdefault(info.filename.replace("\\", "/").rpartition("/")[2], info)

    def read(name: str) -> bytes | None:
        info = entries.get(name)
        if info is None:
            return None
        try:
            with archive.open(info) as handle:
                return handle.read(HEADER_BYTES)
        except Exception:
            return None

    return read


def _no_header(name: str) -> bytes | None:
    """Reader for containers whose entries cannot be read: always .7z."""
    return None


class Classifier:
    """Decides which system a file belongs to, using the console's own table."""

    def __init__(self, table: SystemTable) -> None:
        self.table = table
        # Rules that name a system this console does not have are discarded.
        self.defaults = {
            ext: system for ext, system in DEFAULTS.items() if system in table.owners(ext)
        }
        self.signatures = tuple(
            entry
            for entry in SIGNATURES
            if any(table.accepts(entry[3], ext) for ext in entry[0])
        )

    def classify_name(self, name: str) -> Decision:
        ext = extension(name)
        if not ext:
            return Decision(None, "unknown", "El archivo no tiene extensión.", (), ext=ext)
        owners = self.table.owners(ext)
        if not owners:
            return Decision(
                None,
                "unknown",
                f"La extensión .{ext} no figura en es_systems.cfg.",
                (),
                ext=ext,
            )
        if len(owners) == 1:
            return Decision(
                owners[0],
                "certain",
                f"Solo {self._display(owners[0])} acepta .{ext}.",
                owners,
                ext=ext,
            )
        if ext == "md":
            return Decision(
                None, "unknown", "Un archivo .md no es una ROM de Mega Drive.", (), ext=ext
            )
        default = self.defaults.get(ext)
        if default is not None:
            return Decision(
                default,
                "probable",
                f".{ext} lo aceptan varios sistemas; por defecto {self._display(default)}.",
                owners,
                ext=ext,
            )
        return Decision(
            None, "ambiguous", f".{ext} lo aceptan {len(owners)} sistemas.", owners, ext=ext
        )

    def classify_file(self, path: Path, name: str | None = None) -> Decision:
        """Classify a file on disk: by name, then by its header or its contents."""
        name = name or path.name
        base = self.classify_name(name)
        ext = extension(name)
        if ext in ARCHIVE_EXTENSIONS:
            try:
                names = archives.inner_names(path, ext)
            except archives.ArchiveError as exc:
                return Decision(None, "unknown", str(exc), base.candidates, ext=ext)
            if ext == "zip":
                try:
                    with zipfile.ZipFile(path) as archive:
                        decision = self._from_inner(ext, names, _entry_headers(archive))
                except (zipfile.BadZipFile, OSError):
                    return Decision(
                        None, "unknown", "El .zip está corrupto.", base.candidates, ext=ext
                    )
            else:
                decision = self._from_inner(ext, names, _no_header)
            if decision.system is not None and not self.table.accepts(decision.system, ext):
                warning = (
                    f"{self._display(decision.system)} no acepta .{ext}: "
                    "extrae el archivo y sube su contenido."
                )
                decision = replace(decision, warnings=decision.warnings + (warning,))
            return decision
        if path.stat().st_size == 0:
            return base
        with path.open("rb") as handle:
            header = handle.read(HEADER_BYTES)
        hit = self._signature(ext, header)
        if hit is None or not self.table.accepts(hit.system, ext):
            return base
        return Decision(
            hit.system,
            hit.confidence,
            f"La cabecera del archivo indica {self._display(hit.system)}.",
            base.candidates,
            ext=ext,
        )

    def _signature(self, ext: str, header: bytes) -> _Hit | None:
        """Return the system named by the header of a file with this extension."""
        if ext in ISO_EXTENSIONS:
            for offset in ISO_OFFSETS:
                if header[offset:offset + 5] == b"CD001":
                    # offset points at "CD001"; the 32-byte System Identifier
                    # follows the version and the unused byte, at offset + 7.
                    sysid = header[offset + 7:offset + 39]
                    if sysid.startswith(b"PLAYSTATION"):
                        return _Hit("psx", "certain")
                    if sysid.startswith(b"PSP GAME"):
                        return _Hit("psp", "certain")
        for extensions, offset, magic, system, confidence in self.signatures:
            if ext in extensions and header[offset:offset + len(magic)] == magic:
                return _Hit(system, confidence)
        return None

    def _from_inner(
        self, container_ext: str, names: list[str], reader: HeaderReader
    ) -> Decision:
        """Classify an archive from the names of the files it contains."""
        exts = [ext for ext in (extension(name) for name in names) if ext]
        if not exts:
            return Decision(
                None,
                "unknown",
                "El archivo comprimido no contiene ninguna ROM reconocible.",
                (),
                ext=container_ext,
            )
        main = set(exts)
        if "cue" in main:
            main = {"cue"}
        if "m3u" in main:
            main = {"m3u"}
        joined = ", ".join("." + ext for ext in sorted(main))
        candidates = sorted(set.intersection(*(set(self.table.owners(ext)) for ext in main)))
        if not candidates:
            return Decision(
                None,
                "unknown",
                f"El contenido ({joined}) no corresponde a ningún sistema.",
                (),
                ext=container_ext,
            )
        if len(candidates) == 1:
            return Decision(
                candidates[0],
                "certain",
                f"Dentro hay {joined} y solo {self._display(candidates[0])} lo acepta.",
                tuple(candidates),
                ext=container_ext,
            )
        # The .bin of a .cue/.bin pair carries the disc header, so it goes first.
        probe = [name for name in names if extension(name) == "bin"] if "cue" in exts else []
        probe += [name for name in names if extension(name) in main]
        for name in probe:
            header = reader(name)
            if not header:
                continue
            hit = self._signature(extension(name), header)
            if hit is not None and hit.system in candidates:
                return Decision(
                    hit.system,
                    hit.confidence,
                    f"Dentro hay un .{extension(name)} con cabecera de "
                    f"{self._display(hit.system)}.",
                    tuple(candidates),
                    ext=container_ext,
                )
        if len(main) == 1:
            ext = next(iter(main))
            default = self.defaults.get(ext)
            if default is not None and default in candidates:
                return Decision(
                    default,
                    "probable",
                    f"Dentro hay .{ext} y por defecto {self._display(default)}.",
                    tuple(candidates),
                    ext=container_ext,
                )
        return Decision(
            None,
            "ambiguous",
            f"Dentro hay {joined} y lo aceptan {len(candidates)} sistemas.",
            tuple(candidates),
            ext=container_ext,
        )

    def _display(self, system_id: str) -> str:
        system = self.table.get(system_id)
        return system.name if system is not None else system_id

"""Classification of an uploaded file: by name first, then by content."""

import zipfile
from collections.abc import Callable, Sequence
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
MAX_JOINED_EXTENSIONS = 8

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

    `reason` and `warnings` are shown to the user, so they are in Spanish; the
    structured `reason_code`/`reason_params` and `warnings_meta` describe the
    same messages for localization. `ext` is the extension of the classified
    name; in `to_json`, `inspect` means the file is an archive container
    (`zip`/`7z`) that is looked into on upload, not an upload target.
    """

    system: str | None
    confidence: str
    reason: str
    candidates: tuple[str, ...]
    warnings: tuple[str, ...] = ()
    ext: str = field(default="", kw_only=True)
    reason_code: str | None = field(default=None, kw_only=True)
    reason_params: dict | None = field(default=None, kw_only=True)
    warnings_meta: tuple[tuple[str, dict], ...] = field(default=(), kw_only=True)
    error_code: str | None = field(default=None, kw_only=True)

    def to_json(self) -> dict:
        return {
            "system": self.system,
            "confidence": self.confidence,
            "reason": self.reason,
            "candidates": list(self.candidates),
            "warnings": list(self.warnings),
            "inspect": self.ext in ARCHIVE_EXTENSIONS,
            "reason_code": self.reason_code,
            "reason_params": self.reason_params,
            "warnings_meta": [
                {"code": code, "params": params}
                for code, params in self.warnings_meta
            ],
            "error_code": self.error_code,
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
            return Decision(
                None,
                "unknown",
                "El archivo no tiene extensión.",
                (),
                ext=ext,
                reason_code="classify.no_extension",
                reason_params={},
            )
        owners = self.table.owners(ext)
        if not owners:
            return Decision(
                None,
                "unknown",
                f"La extensión .{ext} no figura en es_systems.cfg.",
                (),
                ext=ext,
                reason_code="classify.unknown_extension",
                reason_params={"ext": ext},
            )
        if len(owners) == 1:
            display = self._display(owners[0])
            return Decision(
                owners[0],
                "certain",
                f"Solo {display} acepta .{ext}.",
                owners,
                ext=ext,
                reason_code="classify.single_owner",
                reason_params={"system": display, "ext": ext},
            )
        if ext == "md":
            return Decision(
                None,
                "unknown",
                "Un archivo .md no es una ROM de Mega Drive.",
                (),
                ext=ext,
                reason_code="classify.md_not_megadrive",
                reason_params={},
            )
        default = self.defaults.get(ext)
        if default is not None:
            display = self._display(default)
            return Decision(
                default,
                "probable",
                f".{ext} lo aceptan varios sistemas; por defecto {display}.",
                owners,
                ext=ext,
                reason_code="classify.default_shared",
                reason_params={"ext": ext, "system": display},
            )
        return Decision(
            None,
            "ambiguous",
            f".{ext} lo aceptan {len(owners)} sistemas.",
            owners,
            ext=ext,
            reason_code="classify.ambiguous_shared",
            reason_params={"ext": ext, "count": len(owners)},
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
                return Decision(
                    None,
                    "unknown",
                    str(exc),
                    (),
                    ext=ext,
                    reason_code=exc.code,
                    reason_params={},
                    error_code=exc.code,
                )
            if ext == "zip":
                try:
                    with zipfile.ZipFile(path) as archive:
                        decision = self._from_inner(ext, names, _entry_headers(archive))
                except archives.ZIP_READ_ERRORS:
                    return self._archive_error_decision("zip", "corrupt", ext)
            else:
                decision = self._from_inner(ext, names, _no_header)
            return self._with_container_warning(decision, ext)
        if path.stat().st_size == 0:
            return base
        with path.open("rb") as handle:
            header = handle.read(HEADER_BYTES)
        hit = self._signature(ext, header)
        if hit is None or not self.table.accepts(hit.system, ext):
            return base
        display = self._display(hit.system)
        return Decision(
            hit.system,
            hit.confidence,
            f"La cabecera del archivo indica {display}.",
            base.candidates,
            ext=ext,
            reason_code="classify.signature_header",
            reason_params={"system": display},
        )

    def classify_inner_names(self, name: str, entries: Sequence[str]) -> Decision:
        """Names-only classification of a .zip from client-supplied entry names.

        Shares `_from_inner` with `classify_file`; header probing is deliberately
        skipped. `entries` are normalized again with `archives.base_names` because
        they are untrusted input.
        """
        base = self.classify_name(name)
        ext = extension(name)
        if ext not in ARCHIVE_EXTENSIONS:
            return base
        if ext != "zip":
            return base  # .7z cannot be previewed from browser entries
        names = archives.base_names(entries)
        if not names:
            return self._archive_error_decision("zip", "empty", ext)
        decision = self._from_inner(ext, names, _no_header)
        return self._with_container_warning(decision, ext)

    def classify_inner_error(self, name: str, short_code: str) -> Decision:
        """Confirmed browser ZIP error as an unknown decision with its full code."""
        base = self.classify_name(name)
        ext = extension(name)
        if ext != "zip":
            return base
        return self._archive_error_decision("zip", short_code, ext)

    def explicit_container_warning(self, system_id: str, ext: str) -> str | None:
        """Warning for an explicit upload whose system does not accept `ext`."""
        ext = ext.lower().lstrip(".")
        if system_id and not self.table.accepts(system_id, ext):
            return (
                f"{self._display(system_id)} no acepta .{ext}: "
                "es posible que no aparezca."
            )
        return None

    def verify_archive(self, path: Path, name: str, system_id: str) -> tuple[str, ...]:
        """Non-blocking warnings for an explicit upload of an archive container."""
        ext = extension(name)
        if ext not in ARCHIVE_EXTENSIONS:
            return ()
        warnings: list[str] = []
        warning = self.explicit_container_warning(system_id, ext)
        if warning is not None:
            warnings.append(warning)
        try:
            archives.inner_names(path, ext)
        except archives.ArchiveError as exc:
            warnings.append(str(exc))
        return tuple(warnings)

    def _archive_error_decision(
        self, container: str, short_code: str, ext: str
    ) -> Decision:
        code, message = archives.archive_error(container, short_code)
        return Decision(
            None,
            "unknown",
            message,
            (),
            ext=ext,
            reason_code=code,
            reason_params={},
            error_code=code,
        )

    def _with_container_warning(self, decision: Decision, ext: str) -> Decision:
        if decision.system is not None and not self.table.accepts(decision.system, ext):
            display = self._display(decision.system)
            warning = (
                f"{display} no acepta .{ext}: "
                "extrae el archivo y sube su contenido."
            )
            meta = decision.warnings_meta + (
                (
                    "classify.warning.container_extract",
                    {"system": display, "ext": ext},
                ),
            )
            return replace(
                decision,
                warnings=decision.warnings + (warning,),
                warnings_meta=meta,
            )
        return decision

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
                reason_code="classify.no_inner_roms",
                reason_params={},
            )
        main = set(exts)
        if "cue" in main:
            main = {"cue"}
        if "m3u" in main:
            main = {"m3u"}
        ordered = sorted(main)
        shown = ordered[:MAX_JOINED_EXTENSIONS]
        tokens = ["." + ext for ext in shown]
        if len(ordered) > MAX_JOINED_EXTENSIONS:
            tokens.append("…")
        joined = ", ".join(tokens)
        candidates = sorted(set.intersection(*(set(self.table.owners(ext)) for ext in main)))
        if not candidates:
            return Decision(
                None,
                "unknown",
                f"El contenido ({joined}) no corresponde a ningún sistema.",
                (),
                ext=container_ext,
                reason_code="classify.inner_mismatch",
                reason_params={"joined": tokens},
            )
        if len(candidates) == 1:
            display = self._display(candidates[0])
            return Decision(
                candidates[0],
                "certain",
                f"Dentro hay {joined} y solo {display} lo acepta.",
                tuple(candidates),
                ext=container_ext,
                reason_code="classify.inner_single",
                reason_params={"joined": tokens, "system": display},
            )
        # The .bin of a .cue/.bin pair carries the disc header, so it goes first.
        probe = [name for name in names if extension(name) == "bin"] if "cue" in exts else []
        probe += [name for name in names if extension(name) in main]
        for name in probe:
            header = reader(name)
            if not header:
                continue
            inner_ext = extension(name)
            hit = self._signature(inner_ext, header)
            if hit is not None and hit.system in candidates:
                display = self._display(hit.system)
                return Decision(
                    hit.system,
                    hit.confidence,
                    f"Dentro hay un .{inner_ext} con cabecera de {display}.",
                    tuple(candidates),
                    ext=container_ext,
                    reason_code="classify.inner_header",
                    reason_params={"ext": inner_ext, "system": display},
                )
        if len(main) == 1:
            ext = next(iter(main))
            default = self.defaults.get(ext)
            if default is not None and default in candidates:
                display = self._display(default)
                return Decision(
                    default,
                    "probable",
                    f"Dentro hay .{ext} y por defecto {display}.",
                    tuple(candidates),
                    ext=container_ext,
                    reason_code="classify.inner_default",
                    reason_params={"ext": ext, "system": display},
                )
        return Decision(
            None,
            "ambiguous",
            f"Dentro hay {joined} y lo aceptan {len(candidates)} sistemas.",
            tuple(candidates),
            ext=container_ext,
            reason_code="classify.inner_ambiguous",
            reason_params={"joined": tokens, "count": len(candidates)},
        )

    def _display(self, system_id: str) -> str:
        system = self.table.get(system_id)
        return system.name if system is not None else system_id

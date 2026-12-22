# knulli-webdrop Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A stdlib-only Python web app that runs on a KNULLI console, accepts ROM files dropped from a phone or PC browser, and places each one in the right `/userdata/roms/<system>/` folder, with a per-file override.

**Architecture:** One Python process on the console serves a single-page UI and a small JSON API (`http.server.ThreadingHTTPServer`). Uploads stream to a staging file, the server classifies the file from its name and content against the console's own `es_systems.cfg`, moves it atomically into the system folder, and tells EmulationStation through its local HTTP API. Four work packages touch disjoint files and can run in parallel: core classification (Tasks 1–4), server (Tasks 5–7), web UI (Task 8), ops (Task 9).

**Tech Stack:** Python 3.12 standard library only (`http.server`, `zipfile`, `xml.etree.ElementTree`, `urllib.request`, `subprocess` for `7zr`). No pip packages. HTML + CSS + vanilla JS, no CDN.

**Spec:** `docs/superpowers/specs/2026-12-22-knulli-webdrop-design.md`

## Global Constraints

- Python floor 3.12 (console: 3.12.8; dev machine: 3.14). No 3.13+ APIs. No third-party libraries. `sqlite3` is NOT available on the console.
- The app writes only under `--roms` (default `/userdata/roms`) and `--state-dir` (default `/userdata/system/tools/knulli-webdrop`). Never write to `/userdata/system/configs`, `/boot`, or the root filesystem.
- Never delete or modify an existing ROM. The only deletions are the app's own temp files, and, on an explicit overwrite, the single file the user chose to replace.
- Disk names: NFC-normalised, valid UTF-8, at most 200 bytes.
- Every upload: temp file in staging → `fsync` → `os.replace` into the system folder.
- User-facing text (UI and `reason`/`warnings` strings): Spanish. Code, identifiers, comments, docstrings: English.
- Every HTTP response carries `Content-Length`; every `/api/*` error is JSON `{"error": "..."}`.
- No inline scripts or styles in HTML; the page is served with `Content-Security-Policy: default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`.
- Tests: `python3 -m unittest discover -s tests -v` from the repo root passes on 3.12 and 3.14, pristine output (no warnings), under 10 s.
- In this execution the four work packages run in parallel: implementers do NOT run `git commit`; the controller reviews each package and makes one commit per task.

## Review Focus

- A name that is valid on the sender but invalid on exFAT (`:` `?` `\` `*` `"` `<` `>` `|`, trailing dot or space, over 200 bytes, NFD form): rejected with 400, nothing written. Pinned in Task 5 (`test_safe_name_*`) and Task 7 (`test_upload_rejects_invalid_names`).
- A client that disconnects mid-upload: temp file deleted, nothing in the roms folder. Pinned in Task 7 (`test_upload_client_disconnect_leaves_nothing`).
- A zip whose inner extension is shared (`.rom`, `.dsk`, `.bin`): never placed by a wrong guess; returns `ambiguous` with candidates, or the system a header names. Pinned in Task 4 (`test_zip_shared_inner_extension_*`).
- A file that already exists in the target folder under a different case: 409, nothing overwritten. Pinned in Task 5 (`test_place_conflict_is_case_insensitive`) and Task 7 (`test_upload_existing_file_conflict`).
- A zip for a system that does not accept `.zip` (psx): placed, with a warning that says so. Pinned in Task 4 (`test_zip_for_system_that_rejects_zip_warns`).
- EmulationStation unreachable: the upload still succeeds with `"es": false`. Pinned in Task 7 (`test_upload_succeeds_when_es_is_down`).

---

### Task 1: System table

**Files:**
- Create: `knulli_webdrop/__init__.py`
- Create: `knulli_webdrop/systems.py`
- Create: `tests/fixtures/es_systems.cfg`
- Create: `tests/test_systems.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `__version__ = "1.0.0"` in `knulli_webdrop/__init__.py`.
  - `@dataclass(frozen=True) class System: id: str; name: str; extensions: tuple[str, ...]` (extensions lowercase, no leading dot, sorted).
  - `class SystemTable:` built with `SystemTable(systems: Iterable[System])`; attributes `systems: dict[str, System]` and `by_extension: dict[str, tuple[str, ...]]` (system ids sorted ASCII); methods `get(system_id) -> System | None`, `owners(ext) -> tuple[str, ...]` (lowercases `ext`, strips a leading dot; empty tuple when unknown), `accepts(system_id, ext) -> bool`, `ids() -> tuple[str, ...]` (sorted by `(name.casefold(), id)`).
  - `load_system_table(paths: Sequence[Path], roms_root: Path) -> SystemTable`. `paths` are cfg files in increasing precedence. A later file's `<system>` that has an `<extension>` replaces the earlier system's extensions (and its `fullname` when present); tags it does not mention are kept.

**Rules for `load_system_table`:**
- Parse each file with `xml.etree.ElementTree`. On a parse error raise `ValueError(f"{path}: {exc}")`.
- Skip a system with no `<name>`, no `<extension>`, or whose `<path>` is missing or is not under `roms_root` (compare resolved string prefixes with a trailing separator).
- Extension tokens: lowercase, strip one leading dot, drop empties, de-duplicate, sort.
- If no system survives, raise `ValueError("no systems found")`.

- [ ] **Step 1: Write `tests/fixtures/es_systems.cfg`** with exactly these systems (real KNULLI extension lists):

```xml
<?xml version="1.0"?>
<systemList>
  <system><fullname>Super Nintendo Entertainment System</fullname><name>snes</name><path>/userdata/roms/snes</path><extension>.smc .fig .sfc .gd3 .gd7 .dx2 .bsx .swc .zip .7z</extension></system>
  <system><fullname>Super Disc System (MSU1)</fullname><name>snes-msu1</name><path>/userdata/roms/snes-msu1</path><extension>.smc .sfc .squashfs</extension></system>
  <system><fullname>Satellaview</fullname><name>satellaview</name><path>/userdata/roms/satellaview</path><extension>.bs .smc .sfc .zip .7z .squashfs</extension></system>
  <system><fullname>Sufami Turbo</fullname><name>sufami</name><path>/userdata/roms/sufami</path><extension>.st .fig .bs .smc .sfc .zip .7z</extension></system>
  <system><fullname>GamePark 32</fullname><name>gp32</name><path>/userdata/roms/gp32</path><extension>.smc .zip .7z</extension></system>
  <system><fullname>Game Boy</fullname><name>gb</name><path>/userdata/roms/gb</path><extension>.gb .zip .7z</extension></system>
  <system><fullname>Game Boy 2 Players</fullname><name>gb2players</name><path>/userdata/roms/gb2players</path><extension>.gb .gb2 .gbc2 .zip .7z</extension></system>
  <system><fullname>Super Game Boy</fullname><name>sgb</name><path>/userdata/roms/sgb</path><extension>.gb .gbc .zip .7z</extension></system>
  <system><fullname>Super Game Boy (MSU1)</fullname><name>sgb-msu1</name><path>/userdata/roms/sgb-msu1</path><extension>.gb .gbc .zip .7z .squashfs</extension></system>
  <system><fullname>Game Boy Color</fullname><name>gbc</name><path>/userdata/roms/gbc</path><extension>.gbc .zip .7z</extension></system>
  <system><fullname>Game Boy Color 2 Players</fullname><name>gbc2players</name><path>/userdata/roms/gbc2players</path><extension>.gbc .gb2 .gbc2 .zip .7z</extension></system>
  <system><fullname>Nintendo Entertainment System</fullname><name>nes</name><path>/userdata/roms/nes</path><extension>.nes .unif .unf .zip .7z</extension></system>
  <system><fullname>Famicom Disk System</fullname><name>fds</name><path>/userdata/roms/fds</path><extension>.fds .zip .7z</extension></system>
  <system><fullname>Mega Drive</fullname><name>megadrive</name><path>/userdata/roms/megadrive</path><extension>.bin .gen .md .sg .smd .zip .7z</extension></system>
  <system><fullname>Sega 32X</fullname><name>sega32x</name><path>/userdata/roms/sega32x</path><extension>.32x .chd .smd .bin .md .zip .7z</extension></system>
  <system><fullname>PlayStation</fullname><name>psx</name><path>/userdata/roms/psx</path><extension>.cue .img .mdf .pbp .toc .cbn .m3u .ccd .chd .iso</extension></system>
  <system><fullname>PlayStation Portable</fullname><name>psp</name><path>/userdata/roms/psp</path><extension>.iso .cso .pbp .chd</extension></system>
  <system><fullname>Saturn</fullname><name>saturn</name><path>/userdata/roms/saturn</path><extension>.cue .ccd .m3u .chd .iso .zip .mds</extension></system>
  <system><fullname>Sega CD</fullname><name>segacd</name><path>/userdata/roms/segacd</path><extension>.cue .iso .chd .m3u</extension></system>
  <system><fullname>Dreamcast</fullname><name>dreamcast</name><path>/userdata/roms/dreamcast</path><extension>.cdi .cue .gdi .chd .m3u</extension></system>
  <system><fullname>PC Engine</fullname><name>pcengine</name><path>/userdata/roms/pcengine</path><extension>.pce .bin .zip .7z</extension></system>
  <system><fullname>PC Engine CD</fullname><name>pcenginecd</name><path>/userdata/roms/pcenginecd</path><extension>.pce .cue .ccd .iso .img .chd</extension></system>
  <system><fullname>SuperGrafx</fullname><name>supergrafx</name><path>/userdata/roms/supergrafx</path><extension>.pce .sgx .cue .ccd .chd .zip .7z</extension></system>
  <system><fullname>Amstrad CPC</fullname><name>amstradcpc</name><path>/userdata/roms/amstradcpc</path><extension>.dsk .sna .tap .cdt .voc .m3u .zip .7z</extension></system>
  <system><fullname>MSX</fullname><name>msx1</name><path>/userdata/roms/msx1</path><extension>.dsk .mx1 .rom .zip .7z .cas .m3u .ogv .openmsx</extension></system>
  <system><fullname>MSX2</fullname><name>msx2</name><path>/userdata/roms/msx2</path><extension>.dsk .mx2 .rom .zip .7z .cas .m3u .ogv .openmsx</extension></system>
  <system><fullname>MSX2+</fullname><name>msx2+</name><path>/userdata/roms/msx2+</path><extension>.dsk .mx2 .rom .zip .7z .cas .m3u .openmsx</extension></system>
  <system><fullname>MSX Turbo R</fullname><name>msxturbor</name><path>/userdata/roms/msxturbor</path><extension>.dsk .mx2 .rom .zip .7z .openmsx .m3u</extension></system>
  <system><fullname>Atari 800</fullname><name>atari800</name><path>/userdata/roms/atari800</path><extension>.rom .xfd .atr .atx .cdm .cas .car .bin .a52 .xex .zip .7z .m3u</extension></system>
  <system><fullname>Commodore 64</fullname><name>c64</name><path>/userdata/roms/c64</path><extension>.d64 .d71 .d81 .crt .prg .tap .t64 .m3u .zip .7z .nib .g64</extension></system>
  <system><fullname>VIC-20</fullname><name>c20</name><path>/userdata/roms/c20</path><extension>.20 .40 .60 .rom .a0 .b0 .crt .d64 .d81 .prg .tap .t64 .m3u .zip .7z</extension></system>
  <system><fullname>Commodore PET</fullname><name>pet</name><path>/userdata/roms/pet</path><extension>.a0 .b0 .crt .d64 .d81 .prg .tap .t64 .m3u .zip .7z</extension></system>
  <system><fullname>Commodore 128</fullname><name>c128</name><path>/userdata/roms/c128</path><extension>.d64 .d81 .prg .lnx .m3u .zip .7z</extension></system>
  <system><fullname>Commodore Plus/4</fullname><name>cplus4</name><path>/userdata/roms/cplus4</path><extension>.d64 .prg .tap .m3u .zip .7z</extension></system>
  <system><fullname>ColecoVision</fullname><name>colecovision</name><path>/userdata/roms/colecovision</path><extension>.bin .col .rom .zip .7z</extension></system>
  <system><fullname>ADAM</fullname><name>adam</name><path>/userdata/roms/adam</path><extension>.wav .ddp .mfi .dfi .hfe .mfm .td0 .imd .d77 .d88 .1dd .cqm .cqi .dsk .rom .col .bin .zip .7z</extension></system>
  <system><fullname>Sharp X68000</fullname><name>x68000</name><path>/userdata/roms/x68000</path><extension>.dim .img .d88 .88d .hdm .dup .2hd .xdf .hdf .cmd .m3u .zip .7z</extension></system>
  <system><fullname>Atari ST</fullname><name>atarist</name><path>/userdata/roms/atarist</path><extension>.st .msa .stx .dim .ipf .m3u .zip .7z .hd .gemdos</extension></system>
  <system><fullname>Acorn Archimedes</fullname><name>archimedes</name><path>/userdata/roms/archimedes</path><extension>.mfi .dfi .hfe .mfm .td0 .imd .d77 .d88 .1dd .cqm .cqi .dsk .ima .img .ufi .360 .ipf .adf .apd .jfd .ads .adm .adl .ssd .bbc .dsd .st .msa .chd .zip .7z</extension></system>
  <system><fullname>Atari Lynx</fullname><name>lynx</name><path>/userdata/roms/lynx</path><extension>.bll .lnx .lyx .o .zip .7z</extension></system>
  <system><fullname>ZX Spectrum</fullname><name>zxspectrum</name><path>/userdata/roms/zxspectrum</path><extension>.tzx .tap .z80 .rzx .scl .trd .dsk .zip .7z</extension></system>
  <system><fullname>ZX81</fullname><name>zx81</name><path>/userdata/roms/zx81</path><extension>.tzx .p .zip .7z</extension></system>
  <system><fullname>Amiga 1200</fullname><name>amiga1200</name><path>/userdata/roms/amiga1200</path><extension>.adf .uae .ipf .dms .dmz .adz .lha .hdf .exe .m3u .zip .raw .scp</extension></system>
  <system><fullname>Amiga 500</fullname><name>amiga500</name><path>/userdata/roms/amiga500</path><extension>.adf .uae .ipf .dms .dmz .adz .lha .hdf .exe .m3u .zip .raw .scp</extension></system>
  <system><fullname>Nintendo 64</fullname><name>n64</name><path>/userdata/roms/n64</path><extension>.z64 .n64 .v64 .zip .7z</extension></system>
  <system><fullname>Nintendo 64DD</fullname><name>n64dd</name><path>/userdata/roms/n64dd</path><extension>.z64 .n64 .ndd .zip .7z</extension></system>
  <system><fullname>MAME</fullname><name>mame</name><path>/userdata/roms/mame</path><extension>.zip .7z</extension></system>
  <system><fullname>CD-i</fullname><name>cdi</name><path>/userdata/roms/cdi</path><extension>.chd .cue .toc .nrg .gdi .iso .cdr</extension></system>
  <system><fullname>VIS</fullname><name>vis</name><path>/userdata/roms/vis</path><extension>.chd .cue .toc .nrg .gdi .iso .cdr</extension></system>
  <system><fullname>Image Viewer</fullname><name>imageviewer</name><path>/userdata/screenshots</path><extension>.png .jpg</extension></system>
  <system><fullname>Amiga</fullname><name>amiga</name></system>
</systemList>
```

- [ ] **Step 2: Write the failing tests** in `tests/test_systems.py` (helper `FIXTURE = Path(__file__).parent / "fixtures" / "es_systems.cfg"`, `ROMS = Path("/userdata/roms")`):
  - `test_keeps_only_systems_with_extensions_under_roms_root`: `len(table.systems) == 49`; `"snes" in table.systems`; `"amiga" not in table.systems`; `"imageviewer" not in table.systems`.
  - `test_owners_are_sorted_system_ids`: `table.owners("sfc") == ("satellaview", "snes", "snes-msu1", "sufami")`; `table.owners("bin") == ("adam", "atari800", "colecovision", "megadrive", "pcengine", "sega32x")`; `table.owners("gen") == ("megadrive",)`.
  - `test_owners_is_case_insensitive_and_strips_dot`: `table.owners("SFC") == table.owners("sfc") == table.owners(".sfc")`; `table.owners("txt") == ()`.
  - `test_accepts`: `table.accepts("snes", "zip")`; `not table.accepts("psx", "zip")`; `not table.accepts("nope", "zip")`; `table.accepts("megadrive", ".BIN")`.
  - `test_ids_sorted_by_display_name`: `table.ids()[0] == "archimedes"`; `table.ids()[-1] == "zx81"`; `table.get("snes").name == "Super Nintendo Entertainment System"`.
  - `test_later_file_overrides_extensions`: write a temp cfg with `<system><name>c64</name><extension>.d64 .tap</extension></system>`; `load_system_table([FIXTURE, override], ROMS)` → `table.accepts("c64", "tap")`, `not table.accepts("c64", "t64")`, `table.get("c64").extensions == ("d64", "tap")`, `table.get("c64").name == "Commodore 64"` (fullname kept), and `table.owners("t64") == ("c20", "pet")`.
  - `test_invalid_xml_names_the_file`: a temp file containing `<systemList>` → `assertRaisesRegex(ValueError, "broken.cfg")`.
  - `test_no_systems_raises`: a cfg with only `<system><name>x</name><extension>.x</extension><path>/elsewhere/x</path></system>` → `assertRaisesRegex(ValueError, "no systems")`.
- [ ] **Step 3: Run the tests and confirm they fail** (`python3 -m unittest tests.test_systems -v`; expected: import error for `knulli_webdrop.systems`).
- [ ] **Step 4: Implement `knulli_webdrop/systems.py`** per the Interfaces and Rules.
- [ ] **Step 5: Run `python3 -m unittest tests.test_systems -v`**; expected: 8 tests OK.
- [ ] **Step 6: Commit** (`git add knulli_webdrop/__init__.py knulli_webdrop/systems.py tests/fixtures/es_systems.cfg tests/test_systems.py && git commit -m "add system table from es_systems.cfg"`).

### Task 2: Classification by name

**Files:**
- Create: `knulli_webdrop/classify.py`
- Create: `tests/test_classify.py`

**Interfaces:**
- Consumes: `System`, `SystemTable` from Task 1.
- Produces:
  - `CONFIDENCES = ("certain", "probable", "ambiguous", "unknown")`.
  - `@dataclass(frozen=True) class Decision: system: str | None; confidence: str; reason: str; candidates: tuple[str, ...]; warnings: tuple[str, ...] = ()`; method `to_json() -> dict` returning `{"system", "confidence", "reason", "candidates": list, "warnings": list, "inspect": bool}` where `inspect` is True when the extension is `zip` or `7z`.
  - `def extension(name: str) -> str`: text after the last dot of the base name, lowercased; `""` when there is no dot, the name ends with a dot, or the only dot is the first character.
  - `DEFAULTS: dict[str, str]` and `SIGNATURES: tuple` module-level tables (Task 4 uses them; define them here).
  - `class Classifier:` with `__init__(self, table: SystemTable)` and `classify_name(self, name: str) -> Decision`. `classify_file` is added in Task 4.

**Tables (exact):**

```python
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
```

**Imports:** `classify.py` does not import the archive module until Task 4, which adds `from . import archives` at its top (tests patch `knulli_webdrop.classify.archives.inner_names`).

**Rules for `Classifier.__init__`:** keep a DEFAULTS entry only when `DEFAULTS[ext] in table.owners(ext)`; keep a SIGNATURES entry only when `table.accepts(system, ext)` for at least one of its extensions. Store the filtered tables on the instance.

**Rules for `classify_name(name)`:**
1. `ext = extension(name)`; `""` → `Decision(None, "unknown", "El archivo no tiene extensión.", ())`.
2. `owners = table.owners(ext)`; empty → `Decision(None, "unknown", f"La extensión .{ext} no figura en es_systems.cfg.", ())`.
3. `len(owners) == 1` → `Decision(owners[0], "certain", f"Solo {display} acepta .{ext}.", owners)` where `display` is the system's `name`.
4. `ext == "md"` → `Decision(None, "unknown", "Un archivo .md no es una ROM de Mega Drive.", ())`.
5. `ext in self.defaults` → `Decision(default, "probable", f".{ext} lo aceptan varios sistemas; por defecto {display}.", owners)`.
6. Otherwise → `Decision(None, "ambiguous", f".{ext} lo aceptan {len(owners)} sistemas.", owners)`.

- [ ] **Step 1: Write the failing tests** in `tests/test_classify.py` (table loaded from the Task 1 fixture):
  - `test_single_owner_is_certain`: `classify_name("Game.nes")` → `system == "nes"`, `confidence == "certain"`, `candidates == ("nes",)`, `warnings == ()`.
  - `test_extension_is_case_insensitive`: `classify_name("GAME.NES").system == "nes"`.
  - `test_no_extension_is_unknown`: `classify_name("README")` → `(None, "unknown")`; `classify_name(".hidden")` → `(None, "unknown")`; `classify_name("Game.")` → `(None, "unknown")`.
  - `test_unknown_extension`: `classify_name("notes.txt")` → `(None, "unknown")`, `".txt" in reason`.
  - `test_shared_extension_with_default_is_probable`: `classify_name("Game.sfc")` → `("snes", "probable")`, `candidates == ("satellaview", "snes", "snes-msu1", "sufami")`.
  - `test_shared_extension_without_default_is_ambiguous`: `classify_name("Game.bin")` → `(None, "ambiguous")`, `candidates == ("adam", "atari800", "colecovision", "megadrive", "pcengine", "sega32x")`.
  - `test_md_is_never_megadrive_by_name`: `classify_name("notes.md")` → `(None, "unknown")`.
  - `test_default_dropped_when_system_missing`: `Classifier(SystemTable([System("snes-msu1", "MSU1", ("sfc",)), System("sufami", "Sufami Turbo", ("sfc",))]))` → `classify_name("Game.sfc")` → `(None, "ambiguous")`.
  - `test_inspect_flag`: `classify_name("Game.zip").to_json()["inspect"] is True`; `classify_name("Game.nes").to_json()["inspect"] is False`.
  - `test_to_json_keys`: `set(to_json()) == {"system", "confidence", "reason", "candidates", "warnings", "inspect"}`; `candidates` and `warnings` are lists.
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement `knulli_webdrop/classify.py`** (tables, `extension`, `Decision`, `Classifier.classify_name`).
- [ ] **Step 4: Run `python3 -m unittest tests.test_classify -v`**; expected: 10 tests OK.
- [ ] **Step 5: Commit** (`git commit -m "classify ROMs by file name"`).

### Task 3: Archive listing

**Files:**
- Create: `knulli_webdrop/archives.py`
- Create: `tests/test_archives.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `class ArchiveError(Exception)`: the message is user-facing Spanish.
  - `def inner_names(path: Path, kind: str | None = None) -> list[str]`: file names (base names only) inside a `.zip` or `.7z`, without extracting. `kind` (an extension such as `"zip"` or `"7z"`) decides the container when given; otherwise `path.suffix` is used. Raises `ArchiveError` when the archive cannot be listed. (Added after the final review: the server stages uploads as `<uuid>.part`, so `classify_file` passes `ext` as `kind`.)
  - `def parse_7z_list(text: str) -> list[str]`: pure parser for `7zr l -slt` output (used by `inner_names`).

**Rules:**
- Dispatch on `kind.lower().lstrip(".")` when `kind` is given, else on `path.suffix.lower()`: `zip` → zipfile; `7z` → `7zr`; anything else → `ArchiveError("No es un archivo comprimido.")`.
- Shared clean-up for both: drop entries ending in `/`; drop anything whose path contains `__MACOSX/` or starts with `__MACOSX/`; drop base names starting with `._`; drop `.DS_Store`, `Thumbs.db`, `desktop.ini` (case-insensitive); replace `\` with `/` and take the base name; keep the original order; drop duplicates.
- zip: open with `zipfile.ZipFile(path)`; `zipfile.BadZipFile` or `OSError` → `ArchiveError("El .zip está corrupto.")`. If any entry has `flag_bits & 0x1` → `ArchiveError("El .zip está cifrado.")`. If the archive has more than 5000 file entries → `ArchiveError("El .zip tiene demasiados archivos.")` (check `len(infolist())` right after opening). If no file entry remains after clean-up → `ArchiveError("El .zip está vacío.")`.
- 7z: binary is `7zr` if `shutil.which("7zr")` else `7z` if `shutil.which("7z")` else `ArchiveError("No se puede inspeccionar .7z en esta consola.")`. Run `subprocess.run([binary, "l", "-slt", "-sccUTF-8", str(path)], cwd="/usr/bin", stdin=subprocess.DEVNULL, capture_output=True, timeout=30)`; decode stdout as UTF-8 with `errors="replace"`. `FileNotFoundError`/`subprocess.TimeoutExpired`/non-zero return code → `ArchiveError("El .7z está corrupto o cifrado.")`. Parse with `parse_7z_list`; empty → `ArchiveError("El .7z está vacío.")`.
- `parse_7z_list(text)`: consider only the lines after the first line that is exactly `----------`; an entry starts at a line beginning `Path = `; it is a folder when its block contains a line `Folder = +` or a line `Attributes = ` whose value starts with `D` (7-Zip 17.05 uses the first, 26.x the second); stop at the next `----------` line.

- [ ] **Step 1: Write the failing tests** in `tests/test_archives.py` (zip fixtures built in a temp dir with `zipfile`):
  - `test_zip_single_file`: zip with `Game.sfc` → `["Game.sfc"]`.
  - `test_zip_drops_directories_and_metadata`: zip with entries `dir/`, `dir/Game.sfc`, `__MACOSX/._Game.sfc`, `.DS_Store`, `Thumbs.db`, `desktop.ini`, `sub/dir/Other.nes` → `["Game.sfc", "Other.nes"]`.
  - `test_zip_keeps_order_and_drops_duplicates`: entries `b.nes`, `a.nes`, `x/b.nes` → `["b.nes", "a.nes"]`.
  - `test_zip_empty`: empty zip → `assertRaisesRegex(ArchiveError, "vacío")`.
  - `test_zip_corrupt`: a file named `x.zip` containing `b"not a zip"` → `assertRaisesRegex(ArchiveError, "corrupto")`.
  - `test_zip_too_many_entries`: 5001 empty entries → `assertRaisesRegex(ArchiveError, "demasiados")`.
  - `test_not_an_archive`: a `.txt` file → `assertRaisesRegex(ArchiveError, "No es un archivo comprimido")`.
  - `test_parse_7z_list`: feed this text → `["Gem Smashers.gba", "docs/readme.txt"]`:

```
7-Zip (a) [64] 17.05 : Copyright (c) 1999-2021 Igor Pavlov

Scanning the drive for archives:
1 file, 1339892 bytes (1309 KiB)

Listing archive: /userdata/roms/gba/Gem Smashers.7z

--
Path = /userdata/roms/gba/Gem Smashers.7z
Type = 7z
Physical Size = 1339892

----------
Path = Gem Smashers.gba
Size = 4194304
Folder = -
Attributes = A

Path = docs
Folder = +

Path = docs/readme.txt
Size = 12
Folder = -

----------
Everything is Ok
```
  - `test_parse_7z_list_empty`: text with no entries after the separator → `[]`.
  - `test_parse_7z_list_attributes_d`: an entry block `Path = docs` followed by `Attributes = D....` is treated as a folder and not listed.
  - `test_7z_missing_binary_is_reported`: patch `shutil.which` to return `None` → `inner_names(Path("x.7z"))` raises `ArchiveError` mentioning `.7z`.
  - `test_7z_integration` (skip unless `shutil.which("7zr")`): in a temp dir write `Game.gb` with a few bytes, run `7zr a game.7z Game.gb`, then `inner_names(dir / "game.7z") == ["Game.gb"]`.
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement `knulli_webdrop/archives.py`.**
- [ ] **Step 4: Run `python3 -m unittest tests.test_archives -v`**; expected: all OK (one may skip).
- [ ] **Step 5: Commit** (`git commit -m "list archive contents without extracting"`).

### Task 4: Classification with content

**Files:**
- Modify: `knulli_webdrop/classify.py`
- Create: `tests/test_classify_file.py`

**Interfaces:**
- Consumes: `archives.inner_names`, `ArchiveError` (Task 3); `Decision`, `Classifier`, tables (Task 2).
- Produces: `Classifier.classify_file(self, path: Path, name: str | None = None) -> Decision` and the private helpers `_signature(ext, header) -> tuple[str, str] | None` and `_from_inner(container_ext, names, reader) -> Decision`.

**Rules:**
- `HEADER_BYTES = 0x9400` (37888). Reading a header: `path.open("rb").read(HEADER_BYTES)`.
- `classify_file(path, name)`:
  1. `name = name or path.name`; `base = self.classify_name(name)`; `ext = extension(name)`.
  2. If `ext in ("zip", "7z")`: `names = archives.inner_names(path, ext)`; on `ArchiveError as exc` return `Decision(None, "unknown", str(exc), base.candidates)`. Otherwise `decision = self._from_inner(ext, names, reader)` where `reader` returns the first `HEADER_BYTES` bytes of an inner entry for zip (`zipfile.ZipFile(path).open(entry).read(HEADER_BYTES)`, returning `None` on any exception) and always `None` for 7z.
  3. Else if `path.stat().st_size == 0`: return `base` (never inspect an empty file).
  4. Else: `hit = self._signature(ext, header)`; if `hit` and `table.accepts(hit.system, ext)` → `Decision(hit.system, hit.confidence, f"La cabecera del archivo indica {display}.", base.candidates)`; else return `base`.
  5. For an archive decision with a system: if `not table.accepts(system, container_ext)` add the warning `f"{display} no acepta .{container_ext}: extrae el archivo y sube su contenido."`.
- `_signature(ext, header)`: first the ISO rule — for `ext in ("iso", "bin", "img")` and each offset in `(0x8001, 0x9311, 0x9319)`, if `header[offset:offset + 5] == b"CD001"`: `sysid = header[offset + 7:offset + 39]` (the 32-byte System Identifier: the PVD has type at byte 1, `CD001` at bytes 2–6, version at byte 7, an unused `0x00` at byte 8, and the identifier at bytes 9–40; `offset` points at `CD001`); `sysid.startswith(b"PLAYSTATION")` → `("psx", "certain")`; `sysid.startswith(b"PSP GAME")` → `("psp", "certain")`. Then the SIGNATURES table: first entry whose extensions contain `ext` and whose magic matches at its offset → `(system, confidence)`. None if nothing matches.
- `_from_inner(container_ext, names, reader)`: in every reason below, `joined` means `', '.join('.' + e for e in sorted(main))` (each extension with its dot).
  1. `exts = [extension(n) for n in names]`; drop empty strings. No exts → `Decision(None, "unknown", "El archivo comprimido no contiene ninguna ROM reconocible.", ())`.
  2. `main = set(exts)`. If `"cue" in main`: `main = {"cue"}`. If `"m3u" in main`: `main = {"m3u"}`.
  3. `candidates = sorted(set.intersection(*(set(self.table.owners(e)) for e in main)))`; empty → `Decision(None, "unknown", f"El contenido ({joined}) no corresponde a ningún sistema.", ())`.
  4. One candidate → `Decision(c, "certain", f"Dentro hay {joined} y solo {display} lo acepta.", tuple(candidates))`.
  5. Otherwise: try inner names in this order — first the names with extension `bin` when `"cue"` is in `exts` (the `.bin` carries the disc header), then the names whose extension is in `main`. For each, `header = reader(name)`; if `header`: `hit = self._signature(extension(name), header)`; if `hit` and `hit.system in candidates` → `Decision(hit.system, hit.confidence, f"Dentro hay un .{extension(name)} con cabecera de {display}.", tuple(candidates))`.
  6. Still undecided and `len(main) == 1`: apply the same default as `classify_name` would for that extension when its default is in `candidates` → `probable` with reason `f"Dentro hay .{ext} y por defecto {display}."`.
  7. Otherwise `Decision(None, "ambiguous", f"Dentro hay {joined} y lo aceptan {len(candidates)} sistemas.", tuple(candidates))`.

- [ ] **Step 1: Write the failing tests** in `tests/test_classify_file.py` (fixture table; temp dir; helper `make(name, data)` writes a file and returns its path; helper `make_zip(name, entries)` where entries is a list of `(inner_name, bytes)`):
  - `test_megadrive_header_in_bin`: `Game.bin` = `b"\0" * 0x100 + b"SEGA MEGA DRIVE " + b"\0" * 64` → `("megadrive", "certain")`.
  - `test_sega32x_header_in_bin`: `Game.bin` with `b"SEGA 32X"` at 0x100 → `("sega32x", "certain")`.
  - `test_saturn_header_in_iso`: `Game.iso` starting with `b"SEGA SEGASATURN "` → `("saturn", "certain")`.
  - `test_iso9660_playstation`: `Game.iso` = `b"\0" * 0x8000 + b"\x01CD001\x01" + b"PLAYSTATION" + b"\0" * 64` → `("psx", "certain")`.
  - `test_iso9660_psp`: same with `b"PSP GAME"` → `("psp", "certain")`.
  - `test_raw_2352_iso_in_img`: `Game.img` with `b"\x01CD001\x01" + b"PLAYSTATION" + b"\0" * 64` starting at 0x9311 - 1 - 6... build it as `b"\0" * 0x9310 + b"\x01CD001\x01" + b"PLAYSTATION" + b"\0" * 64` → `("psx", "certain")`.
  - `test_signature_ignored_when_system_rejects_extension`: `Game.bin` with a PLAYSTATION ISO9660 header at 0x8000 → `(None, "ambiguous")` (psx does not accept `.bin`).
  - `test_md_with_megadrive_header`: `notes.md` with the Mega Drive header → `("megadrive", "certain")`; `notes.md` with `b"# hello"` → `(None, "unknown")`.
  - `test_rom_headers`: `Game.rom` = `b"AB" + b"\0" * 16` → `("msx1", "probable")`; `Game.rom` = `b"CART" + b"\0" * 16` → `("atari800", "certain")`.
  - `test_dsk_col_ipf_t64_crt_tzx_lnx_lha_headers`: one assertion each: `b"MV - CPC"` → amstradcpc certain; `b"\xaa\x55"` in `.col` → colecovision probable; `b"CAPS"` in `.ipf` → atarist probable; `b"C64 tape image file"` → c64 certain; `b"C64 CARTRIDGE   "` → c64 certain; `b"ZXTape!\x1a"` → zxspectrum certain; `b"LYNX"` → lynx certain; `b"\0\0-lh5-"` in `.lha` → amiga1200 probable.
  - `test_empty_file_is_not_inspected`: empty `Game.bin` → `(None, "ambiguous")`.
  - `test_zip_single_inner_extension`: zip with `Game.nes` → `("nes", "certain")`, `".nes" in reason`.
  - `test_zip_inner_default`: zip with `Game.sfc` → `("snes", "probable")`.
  - `test_zip_inner_header`: zip with `Game.dsk` = `b"MV - CPC" + b"\0" * 16` → `("amstradcpc", "certain")`.
  - `test_zip_shared_inner_extension_without_header`: zip with `Game.rom` = `b"\0" * 32` → `(None, "ambiguous")`, `"msx1" in candidates`.
  - `test_zip_cue_and_bin_use_bin_header`: zip with `Game.cue` = `b'FILE "Game.bin" BINARY\n'` and `Game.bin` = `b"SEGA SEGASATURN " + b"\0" * 64` → `("saturn", "certain")`.
  - `test_zip_mixed_systems_is_unknown`: zip with `Game.nes` and `Game.gba`... use `Game.nes` and `Game.sfc` → `(None, "unknown")`.
  - `test_zip_for_system_that_rejects_zip_warns`: zip with `Game.cue` and `Game.bin` = `b"\0" * 0x8000 + b"\x01CD001\x01" + b"PLAYSTATION" + b"\0" * 64` → `system == "psx"`, `confidence == "certain"`, `any("no acepta .zip" in w for w in warnings)`.
  - `test_zip_corrupt_is_unknown`: a `.zip` file containing garbage → `(None, "unknown")`, `"corrupto" in reason`.
  - `test_7z_uses_inner_names`: patch `knulli_webdrop.classify.archives.inner_names` to return `["Game.gb"]` → `classify_file(Path("x.7z"))` → `("gb", "probable")`.
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement `classify_file`, `_signature`, `_from_inner`** in `knulli_webdrop/classify.py`.
- [ ] **Step 4: Run `python3 -m unittest tests.test_classify tests.test_classify_file -v`**; expected: all OK.
- [ ] **Step 5: Commit** (`git commit -m "classify ROMs by content and archive contents"`).

### Task 5: Storage

**Files:**
- Create: `knulli_webdrop/storage.py`
- Create: `tests/test_storage.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `class StorageError(Exception): def __init__(self, status: int, message: str, **extra)` with attributes `status`, `message`, `extra` (a dict merged into the JSON error body).
  - `def safe_name(name: str) -> str` (raises `StorageError(400, ...)`).
  - `def free_bytes(path: Path) -> int` (`os.statvfs(path).f_bavail * f_frsize`).
  - `def find_existing(directory: Path, name: str) -> str | None`: the entry in `directory` whose name equals `name` the way exFAT compares names — `entry.upper() == name.upper()` **and** `len(entry) == len(name)` (exFAT folds with a one-to-one up-case table, so a mapping that changes length, such as `ß` → `SS`, is not a match) — or `None`. `FileNotFoundError` and `NotADirectoryError` → `None`; any other `OSError` → `StorageError(500, "No se pudo leer la carpeta.")`.
  - `class Storage:` with `__init__(self, roms_root: Path, staging: Path)`, `system_dir(system_id) -> Path`, `new_temp() -> Path` (creates `staging` if needed, returns `staging / f"{uuid4().hex}.part"`), `place(temp, system_id, name, overwrite=False) -> Path`, `move(name, src_system, dst_system) -> Path`, `cleanup_staging() -> int`.

**Rules:**
- `safe_name`: `unicodedata.normalize("NFC", name)`; raise 400 `"El nombre está vacío."` for `""`; 400 `"El nombre es demasiado largo."` when `len(name.encode("utf-8")) > 200`; 400 `"El nombre tiene caracteres no válidos."` when it contains `/`, `\`, `\0`, a character with `ord(c) < 32`, any of `"*:<>?|`, starts with `.`, or ends with `.` or a space; 400 `"El nombre no es UTF-8 válido."` when `name.encode("utf-8")` raises `UnicodeEncodeError`.
- `place`: `name = safe_name(name)`; `target_dir = system_dir(system_id)`; `target_dir.mkdir(parents=True, exist_ok=True)`; `existing = find_existing(target_dir, name)`; if `existing` and not `overwrite` → `StorageError(409, "Ya existe un archivo con ese nombre.", exists=True)`; if `existing` and `os.path.isdir(target_dir / existing)` → `StorageError(409, "Ya existe una carpeta con ese nombre.", exists=True)`; if `existing` and `existing != name` → `os.remove(target_dir / existing)`; `os.replace(temp, target_dir / name)` (atomic when the names are identical); on `OSError` with `errno.EXDEV` → `StorageError(500, "No se pudo guardar el archivo: la carpeta temporal está en otro disco.")`; on any other `OSError` → `StorageError(500, "No se pudo guardar el archivo.")`. There is no copy fallback: a copy to the final name would not be atomic. Return the final path.
- `move`: `src = system_dir(src_system) / safe_name(name)`; if `not os.path.isfile(src)` or `os.path.islink(src)` → `StorageError(404, "El archivo ya no está en ese sistema.")`; `dst_dir = system_dir(dst_system)`; mkdir; `existing = find_existing(dst_dir, name)` → if existing → `StorageError(409, "Ya existe un archivo con ese nombre en el sistema destino.", exists=True)`; `os.replace(src, dst_dir / name)`; on `OSError` → `StorageError(500, "No se pudo mover el archivo.")`; return the final path.
- `cleanup_staging`: remove every regular file in `staging`; return how many were removed; do not fail when `staging` does not exist.

- [ ] **Step 1: Write the failing tests** in `tests/test_storage.py` (temp dirs):
  - `test_safe_name_accepts_typical_rom_names`: `safe_name("Super Mario World (USA) [!].sfc")` returns it unchanged; `safe_name("café.gba")` returns the NFC form (input `"cafe\u0301.gba"` → `"caf\u00e9.gba"`).
  - `test_safe_name_rejects_separators_and_controls`: for `["a/b", "a\\b", "a\0b", "a\nb", "..", ".hidden", "x.", "x "]` → `assertRaises(StorageError)` and `exc.status == 400`.
  - `test_safe_name_rejects_exfat_invalid_characters`: for `['a:b', 'a?b', 'a*b', 'a"b', 'a<b', 'a>b', 'a|b']` → 400.
  - `test_safe_name_rejects_long_names`: `"a" * 201` → 400; `"a" * 200` → OK.
  - `test_find_existing_is_case_insensitive`: dir with `Game.SFC` → `find_existing(dir, "game.sfc") == "Game.SFC"`; `find_existing(dir, "other.sfc") is None`.
  - `test_place_moves_temp_into_system_folder`: creates `roms/snes`, file content preserved, temp no longer exists, returns `roms/snes/Game.sfc`.
  - `test_place_conflict_is_case_insensitive`: existing `game.sfc` with content `b"old"`; `place(temp, "snes", "Game.sfc")` → `StorageError` 409 with `exc.extra == {"exists": True}`; existing content still `b"old"`; temp still exists.
  - `test_place_overwrite_replaces_existing`: with `overwrite=True` → content is the new bytes and the directory holds exactly one file.
  - `test_place_overwrite_directory_conflict`: existing directory `Game.sfc/` → 409, directory untouched.
  - `test_move_between_systems`: file in `snes` → `move("Game.sfc", "snes", "megadrive")` → exists in megadrive, gone from snes.
  - `test_move_missing_source_is_404`; `test_move_conflict_is_409_and_keeps_source`.
  - `test_cleanup_staging_removes_leftovers`: two files in staging → returns 2, directory empty.
  - `test_free_bytes_is_positive`: `free_bytes(tmp) > 0`.
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement `knulli_webdrop/storage.py`.**
- [ ] **Step 4: Run `python3 -m unittest tests.test_storage -v`**; expected: all OK.
- [ ] **Step 5: Commit** (`git commit -m "add staging and atomic placement"`).

### Task 6: EmulationStation API client

**Files:**
- Create: `knulli_webdrop/esapi.py`
- Create: `tests/test_esapi.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `class EsApi:` with `__init__(self, base_url: str = "http://127.0.0.1:1234", timeout: float = 5.0, enabled: bool = True)`, `add_games(system_id, names) -> bool`, `remove_games(system_id, names, gamelist_path: Path | None = None) -> bool`, `reload() -> bool`, `message(text: str) -> bool`. None of these ever raises.

**Rules:**
- When `enabled` is False every method returns False without touching the network.
- Requests use `urllib.request.Request` + `urlopen(..., timeout=self.timeout)`. Catch `Exception` (URLError, OSError, HTTPError, timeout) and return False.
- `add_games`: POST `f"{base}/addgames/{system_id}"`, `Content-Type: application/xml`, body built with ElementTree: root `gameList`, one `game` per name with `path` = `./<name>`, `name` = `<name without its extension>` and `sortname` = the same base name (EmulationStation drops a node whose only metadata is the default name; the `sortname` keeps it and does not change what is shown); XML declaration `<?xml version="1.0"?>`. True for status 200 or 201; 204 ("No game added / updated") is False.
- `remove_games`: same body shape (only `path`) to `f"{base}/removegames/{system_id}"`. When `gamelist_path` is given, always try the prune below after the request and return True when the status was 200 or 204 or the file was edited (with `gamelist_path=None`, True only for 200). When `gamelist_path` is an existing file: remove every `game` element whose `path` text, after stripping a leading `./`, equals one of `names`; write the file atomically (temp file in the same directory + `os.replace`); return True if the file was edited, False otherwise.
- `reload`: GET `f"{base}/reloadgames"`; True for 200.
- `message`: POST `f"{base}/messagebox"`, `Content-Type: text/plain`, body = text encoded UTF-8; True for 200.

- [ ] **Step 1: Write the failing tests** in `tests/test_esapi.py`. Use a `http.server.ThreadingHTTPServer` on `127.0.0.1:0` whose handler records `(method, path, headers, body)` and replies with a status taken from a mutable attribute:
  - `test_add_games_posts_partial_gamelist`: status 200 → True; recorded path `/addgames/snes`; `Content-Type` starts with `application/xml`; body parsed with ElementTree has `game/path == "./Game.sfc"`, `game/name == "Game"` and `game/sortname == "Game"`.
  - `test_add_games_escapes_names`: names `["A & B <1>.sfc"]` → body contains `&amp;` and `&lt;` and parses back to the original path.
  - `test_add_games_accepts_200_and_201`: both True; `test_add_games_204_means_not_added`: 204 → False.
  - `test_add_games_false_on_error`: status 500 → False.
  - `test_add_games_false_when_server_is_down`: base URL pointing at a closed port → False.
  - `test_remove_games`: status 200 → True and path `/removegames/snes`; body has `path` and no `name`.
  - `test_remove_games_404_falls_back_to_gamelist_file`: status 404; `gamelist.xml` with two `game` elements, one with `<path>./Game.sfc</path>` and one with `<path>./Other.sfc</path>` → True; file keeps only `Other.sfc`; other elements of the removed game are gone.
  - `test_remove_games_404_without_file_is_false`.
  - `test_reload`: 200 → True, path `/reloadgames`.
  - `test_message`: 200 → True, path `/messagebox`, body is the text, content type `text/plain`.
  - `test_disabled_never_connects`: `EsApi(enabled=False)` → every method False and the stub recorded nothing.
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement `knulli_webdrop/esapi.py`.**
- [ ] **Step 4: Run `python3 -m unittest tests.test_esapi -v`**; expected: all OK.
- [ ] **Step 5: Commit** (`git commit -m "notify EmulationStation through its local API"`).

### Task 7: HTTP server

**Files:**
- Create: `knulli_webdrop/server.py`
- Create: `knulli_webdrop/__main__.py`
- Create: `tests/test_server.py`

**Interfaces:**
- Consumes: `SystemTable` (Task 1), `Classifier`, `Decision` (Tasks 2 and 4), `Storage`, `StorageError`, `safe_name`, `free_bytes` (Task 5), `EsApi` (Task 6), `__version__`.
- Produces:
  - `@dataclass class Settings:` fields `host: str = "0.0.0.0"`, `port: int = 8080`, `roms_root: Path = Path("/userdata/roms")`, `es_systems: Path = Path("/usr/share/emulationstation/es_systems.cfg")`, `user_es_dir: Path = Path("/userdata/system/configs/emulationstation")`, `state_dir: Path = Path("/userdata/system/tools/knulli-webdrop")`, `es_api: str = "http://127.0.0.1:1234"`, `es_enabled: bool = True`, `reserve_bytes: int = 64 << 20`, `max_upload_bytes: int = 16 << 30`, `chunk_size: int = 1 << 20`.
  - `def build_server(settings: Settings, *, table, classifier, storage, es, token: str) -> WebDropServer`.
  - `class WebDropServer(ThreadingHTTPServer)`: `daemon_threads = True`, `request_queue_size = 16`, `max_clients = 8`; attributes `settings`, `table`, `classifier`, `storage`, `es`, `token`, `static: dict[str, tuple[bytes, str]]` (loaded once from `Path(__file__).parent / "web"`: `index.html` → `text/html; charset=utf-8`, `app.css` → `text/css; charset=utf-8`, `app.js` → `application/javascript; charset=utf-8`). When more than `max_clients` requests are in flight, answer `503` with `Connection: close` and do not start a thread. Override `handle_error` to print one line to stderr.
  - `class WebDropHandler(BaseHTTPRequestHandler)`: `protocol_version = "HTTP/1.1"`, `timeout = 30`, `server_version = "knulli-webdrop"`, `sys_version = ""`.
  - `python3 -m knulli_webdrop` entry point (see rules).

**HTTP contract:**
- Every response: `Content-Length`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`. `GET /` also sends the CSP header from the Global Constraints.
- Auth: cookie `kw_token`. Missing or wrong → `401 {"error": "No autorizado."}`. Public routes: `GET /`, `/app.css`, `/app.js`, `/favicon.ico` (204), `POST /api/login`. `GET /?token=<t>` with the right token → `302` to `/` plus the cookie.
- `POST /api/login`: body `token=<value>` (form, ≤ 256 bytes); right → `200 {"ok": true}` + `Set-Cookie: kw_token=<t>; Path=/; HttpOnly; SameSite=Strict`; wrong → `403 {"error": "Token incorrecto."}`.
- `POST /api/logout`: `200 {"ok": true}` + cookie with `Max-Age=0`.
- `GET /api/status`: `{"version": __version__, "free_bytes": int, "es_enabled": bool}`.
- `GET /api/systems`: `{"systems": [{"id", "name", "extensions": [...]}, ...]}` in `table.ids()` order.
- `POST /api/classify`: JSON `{"names": [str, ...]}` (≤ 64 KiB, ≤ 500 names) → `{"results": [decision.to_json() with "name": n, ...]}`; malformed → `400`.
- `PUT /api/upload?name=<n>&system=<id|auto>&overwrite=<0|1>` with the raw file as body:
  - 400: invalid name, unknown system id, or `overwrite` that is neither `0` nor `1` (default `0`).
  - 411: no `Content-Length`, or a `Transfer-Encoding` header is present.
  - 413: `Content-Length > max_upload_bytes`.
  - 507: `Content-Length + reserve_bytes > free_bytes(state_dir)`; body includes `"free_bytes"`.
  - Body is streamed to `storage.new_temp()` in `chunk_size` reads; `os.fsync` before closing. Short read → 400 `"La subida se interrumpió."`; `OSError` with `errno.ENOSPC` → 507; any other `OSError` → 400. On every failure the temp file is removed and the connection is closed.
  - With `system=auto`: `decision = classifier.classify_file(temp, name)`; `decision.system is None` → remove temp, `422 {"error": decision.reason, "unknown": true, "candidates": [...]}`. With an explicit system: `decision = Decision(system, "certain", f"Elegiste {display}.", (system,), warnings)` where warnings holds `f"{display} no acepta .{ext}: es posible que no aparezca."` when the system does not accept the extension.
  - `storage.place(temp, decision.system, name, overwrite)`; then `es_ok = es.add_games(decision.system, [name])` (any exception → False).
  - `201 {"name", "system", "confidence", "reason", "candidates", "warnings", "size", "es"}`.
  - On 400/409/411/413/507 answered before the body was read, set `self.close_connection = True` so leftover body bytes are never parsed as a request.
- `POST /api/move`: JSON `{"name", "from", "to"}`; `from == to` → 400; unknown system → 400; `storage.move`; then `es.remove_games(from, [name], gamelist_path=storage.system_dir(from) / "gamelist.xml")` only when the old path no longer exists, then `es.add_games(to, [name])`; `200 {"name", "system": to, "es": both}`.
- `POST /api/refresh`: `es.reload()` → `200 {"ok": true}` or `502 {"ok": false, "error": "EmulationStation no respondió."}`.
- Anything else: `404 {"error": "No encontrado."}`.
- Socket timeout: keep `timeout = 30` for reading the request line and headers; set `self.connection.settimeout(None)` before streaming an upload body and restore it afterwards.
- Override `handle_expect_100` to answer `401` when the request is not authorised (do not let the stdlib send `100 Continue` to an anonymous client).

**`__main__.py`:** `argparse` with `--host`, `--port`, `--roms`, `--es-systems`, `--user-es-dir`, `--state-dir`, `--es-api`, `--no-es` (defaults from `Settings`). Load the system table from `[settings.es_systems, *sorted(user_es_dir.glob("es_systems_*.cfg"))]` when the files exist. Token: read `state_dir / "token"`; if missing, create it with `secrets.token_urlsafe(24)` (mode 0600). Clean staging. Print one line with the URL including the token. Install `SIGINT`/`SIGTERM` handlers that call `server.shutdown()`. `server.serve_forever()`.

- [ ] **Step 1: Write the failing tests** in `tests/test_server.py`. Fixtures: a temp dir with `roms/` and `state/`; `Settings(host="127.0.0.1", port=0, roms_root=..., state_dir=..., es_enabled=False, chunk_size=1 << 16)`; a `FakeEs` recording calls (`add_games`, `remove_games`, `reload`, `message`) and returning a settable result; a helper that starts `build_server(...)` in a thread and returns `(server, base_url, token)`; a helper `call(method, path, data=None, cookie=True, headers=None)` using `urllib.request` with the cookie set. Tests:
  - `test_static_pages`: `GET /` → 200, `text/html`, body contains `KNULLI`, header `Content-Security-Policy` starts with `default-src 'self'`; `GET /app.js` → 200 `application/javascript`; `GET /nope` → 404 JSON.
  - `test_api_requires_token`: `GET /api/status`, `GET /api/systems`, `POST /api/classify`, `POST /api/move` without cookie → 401 each.
  - `test_login`: wrong token → 403; right token → 200 and `Set-Cookie` contains `HttpOnly` and `SameSite=Strict`.
  - `test_token_in_url_sets_cookie`: `GET /?token=<t>` → 302 with `Location: /` and `Set-Cookie` (use a `urllib.request` opener built with a `HTTPRedirectHandler` subclass whose `redirect_request` returns `None`, so the redirect is not followed).
  - `test_status_and_systems`: `/api/status` has `version` and integer `free_bytes`; `/api/systems` returns 49 systems, first id `archimedes`.
  - `test_classify_endpoint`: `{"names": ["Game.nes", "Game.bin"]}` → results[0].system `nes`, results[1].confidence `ambiguous`, each has `name`.
  - `test_upload_auto_places_and_notifies_es`: `PUT /api/upload?name=Game.nes&system=auto` with `b"data"` → 201; `roms/nes/Game.nes` contains `b"data"`; response `system == "nes"`, `es is True`; `FakeEs.added == [("nes", ["Game.nes"])]`; staging is empty.
  - `test_upload_explicit_system`: `name=notes.txt&system=snes` → 201; file in `roms/snes`; `warnings` non-empty.
  - `test_upload_unknown_auto_is_422`: `name=notes.txt&system=auto` → 422 with `unknown is True`; nothing under `roms`; staging empty.
  - `test_upload_rejects_invalid_names`: for `name=../x`, `name=a:b`, `name=.hidden` → 400 and `roms` does not exist or is empty.
  - `test_upload_unknown_system_is_400`.
  - `test_upload_existing_file_conflict`: upload `Game.nes` twice → second 409 with `exists is True`; file content is the first upload.
  - `test_upload_overwrite`: second upload with `overwrite=1` → 201 and content replaced.
  - `test_upload_without_content_length_is_411`: send a raw request with `Transfer-Encoding: chunked` via `http.client` → 411.
  - `test_upload_needs_space_is_507`: server built with `reserve_bytes=1 << 60` → 507 with `free_bytes`.
  - `test_upload_client_disconnect_leaves_nothing`: raw socket: send headers with `Content-Length: 100000`, send 1000 bytes, close; wait until the handler thread finishes (poll the staging dir for up to 2 s); `roms` has no files and staging is empty.
  - `test_upload_large_body_is_byte_exact`: 2 MiB of pseudo-random bytes with `chunk_size` 64 KiB → file content identical.
  - `test_upload_succeeds_when_es_is_down`: `FakeEs` raising `OSError` in `add_games` → 201 with `es is False`.
  - `test_move`: upload to snes, then `POST /api/move {"name": "Game.nes", "from": "snes", "to": "megadrive"}` → 200; file in megadrive, gone from snes; `FakeEs.removed == [("snes", ["Game.nes"])]`, `FakeEs.added[-1] == ("megadrive", ["Game.nes"])`.
  - `test_move_same_system_is_400`; `test_move_missing_file_is_404`.
  - `test_refresh`: `FakeEs.reload` True → 200 `ok`; False → 502.
  - `test_no_files_leak_into_roms_root`: after all of the above in one server, `list(roms_root.iterdir())` contains only the expected system folders.
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement `knulli_webdrop/server.py` and `knulli_webdrop/__main__.py`.** If `knulli_webdrop/web/` does not exist yet (Task 8 runs in parallel), `static` may be empty and `GET /` returns 404; the tests for `/` and `/app.js` must skip when `static` is empty.
- [ ] **Step 4: Run `python3 -m unittest tests.test_server -v`**; expected: all OK (two may skip until Task 8 lands).
- [ ] **Step 5: Commit** (`git commit -m "add HTTP API with streaming uploads"`).

### Task 8: Web UI

**Files:**
- Create: `knulli_webdrop/web/index.html`
- Create: `knulli_webdrop/web/app.css`
- Create: `knulli_webdrop/web/app.js`
- Create: `tests/test_web.py`

**Interfaces:**
- Consumes: the HTTP contract of Task 7.
- Produces: three static files served by Task 7; no other module imports them.

**Page (`index.html`, Spanish, no inline script or style):**

```html
<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KNULLI WebDrop</title>
<link rel="stylesheet" href="/app.css">
</head>
<body>
<header>
  <h1>KNULLI <span>WebDrop</span></h1>
  <div class="meta">
    <span id="free"></span>
    <button id="refresh" type="button">Actualizar lista</button>
    <button id="logout" type="button" hidden>Salir</button>
  </div>
</header>
<form id="login" hidden>
  <h2>Acceso</h2>
  <label for="token">Escribe el token que muestra la consola en Tools → KNULLI WebDrop.</label>
  <input id="token" type="password" autocomplete="current-password" required>
  <button type="submit">Entrar</button>
  <p id="loginStatus" role="status"></p>
</form>
<main id="app" hidden>
  <div id="drop" tabindex="0" role="button" aria-label="Zona para arrastrar archivos">
    <strong>Arrastra aquí tus ROMs o pulsa para elegirlas</strong>
    <span>Cada archivo se coloca solo en su sistema. Siempre puedes cambiarlo.</span>
    <input id="picker" type="file" multiple hidden>
  </div>
  <div class="actions">
    <button id="upload" type="button" disabled>Subir</button>
    <button id="clear" type="button">Limpiar</button>
  </div>
  <table>
    <thead><tr><th>Archivo</th><th>Tamaño</th><th>Sistema</th><th>Estado</th></tr></thead>
    <tbody id="rows"></tbody>
  </table>
</main>
<script src="/app.js"></script>
</body>
</html>
```

**Behaviour (`app.js`):**
- On load: `GET /api/status` and `GET /api/systems`. On 401 show the login form. Otherwise show the app, print free space ("4,2 GB libres"), keep the system list.
- All requests go through `api(path, options)`; a 401 anywhere switches to the login form. File names and server messages are inserted with `textContent`, never `innerHTML`.
- Adding files (drop or picker; files only, no folders): create one row per file and classify in chunks of at most 100 names and 48 KiB of JSON per `POST /api/classify {"names": [...]}`; fill each row from its result. A row whose result has a system → select set to it, state `listo`. A row with `system: null` and `inspect: false` → state `elige-sistema` (not uploaded until a system is chosen). A row with `inspect: true` → select shows "Se decide al subir" and state `listo` (uploaded with `system=auto`).
- The select has a placeholder option "Elige un sistema…", then an optgroup "Sugeridos" with the row's candidates, then an optgroup "Todos" with every system. Changing it: for a row not yet uploaded → set the row's system (`system=auto` is replaced by the chosen id); for a placed row → `POST /api/move`; on success update the row; on failure show the error in the row and restore the previous value.
- Linked rows: rows whose base name (file name without extension) is equal and whose extension is one of `cue bin img ccd sub gdi raw m3u iso` are linked. When the user changes one linked row, the others that are not user-chosen follow (same change, same request type). After a placement, a linked row still waiting gets that system preselected if it has none; a linked row already placed in a different system gets the status "Su compañero está en X".
- Upload: the "Subir" button starts a sequential queue over rows in state `listo`; each uses `XMLHttpRequest` `PUT /api/upload?name=…&system=…&overwrite=0` with `xhr.send(file)`; progress from `xhr.upload.onprogress` using `loaded / total` (never `loadstart`); state `subiendo` with a percentage; on 201 → state `guardado`, update system, reason, candidates, warnings; mark the row `revisar` when confidence is `ambiguous`; on 422 → state `elige-sistema` with the error text; on 409 → state `conflicto` with buttons "Reemplazar" (re-upload with `overwrite=1`) and "Omitir"; other errors → state `error` with a "Reintentar" button. The button is disabled while the queue runs.
- Memory: when the user picks a system for a row whose confidence is `ambiguous` or `unknown`, store `localStorage["kw_choice_" + ext] = system`; a new row with the same extension and no system (or `ambiguous`) starts with that system preselected and the status "Tu elección anterior".
- "Actualizar lista" → `POST /api/refresh`; show "Lista actualizada" or the error. "Salir" → `POST /api/logout` then show the login form. "Limpiar" removes rows that are not `subiendo`.
- The status cell shows: state text, the server's `reason`, then `warnings`.

- [ ] **Step 1: Write the failing tests** in `tests/test_web.py`:
  - `test_index_has_no_inline_code`: `index.html` has no `<script>` with text content, no `<style>`, no `on\w+=` attribute, no `style=` attribute; it links `/app.css` and `/app.js`.
  - `test_spanish_labels`: `index.html` contains "Arrastra", "Sistema", "Subir", "Actualizar lista".
  - `test_app_js_parses` (skip unless `node` exists): `node --check knulli_webdrop/web/app.js` exits 0.
  - `test_page_renders_in_headless_chrome` (skip unless `google-chrome` exists): start a `ThreadingHTTPServer` on `127.0.0.1:0` that serves the three real files and answers `/api/status` → `{"version": "1.0.0", "free_bytes": 4500000000, "es_enabled": true}` and `/api/systems` → `{"systems": [{"id": "snes", "name": "Super Nintendo", "extensions": ["sfc"]}, {"id": "nes", "name": "NES", "extensions": ["nes"]}]}`; run `google-chrome --headless=new --disable-gpu --no-sandbox --virtual-time-budget=5000 --dump-dom <url>`; the dumped DOM contains `<option value="snes">`, the text `Arrastra`, and `<form id="login" hidden`.
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement the three files.**
- [ ] **Step 4: Run `python3 -m unittest tests.test_web -v`**; expected: all OK (Chrome test may skip).
- [ ] **Step 5: Commit** (`git commit -m "add the web page"`).

### Task 9: Service, launcher, installer, README

**Files:**
- Create: `service/knulliwebdrop`
- Create: `tools/KNULLI WebDrop.sh`
- Create: `tools/show_url.py`
- Create: `install.sh`
- Create: `README.md` (English)
- Create: `tests/test_ops.py`
- Uses: `assets/knulli-webdrop.png` (already in the repo)

**Interfaces:**
- Consumes: `python3 -m knulli_webdrop` CLI (Task 7), `EsApi.message` (Task 6).
- Produces: the files above. `tools/show_url.py` is standalone (it must not import `knulli_webdrop`, because it runs from the Tools folder).

**Rules:**
- `service/knulliwebdrop` (`/bin/sh`): `APP=/userdata/system/tools/knulli-webdrop`, `PIDFILE=/var/run/knulliwebdrop.pid`, `LOG=/userdata/system/logs/knulli-webdrop.log`, `PORT=8080`. `start`: `mkdir -p` the log directory; if the pidfile exists and `start-stop-daemon --status --pidfile "$PIDFILE"` succeeds, print "knulli-webdrop ya está en marcha" and exit 0; otherwise `start-stop-daemon --start --quiet --background --make-pidfile --pidfile "$PIDFILE" --chdir "$APP" --output "$LOG" --exec /usr/bin/python3 -- -m knulli_webdrop --port "$PORT"`. `stop`: `start-stop-daemon --stop --quiet --pidfile "$PIDFILE" --remove-pidfile` (exit 0 when nothing was running). `restart`: stop then start. `status`: prints "en marcha" or "parado". Unknown argument: usage, exit 1.
- `tools/KNULLI WebDrop.sh` (`/bin/sh`): starts the service (`/userdata/system/services/knulliwebdrop start >/dev/null 2>&1`), then `exec /usr/bin/python3 /userdata/system/tools/knulli-webdrop/tools/show_url.py`.
- `tools/show_url.py`: reads the token from `/userdata/system/tools/knulli-webdrop/token`, finds the LAN address with a UDP socket connected to `8.8.8.8:80` (`getsockname()[0]`; fall back to `127.0.0.1`), prints `KNULLI WebDrop\nhttp://<ip>:8080/?token=<token>`, and POSTs the same text to `http://127.0.0.1:1234/messagebox` with `urllib.request` (ignore failures). Arguments `--state-dir`, `--port`, `--es-api` with those defaults.
- `install.sh` (`#!/usr/bin/env bash`, run on the PC): options `--host` (default `192.168.174.147`), `--user` (default `root`), `--password` (default from `$KNULLI_PASSWORD`, else `linux`), `--port` (default `8080`), `--no-tools`, `--uninstall`, `--dry-run`, `-h|--help`. Uses `ssh`, `rsync`, `setsid` with `SSH_ASKPASS` for the password (same mechanism as the user's `roms-lib.sh`), `StrictHostKeyChecking=no`, `UserKnownHostsFile=/dev/null`. Steps, in order:
  1. Preflight: check `ssh`, `rsync`, `setsid` exist (not `rsync` for `--uninstall`) and the local files exist (not for `--uninstall`); fail with `ERROR:` otherwise.
  2. `--dry-run` prints the plan (one `[dry-run]` line per step) and exits 0 without connecting.
  3. Rsync `knulli_webdrop/`, `service/`, `tools/`, `assets/` to `/userdata/system/tools/knulli-webdrop/` with `-r --whole-file --partial --partial-dir=.rsync-partial --no-owner --no-group --no-perms --no-times --omit-dir-times --no-acls --no-xattrs` (the console's `/userdata` is exFAT over FUSE and refuses `chown`), excluding `__pycache__`, `*.pyc`, `staging`, `token`, never `--delete`.
  4. Copy `service/knulliwebdrop` to `/userdata/system/services/knulliwebdrop`, `chmod +x`.
  5. Enable it: read `knulli-settings-get system.services`; if `knulliwebdrop` is not in the list, `knulli-settings-set system.services "<existing> knulliwebdrop"`.
  6. Start or restart: `/userdata/system/services/knulliwebdrop restart` (so a reinstall loads the new code), then poll `GET http://127.0.0.1:$PORT/` from the console (10 tries, 0.5 s apart, expecting 200) and fail with `ERROR:` pointing at the log if it never answers.
  7. Tools entry (unless `--no-tools`): detect the `.sh` system folder (first of `/userdata/roms/tools`, `/userdata/roms/ports`, `/userdata/roms/emulators` that exists); copy the launcher to `<folder>/KNULLI WebDrop.sh` (chmod +x) and `assets/knulli-webdrop.png` to `<folder>/images/knulli-webdrop.png`; then `curl -s -X POST -H 'Content-Type: application/xml' --data-binary @- http://127.0.0.1:1234/addgames/<system>` with a partial gamelist containing `path ./KNULLI WebDrop.sh`, `name KNULLI WebDrop`, `desc` (English, one sentence), `image ./images/knulli-webdrop.png`, `developer Local`, `genre Utility`.
  8. Print the URL with the token (read `/userdata/system/tools/knulli-webdrop/token` over SSH) and how to open it.
  9. `--uninstall`: stop the service, remove it from `system.services`, delete `/userdata/system/services/knulliwebdrop` and `/userdata/system/tools/knulli-webdrop`, remove the launcher, its image and its `gamelist.xml` entry (POST `/removegames/<system>` only when the launcher file is already gone).
  The installer never restarts EmulationStation and never reboots.
- `README.md`: English, for GitHub. Sections: what it is; how it decides the system (table source, rules, archives, defaults, limits); install (requirements, `./install.sh`, options, what it changes on the console); usage (URL, token, dropping files, changing the system, Tools entry); HTTP API reference; security notes (token, no HTTPS, trusted LAN only, SMB share exposes the token file); development (layout, running tests, running locally with `--roms`/`--state-dir`/`--no-es`); troubleshooting (port, token, ES not updating, `.7z` without `7zr`); credits (EmulationStation API; signature offsets re-derived from public format documentation, no tables copied from GPL/AGPL projects). No emojis, no badges.

- [ ] **Step 1: Write the failing tests** in `tests/test_ops.py`:
  - `test_shell_syntax`: `bash -n install.sh`, `sh -n service/knulliwebdrop`, `sh -n "tools/KNULLI WebDrop.sh"` all exit 0.
  - `test_show_url_compiles`: `python3 -m py_compile tools/show_url.py`.
  - `test_installer_dry_run`: `bash install.sh --dry-run --host 127.0.0.1` exits 0, prints at least five `[dry-run]` lines, and does not create any file in the repo.
  - `test_service_uses_expected_paths`: the service script contains `/userdata/system/tools/knulli-webdrop`, `/var/run/knulliwebdrop.pid`, `-m knulli_webdrop`.
  - `test_readme_is_english_and_documents_install`: README contains "install.sh", "es_systems.cfg", "8080", and no Spanish-only section headings (no line starting with `## ` that contains "Instalación" or "Uso").
- [ ] **Step 2: Run the tests and confirm they fail.**
- [ ] **Step 3: Implement the five files.**
- [ ] **Step 4: Run `python3 -m unittest tests.test_ops -v`**; expected: all OK.
- [ ] **Step 5: Commit** (`git commit -m "add service, launcher, installer and README"`).

### Task 10: Verify on the console and publish (controller, not dispatched)

**Files:** none created in the repo.

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: Run the whole suite on the dev machine:** `python3 -m unittest discover -s tests -v`. Expected: all OK, no warnings.
- [ ] **Step 2: Run the suite on the console (Python 3.12):** rsync the repo to `/userdata/system/tools/knulli-webdrop-test/` (excluding `.git`, `docs`, `staging`, `token`) and run `cd /userdata/system/tools/knulli-webdrop-test && python3 -m unittest discover -s tests`. Expected: all OK (the Chrome test skips). Remove the directory afterwards.
- [ ] **Step 3: Install:** `bash install.sh --host 192.168.174.147`. Expected: ends with the URL line; `system.services` contains `knulliwebdrop`; `/userdata/roms/tools/KNULLI WebDrop.sh` and `images/knulli-webdrop.png` exist; `GET /api/status` on the console returns 200 with the cookie.
- [ ] **Step 4: End-to-end with curl from the PC** against `http://192.168.174.147:8080`: login; classify `["Probe.nes"]`; upload a 1 KiB probe file named `ZZZ-webdrop-probe.nes` with `system=auto`; verify the file is in `/userdata/roms/nes/`, the response has `"es": true`, and `GET http://127.0.0.1:1234/systems/nes/games` (run on the console) lists it; move it to `fds`; verify it left `nes` (file gone, old gamelist entry removed, new entry present in `fds`); clean up: on the console `curl -X POST .../removegames/fds` with the probe path, then verify the file and its gamelist entry are gone. If the console's `nes` folder or gamelist changed in any other way, restore from a backup taken in Step 3.
- [ ] **Step 5: Browser check:** drive headless Chrome against the console URL with the token and confirm the page lists systems and shows free space (DOM dump).
- [ ] **Step 6: Publish:** merge the branch into `main`, create the public GitHub repository with `gh repo create knulli-webdrop --public --source . --push`, confirm the remote `main` matches the local `main`.

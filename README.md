# KNULLI WebDrop

> **v2 is implemented on this branch.** The screenshots below come from the v2
> app. Design notes live in
> [`docs/superpowers/specs/2026-12-22-knulli-webdrop-v2-design.md`](docs/superpowers/specs/2026-12-22-knulli-webdrop-v2-design.md).

KNULLI WebDrop turns a KNULLI handheld (Anbernic RG40XX-H and other
Batocera-based consoles) into a local drop bay for ROMs: open **Tools → KNULLI
WebDrop** on the console, scan the QR code with a phone or open the address on
a PC, drop ROM files, and the console files each one under
`/userdata/roms/<system>/` and notifies EmulationStation so the new games show
up without a rescan.

Unlike v1, v2 is an **on-demand Tools app**, not a background service. Opening
it starts the HTTP server and the QR screen in one process; while that screen
is open the phone can upload. Closing the screen stops the server, drains or
aborts active uploads and frees all memory — nothing stays running in the
background.

- One Python process, standard library only: no pip packages, no build step,
  no external fonts or JavaScript libraries.
- Mobile-first web UI for iPhone Safari and Android Chrome, with six dark neon
  themes, six UI languages (Spanish, English, French, Italian, German and Brazilian Portuguese), a searchable system picker and clear row states.
- QR screen on the console (640×480) in the same six themes, matching the web
  UI language, with a large PIN plate when the optional PIN is enabled.
- Optional rotating 6-digit PIN, **off by default**; when enabled, a fresh PIN
  is generated in memory on each activation and never written to disk.
- Automatic system classification from the console's own `es_systems.cfg`,
  header/magic inspection, archive inspection (`.zip` and `.7z`) and a manual
  override for every file.
- ROMs already on the console are never overwritten or deleted without asking:
  a name conflict is reported and you choose to replace or skip.

## Screenshots

Screenshots from the v2 app (Spanish; English, French, Italian, German and Brazilian Portuguese are also available).

### Web UI — "La bahía neón"

| Mobile (390×844) | Desktop (1280×900) |
|---|---|
| ![Mobile upload bay with ROM rows](docs/screenshots/web-mobile.png) | ![Desktop upload bay and queue](docs/screenshots/web-desktop.png) |
| *Mobile: compact cartridge-bay drop area, cartridge-label rows, detected system plates and a fixed bottom upload dock.* | *Desktop: sticky bay on the left, queue on the right, same dock actions.* |

| PIN login | Settings |
|---|---|
| ![PIN login screen](docs/screenshots/web-pin-login.png) | ![Settings sheet with theme and language](docs/screenshots/web-settings.png) |
| *Optional PIN pairing screen (only shown when `pin_enabled` is on).* | *Settings: theme cards, language and security/server options.* |

![The six themes side by side](docs/screenshots/web-themes.png)

*The six themes share one semantic token set between the web UI and the QR
screen: Cyberpunk (default, shown above), Matrix, Amber CRT, Synthwave, Game
Boy and KNULLI.*

### Console QR screen (640×480)

| Cyberpunk, PIN off (Spanish) | Amber CRT, PIN on (Spanish) |
|---|---|
| ![Cyberpunk QR screen without PIN](docs/screenshots/qr-cyberpunk.png) | ![Amber CRT QR screen with PIN](docs/screenshots/qr-amber-pin.png) |
| *Default mode: the QR opens the bare URL and the URL is printed below it for typing on a PC.* | *PIN enabled: the QR auto-pairs, the PIN is shown in the plate and the URL below is printed for manual entry on a PC.* |

| KNULLI theme, PIN on (English) | Matrix, PIN off (Spanish) |
|---|---|
| ![KNULLI QR screen in English with PIN](docs/screenshots/qr-knulli-en.png) | ![Matrix QR screen without PIN](docs/screenshots/qr-matrix.png) |
| *QR screen language follows `config.json`; QR chips show language and theme.* | *QR card stays black-on-white for reliable scanning; theme colors stay outside the card.* |

| Cyberpunk, PIN on (French) | Synthwave, PIN on (Brazilian Portuguese) |
|---|---|
| ![French QR screen with PIN](docs/screenshots/qr-french.png) | ![Brazilian Portuguese QR screen with PIN](docs/screenshots/qr-portuguese.png) |
| *The same screen with `language: "fr"`; accents use the extended bitmap font.* | *The same screen with `language: "pt-BR"`; all six languages share the theme system.* |

## Features

- **On-demand lifecycle:** `Tools → KNULLI WebDrop` runs one process containing
  the HTTP server thread and the SDL QR screen. The socket is bound before the
  QR is drawn; if the server fails to bind or dies, no misleading QR stays on
  screen. Closing the screen stops the server and releases memory. A single
  instance lock prevents two copies from running.
- **QR screen:** 640×480 pixel-art screen with brand header, language/theme
  chips, high-contrast black-on-white QR card and footer hints. Six themes and
  six languages (Spanish, English, French, Italian, German and Brazilian
  Portuguese) with accented glyphs. When a PIN is enabled, the QR
  includes it and the PIN is also shown in large grouped digits (`482 913`).
- **Mobile-first web UI:** "La bahía neón" design for iPhone and Android with
  a cartridge-slot drop bay, cartridge-label file rows, native `<progress>`,
  native `<dialog>` bottom sheets/modals, safe-area and virtual-keyboard
  handling, 44–56 px touch targets, WCAG 2.2 AA contrast per theme and no
  hover-only or drag-only paths.
- **Optional rotating PIN:** off by default. When on, each activation generates
  a random 6-digit PIN in memory (`?pin=NNNNNN` in the QR auto-pairs; manual
  entry uses a numeric input). Sessions are opaque cookies kept in memory,
  revoked on logout or when the app closes, with per-IP and global rate limits.
  No PIN, session or token is written to `/userdata`.
- **Theme system:** six themes (`cyberpunk` default, `matrix`, `amber_crt`,
  `synthwave`, `game_boy`, `knulli`) with shared semantic tokens between the
  web CSS and SDL screen. Web theme changes apply instantly; the QR screen picks
  up the new theme on its next activation.
- **Six-language i18n (ES/EN/FR/IT/DE/PT-BR):** only for user-facing surfaces —
  the QR screen, the web UI and server messages shown in the web UI. One
  catalog with structured message codes/params; language can change live in
  the browser without losing queued rows. Web language follows
  query/cookie/`Accept-Language`/config (`pt`/`pt-PT` aliases resolve to
  `pt-BR`); QR language follows `config.json`. CLI, installer, logs, Tools
  description and this README remain English.
- **Classification from `es_systems.cfg`:** never a hard-coded system list;
  extension, header/ISO magic bytes and archive contents in a defined order.
- **Advisory ZIP preview + authoritative upload:** the browser reads only the
  central directory of a local `.zip` (no decompression, bounded slices) to
  show a probable system before uploading; the server always reclassifies the
  real uploaded file when `system=auto`. No two-phase staging. `.7z` is
  inspected on the server with `7zr` when uploaded.
- **Searchable system picker:** one shared dialog listing suggested systems,
  recent choices and all systems, with aliases (e.g. `snes`, `ps1`, `genesis`,
  `gameboy`), extension search, keyboard/ARIA support and no giant per-row
  `<select>`.
- **Conflict and row handling:** explicit row states (classifying, ready,
  choose-system, uploading, saved, review, conflict, error, skipped, moving,
  move-error), replace/skip on `409`, retry, post-upload system moves with
  EmulationStation notifications, linked companion files (`.cue`, `.bin`,
  `.img`, `.m3u`) and remembered choices only for non-archive ambiguous files.
- **EmulationStation integration:** local HTTP API notifications on upload,
  move and refresh; optional localized messagebox on startup failure.
- **No build step:** Python 3.12+ standard library, vanilla HTML/CSS/JS,
  strict CSP without inline scripts or styles, system fonts only.

## How it decides the system

### Where the table comes from

At start-up the app reads `/usr/share/emulationstation/es_systems.cfg` and then
every `es_systems_*.cfg` in `/userdata/system/configs/emulationstation`, in that
order: a later file replaces the tags it mentions for a system and keeps the
rest. A system is kept only when it has a name, at least one extension and a
`<path>` inside the ROMs folder (`/userdata/roms` by default); anything else is
ignored. The console's configuration is only read, never written.

### The rules, in order

For every file the classifier tries, in this order:

| Step | What it looks at | Confidence |
|---|---|---|
| 1 | The extension, when a single system accepts it | `certain` |
| 2 | The header of the file: magic bytes, ISO 9660 volume identifier | `certain` or `probable` |
| 3 | The default system of an extension that several systems accept | `probable` |
| 4 | Nothing matched | `ambiguous`, with the list of candidates |

A file without an extension, or with an extension no system accepts, is
`unknown`. A `.md` file is never taken for a Mega Drive ROM by its name.

The header rules cover the Mega Drive, 32X, Sega CD, Saturn and Dreamcast boot
headers, ISO 9660 discs whose volume identifier starts with `PLAYSTATION` or
`PSP GAME`, and the magic bytes of MSX, Atari 800, Amstrad CPC, ColecoVision,
Atari ST (IPF), C64 tape and cartridge images, ZX Spectrum tapes, Lynx and LHA
files. A rule is dropped at start-up when the console's table does not accept
the extension it names, so the app never proposes a system that cannot run the
file.

### Archives (v2)

`.zip` and `.7z` files are listed, not extracted: `.zip` with the standard
`zipfile` module, `.7z` with the `7zr` (or `7z`) binary of the console (bounded
output and timeout). The decision uses the extensions and names found inside:

- Archive inspection enforces limits: at most 5000 entries, 4096 bytes per
  entry name, 2 MiB of names per archive and an 8 MiB central-directory
  preflight. Encrypted entries, corrupt archives, empty archives and oversized
  archives produce stable `archive.*` error codes (`corrupt`, `too_many`,
  `encrypted`, `too_large`, `empty`, plus `archive.7z.unavailable` when no
  extractor exists) instead of an HTTP 500.
- When the archive holds a `.cue` or an `.m3u`, only that extension counts;
  when a `.cue` comes with a `.bin`, the header of the `.bin` decides.
- The systems that accept every inner extension are the candidates; a single
  candidate means `certain`.
- When the chosen system does not accept the container (`.zip` for `psx`, for
  example) the file is still placed and the answer carries a warning that says
  so.
- **Browser preview:** `web/zip.js` reads the local ZIP central directory with
  bounded `Blob.slice` windows (ZIP64, SFX, CP437/UTF-8 names, comments and
  encryption flags supported) and sends the names or an archive error to
  `POST /api/classify` with `files`. Results are **provisional/advisory**: a
  ZIP upload with `system=auto` is always reclassified by the server on the
  real file. `.7z` is not parsed in the browser; it is inspected on the server
  during upload.
- **Explicit archive upload:** if you pick a system for a corrupt, encrypted or
  empty archive before upload, the file is still uploaded to that system but
  the server adds a warning and asks you to review it. System choices are never
  remembered for `.zip`/`.7z`.

### Default systems for shared extensions

| Extension | Default system |
|---|---|
| `.sfc`, `.smc` | `snes` |
| `.gb` | `gb` |
| `.gbc` | `gbc` |
| `.pce` | `pcengine` |
| `.pbp` | `psx` |
| `.dim` | `x68000` |
| `.st` | `atarist` |
| `.a0` | `c20` |
| `.mx2` | `msx2` |
| `.gdi` | `dreamcast` |
| `.d64`, `.prg` | `c64` |
| `.lha` | `amiga1200` |
| `.n64`, `.z64`, `.v64` | `n64` |

A default is used only when the console's own table lists that system among the
owners of the extension; otherwise the file stays `ambiguous` and the page asks
you to choose. Extensions shared by several systems, such as `.bin`, `.rom`,
`.dsk`, `.iso` and `.img`, are never guessed: the header decides, or you do.

### Limits

- File names are normalised to NFC, must be valid UTF-8 and at most 200 bytes,
  and may not contain `/ \ : * ? " < > |` or control characters, start with a
  dot or end with a dot or a space: the characters exFAT rejects.
- An upload needs a `Content-Length`; a chunked body is refused with `411`.
- One upload is at most 16 GiB, and the console must keep 64 MiB free.
- `POST /api/classify` takes at most 500 items and a 1 MiB JSON body
  (`names` legacy or `files`); other JSON endpoints such as `/api/move` cap
  their bodies at 64 KiB. Per ZIP file: at most 5000 entries, 4096 bytes per
  entry name, 2 MiB of names; at most 20,000 entries across one request.
- A `.zip` with more than 5000 entries is not inspected.
- A file that already exists in the target folder, in any letter case, is a
  conflict (`409`); nothing is overwritten unless you explicitly request
  `overwrite=1`.
- A delivered file is written to a temporary `.part` file and moved into place
  atomically only when complete, so an interrupted or aborted upload leaves no
  partial ROM behind.

## Install

### Requirements

On your PC:

- `bash`, `ssh`, `rsync` and `setsid`.
- A checkout of this repository.

On the console:

- KNULLI (Batocera 42 based, e.g. Anbernic RG40XX-H) with SSH enabled; the
  defaults are user `root` and password `linux`.
- Python 3.12 at `/usr/bin/python3` (KNULLI ships it), `curl`,
  `start-stop-daemon` and `knulli-settings-get` / `knulli-settings-set`.
- libSDL2 for the QR screen (shipped with KNULLI). `7zr` (or `7z`) is optional
  and only needed to inspect `.7z` archives; `.zip` uses the standard library.
- The PC and the console on the same network.

### Running the installer

```sh
./install.sh --host 192.168.1.50
```

The installer prints each step and ends with the base address
`http://<console>:<configured port>/` (default port `8080`). It does **not**
start the server or print a PIN: open Tools → KNULLI WebDrop on the console to
start the server, see the QR code and, if enabled, the PIN. Closing that screen
stops the server.

When something fails it prints a line that starts with `ERROR:` and stops.

### Options

| Option | Meaning |
|---|---|
| `--host HOST` | Address of the console (default `192.168.174.147`) |
| `--user USER` | SSH user (default `root`) |
| `--password PASS` | SSH password (default `$KNULLI_PASSWORD`, else `linux`) |
| `--port PORT` | Write the port into `config.json` (default `8080`); validated 1024–65535 and not `1234` |
| `--no-tools` | Do not add the entry to the Tools menu |
| `--uninstall` | Stop a running app, remove the app, legacy service, Tools entry, icon and game list entry |
| `--dry-run` | Print the plan and exit without connecting to the console |
| `-h`, `--help` | Show the help |

### What it changes on the console

- `/userdata/system/tools/knulli-webdrop/` — the app (`knulli_webdrop/`,
  `tools/`, `assets/`), its persistent state (`config.json`), `staging/` and,
  on v1 installations, the legacy `token` file which is deleted. Reinstalling
  preserves `config.json`, `staging/` and the ROMs; `rsync` excludes
  `config.json`, `token`, `staging/`, `service/`, `__pycache__/` and `*.pyc`.
- `/usr/share/emulationstation/es_systems.cfg` and
  `/userdata/system/configs/emulationstation/es_systems_*.cfg` are only read
  by the app and never modified.
- `/userdata/system/logs/knulli-webdrop.log` — app log, truncated to 256 KiB at
  start and appended afterwards. It never contains the PIN, sessions, cookies
  or URLs carrying `?pin=`.
- `/var/run/knulliwebdrop.lock` and `/var/run/knulliwebdrop.pid` — single
  instance lock and pidfile in tmpfs; removed on clean exit.
- The Tools entry — `KNULLI WebDrop.sh` and `images/knulli-webdrop.png` in the
  first folder that exists among `/userdata/roms/tools`, `/userdata/roms/ports`
  and `/userdata/roms/emulators`, plus its entry in the game list, added
  through the EmulationStation API when it is not listed yet.
- **No boot service and no autostart entry** are installed in v2. The old
  `service/knulliwebdrop` file and its `system.services` entry are removed.

The installer never restarts EmulationStation and never reboots the console.
Reinstalling is safe; it only rewrites its own files and verifies the resulting
installation with `python3 -m knulli_webdrop --check --state-dir <app-dir>`.

### Migrating from v1

The v2 installer upgrades an existing v1 installation in place:

1. Stops the old `knulliwebdrop` service if it is running, verifying the
   process command line before falling back to `SIGTERM`/`SIGKILL`.
2. Captures the old service's `PORT=` value only when no `config.json` exists
   yet, then writes `config.json` with valid defaults (or the `--port` value).
3. Removes `knulliwebdrop` from `system.services` while preserving all other
   entries.
4. Deletes the old `service/knulliwebdrop` script and the old `token` file;
   the app never reads the token as a credential again.
5. Installs the updated app, Tools launcher, icon and game list entry, and
   prints the base URL with instructions to open Tools to start the server.

`--uninstall` stops a live app (verifying pidfile/command line), removes any
legacy service entry, and deletes the app folder (including `config.json` and
staging), launcher, icon and game list entry.

## Usage

### Opening WebDrop

Open **Tools → KNULLI WebDrop** on the console. A single process starts the
HTTP server and opens the full-screen QR screen. Scan the QR code with the
phone camera to open the page, or type the address shown below the QR into a
PC browser. Press any button or key (or close the screen) to return to
EmulationStation.

Closing the screen stops the server immediately: active uploads are drained for
up to 2 seconds, in-flight streams are aborted safely and temporary `.part`
files are removed, so no partial ROM appears. Keep the QR screen open while
uploading; the phone shows a clear offline state if the screen is closed.

Start-up failures (invalid `config.json`, port already in use, another
instance already open, or SDL/display unavailable) show a localized error
screen or fall back to an EmulationStation messagebox and exit with status 1.
In Tools mode, a server is never left running without a way to close it.

### QR screen and optional PIN

- **PIN off (default):** the QR encodes the bare URL
  `http://<lan-ip>:8080/`. Opening it needs no login. The page and all `/api/*`
  endpoints are open to anyone on the same LAN while the app is open.
- **PIN on:** every activation generates a new random 6-digit PIN in memory.
  The QR encodes `http://<lan-ip>:8080/?pin=NNNNNN` so scanning auto-pairs the
  phone; the screen also shows the PIN in large digits (`482 913`) and prints
  the full URL below it for manual entry on a PC. The PIN is never written to
  disk, never logged and never returned by an API. Closing and reopening the
  app invalidates the PIN and every session; clients must enter the new PIN.

The QR screen follows `config.json` for language and theme (defaults:
`language: "es"`, `theme: "cyberpunk"`). Theme and language changes made on the
web apply to the QR screen the next time the app is opened.

### Uploading files

On the phone or PC, tap the drop bay to choose files (or drag and drop on a
desktop). Each file becomes a cartridge-label row with:

- a system plate showing the chosen/decided system (main control for
  overriding),
- state icon plus text and a colored status rail,
- reason/warnings as sentences, and actions such as Replace, Skip, Retry or
  Retry move.

For `.zip` files the browser previews the central directory and shows a
provisional system before upload; the label says it will be confirmed on
upload. The server reclassifies every `system=auto` upload and reports the
final decision, including a notice if it differs from the preview. `.7z` files
are inspected on the server once uploaded.

Tap **Upload N files** in the bottom dock. Files upload sequentially with
progress bars; each completed row reports the final system and warnings. A name
conflict (`409`) asks you to replace (`overwrite=1`) or skip. An unclassified
`system=auto` upload (`422`) asks you to choose a system and re-upload that
file. A partial upload never appears in the ROMs folder.

### Choosing or changing the system

Tap a row's system plate to open the shared system picker:

- Without a query it shows **Automatic** (where allowed), **Suggested** systems
  for that file, **Recent** choices and **All systems** A–Z.
- Search accepts names, IDs, common aliases (e.g. `snes`, `ps1`, `genesis`,
  `gameboy`) and extensions, accent-insensitively, with keyboard navigation
  and ARIA combobox/listbox semantics.

Before upload, choosing a system pins the upload target. After upload, choosing
another system moves the file and notifies EmulationStation (`removegames` for
the old system, `addgames` for the new one). Companion files with linked
extensions (`.cue`, `.bin`, `.img`, `.m3u`) follow the same choice. Choices are
remembered per extension only for ambiguous/unknown non-archive files; archive
choices are never remembered.

### Settings

The settings dialog contains (in order):

- **Language:** browser language (`Español`, `English`, `Français`, `Italiano`,
  `Deutsch`, `Português (Brasil)`) applied live without reloading or losing
  rows, plus the console/QR language written to
  `config.json` for the next activation.
- **Theme:** the six theme cards; applies instantly to the web UI via
  `POST /api/config {theme}` (with revert on failure) and to the QR screen next
  activation.
- **Security:** the "Ask for PIN" switch, with inline confirmation; writes
  `config.json` and takes effect on the next activation. With PIN off it shows
  a persistent warning that the LAN is open.
- **Server (read-only):** shows that the server is active only while KNULLI
  WebDrop is open on the console, displays the configured port with a note
  that it is edited only in the console's `config.json`, and offers **Reload
  game list**.
- **Session:** log out on this device (only when PIN is on).

The web UI has no port editor, no button to stop the server and no
always-on/boot switch. With PIN enabled, settings require a valid session.

### Offline and session expiry

If the console is off, on another network, or the Tools screen was closed, the
page shows an offline view or banner with instructions to open Tools → KNULLI
WebDrop on the console and a Retry button (no automatic retry loop). Rows are
kept, upload/edit controls are disabled, in-flight rows become errors/retryable
and uploads are never resumed automatically. With PIN on, opening the app again
invalidates old sessions: the page receives `401`, asks for the new PIN and
keeps completed rows while stopping queued work.

## Configuration

`<state_dir>/config.json` (default
`/userdata/system/tools/knulli-webdrop/config.json`) is the single source of
truth. It is written atomically (temp file in the same directory, `fsync`,
`os.replace`, chmod `0600` best effort) and preserved across reinstalls.

```json
{"schema": 1, "port": 8080, "pin_enabled": false, "language": "es", "theme": "cyberpunk"}
```

| Key | Type / values | Default | Notes |
|---|---|---|---|
| `schema` | integer `1` | `1` | Unsupported versions raise a configuration error |
| `port` | integer `1024`–`65535` | `8080` | `1234` is forbidden (EmulationStation API). Read-only in the web UI/API; edit this file only. Changes apply on next activation |
| `pin_enabled` | boolean | `false` | Enables the optional rotating 6-digit PIN; applies on next activation (`restart_required: true`) |
| `language` | `"es"`, `"en"`, `"fr"`, `"it"`, `"de"` or `"pt-BR"` | `"es"` | Language of the console QR screen and fallback for the web UI (`pt` and other `pt-*` tags normalize to `pt-BR`). Unknown values fall back with a log warning |
| `theme` | theme id | `"cyberpunk"` | One of `cyberpunk`, `matrix`, `amber_crt`, `synthwave`, `game_boy`, `knulli`. Unknown values fall back to `cyberpunk` with a log warning |

- Unknown keys are ignored on read and preserved on write. No secrets are ever
  stored in the file.
- A missing file means defaults (the file is not created just by reading it).
- Corrupt JSON, a non-object document or an invalid critical field raises a
  visible configuration error (error screen, log, exit 1) and the file is never
  overwritten.
- Precedence: explicit CLI flags > `config.json` > defaults. Environment
  variables are only used for runtime/log paths
  (`KNULLI_WEBDROP_RUNTIME_DIR`, `KNULLI_WEBDROP_LOG`).
- Edits made to the file while the app is running apply on the next activation.
- Helper CLI:

```sh
python3 -m knulli_webdrop.config show
python3 -m knulli_webdrop.config set-port 8081
```

The same schema is exposed by `GET /api/config`; `POST /api/config` accepts only
a subset of `{pin_enabled, language, theme}` and rejects `port`, unknown keys
and invalid types/values with `400` (`invalid_config`, `port_read_only`).

### Themes

| Slug | Web label | QR chip | Character |
|---|---|---|---|
| `cyberpunk` (default) | Cyberpunk | `CYBERPUNK` | navy, cyan, magenta, violet, lime |
| `matrix` | Matrix | `MATRIX` | terminal green on black |
| `amber_crt` | Amber CRT | `AMBER CRT` | monochrome amber |
| `synthwave` | Synthwave | `SYNTHWAVE` | purple, cyan, pink, gold |
| `game_boy` | Game Boy | `GAME BOY` | DMG olive/green |
| `knulli` | KNULLI | `KNULLI` | navy, teal, amber, orange from the app icon |

All six use a shared semantic token set with contrast checked for WCAG AA; the
QR card itself is always pure black modules on pure white with an intact quiet
zone, independent of the theme.

## HTTP API reference

Every response carries `Content-Length`, `Cache-Control: no-store`,
`X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`. Errors on
`/api/*` are JSON with `{"error", "code", "params"}`; `error` and
`reason`/`warnings` are localized to the request locale, while `code` (and
`reason_code`, `reason_params`, `warnings_meta`) are stable structured
identifiers for clients. `429` responses also include `retry_after` in JSON
and a `Retry-After` header. The static page is served with
`Content-Security-Policy: default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`.

### Authentication modes

- **PIN off (default):** `/`, static files, `/healthz`, `/api/auth` and all
  `/api/*` endpoints are public. No auth cookie is set; `?token=`, `?pin=` and
  old `kw_token` cookies are ignored. `POST /api/login` answers
  `400 auth_disabled`; `POST /api/logout` is an idempotent no-op that clears old
  cookies.
- **PIN on:** every route except `/healthz`, `/api/auth`, `/api/login`,
  `/api/logout` and the public page/static assets requires a valid `kw_session`
  cookie; otherwise
  `401 unauthorized`, or `401 session_expired` for an invalid/expired session.
  Sessions are random 256-bit tokens stored only as SHA-256 hashes in memory
  (max 32, 12 h inactivity expiry), multi-device allowed, revoked by logout or
  app close. Cookie: `kw_session=<token>; Path=/; HttpOnly; SameSite=Strict`
  (no `Max-Age`, no `Secure` because the server is HTTP).

### Endpoints

| Method and path | Body | Answer |
|---|---|---|
| `GET /` | — | Localized HTML page (`<html lang>` from negotiation, `Content-Language`, `Vary: Accept-Language, Cookie`) |
| `GET /?pin=<NNNNNN>` | — | PIN on and valid: `302 /` + session cookie. Invalid/limited: `302 /?auth=invalid\|rate\|locked`. PIN off: query ignored |
| `GET /app.css`, `GET /app.js`, `GET /themes.css`, `GET /zip.js`, `GET /i18n.js`, `GET /favicon.ico` | — | Static assets (`204` for favicon if absent) |
| `GET /healthz` | — | Public always: `200 {"ok": true, "app": "knulli-webdrop", "version": "..."}` |
| `GET /api/auth` | — | Public: `{"pin_required", "authenticated", "session_expired"}` |
| `POST /api/login` | form `pin=<NNNNNN>` | PIN on: `200 {"ok": true}` + `Set-Cookie: kw_session=...`; wrong/malformed PIN: `403 code=invalid_pin`; rate-limited: `429 code=rate_limited` + `Retry-After`; locked: `429 code=pin_locked`. PIN off: `400 code=auth_disabled` |
| `POST /api/logout` | — | `200 {"ok": true}`; revokes the session and clears the cookie |
| `GET /api/config` | — | `{"schema", "port", "pin_enabled", "language", "theme"}` |
| `POST /api/config` | JSON subset of `{pin_enabled, language, theme}` | `200 {"ok": true, "config": {...}, "restart_required": bool}`; `400` with `code`/`params` (`invalid_config`, `port_read_only`) for invalid values, `port` or unknown keys; `415` without JSON content type; `500 config_write_failed` on write error without changing live state |
| `GET /api/status` | — | `{"version", "free_bytes", "es_enabled", "pin_enabled", "port"}` |
| `GET /api/systems` | — | `{"systems": [{"id", "name", "extensions"}, ...]}` |
| `POST /api/classify` | JSON exactly one of `names: ["Game.nes", ...]` (legacy) or `files: [...]` | `{"results": [...]}` aligned by index |
| `PUT /api/upload?name=<n>&system=<id\|auto>&overwrite=<0\|1>` | raw file bytes | `201 {"name", "system", "confidence", "reason", "reason_code", "reason_params", "candidates", "warnings", "warnings_meta", "size", "es"}` |
| `POST /api/move` | JSON `{"name", "from", "to"}` (max 64 KiB) | `200 {"name", "system", "es"}` |
| `POST /api/refresh` | JSON `{}` | `200 {"ok": true}`, or `502` when EmulationStation does not answer |

Anything else answers `404` with a JSON error.

### Classification and upload details

`POST /api/classify` items:

- `names` is the legacy name-only form; each result gets the base fields plus
  structured `reason_code`, `reason_params` and `warnings_meta`.
- `files` accepts `{name}`, or for `.zip`: `{name, entries?, total_entries?}`
  or `{name, error: "corrupt"|"encrypted"|"empty"|"too_many"|"too_large",
  total_entries?}`. `entries`/`error` on non-ZIP files is `400`. Client-sent
  `system`/`confidence`/`reason` fields are never trusted. Results add
  `previewed`, `needs_upload` (true for ZIP/7z), `source`
  (`name`/`entries`/`archive-error`) and `error_code`. Validation failures
  return `400` and close the connection; per-item classification results always
  return `200`.
- `.7z` returns an ambiguous name-based result with candidate owners,
  `source: "name"`, `previewed: false`, `needs_upload: true`; the server
  inspects it when uploaded.
- Limits: 500 items, 1 MiB JSON, 5000 entries per file, 4096 bytes per entry
  name, 2 MiB names per file, 20,000 entries per request. The browser chunks
  requests at 100 items / 256 KiB / 10,000 entries without splitting a file's
  entries, falling back to name-only for oversized single items.

Upload answers:

| Status | When |
|---|---|
| `400` | Invalid name/system, bad `overwrite`, or interrupted body |
| `401` / `403` | Missing/invalid session or PIN credential when auth is required |
| `409` | A file with that name already exists in the target folder (`"exists": true`) |
| `411` | No `Content-Length`, or a chunked `Transfer-Encoding` header |
| `413` | Body larger than 16 GiB |
| `415` | JSON endpoint called without `Content-Type: application/json` |
| `422` | `system=auto` and the file could not be classified (`"unknown": true` + candidates); choose a system and re-upload |
| `500` | Unexpected internal error (`server.internal_error`) |
| `503` | Server closing, too many concurrent requests (`server.overloaded`), or upload closing (`server.upload_closing`) |
| `507` | Not enough free space (`"free_bytes"` in the answer) |

`es` in upload/move/refresh answers tells whether EmulationStation accepted the
notification; `false` means the file is in place and will appear after the next
game list refresh. `system=auto` uploads are always reclassified on the server
from the real file, regardless of any browser preview.

### CSRF and content-type rules

State-changing requests (`POST`/`PUT`/`PATCH`/`DELETE`) have no CORS headers. If
an `Origin` header is present it must match `http://<Host>` (IPv6 hosts in
brackets); if `Sec-Fetch-Site` is present it must be `same-origin` or `none`.
If both headers are absent (e.g. `curl` or tests) the request is allowed. JSON
endpoints require `Content-Type: application/json` (`415` otherwise);
`POST /api/login` remains form-urlencoded. Static assets are same-origin only
and registered explicitly in the server's allow-list.

## Security notes

- **Trusted private LAN only.** There is no HTTPS and no authentication when
  the PIN is off (the default). While the app is open, anyone on the same
  network can upload/move files and change the theme, language or PIN setting.
  Never forward port 8080 to the Internet.
- **Optional PIN is a pairing code, not a password.** It is 6 digits generated
  with a CSPRNG per activation, lives only in memory, is compared in constant
  time, and is protected by rate limits: 5 failures per IP per 5 minutes
  (`429 rate_limited`) and 10 failures globally per activation
  (`429 pin_locked`, cleared by reopening the app). Client IPs are taken from
  the socket address, never from `X-Forwarded-For`; IPv6 clients are grouped by
  `/64`. The PIN has no time-based expiry within one activation, so close the
  screen to invalidate it.
- **No secrets on disk.** PIN, sessions and rate-limit state live only in
  memory. `/userdata` is shared over SMB, so the old v1 `token` file is deleted
  or ignored and never used as a credential again. The log never records the
  PIN, sessions, cookies or URLs containing `?pin=`.
- **Sessions** are revocable in memory (max 32, 12 h inactivity), invalidated
  when the app closes, and stored in an `HttpOnly; SameSite=Strict` cookie.
  Closing the app is the reliable way to kick every paired device off.
- **Browser hardening:** strict Content-Security-Policy with no inline scripts
  or styles, no external resources or fonts, no CORS, origin and fetch-metadata
  checks plus JSON content-type checks on mutations, and `no-store` responses.
- **Filesystem scope:** the app writes only under the ROMs folder and its own
  state folder. It never deletes or overwrites an existing ROM without explicit
  confirmation, and EmulationStation's `es_systems.cfg` is read-only to the app.
- **Web limits:** no port editor, no stop-server button and no always-on switch
  in the web UI; stopping the server requires the console screen to be closed.
  If the PIN is enabled from the web, it protects the app starting from the
  next activation (a visible warning explains this).

## Development

### Layout

```
knulli_webdrop/            app package: config, themes, i18n, auth, systems, classify,
                           archives, storage, esapi, server, qr, qrscreen, web/
knulli_webdrop/web/        index.html template, app.css, app.js, themes.css, zip.js
tools/                     Tools launcher and show_url.py (thin launcher for the app)
assets/                    the app icon
install.sh                 installer that runs on the PC
run.sh                     run the app locally on a PC for testing
tests/                     unittest suite (stdlib only)
docs/superpowers/specs/    v1 and v2 design documents
docs/screenshots/          README demo screenshots
```

The code, CLI, installer and this README stay in English; only the QR screen,
web UI and web-visible server messages are localized (`es`/`en`).

### Running the tests

```sh
python3 -m unittest discover -s tests -v
```

The suite needs nothing but the standard library and passes on Python 3.12
(console, with documented Node/Chrome skips) and 3.14 (development, including
Node/Chrome tests with 0 skips).

### Running it locally on a PC

The quickest way to try the app locally is `run.sh`:

```sh
./run.sh
```

It creates isolated folders under `.local/` (ignored by git), generates
`es_systems.local.cfg` from the test fixture and starts the headless server
without EmulationStation on `http://127.0.0.1:8080/`. `Ctrl+C` stops it.
Environment overrides: `HOST`, `PORT`, `PYTHON`, `LOCAL_DIR`. Extra arguments
are passed to the app, for example `./run.sh --check` or `./run.sh --screen`
(on a PC with SDL2).

Equivalent manual command:

```sh
mkdir -p roms state run
sed "s#/userdata/roms#$PWD/roms#" tests/fixtures/es_systems.cfg > es_systems.local.cfg
python3 -m knulli_webdrop --roms "$PWD/roms" --state-dir "$PWD/state" \
    --es-systems "$PWD/es_systems.local.cfg" --runtime-dir "$PWD/run" \
    --log-file "$PWD/knulli-webdrop.log" --no-es --port 8080
```

`--no-es` keeps the app from talking to EmulationStation, and `--roms`,
`--state-dir`, `--es-systems`, `--runtime-dir` and `--log-file` point it at
local folders. The table keeps only systems whose `<path>` is inside the ROMs
folder, which is why the fixture is rewritten above. `--screen` runs the Tools
mode (HTTP server + QR screen), `--check` validates config, system table,
static files and a test bind of the configured port and exits 0/1 with a
one-line error, and `--print-only` / `--png` remain developer helpers without a
server. The headless server prints the URL and, when PIN is enabled, the
current PIN to stdout.

## Troubleshooting

- **The address does not answer / phone shows offline.** In v2 the server only
  runs while **Tools → KNULLI WebDrop** is open on the console. Open the app
  (closing that screen stops the server and releases the port), check the
  console and phone are on the same Wi-Fi, then press Retry on the phone. Check
  `/userdata/system/logs/knulli-webdrop.log` for app errors.
- **Port 8080 is busy.** The app shows an error screen naming the port/errno and
  exits without showing a QR. Stop whatever uses the port or edit `port` in
  `config.json` (range 1024–65535, not 1234). On v1, check that the old
  `knulliwebdrop` service or another process is not already listening on 8080.
- **Config error on startup.** Invalid JSON, a non-object config, an
  unsupported `schema` or an invalid port makes the app show an error and exit
  without overwriting the file. Fix the file (or delete it to restore defaults)
  and reopen Tools. Unknown `language`/`theme` values only log a warning and
  fall back to defaults.
- **The PIN does not work / changed.** With PIN enabled a new PIN is generated
  on every activation; old PINs and sessions stop working when the app closes.
  After 5 wrong attempts from one IP wait 5 minutes; after 10 wrong attempts
  globally the PIN is locked for that activation — close and reopen Tools to get
  a fresh PIN. Scan the QR to auto-pair if manual entry fails.
- **Upload interrupted by closing the screen.** Pressing a button on the QR
  screen stops the server: active uploads are aborted safely and their `.part`
  files are removed, so no partial ROM is left. Reopen Tools and re-upload the
  affected files; the phone keeps its row list and marks in-flight rows as
  retryable.
- **A `.7z` is not recognised.** Looking inside a `.7z` needs the `7zr` (or
  `7z`) binary on the console; without it the file is unknown (or carries
  `archive.7z.unavailable`) and you choose the system by hand. `.zip` files are
  read with the standard library and always work.
- **The game does not appear in EmulationStation.** The upload still succeeded
  when the answer has `"es": false` (EmulationStation API did not answer). Use
  **Reload game list** in Settings or let EmulationStation refresh its game
  list; the installer never restarts EmulationStation.
- **QR screen does not appear / startup error.** In Tools mode, if SDL or the
  display is unavailable the server is closed, the error is logged and a
  localized message is posted to the EmulationStation messagebox, then the app
  exits 1. It never leaves a headless server running. Check
  `/userdata/system/logs/knulli-webdrop.log`.
- **The installer stops with `ERROR:`.** The line says which step failed: fix
  the cause and run it again. Re-running is safe and handles both fresh
  installs and v1 migrations; it preserves `config.json`, staging and ROMs and
  removes the legacy boot service and token.

## Credits

- EmulationStation notifications use its local HTTP API (`/addgames`,
  `/removegames`, `/reloadgames`, `/messagebox`).
- Header offsets and magic bytes were re-derived from public format
  documentation; no tables were copied from GPL or AGPL projects.
- The neon theme palettes come from the `roms-dashboard` project, mapped to
  KNULLI WebDrop's web/SDL tokens with small accessibility lifts; the QR
  encoder is the pure-Python implementation in
  `qr.py`.
- KNULLI and EmulationStation are the work of their own projects. This
  repository is not affiliated with them.

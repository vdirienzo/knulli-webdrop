# KNULLI WebDrop v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn KNULLI WebDrop from a boot-time token service into an on-demand Tools app (HTTP server + SDL QR screen in one process), with optional rotating PIN, cyberpunk neon themes, mobile-first ES/EN web UI, advisory ZIP preview, config file and v1 migration.

**Architecture:** One Python process owns the HTTP server thread and SDL screen; closing the screen shuts the server down and frees memory. New pure modules (`config.py`, `themes.py`, `i18n.py`, `auth.py`, `web/zip.js`) sit behind explicit interfaces; `server.py`, `qrscreen.py`, `__main__.py`, `web/*` and `install.sh` integrate them. Tests are stdlib `unittest`; Node/Chrome tests run on dev only.

**Tech Stack:** Python 3.12+ stdlib only, vanilla HTML/CSS/JS, SDL2 via ctypes, `zipfile`, `7zr` on console, Node/Chrome for dev verification.

**Spec:** `docs/superpowers/specs/2026-12-22-knulli-webdrop-v2-design.md` (authoritative; detailed design inputs in `/tmp/opencode/kw/design-inputs/` for exact theme tables, copy deck and ZIP parser rules).

## Global Constraints

- Python 3.12+ standard library only; no third-party runtime libraries; no build step; vanilla HTML/CSS/JS; system fonts only.
- CSP stays `default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`; no inline scripts/styles/`style=`/`on*`; no external resources/`data:`.
- User-facing i18n scope: QR screen + web UI + server messages shown in web, ES/EN only. CLI/argparse, installer, service, Tools `<desc>`, developer logs, README stay English. Code/identifiers/comments English.
- Default config: `{"schema":1,"port":8080,"pin_enabled":false,"language":"es","theme":"cyberpunk"}`. Port only in config file/CLI, no UI/API write; range 1024–65535, never 1234.
- No auth by default; PIN enabled ⇒ fresh CSPRNG 6-digit PIN per activation in memory only; no token/PIN/session files; old `token`/`?token=`/`kw_token` never authenticate.
- Closing the Tools app stops the server and all resources; bind before QR; no boot service; no orphan processes; QR screen stays open during uploads.
- ZIP preview is advisory; uploads with `system=auto` always reclassify the real file; no two-phase staging; `.zip`/`.7z` never remembered; purge legacy keys.
- QR card/modules always pure white/black, quiet zone 4 modules, ECC M→L, versions 1–10; theme only outside card.
- Tests: `python3 -m unittest discover -s tests`; dev Python 3.14 + Node + Chrome with 0 skips; console Python 3.12.8 with only documented Node/Chrome skips. TDD: failing test before production code.

## Review Focus

1. Closing the app during an active upload: no partial ROM, no leftover `.part`, server port released, process gone.
2. PIN disabled default: no login flash, no cookie/token required, old `?token=`/`kw_token` ignored; PIN enabled: rotating PIN, rate limits, session revocation.
3. Archive preview vs upload mismatch: `.zip` with `.nes`/`.sms` shows provisional system but upload stays `auto`; header-dependent ZIP and `.7z` resolve/fallback correctly; `kw_choice_zip` cannot misroute.
4. QR screen: pure black/white card and quiet zone intact across all themes/PIN modes/languages; accented glyphs render; no-network state and DHCP IP change repaint; port busy shows error and no QR.
5. Config/i18n/static contract: `/api/config` rejects port; `kw_lang` vs `config.language` separation; all user-visible strings both locales; new static routes CSP/public allow-list; no inline code.

---

### Task 1: Config module

**Files:**
- Create: `knulli_webdrop/config.py`, `tests/test_config.py`
- Modify: `knulli_webdrop/__init__.py` only if needed (no version bump required)

**Interfaces:**
- Produces: `DEFAULT_CONFIG` values, `Config` frozen dataclass (`schema:int=1, port:int=8080, pin_enabled:bool=False, language:str="es", theme:str="cyberpunk"`), `ConfigError`, `validate_config(data, *, strict=False) -> Config`, `load_config(state_dir: Path) -> Config`, `save_config(state_dir: Path, config: Config) -> None`, `update_config(state_dir: Path, changes: dict) -> Config`, `resolve_port(cli_port: int|None, config: Config) -> int`, `config_cli(argv: list[str]|None=None) -> int`.
- `load_config`: missing file → defaults; malformed JSON/non-object/invalid schema/port/pin_enabled → `ConfigError` (no overwrite); unknown `language`/`theme` → default + `logging.warning`; unknown keys ignored on read and preserved on write.
- `update_config` rejects unknown keys and invalid values (including `port` for API path unless `allow_port` helper used by CLI); `save_config` atomic temp in same dir + fsync + `os.replace`, best-effort chmod 0600, preserves unknown keys.
- `python3 -m knulli_webdrop.config show` prints JSON or exits 1; `set-port N` validates and writes atomically (creates config if missing).
- `resolve_port`: explicit CLI (including 0 for tests) wins, else config.port.

**Steps:**
- [ ] Write failing tests: defaults/missing file; strict validation (bool not int for port, 0/1023/65536/1234 rejected, schema !=1, bad types); malformed/non-object JSON raises; unknown language/theme fallback; unknown keys preserved; atomic write; update rejects unknown/invalid; `show`/`set-port` CLI; `resolve_port` precedence.
- [ ] Run `python3 -m unittest tests.test_config -v` (fails: module missing).
- [ ] Implement `config.py`; run tests and full suite.
- [ ] Commit: `git add knulli_webdrop/config.py tests/test_config.py && git commit -m "add persistent config module"`.

### Task 2: Themes registry and CSS tokens

**Files:**
- Create: `knulli_webdrop/themes.py`, `knulli_webdrop/web/themes.css`, `tests/test_themes.py`
- Reference: `/tmp/opencode/kw/design-inputs/themes-visual.md` §3 (exact 28-token × 6-theme table and SDL palettes)

**Interfaces:**
- `Theme` dataclass (`id`, `label`, `web: dict[str,str]`, `sdl: dict[str, tuple[int,int,int]]`); `THEMES: dict[str, Theme]`; `THEME_NAMES` in order `cyberpunk, matrix, amber_crt, synthwave, game_boy, knulli`; `THEME_LABELS`; `DEFAULT_THEME = "cyberpunk"`; `get_theme(theme_id: str|None) -> Theme` (unknown/None → default).
- Web tokens exact names `--bg`, `--bg-grid`, `--bg-scan`, `--surface`, `--surface-raised`, `--surface-deep`, `--backdrop`, `--line`, `--line-strong`, `--text`, `--text-muted`, `--text-faint`, `--on-accent`, `--accent`, `--accent-2`, `--accent-3`, `--accent-4`, `--accent-strong`, `--focus-ring`, `--selection`, `--ok`, `--warn`, `--danger`, `--info`, `--ok-surface`, `--warn-surface`, `--danger-surface`, `--info-surface`; SDL keys `SD_BG, SD_GRID, SD_SCAN, SD_PANEL, SD_DEEP, SD_LINE, SD_LINE_HI, SD_TEXT, SD_MUTED, SD_ACCENT, SD_ACCENT2, SD_PIN, SD_OK, SD_WARN, SD_DANGER`.
- `web/themes.css`: `:root, [data-theme="cyberpunk"] { ... }` then `[data-theme="<id>"] { ... }` blocks with exact tokens; no component rules/raw hex outside blocks; non-color root tokens allowed in `themes.css` or `app.css` (keep color tokens here).
- Test parity between `themes.py` web dict and parsed CSS; SDL hex match; contrast checks for key pairs; unknown fallback; QR constants not in theme.

**Steps:**
- [ ] Write failing `tests/test_themes.py` (parity, exact default, order, contrast, get_theme fallback).
- [ ] Run focused test (fails).
- [ ] Implement `themes.py` and `themes.css` from the exact table in `themes-visual.md` §3.2–3.3.
- [ ] Run tests + full suite; commit `git add knulli_webdrop/themes.py knulli_webdrop/web/themes.css tests/test_themes.py && git commit -m "add shared neon theme registry"`.

### Task 3: i18n catalogs and negotiation

**Files:**
- Create: `knulli_webdrop/i18n.py`, `tests/test_i18n.py`
- Reference: `/tmp/opencode/kw/design-inputs/auth-i18n.md` §B (catalog design, string inventory), `/tmp/opencode/kw/design-inputs/web-ux.md` §8 (copy deck), current Spanish strings in `classify.py`, `archives.py`, `storage.py`, `server.py`, `qrscreen.py`, `web/*`.

**Interfaces:**
- `SUPPORTED=("es","en")`, `DEFAULT_LOCALE="es"`, `NATIVE_NAMES`, `CATALOGS` (immutable dicts, flat semantic keys, `str` or `{"one","other"}` plural), `normalize_locale(tag)`, `parse_accept_language(header) -> list[tuple[str,float]]`, `resolve_locale(query=None, cookie=None, accept_language=None, config_locale=None) -> str`, `plural_category(locale,count)`, `format_list(locale, items)`, `translate(locale, key, **params) -> str` (fallback default locale; missing key returns key), `render_template(template: str, locale: str, *, theme: str|None=None) -> str` (replaces `{{locale}}`, `{{theme}}` when given and `{{key}}` with `translate`; missing key leaves placeholder; tests require catalog keys exist), `render_index(locale, theme="cyberpunk")` reads `web/index.html` via `render_template`, `catalog_for_js() -> bytes` (`window.KW_I18N = <json>;`), `resolve_request_locale(headers, query, config_locale)` helper if useful.
- Precedence: query `lang` > cookie `kw_lang` > `Accept-Language` q-values/prefixes (`es-AR`→`es`, `en-GB`→`en`, `q=0` excludes) > config `language` > `es`. QR uses config only.
- Catalog must include both locales for all keys used by later tasks. Required key groups:
  - QR: `qr.footer.scan`, `qr.footer.scan_or_pin`, `qr.footer.back`, `qr.pin.label`, `qr.fallback.open`, `qr.error.qr_failed`, `qr.error.port_invalid`, `qr.error.png_write_failed`, `qr.error.missing_pin`, `qr.state.no_network`, `qr.state.no_network_body`, `qr.state.port_busy`, `qr.state.config_error`, `qr.state.server_error`, `qr.state.already_open`, `qr.state.press_back`.
  - Classifier codes: `classify.no_extension`, `classify.unknown_extension` `{ext}`, `classify.single_owner` `{system,ext}`, `classify.md_not_rom`, `classify.default_shared` `{ext,system}`, `classify.ambiguous_shared` `{ext,count}`, `classify.signature_header` `{system}`, `classify.no_inner_roms`, `classify.inner_mismatch` `{joined}`, `classify.inner_single` `{joined,system}`, `classify.inner_header` `{ext,system}`, `classify.inner_default` `{ext,system}`, `classify.inner_ambiguous` `{joined,count}`, `classify.manual_system` `{system}`, `classify.warning.container_extract` `{system,ext}`, `classify.warning.container_maybe` `{system,ext}`.
  - Archive codes: `archive.zip.corrupt`, `archive.zip.encrypted`, `archive.zip.empty`, `archive.zip.too_many`, `archive.zip.too_large`, `archive.7z.corrupt_or_encrypted`, `archive.7z.encrypted`, `archive.7z.empty`, `archive.7z.too_many`, `archive.7z.too_large`, `archive.7z.unavailable`, `archive.not_archive`.
  - Storage codes: `storage.empty_name`, `storage.invalid_utf8`, `storage.name_too_long`, `storage.invalid_chars`, `storage.dir_unreadable`, `storage.exists_file`, `storage.exists_dir`, `storage.cross_device`, `storage.save_failed`, `storage.not_in_source`, `storage.exists_dest`, `storage.move_failed`.
  - Server codes: `server.too_many_connections`, `server.internal_error`, `server.not_found`, `server.invalid_request`, `server.unauthorized`, `server.invalid_pin`, `server.auth_disabled`, `server.rate_limited` `{count}`, `server.pin_locked`, `server.session_expired`, `server.cross_origin`, `server.unsupported_media_type`, `server.invalid_config`, `server.port_read_only`, `server.config_write_failed`, `server.unknown_system`, `server.invalid_overwrite`, `server.transfer_encoding`, `server.missing_length`, `server.invalid_length`, `server.too_large`, `server.no_space`, `server.upload_interrupted`, `server.upload_closing`, `server.file_already_there`, `server.es_unreachable`, `server.overloaded` (alias text same as too_many_connections), `server.already_open`.
  - Web UI keys: all labels/copy from `web-ux.md` §2–§8: `ui.brand`, header/settings/free space/refresh/clear/upload, bay/drop texts, tray/title/empty, row states/substates/preview/remembered/archive-error/notes, actions, picker title/context/search/automatic/suggested/recent/all/empty/current/linked note/counts, PIN login labels/hints/errors/cooldowns/session-expired/logout, settings sections/language/theme/PIN toggle warnings/confirm/cancel/server info/reload/session, offline boot/banner/retry/copy, notices, upload errors/conflicts/retry, theme labels (proper nouns same in both), language names native.
- Spanish neutral (`tú`), no voseo; English neutral sentence case. Use `Intl` in JS; Python helper for lists/plurals in server messages.

**Steps:**
- [ ] Write failing tests: catalog parity (same keys, same placeholders, plural forms), translation ES/EN samples, missing key fallback, locale negotiation precedence/q-values/prefixes/q=0/wildcards/invalid, `format_list`/plurals, `render_template` escaping? (template values trusted; check `{{locale}}`/keys), `catalog_for_js` valid JS/JSON both locales, required code keys present in both.
- [ ] Run focused test (fails).
- [ ] Implement catalogs and functions; run tests + full suite.
- [ ] Commit `git add knulli_webdrop/i18n.py tests/test_i18n.py && git commit -m "add Spanish and English catalog and locale negotiation"`.

### Task 4: Archive/classifier robustness, structured codes, preview

**Files:**
- Modify: `knulli_webdrop/archives.py`, `knulli_webdrop/classify.py`, `knulli_webdrop/storage.py`
- Modify: `tests/test_archives.py`, `tests/test_classify.py`, `tests/test_classify_file.py`, `tests/test_storage.py`
- Reference: `/tmp/opencode/kw/design-inputs/zip-preview.md` §2, §5; spec §4.

**Interfaces:**
- `archives.py`: constants `MAX_ARCHIVE_ENTRIES=5000` (`MAX_ZIP_ENTRIES` alias), `MAX_ENTRY_NAME_BYTES=4096`, `MAX_TOTAL_NAME_BYTES=2*1024*1024`, `ZIP_ENCRYPTED_FLAGS=0x1|0x40|0x2000`, `ZIP_READ_ERRORS`; `ArchiveError(message, code="archive.error")`; `base_names(entries)` public (NUL truncation, backslash, dirs, `__MACOSX/`, `._*`, metadata, case-sensitive dedupe/order); `_zip_names` catches `ZIP_READ_ERRORS` → `archive.zip.corrupt`, precedence corrupt > too_many > encrypted > too_large > empty, caps; optional central-directory preflight ≤8 MiB; `_seven_zip_names` caps/encryption/`Popen` bounded 4 MiB/30 s kill-reap; `parse_7z_list` kept.
- `classify.py`: `Decision` gains kw-only `reason_code`, `reason_params`, `warnings_meta` (`tuple[(code, params), ...]`), `error_code`; `to_json()` includes existing six keys plus `reason_code`, `reason_params`, `warnings_meta`, `error_code`; `classify_inner_names(name, entries)` for `.zip` only (normalizes via `base_names`, `_from_inner` with `_no_header`, container warning, archive errors); `classify_file` ArchiveError → `candidates=()`, `error_code=code`, broad ZIP catch; `_from_inner` caps joined extensions to 8 + `…`; helper container warnings; explicit archive upload verification helper `verify_archive(path, name, system)` or reuse `inner_names` in server.
- `storage.py`: `StorageError(status, message, *, code="storage.error", params=None, **extra)`; all raises get codes from Task 3 storage list; `safe_name`, `place`, `move` behavior otherwise unchanged; keep `message` Spanish fallback.
- Keep Spanish fallback strings in `reason`/`warnings`/`message` (existing tests/behavior), but codes/params exact.

**Steps:**
- [ ] Add failing tests: invalid UTF-8 ZIP name and unsupported extract version → `archive.zip.corrupt` not 500; encrypted flags; caps/empty/too_many/too_large precedence; 7z caps/encrypted/bounded output mocked; `base_names` NUL/filters; `classify_inner_names` `.nes`/`.sms` certain, `.sfc` probable, header-dependent ambiguous, mixed unknown, empty/error; `classify_file` archive error empty candidates + error_code; `to_json` structured fields; explicit container warning parity; storage codes.
- [ ] Run focused tests (fail).
- [ ] Implement; run focused + full suite.
- [ ] Commit `git add knulli_webdrop/archives.py knulli_webdrop/classify.py knulli_webdrop/storage.py tests/test_archives.py tests/test_classify.py tests/test_classify_file.py tests/test_storage.py && git commit -m "harden archives and add advisory inner-name preview"`.

### Task 5: Browser ZIP parser `web/zip.js`

**Files:**
- Create: `knulli_webdrop/web/zip.js`, `tests/test_zipjs.py`
- Reference: `/tmp/opencode/kw/design-inputs/zip-preview.md` §4, §6.3.

**Interfaces:**
- UMD module: Node `module.exports`, browser `globalThis.KWZip`; no DOM/fetch/timers/eval.
- `KWZip.inspect(file, options?) -> Promise<Result>` never rejects: `{ok:true, entries:string[], totalEntries:number}` or `{ok:false, code:"corrupt"|"encrypted"|"empty"|"too_many"|"too_large"|"unsupported", detail?}`. Exports `KWZip.baseNames(rawNames)`, `KWZip.crc32(bytes)`, `KWZip.ERROR_CODES`.
- Bounded `Blob.slice`: tail 65,633 B; EOCD rfind parity; ZIP64 locator/EOCD/extra; SFX `startDir=location-cdSize`; CD chunks 64 KiB max 8 MiB; no local headers/decompression; CP437 table + UTF-8 strict + 0x7075 CRC override; NUL truncation; TLV validation; extract_version>63 corrupt; flags `0x1|0x40|0x2000`; base_names filters/dedupe/order; raw count cap 5000; name/total bytes caps; precedence corrupt > too_many > encrypted > too_large > empty; `unsupported` fallback for multi-disk non-ZIP64/CD>8MiB/ZIP64 unsafe/exceptions; concurrency-safe pure function.

**Steps:**
- [ ] Write failing `tests/test_zipjs.py`: Node driver (skip if no node) loads `web/zip.js`; fixtures generated in Python/temp or inline bytes: plain zip `.nes`/`.sms`/`.sfc`, dirs/metadata, duplicates, ZIP64 forced small archive, CP437 name, UTF-8 invalid flagged, 0x7075 override, comment/trailing, SFX prefix, encrypted flags, empty, 5000/5001, long names, corrupt offsets, fake file slice bounds (max slice ≤ 64 KiB except tail 65,633, total read ≪ 100 MiB), parity with Python `archives.inner_names` on generated corpus, unsupported fallback.
- [ ] Run focused test (fails: file missing).
- [ ] Implement `zip.js`; run tests + full suite.
- [ ] Commit `git add knulli_webdrop/web/zip.js tests/test_zipjs.py && git commit -m "add bounded browser ZIP directory parser"`.

### Task 6: Optional PIN auth manager

**Files:**
- Create: `knulli_webdrop/auth.py`, `tests/test_auth.py`
- Reference: spec §3, `/tmp/opencode/kw/design-inputs/auth-i18n.md` §A.

**Interfaces:**
- `AuthManager(enabled: bool, pin: str|None=None, *, clock=time.monotonic, rng=secrets.randbelow, max_sessions=32, session_idle=12*3600, ip_limit=5, ip_window=300, global_limit=10, bad_session_limit=20)`.
- If `enabled` and `pin is None`: generate `f"{rng(1_000_000):06d}"`; if `pin` given validate 6 ASCII digits. `pin`/`enabled` properties; `pin_display()` returns grouped `NNN NNN` or None.
- `attempt_pin(value: str, client_ip: str) -> tuple[bool, str|None, int|None]`: `(True,None,None)` on success (clears that IP failures), else `(False, "invalid_pin"|"rate_limited"|"pin_locked", retry_after)`. Covers malformed/wrong values; per-IP sliding window (IPv4/IPv4-mapped/IPv6 /64, never X-Forwarded-For), global failures per activation, bounded dicts/locks; clock injected.
- `new_session() -> str` (256-bit token_urlsafe(32)); `validate_session(token: str|None) -> bool` (hash lookup, idle expiry, updates last_seen); `revoke_session(token: str|None)`; `session_count`; `note_bad_session(client_ip) -> bool` (separate bucket, false when limited); all thread-safe; no files; session-only.

**Steps:**
- [ ] Write failing tests: PIN generation/leading zeros/validation; default off; wrong/malformed; per-IP limit/retry_after/refill with fake clock; global lock; IPv6 /64 and IPv4-mapped; success clears IP only; bounded eviction; session create/validate/expire/revoke/cap; raw token not stored (inspect internals or behavior); bad session bucket; thread-safety smoke.
- [ ] Run focused test (fails).
- [ ] Implement; run tests + full suite.
- [ ] Commit `git add knulli_webdrop/auth.py tests/test_auth.py && git commit -m "add optional rotating PIN auth manager"`.

### Task 7: QR screen refactor

**Files:**
- Modify: `knulli_webdrop/qrscreen.py`, `tests/test_qrscreen.py`
- Reference: `/tmp/opencode/kw/design-inputs/themes-visual.md` §4, `auth-i18n.md` §B.7, spec §5.3/§6.

**Interfaces:**
- `build_url(host, port, pin=None) -> str` (plain URL when pin None; `?pin=` when pin); `lan_ip() -> str | None` (None when no usable non-loopback address); `missing_glyphs(text) -> list[str]`.
- `render_canvas(matrix, *, theme_id="cyberpunk", language="es", pin=None, width=640, height=480) -> bytearray` (themes-visual layout: header mark/wordmark/chips, QR band y 46..416/372, footer rule y 424 lines 434/456, PIN plate y 380, fixed white/black card/quiet zone, composed glyphs 10 rows/pitch 11).
- `render_message_canvas(title: str, body: str, *, theme_id="cyberpunk", language="es", width=640, height=480) -> bytearray` (state/error screen with already-localized wrapped strings, footer back).
- `Screen(theme_id="cyberpunk", language="es")` with `open() -> bool`, `present(canvas: bytearray) -> bool`, `poll_exit() -> bool`, `close() -> None`; uses SDL2 ctypes, fake-SDL friendly; opens controllers/joysticks; cleanup every path; `post_message(es_api, text) -> bool` kept.
- Remove token reading/CLI `main` (moved to `__main__.py`); no token file access.

**Steps:**
- [ ] Write failing tests: build_url plain/pin/IPv6; lan_ip returns address/None with mocked sockets; missing glyphs; font accented glyphs; layout geometry/contrast for 640×480/320×240 × themes × languages × pin on/off × versions 1–10 (card `(N+8)*module`, module ≥5 at 640, no overlap, card pure white/black, quiet zone, PIN plate theme pixels only); message canvas; fake SDL Screen open/present/poll_exit/close/cleanup/errors; post_message mocked.
- [ ] Run focused test (fails).
- [ ] Implement; run tests + full suite.
- [ ] Commit `git add knulli_webdrop/qrscreen.py tests/test_qrscreen.py && git commit -m "refactor QR screen with themes, PIN and accented glyphs"`.

### Task 8: Server API, auth, i18n, config and CSRF

**Files:**
- Modify: `knulli_webdrop/server.py`, `tests/test_server.py`
- Reference: spec §2.2, §3, §4.3, §5.2; `/tmp/opencode/kw/design-inputs/auth-i18n.md` §A.5–A.7, §B.4–B.5.

**Interfaces:**
- `Settings` keeps existing fields; `build_server(settings, *, table, classifier, storage, es, config=None, auth=None) -> WebDropServer`; `WebDropServer` stores `config` (Config), `auth` (AuthManager), `closing: threading.Event`, `wait_idle(timeout: float) -> bool`, `active_count`; `self.token` removed.
- Routes:
  - `GET /` (public; PIN off ignores `?pin`/`?token`; PIN on `?pin=` valid → 302 `/` + `kw_session`, invalid/rate/locked → 302 `/?auth=invalid|rate|locked`; renders localized `i18n.render_index(locale)`; `?lang=` sets `kw_lang`; `?auth=` marker passed to page via JS reading URL/query? server can leave query for JS; `render_index` locale).
  - Static public `GET /app.css`, `/app.js`, `/zip.js`, `/themes.css`, `/i18n.js` (dynamic `catalog_for_js()`), `/favicon.ico` 204.
  - `GET /healthz` public minimal `{ok, app, version}`.
  - `GET /api/auth` public `{pin_required, authenticated, session_expired}`.
  - `POST /api/login` form `pin=NNNNNN` (PIN off → 400 `auth_disabled`; PIN on: 200 + `kw_session` cookie or 403 `invalid_pin`, 429 `rate_limited`/`pin_locked` + `Retry-After`).
  - `POST /api/logout` public idempotent, revoke presented session, clear `kw_session`/`kw_token` cookies.
  - All other `/api/*` public when PIN off; PIN on require valid session: missing → 401 `unauthorized`; invalid/expired cookie → 401 `session_expired` (clear cookie maybe).
  - `GET /api/status`: `{version, free_bytes, es_enabled, pin_enabled, port}`.
  - `GET /api/config`: `{schema, port, pin_enabled, language, theme}`; `POST /api/config`: whitelist `pin_enabled/language/theme`; reject port/unknown/types/values 400 with codes; atomic save via config module; return `{ok, config, restart_required}`; `restart_required` true when pin_enabled changed; current auth unchanged.
  - `POST /api/classify`: accept exactly one of legacy `names` or new `files` (items `{name, entries?, error?, total_entries?}`); limits 500 items/1 MiB body/5000 entries/4096 bytes/name/2 MiB names/20k total; validation 400; use `classify_name`/`classify_inner_names`/archive error decision; localize reason/warnings to request locale; response items include base + `reason_code`, `reason_params`, `warnings_meta`, and for files `previewed`, `needs_upload`, `source`, `error_code`.
  - `PUT /api/upload`: keep behavior; archive rows with `system=auto` reclassify real file; explicit archive verification warnings; response 201/422/409/errors localized + structured fields/codes; `error_code` on 422 archive errors.
  - `POST /api/move`, `POST /api/refresh`: localized errors/structured; move 409 unchanged (no overwrite); refresh 502 `es_unreachable`.
- CSRF/Origin on mutations; JSON content-type for JSON endpoints (415); no CORS; `_ApiError(status, code, params=None, *, close=False, extra=None, headers=None)`; locale resolved per request (`kw_lang`/Accept-Language/query/config), `Content-Language` + `Vary`; `_answer_overloaded` raw 503 includes `code:"server.overloaded"` and Spanish fallback; `handle_expect_100` same auth/locale; `closing` checks upload streaming and returns 503/abort; active condition for drain.
- Update tests comprehensively (PIN off/on, cookies, rate limits with fake clock, config API, classify files/limits, structured i18n ES/EN, CSRF, static routes, healthz, overload, lifecycle drain hooks).

**Steps:**
- [ ] Write failing tests for all routes/auth/i18n/CSRF/config/classify/upload; run (fails).
- [ ] Implement; run focused + full suite.
- [ ] Commit `git add knulli_webdrop/server.py tests/test_server.py && git commit -m "add v2 server API with optional PIN, config, i18n and preview"`.

### Task 9: Web UI rewrite

**Files:**
- Modify: `knulli_webdrop/web/index.html`, `knulli_webdrop/web/app.css`, `knulli_webdrop/web/app.js`
- Modify: `tests/test_web.py`
- Reference: `/tmp/opencode/kw/design-inputs/web-ux.md` (layout, picker, states, login, settings, offline, copy deck), `themes-visual.md` §5 (visual system), `zip-preview.md` §5 (row model), `i18n.py` keys (read actual file), `themes.css`.

**Interfaces:**
- `index.html`: localized template with `{{locale}}`, `{{theme}}` and `{{key}}` placeholders plus `data-i18n` attributes; loads `/themes.css`, `/app.css`, `/i18n.js`, `/zip.js`, `/app.js` (all external, no inline); `<html lang="{{locale}}" data-theme="{{theme}}">`; semantic views: auth/login (hidden unless PIN on), app, offline; shared `<dialog id="system-picker">`, settings dialog, theme chooser; drop bay, tray, upload dock; no `<select>`.
- `app.js`: vanilla IIFE; boot `/api/auth` → login if needed, else `/api/status`/`/api/systems`/`/api/config`; language negotiation/cookie + live switch re-rendering descriptors; theme switch via `POST /api/config`; optional PIN login (numeric input, sanitization, auto-submit guard, 403/429/network/session expired); file add + `KWZip.inspect` queue (2 workers) + classify chunks (`files`, 100 items/256 KiB/10k entries, fallback `{name}`), row `decision` vs `choice`, states `clasificando/listo/elige-sistema/subiendo/guardado/revisar/conflicto/error/omitido/moviendo/error-mover`, picker search/aliases/ranking/sections/ARIA/keyboard/history/scroll lock/recents, upload XHR queue/dock progress, 422/409/retry/overwrite, move/move-409 (`error-mover` only choose another), linked rows, purge `kw_choice_zip/7z`, clear/logout busy guards, settings (language browser + console/QR, theme, PIN toggle confirm next activation, read-only server info/reload, logout), offline boot/banner/retry, no polling.
- `app.css`: "La bahía neón" mobile-first + desktop, uses semantic tokens from `themes.css` only; all component states/animations/reduced-motion/focus/touch/safe-area/dvh; no inline styles.
- `tests/test_web.py`: no-inline/CSP extended, catalog/HTML locale render, JS syntax, headless Chrome dev tests (PIN off boot no login, PIN on login, picker search/keyboard/ARIA/focus, ZIP preview row state, theme switch, language live switch, offline, mobile viewport 390×844, no console/CSP errors, no `<select>`/bounded DOM, 185 systems performance), update mock handler for new static/API routes.

**Steps:**
- [ ] Write failing tests (mock handler extended; DOM/Chrome assertions); run (fails).
- [ ] Implement HTML/CSS/JS; run `tests.test_web` + full suite; check headless Chrome screenshot manually via dev server if useful.
- [ ] Commit `git add knulli_webdrop/web/index.html knulli_webdrop/web/app.css knulli_webdrop/web/app.js tests/test_web.py && git commit -m "redesign web UI with neon themes, picker, PIN login and offline states"`.

### Task 10: Installer, launcher and service removal

**Files:**
- Modify: `install.sh`, `tools/KNULLI WebDrop.sh`, `tools/show_url.py`, `tests/test_ops.py`
- Delete: `service/knulliwebdrop`
- Reference: spec §1.5, §2.1; `/tmp/opencode/kw/design-inputs/lifecycle-config.md` §1.8, §2.

**Interfaces:**
- `tools/show_url.py`: inserts app root, calls `knulli_webdrop.__main__.main(["--screen"])`.
- `tools/KNULLI WebDrop.sh`: `exec /usr/bin/python3 /userdata/system/tools/knulli-webdrop/tools/show_url.py` (no service start).
- `install.sh`: remove service install/enable/restart/poll/token read/URL token; preflight no service PORT check; migration stops legacy service, removes `knulliwebdrop` from `system.services`, deletes legacy service/token; rsync excludes `service/`, `config.json`, `token`, `staging`; `--port` writes config via `python3 -m knulli_webdrop.config set-port N`, preserves existing config otherwise, migrates old `PORT` when creating; runs `--check` over ssh; Tools `<desc>` updated; prints base URL/instructions (no token/PIN); uninstall stops live app via verified pidfile/cmdline SIGTERM/wait, cleans legacy service/system.services/app/tools; README layout mentions removed service.
- `tests/test_ops.py`: shell syntax, show_url stdlib+package, launcher no service, no service file, installer fresh/migration/config port/reinstall preservation/`--check`/rsync exclusions/printed output/uninstall, README checks.

**Steps:**
- [ ] Update/add failing tests for new installer/launcher behavior; run (fails).
- [ ] Implement install.sh/tools; delete service file; run tests + full suite.
- [ ] Commit `git add install.sh tools tests/test_ops.py && git rm service/knulliwebdrop && git commit -m "make the app on-demand and migrate the installer from v1"`.

### Task 11: App orchestrator and lifecycle

**Files:**
- Modify: `knulli_webdrop/__main__.py`
- Create: `tests/test_lifecycle.py`, `tests/test_main.py`
- Reference: spec §1, `/tmp/opencode/kw/design-inputs/lifecycle-config.md` §1.

**Interfaces:**
- `parse_args(argv=None)` with `--screen` (Tools), default headless, `--check`, `--print-only`, `--png PATH`, `--seconds N`, `--runtime-dir`, `--log-file`, existing `--host/--port/--roms/--es-systems/--user-es-dir/--state-dir/--es-api/--no-es`; configurable args default `None` where needed.
- `main(argv=None) -> int`: config load; legacy `token` delete/ignore; single-instance flock/pid in runtime dir; cleanup staging under lock; table; AuthManager; `build_server` bind before screen; screen mode loop with `Screen`, periodic `lan_ip` (every ~2s) repaint/no-network/port-busy/config-error/already-open/state screens, server liveness check, `--seconds`, signals, graceful shutdown `closing` + `server.shutdown/server_close` + `wait_idle(2.0)` + cleanup staging/pid/lock/log; SDL failure closes server + localized ES messagebox + exit 1; headless prints URL (+PIN if enabled) to stdout and runs until SIGINT/SIGTERM; `--check` validates config/table/static/bind prints URL exit 0/1; `--print-only`/`--png` dev helpers (localized fallback lines, PIN if enabled, no server). Log bounded 256 KiB, no secrets.
- `tests/test_lifecycle.py`: real subprocess with temp state/roms/runtime/log and `--seconds`/fake SDL env or unit hooks; bind-before-screen, shutdown on close/timeout/SIGINT/SIGTERM releases port/pid/lock/staging, no orphan, port busy error no QR, config error, server thread death, single-instance lock, `--check`, active upload abort leaves no `.part`/ROM, SDL failure path messagebox/no server; `tests/test_main.py`: PIN generation/leading zeros/legacy token removal/display_host/parse_args.

**Steps:**
- [ ] Write failing lifecycle/main tests; run (fails).
- [ ] Implement `__main__.py`; run focused + full suite.
- [ ] Commit `git add knulli_webdrop/__main__.py tests/test_lifecycle.py tests/test_main.py && git commit -m "run the web server and QR screen as one on-demand app process"`.

### Task 12: Integration, docs, console install and push

**Files:**
- Modify: `README.md` (remove status preview caveat, verify all v2 behavior/API/config/install/usage matches implementation; keep screenshots), any docs/spec updates needed.
- Verify: full suite dev (0 skips), console Python 3.12.8 suite, install on console `bash install.sh --host 192.168.100.212`, migration checks, real device QR/phone upload/PIN/theme/offline checks, cleanup `/userdata/roms` and gamelists.

**Steps:**
- [ ] Run full dev suite; fix integration issues until 0 failures/errors/skips (Chrome/Node/7zr present).
- [ ] Run headless Chrome end-to-end against a local real server (PIN off/on, ZIP preview, upload, settings, mobile viewport, CSP console clean).
- [ ] Update README (remove "Status: v2 design preview", ensure docs match implemented endpoints/behavior; keep English).
- [ ] Commit docs; push branch/merge to `main`; push GitHub.
- [ ] Install on console via `install.sh --host 192.168.100.212`; verify migration (old service removed from `system.services`, no `/userdata/system/services/knulliwebdrop`, old token gone, config created, Tools entry present, no process at boot); test on console: Python 3.12 suite, `--check`, launch Tools/QR, QR scan/phone page, upload probe with cleanup, close app frees process/port, PIN toggle/rotation optional, memory/RSS.
- [ ] Final whole-branch review; report evidence/numbers and any unverified items.

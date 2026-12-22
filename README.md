# KNULLI WebDrop

## What it is

KNULLI WebDrop is a small web app that runs on a KNULLI console (Anbernic
RG40XX-H and other Batocera-based handhelds) and receives ROM files from a
phone or a PC browser over Wi-Fi. You drop files on a web page and the console
puts each one in the right `/userdata/roms/<system>/` folder and tells
EmulationStation about it, so the new games show up without a rescan.

- One Python process, standard library only: no pip packages, no build step.
- The system of each file comes from the console's own `es_systems.cfg`, never
  from a fixed list.
- Archives are looked into (`.zip`, `.7z`) without being extracted.
- You can always override the system, per file, before and after the upload.
- It starts with the console as a KNULLI user service and has an entry in the
  Tools menu that opens a full-screen QR code; scan it with the phone camera to
  open the page, and any button or key returns to EmulationStation. When SDL2
  is not available it falls back to printing the address and posting it to the
  EmulationStation message box.
- It never modifies or deletes a ROM that is already on the console without
  asking: a name conflict is reported and you choose whether to replace it.

The web page and the messages the server returns (`reason`, `warnings`) are in
Spanish; the code and this document are in English.

## How it decides the system

### Where the table comes from

At start-up the app reads `/usr/share/emulationstation/es_systems.cfg` and then
every `es_systems_*.cfg` of `/userdata/system/configs/emulationstation`, in that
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

### Archives

`.zip` and `.7z` files are listed, not extracted: `.zip` with the standard
`zipfile` module, `.7z` with the `7zr` (or `7z`) binary of the console. The
decision uses the extensions found inside:

- When the archive holds a `.cue` or an `.m3u`, only that extension counts; when
  a `.cue` comes with a `.bin`, the header of the `.bin` decides.
- The systems that accept every inner extension are the candidates; a single
  candidate means `certain`.
- When the chosen system does not accept the container (`.zip` for `psx`, for
  example) the file is still placed and the answer carries a warning that says
  so.
- A corrupt, encrypted or empty archive is `unknown`, with the reason.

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
- The classification endpoint takes at most 500 names in 64 KiB.
- A `.zip` with more than 5000 entries is not inspected.
- A file that already exists in the target folder, in any letter case, is a
  conflict (`409`); nothing is overwritten unless you ask for it.

## Install

### Requirements

On your PC:

- `bash`, `ssh`, `rsync` and `setsid`.
- A checkout of this repository.

On the console:

- KNULLI (Batocera 42 based) with SSH enabled; the defaults are user `root` and
  password `linux`.
- Python 3.12 at `/usr/bin/python3` (KNULLI ships it), `curl`,
  `start-stop-daemon` and `knulli-settings-get` / `knulli-settings-set`.
- The PC and the console on the same network.

### Running the installer

```sh
./install.sh --host 192.168.1.50
```

The installer prints each step and ends with the address to open. When something
fails it prints a line that starts with `ERROR:` and stops. After starting the
service it checks that the app answers on port 8080 and stops with an `ERROR:`
line that points at `/userdata/system/logs/knulli-webdrop.log` when it does not.

### Options

| Option | Meaning |
|---|---|
| `--host HOST` | Address of the console (default `192.168.174.147`) |
| `--user USER` | SSH user (default `root`) |
| `--password PASS` | SSH password (default `$KNULLI_PASSWORD`, else `linux`) |
| `--port PORT` | Port of the web app (default `8080`); it must match the `PORT` line of `service/knulliwebdrop` |
| `--no-tools` | Do not add the entry to the Tools menu |
| `--uninstall` | Remove the service, the app and the Tools entry |
| `--dry-run` | Print the plan and exit without connecting to the console |
| `-h`, `--help` | Show the help |

### What it changes on the console

- `/userdata/system/tools/knulli-webdrop/` — the app (`knulli_webdrop/`,
  `service/`, `tools/`, `assets/`). The server keeps its `token` and its
  `staging/` folder there, and the installer never overwrites them.
- `/userdata/system/services/knulliwebdrop` — the user service that starts the
  app at boot, with the executable bit.
- `/userdata/system/logs/knulli-webdrop.log` — created by the service when it
  starts; it holds the output and errors of the app.
- `/var/run/knulliwebdrop.pid` — the pidfile the service keeps while the app is
  running (in RAM, removed when it stops).
- `system.services` — `knulliwebdrop` is appended to the list; the entries that
  were already there are kept.
- The Tools entry — `KNULLI WebDrop.sh` and `images/knulli-webdrop.png` in the
  first folder that exists among `/userdata/roms/tools`, `/userdata/roms/ports`
  and `/userdata/roms/emulators`, plus its entry in the game list, added through
  the EmulationStation API when it is not listed yet.

The installer never restarts EmulationStation, never reboots the console and
never deletes anything, except with `--uninstall`, which stops the service,
removes it from `system.services`, deletes the service script and the app
folder, and removes the launcher, its icon and its game list entry.

## Usage

### The address and the token

The installer prints the address at the end:

```
http://<console>:8080/?token=<token>
```

The token is a random value that the server writes in
`/userdata/system/tools/knulli-webdrop/token` the first time it starts. Opening
the address with the token sets the session cookie and redirects to the page;
without it the page asks for the token. The console shows the same address as a
QR code in Tools > KNULLI WebDrop.

### Dropping files

Open the address on a phone or a PC, drag ROM files onto the page (or press it
to pick files) and press **Subir**. The files are uploaded one after the other,
each with its own progress bar, and the table shows what happened to each one:

- the system the app chose and why (the `reason` of the server),
- any warning, for example that the system does not accept the container,
- a conflict when a file with the same name is already there, with the choice to
  replace it or to skip it,
- an error with a retry button when the upload fails.

A file is written to a temporary file first and moved into the system folder
only when the upload is complete, so an interrupted upload leaves nothing
behind.

### Changing the system

Every row has a system selector with the suggested candidates first and then
every system of the console. Before the upload it changes where the file will
go; after the upload the server moves the file and tells EmulationStation
(`removegames` for the old system, `addgames` for the new one). Rows that belong
together (same base name, companion extensions such as `.cue`, `.bin`, `.img`,
`.m3u`) follow the same choice, and the page remembers your last choice per
extension.

### The Tools entry

Tools > KNULLI WebDrop starts the service when it is not running and opens a
full-screen QR code with the address and the token. Scan it with the phone
camera to open the page directly; press any button or key to close the screen
and return to EmulationStation. When the screen cannot be shown (for example
because SDL2 or the display is not available) the entry falls back to printing
the two address lines and posting them to the EmulationStation message box, so
you can still read the token there or in
`/userdata/system/tools/knulli-webdrop/token`.

## HTTP API reference

Every response carries `Content-Length`, `Cache-Control: no-store`,
`X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`. Every
error of `/api/*` is JSON, `{"error": "..."}`. Authentication is the `kw_token`
cookie: a request without it, or with a wrong one, gets `401`.

| Method and path | Body | Answer |
|---|---|---|
| `GET /` | — | The page (`text/html`) with `Content-Security-Policy: default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'` |
| `GET /app.css`, `GET /app.js` | — | The stylesheet and the script |
| `GET /favicon.ico` | — | `204` |
| `GET /?token=<t>` | — | `302` to `/` and the cookie, when the token is right |
| `POST /api/login` | form `token=<value>` | `200 {"ok": true}` and `Set-Cookie: kw_token=...; Path=/; HttpOnly; SameSite=Strict`; `403` when the token is wrong |
| `POST /api/logout` | — | `200 {"ok": true}` and a cookie with `Max-Age=0` |
| `GET /api/status` | — | `{"version", "free_bytes", "es_enabled"}` |
| `GET /api/systems` | — | `{"systems": [{"id", "name", "extensions"}, ...]}` |
| `POST /api/classify` | `{"names": ["Game.nes", ...]}` | `{"results": [{"name", "system", "confidence", "reason", "candidates", "warnings", "inspect"}, ...]}` |
| `PUT /api/upload?name=<n>&system=<id\|auto>&overwrite=<0\|1>` | the raw file | `201 {"name", "system", "confidence", "reason", "candidates", "warnings", "size", "es"}` |
| `POST /api/move` | `{"name", "from", "to"}` | `200 {"name", "system", "es"}` |
| `POST /api/refresh` | — | `200 {"ok": true}`, or `502` when EmulationStation does not answer |

Answers of the upload:

| Status | When |
|---|---|
| `400` | Invalid name, unknown system, bad `overwrite` value, or an interrupted body |
| `409` | A file with that name already exists in the target folder (`"exists": true`) |
| `411` | No `Content-Length`, or a `Transfer-Encoding` header |
| `413` | The body is larger than 16 GiB |
| `422` | `system=auto` and the file could not be classified (`"unknown": true` and the candidates) |
| `507` | Not enough free space (`"free_bytes"` in the answer) |

`es` in an answer tells whether EmulationStation accepted the notification; a
`false` means the file is in place and will show up after the next game list
refresh. Anything else answers `404 {"error": "No encontrado."}`.

## Security notes

- The token is the only credential. It is generated with `secrets`, stored in
  `/userdata/system/tools/knulli-webdrop/token` with mode 0600, kept in an
  `HttpOnly; SameSite=Strict` cookie and compared in constant time.
- There is no HTTPS. The token, the cookie and the files you upload travel in
  clear text, so use WebDrop on a trusted LAN only and never forward port 8080
  to the Internet.
- The token file lives on `/userdata`, the partition the console shares over
  SMB: anyone who can mount that share can read the token and use the app.
- The page has no inline scripts or styles and is served with a strict
  Content-Security-Policy.
- The app writes only under the ROMs folder and its own state folder.

## Development

### Layout

```
knulli_webdrop/            the app: systems, classify, archives, storage, esapi, server, web
knulli_webdrop/qr.py       the pure-Python QR code generator (byte mode)
knulli_webdrop/qrscreen.py the full-screen SDL2 QR screen and its command line
service/knulliwebdrop      the KNULLI user service
tools/                     the Tools launcher and show_url.py (thin launcher for the QR screen)
assets/                    the icon of the app
install.sh                 the installer that runs on the PC
tests/                     the unittest suite
```

### Running the tests

```sh
python3 -m unittest discover -s tests -v
```

The suite needs nothing but the standard library and passes on Python 3.12 and
3.14.

### Running it locally

```sh
mkdir -p roms state
sed "s#/userdata/roms#$PWD/roms#" tests/fixtures/es_systems.cfg > es_systems.local.cfg
python3 -m knulli_webdrop --roms "$PWD/roms" --state-dir "$PWD/state" \
    --es-systems "$PWD/es_systems.local.cfg" --no-es --port 8080
```

`--no-es` keeps the app from talking to EmulationStation, and `--roms`,
`--state-dir` and `--es-systems` point it at local folders. The table keeps only
the systems whose `<path>` is inside the ROMs folder, which is why the fixture
is rewritten above. The server prints the address with the token when it
starts.

## Troubleshooting

- **The address does not answer.** Check that the service runs
  (`/userdata/system/services/knulliwebdrop status`) and read
  `/userdata/system/logs/knulli-webdrop.log`. Port 8080 has to be free: another
  process on it makes the service fail at start.
- **The token is lost.** The console shows it as a QR code in Tools > KNULLI
  WebDrop, and it is in `/userdata/system/tools/knulli-webdrop/token`.
- **The QR screen does not appear.** The entry falls back to the previous
  behaviour: it prints the two address lines and posts them to the
  EmulationStation message box (`KNULLI WebDrop` plus the address with the
  token), so use those lines to open the page. Check
  `/userdata/system/logs/knulli-webdrop.log` if the service itself is not
  running; without the service there is no token to show.
- **The game does not appear in EmulationStation.** The upload succeeded anyway
  (`"es": false` in the answer) when the EmulationStation API did not answer.
  Press "Actualizar lista" on the page, or let EmulationStation refresh its game
  list; the installer never restarts EmulationStation.
- **A `.7z` is not recognised.** Looking inside a `.7z` needs the `7zr` (or
  `7z`) binary of the console. Without it the file is `unknown` and you choose
  the system by hand; `.zip` files are read with the standard library and always
  work.
- **The installer stops with `ERROR:`.** The line says which step failed: fix
  the cause and run it again. Running it twice is safe: it only rewrites its
  own files, restarts the service so the new code is loaded, and leaves the
  token, the staging folder and the ROMs alone.

## Credits

- The notifications use the local HTTP API of EmulationStation (`/addgames`,
  `/removegames`, `/reloadgames`, `/messagebox`).
- The header offsets and the magic bytes were re-derived from public format
  documentation; no tables were copied from GPL or AGPL projects.
- KNULLI and EmulationStation are the work of their own projects. This
  repository is not affiliated with them.

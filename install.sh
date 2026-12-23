#!/usr/bin/env bash
#
# Install knulli-webdrop on a KNULLI console over SSH.
#
# Run it on your PC from a checkout of this repository:
#
#     ./install.sh --host 192.168.1.50
#
# The installer copies the app, adds an entry to the EmulationStation Tools menu
# and prints the base address to open in a browser while the Tools app is
# running. It never installs a boot service, never restarts EmulationStation
# and never reboots the console. Nothing is deleted unless --uninstall is given.

set -u

APP_DIR=/userdata/system/tools/knulli-webdrop
SERVICE_DIR=/userdata/system/services
SERVICE_NAME=knulliwebdrop
SERVICE_PATH=$SERVICE_DIR/$SERVICE_NAME
RUNTIME_DIR=/var/run
PIDFILE=$RUNTIME_DIR/knulliwebdrop.pid
LOG_PATH=/userdata/system/logs/knulli-webdrop.log
LAUNCHER_NAME='KNULLI WebDrop.sh'
IMAGE_NAME=knulli-webdrop.png
ES_API=http://127.0.0.1:1234
TOOLS_FOLDERS='/userdata/roms/tools /userdata/roms/ports /userdata/roms/emulators'

SSH_HOST=192.168.174.147
SSH_USER=root
SSH_PASSWORD=${KNULLI_PASSWORD:-linux}
PORT=8080
PORT_SET=0
NO_TOOLS=0
UNINSTALL=0
DRY_RUN=0
LEGACY_PORT=''
EFFECTIVE_PORT=''

SSH_OPTS=(
    -o StrictHostKeyChecking=no
    -o UserKnownHostsFile=/dev/null
    -o ConnectTimeout=15
    -o PreferredAuthentications=password
    -o PubkeyAuthentication=no
    -o LogLevel=ERROR
)

ASKPASS_FILE=''

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

usage() {
    printf '%s\n' \
        'Usage: install.sh [options]' \
        '' \
        'Installs knulli-webdrop on a KNULLI console over SSH.' \
        '' \
        'Options:' \
        '  --host HOST      address of the console (default 192.168.174.147)' \
        '  --user USER      SSH user (default root)' \
        '  --password PASS  SSH password (default $KNULLI_PASSWORD, else linux)' \
        '  --port PORT      listening port stored in the console config.json' \
        '                   (default 8080, range 1024-65535, not 1234); it is' \
        '                   preserved on reinstall unless this option is passed' \
        '  --no-tools       do not add the entry to the EmulationStation Tools menu' \
        '  --uninstall      stop the app, remove the app, legacy service and Tools entry' \
        '  --dry-run        print the plan and exit without connecting to the console' \
        '  -h, --help       show this help and exit' \
        '' \
        'The installer never installs a boot service, never restarts EmulationStation' \
        'and never reboots the console.'
}

# --- command line ----------------------------------------------------------

while [ $# -gt 0 ]; do
    case $1 in
        --host | --user | --password | --port)
            [ $# -ge 2 ] || die "$1 needs a value (see --help)"
            option=$1
            value=$2
            shift 2
            case $option in
                --host) SSH_HOST=$value ;;
                --user) SSH_USER=$value ;;
                --password) SSH_PASSWORD=$value ;;
                --port) PORT=$value; PORT_SET=1 ;;
            esac
            ;;
        --host=*) SSH_HOST=${1#--host=}; shift ;;
        --user=*) SSH_USER=${1#--user=}; shift ;;
        --password=*) SSH_PASSWORD=${1#--password=}; shift ;;
        --port=*) PORT=${1#--port=}; PORT_SET=1; shift ;;
        --no-tools) NO_TOOLS=1; shift ;;
        --uninstall) UNINSTALL=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        -h | --help) usage; exit 0 ;;
        *) die "unknown option: $1 (see --help)" ;;
    esac
done

[ -n "$SSH_HOST" ] || die "--host must not be empty"
[ -n "$SSH_USER" ] || die "--user must not be empty"
[ -n "$SSH_PASSWORD" ] || die "--password must not be empty"
case $PORT in
    '' | *[!0-9]* | [0-9][0-9][0-9][0-9][0-9][0-9]*)
        die "--port must be a number between 1024 and 65535, got '$PORT'"
        ;;
esac
PORT=$((10#$PORT))
if [ "$PORT" -lt 1024 ] || [ "$PORT" -gt 65535 ]; then
    die "--port must be a number between 1024 and 65535, got '$PORT'"
fi
if [ "$PORT" -eq 1234 ]; then
    die "--port 1234 is reserved by EmulationStation; choose a port between 1024 and 65535"
fi
if [[ $SSH_PASSWORD == *$'\n'* ]]; then
    die "--password must not contain a line break"
fi

# --- repository directory ---------------------------------------------------

case ${BASH_SOURCE[0]} in
    */*) REPO_DIR=${BASH_SOURCE[0]%/*} ;;
    *) REPO_DIR=. ;;
esac
REPO_DIR=$(cd "$REPO_DIR" && pwd) || die "cannot resolve the directory of this script"

# --- preflight --------------------------------------------------------------

preflight() {
    local tool path
    for tool in ssh setsid; do
        command -v "$tool" >/dev/null 2>&1 \
            || die "$tool is not installed on this PC, and it is required to reach the console"
    done
    # Uninstall works from the remote files alone: it copies nothing and
    # prints no URL, so it needs neither rsync nor the local files.
    if [ "$UNINSTALL" = 1 ]; then
        return 0
    fi
    command -v rsync >/dev/null 2>&1 \
        || die "rsync is not installed on this PC, and it is required to copy the files"
    for path in knulli_webdrop "tools/$LAUNCHER_NAME" tools/show_url.py \
        "assets/$IMAGE_NAME"; do
        [ -e "$REPO_DIR/$path" ] \
            || die "missing local file: $REPO_DIR/$path (run this script from a complete checkout)"
    done
}

# --- password helper --------------------------------------------------------

cleanup() {
    if [ -n "$ASKPASS_FILE" ]; then
        rm -f "$ASKPASS_FILE"
        ASKPASS_FILE=''
    fi
}
trap cleanup EXIT
trap 'cleanup; exit 130' INT
trap 'cleanup; exit 143' TERM

# The console answers to a password, and ssh cannot ask for it here, so the
# password goes through SSH_ASKPASS. setsid detaches ssh from the terminal.
init_askpass() {
    if [ -n "$ASKPASS_FILE" ]; then
        return 0
    fi
    local directory=${TMPDIR:-/tmp}
    local quoted
    ASKPASS_FILE=$(mktemp "$directory/knulli-webdrop-askpass-XXXXXX") \
        || die "cannot create a temporary file in $directory"
    chmod 700 "$ASKPASS_FILE" || die "cannot protect $ASKPASS_FILE"
    # The password becomes a single-quoted sh word, so quotes inside it are
    # written as '\'' and nothing else can be misread by the helper.
    quoted="'$(printf '%s' "$SSH_PASSWORD" | sed "s/'/'\\\\''/g")'" \
        || die "cannot prepare the password helper"
    printf '#!/bin/sh\nprintf "%%s\\n" %s\n' "$quoted" > "$ASKPASS_FILE" \
        || die "cannot write $ASKPASS_FILE"
    export SSH_ASKPASS=$ASKPASS_FILE
    export SSH_ASKPASS_REQUIRE=force
    export DISPLAY=${DISPLAY:-:0}
}

# --- remote commands --------------------------------------------------------

report_output() {
    [ -n "$1" ] || return 0
    printf '%s\n' "$1" \
        | grep -vE 'Warning: Permanently added|post-quantum|store now, decrypt later|openssh.com/pq' \
        || true
}

finish_remote() {
    local description=$1 status=$2 output=$3
    if [ "$status" -ne 0 ]; then
        if [ -n "$output" ]; then
            printf '%s\n' "$output" >&2
        fi
        die "$description failed (ssh exit status $status)"
    fi
    report_output "$output"
}

run_command() {
    local description=$1
    shift
    init_askpass
    local output status
    output=$(setsid ssh "${SSH_OPTS[@]}" "$SSH_USER@$SSH_HOST" "$@" < /dev/null 2>&1)
    status=$?
    finish_remote "$description" "$status" "$output"
}

run_script() {
    local description=$1 script=$2
    init_askpass
    local output status
    output=$(printf '%s\n' "$script" \
        | setsid ssh "${SSH_OPTS[@]}" "$SSH_USER@$SSH_HOST" 'sh -s' 2>&1)
    status=$?
    finish_remote "$description" "$status" "$output"
}

capture_script() {
    local description=$1 script=$2
    init_askpass
    local output status
    output=$(printf '%s\n' "$script" \
        | setsid ssh "${SSH_OPTS[@]}" "$SSH_USER@$SSH_HOST" 'sh -s' 2>&1)
    status=$?
    if [ "$status" -ne 0 ]; then
        if [ -n "$output" ]; then
            printf '%s\n' "$output" >&2
        fi
        die "$description failed (ssh exit status $status)"
    fi
    printf '%s\n' "$output"
}

step() {
    local description=$1
    shift
    if [ "$DRY_RUN" = 1 ]; then
        printf '[dry-run] %s\n' "$description"
        return 0
    fi
    printf '==> %s\n' "$description"
    "$@"
}

# --- remote script snippets -------------------------------------------------

# Stop the process recorded in the runtime pidfile only when its command line
# belongs to knulli-webdrop; avoids killing an unrelated process after PID reuse.
live_app_stop_script() {
    local snippet
    snippet=$(cat <<'REMOTE'
pidfile="@PIDFILE@"
if [ -f "$pidfile" ]; then
    pid=$(tr -d ' \t\r\n' < "$pidfile" 2>/dev/null || true)
    case $pid in
        '' | *[!0-9]*)
            echo "removing invalid pidfile $pidfile" >&2
            rm -f "$pidfile"
            ;;
        *)
            if [ ! -d "/proc/$pid" ]; then
                echo "removing stale pidfile $pidfile (pid $pid is gone)"
                rm -f "$pidfile"
            else
                cmdline=$(tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null || true)
                case $cmdline in
                    *knulli_webdrop* | *show_url.py*)
                        kill -TERM "$pid" 2>/dev/null || true
                        waited=0
                        while [ "$waited" -lt 50 ]; do
                            if [ ! -d "/proc/$pid" ]; then
                                break
                            fi
                            state=$(awk '{print $3}' "/proc/$pid/stat" 2>/dev/null || true)
                            if [ "$state" = "Z" ] || ! kill -0 "$pid" 2>/dev/null; then
                                break
                            fi
                            sleep 0.1
                            waited=$((waited + 1))
                        done
                        if kill -0 "$pid" 2>/dev/null; then
                            state=$(awk '{print $3}' "/proc/$pid/stat" 2>/dev/null || true)
                            if [ "$state" != "Z" ]; then
                                kill -KILL "$pid" 2>/dev/null || true
                                sleep 0.1
                            fi
                        fi
                        echo "stopped the running app (pid $pid)"
                        ;;
                    *)
                        echo "pidfile $pidfile points to an unrelated process (pid $pid); not stopping it" >&2
                        ;;
                esac
                rm -f "$pidfile"
            fi
            ;;
    esac
fi
REMOTE
)
    printf '%s\n' "${snippet//@PIDFILE@/$PIDFILE}"
}

# Remove knulliwebdrop from system.services, preserving all other entries.
service_removal_script() {
    local snippet
    snippet=$(cat <<'REMOTE'
command -v knulli-settings-get >/dev/null 2>&1 || { echo "knulli-settings-get not found on the console" >&2; exit 1; }
command -v knulli-settings-set >/dev/null 2>&1 || { echo "knulli-settings-set not found on the console" >&2; exit 1; }
current=$(knulli-settings-get system.services 2>/dev/null || true)
if [ -n "$current" ] && printf '%s' "$current" | LC_ALL=C grep -q '[^A-Za-z0-9_.:@/ -]'; then
    echo "unexpected system.services value: $current" >&2
    exit 1
fi
new=""
for item in $current; do
    if [ "$item" != "@SERVICE_NAME@" ]; then
        new="${new:+$new }$item"
    fi
done
if [ "$new" = "$current" ]; then
    echo "system.services does not list @SERVICE_NAME@"
else
    knulli-settings-set system.services "$new"
    echo "system.services: $new"
fi
final=$(knulli-settings-get system.services 2>/dev/null || true)
case " $final " in
    *" @SERVICE_NAME@ "*) echo "@SERVICE_NAME@ is still in system.services: $final" >&2; exit 1 ;;
esac
if [ "$final" != "$new" ]; then
    echo "system.services changed unexpectedly: expected '$new', got '$final'" >&2
    exit 1
fi
REMOTE
)
    printf '%s\n' "${snippet//@SERVICE_NAME@/$SERVICE_NAME}"
}

# --- installation steps -----------------------------------------------------

do_create_app_dir() {
    run_command "creating $APP_DIR" "mkdir -p '$APP_DIR'"
}

do_stop_legacy() {
    local head script
    head=$(cat <<EOF
set -e
if [ -f "$SERVICE_PATH" ]; then
    if sh "$SERVICE_PATH" stop; then
        echo "legacy service stopped"
    else
        echo "legacy service stop reported an error; checking the pidfile" >&2
    fi
else
    echo "$SERVICE_PATH is not installed"
fi
EOF
)
    script="$head
$(live_app_stop_script)"
    run_script "stopping the legacy service and any running app" "$script"
}

do_read_legacy_port() {
    local snippet script output line
    snippet=$(cat <<'REMOTE'
set -e
port=""
if [ ! -f "@APP_DIR@/config.json" ] && [ -f "@SERVICE_PATH@" ]; then
    while IFS= read -r line; do
        case $line in
            PORT=*) port=${line#PORT=} ;;
        esac
    done < "@SERVICE_PATH@"
fi
printf 'LEGACY_PORT=%s\n' "$port"
REMOTE
)
    script=${snippet//@APP_DIR@/$APP_DIR}
    script=${script//@SERVICE_PATH@/$SERVICE_PATH}
    output=$(capture_script "reading the legacy port" "$script")
    LEGACY_PORT=''
    while IFS= read -r line; do
        line=${line%$'\r'}
        case $line in
            LEGACY_PORT=*) LEGACY_PORT=${line#LEGACY_PORT=} ;;
        esac
    done <<EOF
$output
EOF
}

do_remove_legacy() {
    local cleanup script
    cleanup=$(cat <<EOF
rm -f "$SERVICE_PATH"
rm -f "$APP_DIR/service/$SERVICE_NAME"
rmdir "$APP_DIR/service" 2>/dev/null || true
rm -f "$APP_DIR/token"
EOF
)
    script="set -e
$(service_removal_script)
$cleanup"
    run_script "removing the legacy service, registration and token" "$script"
}

do_rsync() {
    init_askpass
    local output status
    # /userdata is exFAT through FUSE: ownership, permissions, times, ACLs and
    # xattrs cannot be set there (chown fails with EPERM), so rsync must not
    # try. Without --times every file is copied again on a reinstall, which is
    # fine for this small tree and guarantees that code changes arrive.
    output=$(setsid rsync -r \
        --whole-file \
        --partial \
        --partial-dir=.rsync-partial \
        --no-owner \
        --no-group \
        --no-perms \
        --no-times \
        --omit-dir-times \
        --no-acls \
        --no-xattrs \
        --exclude '.rsync-partial' \
        --exclude '__pycache__' \
        --exclude '*.pyc' \
        --exclude 'service/' \
        --exclude 'config.json' \
        --exclude 'staging' \
        --exclude 'token' \
        -e "ssh ${SSH_OPTS[*]}" \
        "$REPO_DIR/knulli_webdrop" \
        "$REPO_DIR/tools" \
        "$REPO_DIR/assets" \
        "$SSH_USER@$SSH_HOST:$APP_DIR/" < /dev/null 2>&1)
    status=$?
    if [ "$status" -ne 0 ]; then
        if [ -n "$output" ]; then
            printf '%s\n' "$output" >&2
        fi
        die "copying the files failed (rsync exit status $status)"
    fi
    report_output "$output"
}

legacy_port_is_valid() {
    case $1 in
        '' | *[!0-9]* | [0-9][0-9][0-9][0-9][0-9][0-9]*) return 1 ;;
    esac
    local number=$((10#$1))
    [ "$number" -ge 1024 ] && [ "$number" -le 65535 ] && [ "$number" -ne 1234 ]
}

do_configure() {
    local target_port=8080
    local snippet script
    if [ "$PORT_SET" = 1 ]; then
        target_port=$PORT
    elif legacy_port_is_valid "$LEGACY_PORT"; then
        target_port=$((10#$LEGACY_PORT))
    fi
    snippet=$(cat <<'REMOTE'
set -e
cd "@APP_DIR@"
if [ "@PORT_SET@" = "1" ]; then
    python3 -m knulli_webdrop.config set-port "@TARGET_PORT@" --state-dir "@APP_DIR@"
    echo "saved port @TARGET_PORT@ in @APP_DIR@/config.json"
elif [ -f "@APP_DIR@/config.json" ]; then
    echo "existing @APP_DIR@/config.json preserved"
else
    python3 -m knulli_webdrop.config set-port "@TARGET_PORT@" --state-dir "@APP_DIR@"
    echo "created @APP_DIR@/config.json with port @TARGET_PORT@"
fi
REMOTE
)
    script=${snippet//@APP_DIR@/$APP_DIR}
    script=${script//@PORT_SET@/$PORT_SET}
    script=${script//@TARGET_PORT@/$target_port}
    run_script "writing or preserving $APP_DIR/config.json" "$script"
}

do_check() {
    local snippet script
    snippet=$(cat <<'REMOTE'
set -e
cd "@APP_DIR@"
python3 -m knulli_webdrop --check --state-dir "@APP_DIR@" || {
    status=$?
    echo "the app check failed; see @LOG_PATH@ on the console" >&2
    exit "$status"
}
REMOTE
)
    script=${snippet//@APP_DIR@/$APP_DIR}
    script=${script//@LOG_PATH@/$LOG_PATH}
    run_script "checking the app with --check" "$script"
}

do_read_effective_port() {
    local snippet script output
    snippet=$(cat <<'REMOTE'
set -e
cd "@APP_DIR@"
python3 -m knulli_webdrop.config show --state-dir "@APP_DIR@"
REMOTE
)
    script=${snippet//@APP_DIR@/$APP_DIR}
    output=$(capture_script "reading the configured port" "$script")
    EFFECTIVE_PORT=$(printf '%s\n' "$output" \
        | sed -n 's/.*"port": *\([0-9][0-9]*\).*/\1/p' | tail -n 1)
    case $EFFECTIVE_PORT in
        '' | *[!0-9]*)
            die "cannot determine the configured port from $APP_DIR/config.json"
            ;;
    esac
}

do_tools_entry() {
    local script
    script=$(cat <<EOF
set -e
folder=""
for candidate in $TOOLS_FOLDERS; do
    if [ -d "\$candidate" ]; then
        folder=\$candidate
        break
    fi
done
if [ -z "\$folder" ]; then
    echo "no .sh system folder found (looked for: $TOOLS_FOLDERS)" >&2
    exit 1
fi
system="\${folder##*/}"
mkdir -p "\$folder/images"
cp "$APP_DIR/tools/$LAUNCHER_NAME" "\$folder/$LAUNCHER_NAME"
chmod +x "\$folder/$LAUNCHER_NAME"
cp "$APP_DIR/assets/$IMAGE_NAME" "\$folder/images/$IMAGE_NAME"
if [ -f "\$folder/gamelist.xml" ] && grep -qF "$LAUNCHER_NAME" "\$folder/gamelist.xml"; then
    # Already listed: adding it again could duplicate the entry in the menu.
    # Update the v1 description in place when it is still there.
    if grep -qF 'Shows the KNULLI WebDrop address and token on the console screen.' "\$folder/gamelist.xml"; then
        sed -i 's#Shows the KNULLI WebDrop address and token on the console screen\.#Starts KNULLI WebDrop and shows its address and QR code on the console screen; shows the PIN when enabled.#g' "\$folder/gamelist.xml"
        echo "the game list of \$folder already has the entry; updated its description"
    else
        echo "the game list of \$folder already has the entry"
    fi
else
    curl -s --fail -X POST -H 'Content-Type: application/xml' --data-binary @- "$ES_API/addgames/\$system" <<'XML'
<?xml version="1.0"?>
<gameList>
  <game>
    <path>./$LAUNCHER_NAME</path>
    <name>KNULLI WebDrop</name>
    <desc>Starts KNULLI WebDrop and shows its address and QR code on the console screen; shows the PIN when enabled.</desc>
    <image>./images/$IMAGE_NAME</image>
    <developer>Local</developer>
    <genre>Utility</genre>
  </game>
</gameList>
XML
echo "Tools entry added to \$folder (system \$system)"
fi
EOF
)
    run_script "adding the Tools entry" "$script"
}

do_print_url() {
    [ -n "$EFFECTIVE_PORT" ] \
        || die "cannot print the address: the configured port is unknown"
    printf '\n'
    printf 'KNULLI WebDrop is installed on %s.\n' "$SSH_HOST"
    printf '\n'
    printf 'Open this address in a browser on your phone or PC while the app is running:\n'
    printf '\n'
    printf '    http://%s:%s/\n' "$SSH_HOST" "$EFFECTIVE_PORT"
    printf '\n'
    printf 'The server is not running now. On the console, open Tools > KNULLI WebDrop\n'
    printf 'to start it and show the address and QR code (and the PIN when enabled).\n'
    printf 'Closing that screen stops the server.\n'
    printf '\n'
    if [ "$NO_TOOLS" = 1 ]; then
        printf 'No Tools entry was created (--no-tools).\n'
    else
        printf 'The Tools entry was added under Tools > KNULLI WebDrop.\n'
    fi
    printf 'EmulationStation was not restarted: the new entry appears after its next\n'
    printf 'game list refresh.\n'
}

# --- uninstall steps --------------------------------------------------------

do_remove_service_entry() {
    local script
    script="set -e
$(service_removal_script)"
    run_script "removing $SERVICE_NAME from system.services" "$script"
}

do_delete_service() {
    local script
    script=$(cat <<EOF
set -e
rm -f "$SERVICE_PATH"
EOF
)
    run_script "deleting $SERVICE_PATH" "$script"
}

do_delete_app() {
    local script
    script=$(cat <<EOF
set -e
rm -rf "$APP_DIR"
EOF
)
    run_script "deleting $APP_DIR" "$script"
}

do_remove_tools_entry() {
    local script
    script=$(cat <<EOF
set -e
for folder in $TOOLS_FOLDERS; do
    [ -d "\$folder" ] || continue
    system="\${folder##*/}"
    rm -f "\$folder/$LAUNCHER_NAME" "\$folder/images/$IMAGE_NAME"
    if [ ! -e "\$folder/$LAUNCHER_NAME" ] && [ -f "\$folder/gamelist.xml" ] \
        && grep -qF "$LAUNCHER_NAME" "\$folder/gamelist.xml"; then
        curl -s --fail -X POST -H 'Content-Type: application/xml' --data-binary @- "$ES_API/removegames/\$system" <<'XML'
<?xml version="1.0"?>
<gameList>
  <game>
    <path>./$LAUNCHER_NAME</path>
  </game>
</gameList>
XML
        echo "entry removed from \$folder/gamelist.xml"
    fi
done
EOF
)
    run_script "removing the Tools entry" "$script"
}

# --- main -------------------------------------------------------------------

preflight

printf 'knulli-webdrop: %s@%s, port %s\n' "$SSH_USER" "$SSH_HOST" "$PORT"

if [ "$UNINSTALL" = 1 ]; then
    step "stop the app and any legacy service" do_stop_legacy
    step "remove $SERVICE_NAME from system.services" do_remove_service_entry
    step "delete legacy $SERVICE_PATH" do_delete_service
    step "delete $APP_DIR with its config and staging files" do_delete_app
    step "remove the Tools launcher, its icon and its gamelist.xml entry" do_remove_tools_entry
    if [ "$DRY_RUN" = 1 ]; then
        exit 0
    fi
    printf '\nknulli-webdrop was removed from %s.\n' "$SSH_HOST"
    printf 'EmulationStation was not restarted and the console was not rebooted.\n'
    exit 0
fi

step "create $APP_DIR on the console" do_create_app_dir
step "stop any legacy service or running app" do_stop_legacy
step "capture the legacy port for migration" do_read_legacy_port
step "remove the legacy service registration and files" do_remove_legacy
step "copy knulli_webdrop/, tools/ and assets/ to $APP_DIR" do_rsync
step "write or preserve $APP_DIR/config.json" do_configure
step "verify the app with python3 -m knulli_webdrop --check" do_check
if [ "$NO_TOOLS" = 0 ]; then
    step "add the Tools entry in the first existing folder among $TOOLS_FOLDERS" do_tools_entry
fi
step "read the configured port" do_read_effective_port
step "print the address and instructions" do_print_url

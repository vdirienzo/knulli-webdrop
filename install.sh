#!/usr/bin/env bash
#
# Install knulli-webdrop on a KNULLI console over SSH.
#
# Run it on your PC from a checkout of this repository:
#
#     ./install.sh --host 192.168.1.50
#
# The installer copies the app, registers the KNULLI user service, adds an entry
# to the EmulationStation Tools menu and prints the address to open in a
# browser. It never restarts EmulationStation and never reboots the console.
# Nothing is deleted unless --uninstall is given.

set -u

APP_DIR=/userdata/system/tools/knulli-webdrop
SERVICE_DIR=/userdata/system/services
SERVICE_NAME=knulliwebdrop
SERVICE_PATH=$SERVICE_DIR/$SERVICE_NAME
LOG_PATH=/userdata/system/logs/knulli-webdrop.log
LAUNCHER_NAME='KNULLI WebDrop.sh'
IMAGE_NAME=knulli-webdrop.png
ES_API=http://127.0.0.1:1234
TOOLS_FOLDERS='/userdata/roms/tools /userdata/roms/ports /userdata/roms/emulators'
NO_TOKEN_MARKER=__KNULLI_WEBDROP_NO_TOKEN__

SSH_HOST=192.168.174.147
SSH_USER=root
SSH_PASSWORD=${KNULLI_PASSWORD:-linux}
PORT=8080
NO_TOOLS=0
UNINSTALL=0
DRY_RUN=0
TOKEN=''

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
        '  --port PORT      port of the web app (default 8080); it must match the' \
        '                   PORT line of service/knulliwebdrop' \
        '  --no-tools       do not add the entry to the EmulationStation Tools menu' \
        '  --uninstall      remove the service, the app and the Tools entry' \
        '  --dry-run        print the plan and exit without connecting to the console' \
        '  -h, --help       show this help and exit' \
        '' \
        'The installer never restarts EmulationStation and never reboots the console.'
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
                --port) PORT=$value ;;
            esac
            ;;
        --host=*) SSH_HOST=${1#--host=}; shift ;;
        --user=*) SSH_USER=${1#--user=}; shift ;;
        --password=*) SSH_PASSWORD=${1#--password=}; shift ;;
        --port=*) PORT=${1#--port=}; shift ;;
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
        die "--port must be a number between 1 and 65535, got '$PORT'"
        ;;
esac
PORT=$((10#$PORT))
if [ "$PORT" -lt 1 ] || [ "$PORT" -gt 65535 ]; then
    die "--port must be a number between 1 and 65535, got '$PORT'"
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
    local tool path line service_port=''
    for tool in ssh setsid; do
        command -v "$tool" >/dev/null 2>&1 \
            || die "$tool is not installed on this PC, and it is required to reach the console"
    done
    # Uninstall works from the remote files alone: it copies nothing and
    # prints no URL, so it needs neither rsync, the local files nor the port
    # check.
    if [ "$UNINSTALL" = 1 ]; then
        return 0
    fi
    command -v rsync >/dev/null 2>&1 \
        || die "rsync is not installed on this PC, and it is required to copy the files"
    for path in knulli_webdrop "service/$SERVICE_NAME" "tools/$LAUNCHER_NAME" \
        tools/show_url.py "assets/$IMAGE_NAME"; do
        [ -e "$REPO_DIR/$path" ] \
            || die "missing local file: $REPO_DIR/$path (run this script from a complete checkout)"
    done
    # The URL printed at the end must be the port the service really listens on.
    while IFS= read -r line; do
        case $line in
            PORT=*) service_port=${line#PORT=} ;;
        esac
    done < "$REPO_DIR/service/$SERVICE_NAME"
    [ "$service_port" = "$PORT" ] \
        || die "service/$SERVICE_NAME listens on port ${service_port:-unknown}, not on $PORT: pass --port ${service_port:-8080} or edit its PORT line"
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

# --- installation steps -----------------------------------------------------

do_create_app_dir() {
    run_command "creating $APP_DIR" "mkdir -p '$APP_DIR'"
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
        --exclude 'staging' \
        --exclude 'token' \
        -e "ssh ${SSH_OPTS[*]}" \
        "$REPO_DIR/knulli_webdrop" \
        "$REPO_DIR/service" \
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

do_install_service() {
    local script
    script=$(cat <<EOF
set -e
mkdir -p "$SERVICE_DIR"
cp "$APP_DIR/service/$SERVICE_NAME" "$SERVICE_PATH"
chmod +x "$SERVICE_PATH"
EOF
)
    run_script "installing the user service" "$script"
}

do_enable_service() {
    local script
    script=$(cat <<EOF
set -e
command -v knulli-settings-get >/dev/null 2>&1 || { echo "knulli-settings-get not found on the console" >&2; exit 1; }
command -v knulli-settings-set >/dev/null 2>&1 || { echo "knulli-settings-set not found on the console" >&2; exit 1; }
current=\$(knulli-settings-get system.services 2>/dev/null || true)
if [ -n "\$current" ] && printf '%s' "\$current" | LC_ALL=C grep -q '[^A-Za-z0-9_.:@/ -]'; then
    echo "unexpected system.services value: \$current" >&2
    exit 1
fi
case " \$current " in
    *" $SERVICE_NAME "*)
        echo "system.services already lists $SERVICE_NAME"
        ;;
    *)
        knulli-settings-set system.services "\${current:+\$current }$SERVICE_NAME"
        ;;
esac
final=\$(knulli-settings-get system.services 2>/dev/null || true)
case " \$final " in
    *" $SERVICE_NAME "*) echo "system.services: \$final" ;;
    *) echo "$SERVICE_NAME is not in system.services after the change" >&2; exit 1 ;;
esac
EOF
)
    run_script "enabling $SERVICE_NAME in system.services" "$script"
}

# Restart, not start: on a reinstall the app is already running and start
# would keep the old process, and so the old code, alive. restart stops it
# first, and stop exits 0 when nothing is running, so this also works on a
# fresh install.
do_start_service() {
    run_command "restarting the service" "$SERVICE_PATH restart"
}

# The daemon forks and reports success before the app has bound its port, and
# on a reinstall the token file already exists, so the token alone does not
# prove that the new process is alive: the page has to answer.
do_wait_for_server() {
    local script
    script=$(cat <<EOF
attempt=0
code=""
while [ "\$attempt" -lt 10 ]; do
    code=\$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/" || true)
    if [ "\$code" = "200" ]; then
        break
    fi
    sleep 0.5
    attempt=\$((attempt + 1))
done
if [ "\$code" != "200" ]; then
    echo "the web app did not answer on port $PORT (last HTTP code: \${code:-none}); check $LOG_PATH on the console" >&2
    exit 1
fi
echo "the web app answers on port $PORT"
EOF
)
    run_script "waiting for the web app" "$script"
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
    echo "the game list of \$folder already has the entry"
else
curl -s --fail -X POST -H 'Content-Type: application/xml' --data-binary @- "$ES_API/addgames/\$system" <<'XML'
<?xml version="1.0"?>
<gameList>
  <game>
    <path>./$LAUNCHER_NAME</path>
    <name>KNULLI WebDrop</name>
    <desc>Shows the KNULLI WebDrop address and token on the console screen.</desc>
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

# read_token: sets TOKEN; returns 1 while the server has not written it yet.
read_token() {
    init_askpass
    local output status
    output=$(setsid ssh "${SSH_OPTS[@]}" "$SSH_USER@$SSH_HOST" \
        "if [ -f '$APP_DIR/token' ]; then cat '$APP_DIR/token'; else echo $NO_TOKEN_MARKER; fi" \
        < /dev/null 2>&1)
    status=$?
    if [ "$status" -ne 0 ]; then
        if [ -n "$output" ]; then
            printf '%s\n' "$output" >&2
        fi
        die "reading $APP_DIR/token failed (ssh exit status $status)"
    fi
    output=${output%$'\n'}
    output=${output##*$'\n'}
    output=${output%$'\r'}
    if [ "$output" = "$NO_TOKEN_MARKER" ]; then
        return 1
    fi
    if [[ $output =~ ^[A-Za-z0-9_-]+$ ]]; then
        TOKEN=$output
        return 0
    fi
    die "unexpected content in $APP_DIR/token"
}

do_print_url() {
    local attempt=1
    while [ "$attempt" -le 15 ]; do
        if read_token; then
            break
        fi
        sleep 1
        attempt=$((attempt + 1))
    done
    [ -n "$TOKEN" ] \
        || die "the server did not write $APP_DIR/token (read $LOG_PATH on the console)"
    printf '\n'
    printf 'KNULLI WebDrop is installed and running on %s.\n' "$SSH_HOST"
    printf '\n'
    printf 'Open this address in a browser on your phone or PC:\n'
    printf '\n'
    printf '    http://%s:%s/?token=%s\n' "$SSH_HOST" "$PORT" "$TOKEN"
    printf '\n'
    if [ "$NO_TOOLS" = 1 ]; then
        printf 'No Tools entry was created (--no-tools).\n'
    else
        printf 'The console shows the same address under Tools > KNULLI WebDrop.\n'
    fi
    printf 'EmulationStation was not restarted: the new entry appears after its next\n'
    printf 'game list refresh.\n'
}

# --- uninstall steps --------------------------------------------------------

do_stop_service() {
    local script
    script=$(cat <<EOF
set -e
if [ -f "$SERVICE_PATH" ]; then
    sh "$SERVICE_PATH" stop
else
    echo "$SERVICE_PATH is not installed"
fi
EOF
)
    run_script "stopping the service" "$script"
}

do_disable_service() {
    local script
    script=$(cat <<EOF
set -e
command -v knulli-settings-get >/dev/null 2>&1 || { echo "knulli-settings-get not found on the console" >&2; exit 1; }
command -v knulli-settings-set >/dev/null 2>&1 || { echo "knulli-settings-set not found on the console" >&2; exit 1; }
current=\$(knulli-settings-get system.services 2>/dev/null || true)
new=""
for item in \$current; do
    if [ "\$item" != "$SERVICE_NAME" ]; then
        new="\${new:+\$new }\$item"
    fi
done
if [ "\$new" = "\$current" ]; then
    echo "system.services does not list $SERVICE_NAME"
else
    knulli-settings-set system.services "\$new"
    echo "system.services: \$new"
fi
EOF
)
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
    step "stop the service" do_stop_service
    step "remove $SERVICE_NAME from system.services" do_disable_service
    step "delete $SERVICE_PATH" do_delete_service
    step "delete $APP_DIR with its token and staging files" do_delete_app
    step "remove the Tools launcher, its icon and its gamelist.xml entry" do_remove_tools_entry
    if [ "$DRY_RUN" = 1 ]; then
        exit 0
    fi
    printf '\nknulli-webdrop was removed from %s.\n' "$SSH_HOST"
    printf 'EmulationStation was not restarted and the console was not rebooted.\n'
    exit 0
fi

step "create $APP_DIR on the console" do_create_app_dir
step "copy knulli_webdrop/, service/, tools/ and assets/ to $APP_DIR" do_rsync
step "install the user service $SERVICE_PATH" do_install_service
step "enable $SERVICE_NAME in system.services" do_enable_service
step "restart the service (or start it when stopped)" do_start_service
step "wait for the web app to answer on port $PORT" do_wait_for_server
if [ "$NO_TOOLS" = 0 ]; then
    step "add the Tools entry in the first existing folder among $TOOLS_FOLDERS" do_tools_entry
fi
step "read the token and print the address" do_print_url

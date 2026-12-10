#!/bin/bash
set -euo pipefail
#####################################################################
# Author    : Erik Dubois
# Website   : https://kiroproject.be
#####################################################################
#
#   DO NOT JUST RUN THIS. EXAMINE AND JUDGE. RUN AT YOUR OWN RISK.
#
#   Purpose:
#   - Test kiro-twm-tweak-tool against one real window manager on a test VM, in a nested X server (Xephyr)
#     beside the session that is already running, so that session is never touched.
#   - Starts the WM through its own Kiro login entry with a throw-away HOME, runtime dir and D-Bus session,
#     opens the tool with Ctrl+Alt+H, then lets vm_check.py set test values through the tool's modules,
#     read them back from the running WM, and put the packaged values back. Screenshots go to
#     /tmp/twmtt-shots/.
#   - Cleans up only what it started (processes of its own display or HOME, its Xephyr, its HOME, and
#     xorg-server-xephyr when it installed it).
#
#   Why: every WM page was first tested by hand-written one-off commands with click coordinates; this is
#   the repeatable version, safe to run while someone uses the VM.
#
#   Usage (on the VM, as the normal user, inside or next to a running X session):
#     ./vm-nested-test.sh <awesome|bspwm|chadwm|dusk|herbstluftwm|i3|leftwm|qtile>
#   Needs the kiro-<wm> package and kiro-twm-tweak-tool installed.
#
#####################################################################

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

#####################################################################
# Colors
#####################################################################
if command -v tput >/dev/null 2>&1 && [[ -t 1 ]]; then
    RED="$(tput setaf 1)"
    GREEN="$(tput setaf 2)"
    YELLOW="$(tput setaf 3)"
    BLUE="$(tput setaf 4)"
    CYAN="$(tput setaf 6)"
    RESET="$(tput sgr0)"
else
    RED="" GREEN="" YELLOW="" BLUE="" CYAN="" RESET=""
fi

#####################################################################
# Logging
#####################################################################
log_section() {
    echo
    echo "${GREEN}############################################################################${RESET}"
    echo "$1"
    echo "${GREEN}############################################################################${RESET}"
    echo
}

log_info() {
    echo
    echo "${BLUE}############################################################################${RESET}"
    echo "$1"
    echo "${BLUE}############################################################################${RESET}"
    echo
}

log_warn() {
    echo
    echo "${YELLOW}############################################################################${RESET}"
    echo "$1"
    echo "${YELLOW}############################################################################${RESET}"
    echo
}

log_error() {
    echo
    echo "${RED}############################################################################${RESET}"
    echo "$1"
    echo "${RED}############################################################################${RESET}"
    echo
}

log_success() {
    echo
    echo "${GREEN}############################################################################${RESET}"
    echo "$1"
    echo "${GREEN}############################################################################${RESET}"
    echo
}

#####################################################################
# Error handling
#####################################################################
on_error() {
    local lineno="$1"
    local cmd="$2"
    echo
    echo "${RED}ERROR on line ${lineno}: ${cmd}${RESET}"
    echo
    sleep 10
}

trap 'on_error "$LINENO" "$BASH_COMMAND"' ERR

#####################################################################
# Settings
#####################################################################
WM="${1:-}"
SHOTS="/tmp/twmtt-shots"
FAILURES=0
XEPHYR_PID=""
INSTALLED_XEPHYR=false
FOREIGN_HELPERS=""

# WM -> "login entry|config folders to seed (space separated)|WM process name"
declare -A WMS=(
    [awesome]="kiro-awesome-session|awesome|awesome"
    [bspwm]="kiro-bspwm-session|bspwm polybar|bspwm"
    [chadwm]="exec-chadwm|chadwm|chadwm"
    [dusk]="exec-dusk|dusk|dusk"
    [herbstluftwm]="kiro-hlwm-session|herbstluftwm polybar|herbstluftwm"
    [i3]="kiro-i3-session|i3|i3"
    [leftwm]="kiro-leftwm-session|leftwm|leftwm"
    [qtile]="kiro-qtile-session|qtile|qtile"
)

# Helpers each WM's autostart kills by name (killall/pkill), whoever started them: a nested run would take them
# from the live session too, so the test refuses to start while another session runs one of them.
declare -A KILLS=(
    [bspwm]="polybar"
    [chadwm]="bar.sh"
    [dusk]="dusk-status.sh"
    [herbstluftwm]="polybar"
    [leftwm]="sxhkd polybar"
)

#####################################################################
# Functions
#####################################################################
usage() {
    log_error "Usage: $(basename "$0") <${!WMS[*]}>"
    exit 1
}

# PIDs of my processes whose environment has the given exact line (DISPLAY=:N or HOME=...).
pids_with_env() {
    local line="$1" pid
    for pid in $(pgrep -u "$(id -u)"); do
        grep -qxF "$line" < <(tr '\0' '\n' 2>/dev/null < "/proc/${pid}/environ") && echo "$pid"
    done
    return 0
}

cleanup() {
    set +e
    trap - ERR
    log_section "Cleaning up the nested session on ${DISP:-?}"
    if [[ -n "${DISP:-}" ]]; then
        for _round in 1 2; do
            # shellcheck disable=SC2046
            kill $(pids_with_env "DISPLAY=${DISP}") $(pids_with_env "HOME=${TESTHOME}") 2>/dev/null
            sleep 1
        done
    fi
    if [[ -n "$XEPHYR_PID" ]]; then
        kill "$XEPHYR_PID" 2>/dev/null
        wait "$XEPHYR_PID" 2>/dev/null   # its display must be free before a next run picks it
    fi
    [[ -n "${TESTHOME:-}" && "$TESTHOME" == /tmp/twmtt-* ]] && rm -rf "$TESTHOME"
    if $INSTALLED_XEPHYR; then
        sudo pacman -Rns --noconfirm xorg-server-xephyr >/dev/null
    fi
    for pid in $FOREIGN_HELPERS; do
        if [[ ! -d "/proc/${pid}" ]]; then
            log_warn "A helper of another session (PID ${pid}) is gone; restart it there (log out and in)"
            FAILURES=$((FAILURES + 1))
        fi
    done
}

host_display() {
    # Xephyr needs a running X server to show its window in.
    if [[ -z "${DISPLAY:-}" ]]; then
        export DISPLAY=:0
    fi
    if [[ -z "${XAUTHORITY:-}" ]]; then
        local auth
        auth="$(ls -t /tmp/xauth_* 2>/dev/null | head -1 || true)"
        export XAUTHORITY="${auth:-$HOME/.Xauthority}"
    fi
    xdpyinfo >/dev/null 2>&1 || { log_error "No X server on ${DISPLAY}: log in on the VM first"; exit 1; }
}

free_display() {
    local n
    for n in 1 2 3 4 5 6 7 8 9; do
        [[ -e "/tmp/.X11-unix/X${n}" || -e "/tmp/.X${n}-lock" ]] || { echo ":${n}"; return 0; }
    done
    log_error "No free X display between :1 and :9"
    exit 1
}

check_helpers() {
    local name running
    for name in ${KILLS[$WM]:-}; do
        running="$(pgrep -x "$name" | tr '\n' ' ' || true)"
        if [[ -n "$running" ]]; then
            log_error "${WM}'s autostart kills every '${name}' of this user, and the running session uses one
(PID ${running}). Log that session into a WM without it (awesome, i3 or qtile) and run this again."
            exit 1
        fi
    done
    # Watched afterwards for every WM: a helper of the live session that disappears is reported.
    FOREIGN_HELPERS="$(pgrep -x 'sxhkd|polybar|bar.sh|dusk-status.sh' | tr '\n' ' ' || true)"
}

ensure_xephyr() {
    if ! command -v Xephyr >/dev/null; then
        log_info "Installing xorg-server-xephyr for the test (removed again at the end)"
        sudo pacman -S --needed --noconfirm xorg-server-xephyr >/dev/null
        INSTALLED_XEPHYR=true
    fi
}

seed_home() {
    local folder
    mkdir -p "${TESTHOME}/.config" "${TESTHOME}/run"
    chmod 700 "${TESTHOME}/run"
    for folder in $FOLDERS; do
        [[ -d "/etc/skel/.config/${folder}" ]] && cp -a "/etc/skel/.config/${folder}" "${TESTHOME}/.config/"
    done
    [[ -d "${TESTHOME}/.config/${FOLDERS%% *}" ]] || { log_error "No /etc/skel/.config/${FOLDERS%% *}: is kiro-${WM} installed?"; exit 1; }
}

nested_env() {
    NESTED=(env HOME="$TESTHOME" XDG_RUNTIME_DIR="${TESTHOME}/run" DISPLAY="$DISP" XAUTHORITY=''
            DESKTOP_SESSION="$WM" XDG_CURRENT_DESKTOP="$WM" XDG_SESSION_DESKTOP="$WM")
}

wm_running() {
    # Ask the nested X server whether a WM owns it (EWMH check window). Process names and /proc environ are not
    # reliable: qtile rewrites its process title and with it what /proc/<pid>/environ shows.
    grep -q "window id" < <(DISPLAY="$DISP" XAUTHORITY='' xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null)
}

start_session() {
    Xephyr "$DISP" -screen 1600x900 -ac -title "twmtt test: ${WM}" >/dev/null 2>&1 &
    XEPHYR_PID=$!
    local _try
    for _try in $(seq 1 20); do
        DISPLAY="$DISP" XAUTHORITY='' xdpyinfo >/dev/null 2>&1 && break
        sleep 0.5
    done
    DISPLAY="$DISP" XAUTHORITY='' xdpyinfo >/dev/null 2>&1 || { log_error "Xephyr did not start on ${DISP}"; return 1; }
    setsid -f "${NESTED[@]}" dbus-run-session "$ENTRY" >"${TESTHOME}/session.log" 2>&1
    for _try in $(seq 1 40); do
        wm_running && return 0
        sleep 1
    done
    cp "${TESTHOME}/session.log" "${SHOTS}/${WM}-session.log" 2>/dev/null || true
    log_error "${WM} did not start on ${DISP}; log copied to ${SHOTS}/${WM}-session.log. Processes on ${DISP}:
$(for pid in $(pids_with_env "DISPLAY=${DISP}"); do cat "/proc/${pid}/comm" 2>/dev/null; done | sort -u | tr '\n' ' ')"
    tail -20 "${TESTHOME}/session.log"
    FAILURES=$((FAILURES + 1))
    return 1
}

shot() {
    DISPLAY="$DISP" XAUTHORITY='' import -window root "${SHOTS}/${WM}-$1.png" 2>/dev/null || true
}

tool_running() {
    local pid
    for pid in $(pids_with_env "HOME=${TESTHOME}"); do
        grep -q "kiro-twm-tweak-tool" < <(tr '\0' ' ' 2>/dev/null < "/proc/${pid}/cmdline") && return 0
    done
    return 1
}

open_tool() {
    # The WM grabs its keys a few seconds after it appears (autostart first), so press again until it works.
    local _try
    for _try in $(seq 1 25); do
        (( _try % 5 == 1 )) && DISPLAY="$DISP" XAUTHORITY='' xdotool key --clearmodifiers ctrl+alt+h
        sleep 1
        if tool_running; then
            echo "PASS  Ctrl+Alt+H opens kiro-twm-tweak-tool"
            sleep 3
            shot tool
            return 0
        fi
    done
    echo "FAIL  Ctrl+Alt+H did not open kiro-twm-tweak-tool"
    FAILURES=$((FAILURES + 1))
}

wm_bus() {
    # The nested session's D-Bus address, read from the WM process (awesome-client and duskc talk over it).
    local pid comm
    for pid in $(pids_with_env "DISPLAY=${DISP}"); do
        comm="$(cat "/proc/${pid}/comm" 2>/dev/null)"
        if [[ "${comm%% *}" == "$PROC" ]]; then
            grep -m1 '^DBUS_SESSION_BUS_ADDRESS=' < <(tr '\0' '\n' 2>/dev/null < "/proc/${pid}/environ") || true
            return 0
        fi
    done
}

run_check() {
    local bus
    bus="$(wm_bus)"
    "${NESTED[@]}" ${bus:+"$bus"} python3 "${SCRIPT_DIR}/vm_check.py" "$WM" "$1" || FAILURES=$((FAILURES + 1))
    sleep 1
    shot "$1"
}

#####################################################################
# Main
#####################################################################
main() {
    [[ -n "$WM" && -n "${WMS[$WM]+set}" ]] || usage
    IFS='|' read -r ENTRY FOLDERS PROC <<< "${WMS[$WM]}"
    command -v "$ENTRY" >/dev/null || { log_error "${ENTRY} not found: install kiro-${WM} first"; exit 1; }
    TESTHOME="/tmp/twmtt-${WM}"
    rm -rf "$TESTHOME"
    mkdir -p "$SHOTS"

    host_display
    check_helpers
    DISP="$(free_display)"
    trap cleanup EXIT
    ensure_xephyr
    seed_home
    nested_env

    log_section "Nested ${WM} on ${DISP} (HOME ${TESTHOME})"
    start_session
    open_tool
    log_info "Apply test values"
    run_check apply
    log_info "Back to the packaged values"
    run_check defaults
    log_info "Display and Wallpaper"
    run_check screen

    if (( FAILURES > 0 )); then
        cp "${TESTHOME}/session.log" "${SHOTS}/${WM}-session.log" 2>/dev/null || true
        log_error "${WM}: ${FAILURES} failed step(s); screenshots in ${SHOTS}"
        exit 1
    fi
    log_success "$(basename "$0") done: ${WM} passed; screenshots in ${SHOTS}"
}

main "$@"

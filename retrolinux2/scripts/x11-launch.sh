#!/bin/sh
# Start an on-demand X11 session on the H700 framebuffer, run a command, and tear down cleanly.
set -eu

if [ "$#" -lt 1 ]; then
    echo "Usage: retro-x11-launch COMMAND [ARGS...]" >&2
    exit 2
fi

DISPLAY_NUM=${RETRO_X11_DISPLAY:-:0}
DISPLAY_ID=${DISPLAY_NUM#:}
XORG_BIN=${RETRO_XORG_BIN:-/usr/bin/Xorg}
OPENBOX_BIN=${RETRO_OPENBOX_BIN:-/usr/bin/openbox}
XSETROOT_BIN=${RETRO_XSETROOT_BIN:-/usr/bin/xsetroot}
HTTP_BRIDGE=${RETRO_HTTP_BRIDGE:-/usr/lib/retro-linux/http_socks_bridge.py}
IPHONE_STATUS=${RETRO_IPHONE_STATUS:-/run/iphone-internet-status}
HTTP_PROXY_PORT=${RETRO_HTTP_PROXY_PORT:-1083}
SOCKS_PORT=${RETRO_SOCKS_PORT:-1080}
USERDATA_DIR=${RETRO_USERDATA:-/userdata}
LOG_DIR=${RETRO_LOG_DIR:-$USERDATA_DIR/logs}
X11_SOCK_DIR=${RETRO_X11_SOCK_DIR:-/tmp/.X11-unix}

mkdir -p "$LOG_DIR"

XORG_PID=""
WM_PID=""
PROXY_PID=""

cleanup() {
    [ -n "$WM_PID" ] && kill "$WM_PID" 2>/dev/null || true
    [ -n "$PROXY_PID" ] && kill "$PROXY_PID" 2>/dev/null || true
    [ -n "$XORG_PID" ] && kill "$XORG_PID" 2>/dev/null || true
    [ -n "$XORG_PID" ] && wait "$XORG_PID" 2>/dev/null || true
    [ -w /sys/class/graphics/fb0/blank ] && echo 0 > /sys/class/graphics/fb0/blank 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# Start HTTP->SOCKS5 bridge when iPhone USB internet is active so X11 browsers work seamlessly.
if [ "$(cat "$IPHONE_STATUS" 2>/dev/null || true)" = "connected" ] && [ -f "$HTTP_BRIDGE" ]; then
    python3 "$HTTP_BRIDGE" >"$LOG_DIR/http-proxy.log" 2>&1 &
    PROXY_PID=$!
    export ALL_PROXY="socks5h://127.0.0.1:${SOCKS_PORT}"
    export all_proxy="socks5h://127.0.0.1:${SOCKS_PORT}"
    export HTTP_PROXY="http://127.0.0.1:${HTTP_PROXY_PORT}"
    export http_proxy="http://127.0.0.1:${HTTP_PROXY_PORT}"
    export HTTPS_PROXY="http://127.0.0.1:${HTTP_PROXY_PORT}"
    export https_proxy="http://127.0.0.1:${HTTP_PROXY_PORT}"
fi

# Start Xorg only if DISPLAY socket (e.g. Xvfb) is not already present.
if [ ! -S "$X11_SOCK_DIR/X${DISPLAY_ID}" ]; then
    if [ ! -x "$XORG_BIN" ]; then
        echo "Xorg server not installed ($XORG_BIN missing)." >&2
        exit 127
    fi
    mkdir -p "$X11_SOCK_DIR"
    VT_ARG=""
    [ -c /dev/tty1 ] && VT_ARG="vt01 -keeptty"
    # shellcheck disable=SC2086
    "$XORG_BIN" "$DISPLAY_NUM" $VT_ARG -nolisten tcp -noreset -allowMouseOpenFail \
        -verbose 6 -logverbose 6 -logfile "$LOG_DIR/Xorg.0.log" \
        >"$LOG_DIR/xorg.log" 2>&1 &
    XORG_PID=$!
    tries=0
    while [ ! -S "$X11_SOCK_DIR/X${DISPLAY_ID}" ]; do
        kill -0 "$XORG_PID" 2>/dev/null || {
            echo "Xorg exited prematurely:" >&2
            grep -E '\((EE|WW)\)' "$LOG_DIR/Xorg.0.log" 2>/dev/null | grep -v 'Fatal server\|no screens' | tail -n 6 >&2 || true
            echo "Pełny log: $LOG_DIR/Xorg.0.log" >&2
            exit 1
        }
        tries=$((tries + 1))
        [ "$tries" -lt 100 ] || {
            echo "Timed out waiting for Xorg on $DISPLAY_NUM" >&2
            exit 1
        }
        sleep 0.1
    done
fi

export DISPLAY="$DISPLAY_NUM"
export GDK_BACKEND=x11
export QT_QPA_PLATFORM=xcb
export SDL_VIDEODRIVER=x11
export PATH="${PATH:-/usr/sbin:/usr/bin:/sbin:/bin}"
if [ -z "${HOME:-}" ] || [ "$HOME" = "/" ]; then
    export HOME="$USERDATA_DIR/home"
fi
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
mkdir -p "$HOME" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME"

[ -x "$XSETROOT_BIN" ] && "$XSETROOT_BIN" -solid "#10121C" >/dev/null 2>&1 || true
if [ -x "$OPENBOX_BIN" ]; then
    "$OPENBOX_BIN" >"$LOG_DIR/openbox.log" 2>&1 &
    WM_PID=$!
    sleep 0.3
fi

"$@"

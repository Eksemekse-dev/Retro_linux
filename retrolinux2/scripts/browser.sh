#!/bin/sh
# Launch the Retro Linux X11 browser (NetSurf GTK by default, or user Chromium AppImage).
set -eu

HOME_DIR=${HOME:-/userdata/home}
USERDATA_DIR=${RETRO_USERDATA:-/userdata}
SD2_DIR=${RETRO_SD2:-/media/sd2}
START_URL=${1:-${RETRO_BROWSER_URL:-https://www.google.com}}
IPHONE_STATUS=${RETRO_IPHONE_STATUS:-/run/iphone-internet-status}
HTTP_PROXY_PORT=${RETRO_HTTP_PROXY_PORT:-1083}
mkdir -p "$HOME_DIR/.netsurf"

# Check if user placed a Chromium AppImage unless NetSurf was explicitly forced.
if [ "${RETRO_BROWSER:-auto}" != "netsurf" ]; then
    for dir in "$USERDATA_DIR/roms/appimage" "$USERDATA_DIR/apps" "$SD2_DIR/roms/appimage"; do
        [ -d "$dir" ] || continue
        for candidate in "$dir"/*[Cc]hromium*.AppImage "$dir"/*[Cc]hrome*.AppImage; do
            if [ -f "$candidate" ]; then
                proxy_flag=""
                if [ "$(cat "$IPHONE_STATUS" 2>/dev/null || true)" = "connected" ]; then
                    proxy_flag="--proxy-server=http://127.0.0.1:${HTTP_PROXY_PORT}"
                fi
                # shellcheck disable=SC2086
                exec /usr/bin/retro-run-app --confirm "$candidate" --no-sandbox $proxy_flag "$START_URL"
            fi
        done
    done
fi

NETSURF_BIN=""
for bin in "${RETRO_NETSURF_BIN:-}" /usr/bin/netsurf-gtk /usr/bin/netsurf-gtk2 /usr/bin/netsurf; do
    if [ -n "$bin" ] && [ -x "$bin" ]; then
        NETSURF_BIN=$bin
        break
    fi
done

if [ -z "$NETSURF_BIN" ]; then
    echo "Brak przeglądarki NetSurf ani Chromium AppImage." >&2
    exit 127
fi

CHOICES="$HOME_DIR/.netsurf/Choices"
# Write clean defaults while updating iPhone proxy toggle dynamically.
if [ "$(cat "$IPHONE_STATUS" 2>/dev/null || true)" = "connected" ]; then
    cat > "$CHOICES" <<EOF
homepage_url:$START_URL
http_proxy:1
http_proxy_host:127.0.0.1
http_proxy_port:$HTTP_PROXY_PORT
http_proxy_auth:0
enable_javascript:1
window_width:640
window_height:480
window_x:0
window_y:0
EOF
else
    cat > "$CHOICES" <<EOF
homepage_url:$START_URL
http_proxy:0
enable_javascript:1
window_width:640
window_height:480
window_x:0
window_y:0
EOF
fi

exec "$NETSURF_BIN" "$START_URL"

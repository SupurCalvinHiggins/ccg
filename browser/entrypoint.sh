#!/bin/sh
set -eu

mkdir -p /data
[ -f /volume/gocryptfs.conf ] || gocryptfs -init -q -scryptn 18 /volume
gocryptfs -nosyslog /volume /data
trap 'fusermount3 -u /data' EXIT

export XDG_RUNTIME_DIR=/tmp/xdg
mkdir -m 700 -p "$XDG_RUNTIME_DIR"

rm -f /data/.ccg-profile/Singleton*

out=/dev/null
[ "${DEBUG:-0}" = "1" ] && out=/dev/stdout
trap 'kill "$pid" 2>/dev/null' TERM INT
xpra start :100 \
    --start-child="chromium --no-sandbox --window-size=1280,720 --disable-dev-shm-usage --disable-gpu --disable-frame-rate-limit --user-data-dir=/data/.ccg-profile --app=${API_URL:-http://api:8080}" \
    --bind-tcp=0.0.0.0:10000 \
    --html=on \
    --daemon=no \
    --exit-with-children=yes \
    --exit-with-client=yes \
    --clipboard=yes \
    --dpi=96 \
    --resize-display=1920x1080 \
    --speaker=off \
    --microphone=off \
    --file-transfer=no \
    --open-url=no \
    --printing=no \
    --pulseaudio=no \
    --webcam=no \
    --notifications=no \
    --system-tray=no \
    --bell=no \
    --mdns=no \
    --refresh-rate=144 \
    --video-encoders=none \
    --encodings=jpeg,rgb \
    >"$out" 2>&1 &
pid=$!
{ wait "$pid" || wait "$pid" || true; } 2>/dev/null

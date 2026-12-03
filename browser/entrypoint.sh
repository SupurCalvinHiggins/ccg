#!/bin/sh
set -eu


quiet() {
    if [ "${DEBUG:-0}" = "1" ]; then
        "$@"
    else
        "$@" >/dev/null 2>&1
    fi
}

mkdir -p /data
[ -f /volume/gocryptfs.conf ] || gocryptfs -init -q -scryptn 18 /volume
gocryptfs -nosyslog /volume /data
trap 'fusermount3 -u /data' EXIT

export XDG_RUNTIME_DIR=/tmp/xdg
mkdir -m 700 -p "$XDG_RUNTIME_DIR"

(
    i=0
    while [ $i -lt 60 ]; do
        if nc -z 127.0.0.1 10000 2>/dev/null; then
            printf '@@CCG:READY@@\r\033[2K\n'
            break
        fi
        sleep 1
        i=$((i + 1))
    done
) &

quiet xpra start :100 \
    --start-child="chromium --no-sandbox --disable-dev-shm-usage --disable-gpu --disable-frame-rate-limit --user-data-dir=/tmp/chromium-profile --app=${API_URL:-http://api:8080}" \
    --bind-tcp=0.0.0.0:10000 \
    --html=on \
    --daemon=no \
    --exit-with-children=yes \
    --exit-with-client=yes \
    --clipboard=yes \
    --dpi=96 \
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
    || true

#!/bin/bash
# Shows the robot's face full screen in Chromium.
set -eu
cd "$(dirname "$0")/.."

port=$(.venv/bin/python -c 'import tomllib; print(tomllib.load(open("config.toml", "rb"))["server"]["port"])')
url="http://127.0.0.1:$port/"

# Chromium doesn't retry a page that failed to load, so wait for the server.
until curl --silent --fail --noproxy '*' --output /dev/null "$url"; do
    sleep 1
done

# A separate profile keeps this apart from normal browsing. password-store=basic
# avoids a password prompt, and hide-crash-restore-bubble the "Restore pages?"
# message after a power cut.
exec chromium \
    --kiosk \
    --user-data-dir="$HOME/.local/share/desk-robot-chromium" \
    --no-first-run \
    --noerrdialogs \
    --hide-crash-restore-bubble \
    --password-store=basic \
    --disable-component-update \
    --disable-pinch \
    --overscroll-history-navigation=0 \
    "$url?kiosk"

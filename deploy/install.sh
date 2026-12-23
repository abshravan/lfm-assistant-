#!/bin/bash
# Installs the robot on a Raspberry Pi. Needs the internet, once. Safe to run again.
#
#   deploy/install.sh              the robot, and its face on the screen after boot
#   deploy/install.sh --no-kiosk   the robot only
#   deploy/install.sh --remove     undo it, but keep this folder and the models
set -euo pipefail

DIR=$(cd "$(dirname "$0")/.." && pwd)
UNITS="$HOME/.config/systemd/user"
AUTOSTART="$HOME/.config/labwc/autostart"
MARK="# desk-robot"  # marks our line in the autostart file

die() { echo "ERROR: $*" >&2; exit 1; }
step() { echo; echo "== $*"; }

remove_autostart() {
    if [ -f "$AUTOSTART" ]; then
        sed -i "/$MARK\$/d" "$AUTOSTART"
    fi
}

install_unit() {
    sed "s|@DIR@|$DIR|g" "$DIR/deploy/$1" > "$UNITS/$1"
}

[ "$(id -u)" -ne 0 ] || die "Run this as your normal user, without sudo. It asks for sudo itself."

kiosk=yes
case "${1:-}" in
    "") ;;
    --no-kiosk) kiosk=no ;;
    --remove)
        systemctl --user disable --now desk-robot.service desk-robot-kiosk.service || true
        rm -f "$UNITS/desk-robot.service" "$UNITS/desk-robot-kiosk.service"
        systemctl --user daemon-reload
        remove_autostart
        echo "Removed. Automatic login is still on; change it with: sudo raspi-config"
        exit 0 ;;
    *) die "Unknown option $1. Use --no-kiosk or --remove." ;;
esac

step "Checking this computer"
[ "$(dpkg --print-architecture)" = arm64 ] || die "This needs the 64-bit Raspberry Pi OS."
. /etc/os-release
[ "${VERSION_ID%%.*}" -ge 13 ] || die "This needs Raspberry Pi OS based on Debian 13 (Trixie) or newer. \
You have ${PRETTY_NAME:-an unknown version}. The llama.cpp download doesn't run on older versions."
case "$DIR" in *[!A-Za-z0-9/._-]*) die "Move the project to a folder without spaces or special characters: $DIR" ;; esac
if [ ! -d "$DIR/models" ] && [ "$(df --output=avail -k "$DIR" | tail -1)" -lt 5000000 ]; then
    die "Not enough disk space. The installation needs 5 GB."
fi
echo "${PRETTY_NAME}, OK"

step "Installing system packages"
packages=(python3-venv libportaudio2 libgomp1 pipewire-alsa curl)
[ $kiosk = no ] || packages+=(chromium)
sudo apt-get update
sudo apt-get install -y "${packages[@]}"

step "Installing Python packages"
[ -x "$DIR/.venv/bin/python" ] || python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install --disable-pip-version-check -r "$DIR/requirements.txt"

step "Downloading llama.cpp and the models (2.5 GB)"
"$DIR/.venv/bin/python" "$DIR/scripts/download_models.py"

step "Setting up the robot service"
mkdir -p "$UNITS"
install_unit desk-robot.service
install_unit desk-robot-kiosk.service
systemctl --user daemon-reload
systemctl --user enable desk-robot.service
systemctl --user restart desk-robot.service

# The robot runs in the user's session, so that session has to start at boot.
step "Setting up the start after boot"
if command -v raspi-config > /dev/null; then
    if [ $kiosk = yes ]; then
        sudo raspi-config nonint do_boot_behaviour B4  # desktop, logged in
    else
        sudo loginctl enable-linger "$USER"            # session without anyone logged in
    fi
fi

remove_autostart
if [ $kiosk = yes ]; then
    mkdir -p "$(dirname "$AUTOSTART")"
    touch "$AUTOSTART"
    # raspi-config adds a swayidle line when screen blanking is on. Turn that off.
    sed -i '/swayidle/d' "$AUTOSTART"
    [ -z "$(tail -c 1 "$AUTOSTART")" ] || echo >> "$AUTOSTART"
    echo "(systemctl --user import-environment WAYLAND_DISPLAY DISPLAY XDG_SESSION_TYPE;" \
         "systemctl --user restart desk-robot-kiosk.service) & $MARK" >> "$AUTOSTART"
fi

step "Done"
echo "The robot is running. See what it does with: journalctl --user -u desk-robot -f"
if [ $kiosk = yes ]; then
    echo "Restart to see its face on the screen: sudo reboot"
fi

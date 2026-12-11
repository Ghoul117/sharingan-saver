#!/bin/sh
# Start the screensaver now and at every login.
# Usage: ./install.sh [style] [lead-seconds]     e.g. ./install.sh sasuke 120
set -eu
style=${1:-itachi}
lead=${2:-60}
dir=$(cd "$(dirname "$0")" && pwd)

case $style in itachi|sasuke|obito) ;; *) echo "style: itachi, sasuke or obito" >&2; exit 1 ;; esac
case $lead in ''|*[!0-9]*) echo "lead must be a number of seconds" >&2; exit 1 ;; esac

if ! /usr/bin/python3 -c 'import gi, cairo
gi.require_version("Gtk", "4.0"); gi.require_foreign("cairo")
from gi.repository import Gtk' 2>/dev/null; then
    echo "Missing libraries. On Ubuntu/Debian run:" >&2
    echo "  sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0" >&2
    exit 1
fi

mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/sharingan-saver.service" <<UNIT
[Unit]
Description=Mangekyo Sharingan idle screensaver
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 "$dir/sharingan.py" --daemon --style $style --lead $lead
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
UNIT

systemctl --user daemon-reload
systemctl --user enable sharingan-saver.service
systemctl --user restart sharingan-saver.service
echo "Installed: $style, opens $lead s before the screen blanks."

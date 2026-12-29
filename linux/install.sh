#!/bin/sh
# Installs Earshot for the current user on Linux Mint 22 (Cinnamon).
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
app="$HOME/.local/share/earshot"

echo "Installing system packages (asks for your password)..."
sudo apt-get update || echo "Couldn't refresh the package list; carrying on."
webkit=gir1.2-webkit2-4.1
apt-cache show "$webkit" >/dev/null 2>&1 || webkit=gir1.2-webkit2-4.0
sudo apt-get install -y python3-venv python3-gi python3-gi-cairo gir1.2-gtk-3.0 "$webkit" \
    gir1.2-ayatanaappindicator3-0.1 bluez pulseaudio-utils libxss1 libnotify-bin

mkdir -p "$app" "$HOME/.local/share/applications"
cp -r "$here"/*.py "$here"/*.png "$here"/ui "$here"/linux "$here"/licenses "$here"/LICENSE "$app"/
# The system Python, which has GTK and Bluetooth support.
/usr/bin/python3 -m venv --clear --system-site-packages "$app/venv"
"$app/venv/bin/pip" install -r "$app/linux/requirements.txt"

cat > "$HOME/.local/share/applications/earshot.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Earshot
Comment=Control realme Buds Air 7
Exec="$app/venv/bin/python" "$app/app_linux.py"
Icon=$app/app_logo.png
Categories=AudioVideo;Audio;
Terminal=false
DESKTOP

echo
echo "Done. Pair your buds in Bluetooth settings, then open Earshot from the menu."

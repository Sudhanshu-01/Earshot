#!/bin/sh
# Removes the app. Your settings stay in ~/.config/"Realme Buds Air 7".
rm -rf "$HOME/.local/share/earshot"
rm -f "$HOME/.local/share/applications/earshot.desktop" "$HOME/.config/autostart/earshot.desktop"

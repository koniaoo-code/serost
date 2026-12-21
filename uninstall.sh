#!/bin/sh
# Remove the bouncing cat prank files and launchers.
set -eu

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
DATA_DIR="$DATA_HOME/kot-prank"

DESKTOP_DIR=""
if command -v xdg-user-dir >/dev/null 2>&1; then
    DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || true)
fi
if [ -z "$DESKTOP_DIR" ] || [ "$DESKTOP_DIR" = "$HOME" ]; then
    if [ -d "$HOME/Desktop" ]; then
        DESKTOP_DIR="$HOME/Desktop"
    elif [ -d "$HOME/Рабочий стол" ]; then
        DESKTOP_DIR="$HOME/Рабочий стол"
    else
        DESKTOP_DIR="$HOME/Desktop"
    fi
fi

rm -f "$DESKTOP_DIR/Скидка_на_пиццу.pdf.desktop"
rm -f "$DATA_HOME/applications/skidka-na-piccu.desktop"
rm -rf "$DATA_DIR"
echo "Пранк удалён. Обои при необходимости смени вручную в настройках."

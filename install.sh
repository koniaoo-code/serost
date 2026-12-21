#!/bin/sh
# Installer for the bouncing cat prank (GNOME / KDE Plasma via XWayland).
set -eu

APP_DIR_NAME="kot-prank"
SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
DATA_DIR="$DATA_HOME/$APP_DIR_NAME"
APPS_DIR="$DATA_HOME/applications"
LAUNCHER_NAME="Скидка_на_пиццу.pdf.desktop"
APP_ENTRY_NAME="skidka-na-piccu.desktop"

if [ "$(id -u)" -eq 0 ]; then
    SUDO=""
elif command -v sudo >/dev/null 2>&1; then
    SUDO="sudo"
else
    SUDO=""
fi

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

python_has_pyside() {
    "$1" -c 'import PySide6.QtWidgets' >/dev/null 2>&1
}

find_python() {
    for candidate in python3 python; do
        path=$(command -v "$candidate" 2>/dev/null || true)
        if [ -n "$path" ] && python_has_pyside "$path"; then
            printf '%s\n' "$path"
            return 0
        fi
    done
    return 1
}

has_audio_player() {
    for player in ffplay pw-play paplay gst-play-1.0 mpv cvlc gst-launch-1.0; do
        if command -v "$player" >/dev/null 2>&1; then
            return 0
        fi
    done
    return 1
}

xbps_install() {
    if ! command -v xbps-install >/dev/null 2>&1; then
        return 1
    fi
    if [ "$(id -u)" -ne 0 ] && [ -z "$SUDO" ]; then
        echo "Для установки пакетов нужен root или sudo." >&2
        return 1
    fi
    $SUDO xbps-install -Sy "$@"
}

install_void_packages() {
    echo "Устанавливаю пакеты Void Linux: python3, python3-pyside6-gui, python3-pyside6-widgets, ffmpeg, xorg-server-xwayland..."
    xbps_install python3 python3-pyside6-gui python3-pyside6-widgets ffmpeg xorg-server-xwayland
}

mkdir -p "$DATA_DIR"
cp -f "$SRC_DIR/prank.py" "$SRC_DIR/kot.jpg" "$SRC_DIR/muz.m4a" "$SRC_DIR/uninstall.sh" "$SRC_DIR/README.txt" "$DATA_DIR/"
chmod 755 "$DATA_DIR/prank.py" "$DATA_DIR/uninstall.sh"

PYTHON_BIN=$(find_python || true)
AUDIO_OK=0
if has_audio_player; then
    AUDIO_OK=1
fi

if [ -z "$PYTHON_BIN" ]; then
    echo "PySide6 не найден, пробую установить зависимости..."
    install_void_packages || true
    PYTHON_BIN=$(find_python || true)
fi

if [ -z "$PYTHON_BIN" ]; then
    # Fallback for non-Void systems: isolated virtualenv with PySide6-Essentials.
    if command -v python3 >/dev/null 2>&1 && python3 -m venv "$DATA_DIR/venv" >/dev/null 2>&1; then
        if "$DATA_DIR/venv/bin/python" -m pip install --quiet --disable-pip-version-check PySide6-Essentials >/dev/null 2>&1; then
            PYTHON_BIN="$DATA_DIR/venv/bin/python"
        fi
    fi
fi

if [ -z "$PYTHON_BIN" ]; then
    echo "Не удалось подготовить PySide6. На Void Linux выполни вручную:" >&2
    echo "  sudo xbps-install -Sy python3 python3-pyside6-gui python3-pyside6-widgets ffmpeg xorg-server-xwayland" >&2
    echo "и запусти install.sh ещё раз." >&2
    exit 1
fi

if [ "$AUDIO_OK" -eq 0 ] && ! has_audio_player; then
    echo "Аудиоплеер не найден, пробую поставить ffmpeg..."
    xbps_install ffmpeg xorg-server-xwayland || true
fi
if ! has_audio_player; then
    echo "Внимание: ffplay/другой плеер не найден — окна запустятся без музыки." >&2
fi

write_launcher() {
    target="$1"
    cat > "$target" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Скидка_на_пиццу.pdf
Exec="$PYTHON_BIN" "$DATA_DIR/prank.py"
Path=$DATA_DIR
Icon=application-pdf
Terminal=false
StartupNotify=false
Categories=Office;
EOF
    chmod 755 "$target"
    if command -v gio >/dev/null 2>&1; then
        gio set "$target" metadata::trusted true >/dev/null 2>&1 || true
    fi
}

mkdir -p "$DESKTOP_DIR" "$APPS_DIR"
write_launcher "$DESKTOP_DIR/$LAUNCHER_NAME"
write_launcher "$APPS_DIR/$APP_ENTRY_NAME"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

echo "Готово."
echo "Ярлык на рабочем столе: $DESKTOP_DIR/$LAUNCHER_NAME"
echo "Также есть в меню приложений: Super → «Скидка»."
echo "Удалить: sh \"$DATA_DIR/uninstall.sh\""

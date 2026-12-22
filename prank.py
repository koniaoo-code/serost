#!/usr/bin/env python3
"""Serost: bouncing cat prank for Linux and Windows desktops."""

from __future__ import annotations

import argparse
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

# Mutter and KWin on Wayland do not let clients position windows, so force
# XWayland whenever an X display is available.
if os.environ.get("DISPLAY"):
    os.environ["QT_QPA_PLATFORM"] = "xcb"

from PySide6.QtCore import (
    QElapsedTimer,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QWidget

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent
IMAGE_PATH = BASE_DIR / "kot.jpg"
AUDIO_PATH = BASE_DIR / ("muz.wav" if os.name == "nt" else "muz.m4a")
if os.name == "nt":
    LOCK_PATH = Path(tempfile.gettempdir()) / "serost.lock"
else:
    LOCK_PATH = Path(f"/tmp/serost-{os.getuid()}.lock")

TITLE_HEIGHT = 34
CORNER_RADIUS = 12
BUTTON_DIAMETER = 22
BUTTON_GAP = 6
BUTTON_MARGIN_RIGHT = 8
TITLE_LEFT = 10
APP_ICON_SIZE = 16
APP_ICON_GAP = 6
CONTENT_TOP = TITLE_HEIGHT
FRAME_INTERVAL_MS = 16
DEFAULT_WINDOWS = 20
MAX_ACTIVE_WINDOWS = 48
# None means run until the process is killed.
DEFAULT_DURATION_S: float | None = None
DEFAULT_VOLUME = 80
DEFAULT_CRASH_S = 1.3
CAT_CURSOR_SIZE = 32
CAT_CURSOR_GAP = 18
SQUASH_TIME_S = 0.16

WINDOW_BG = QColor("#1b1e24")
TITLE_BG = QColor("#2b303b")
BORDER = QColor(0, 0, 0, 150)
SEPARATOR = QColor("#14171c")
TITLE_TEXT = QColor("#eef1f6")
BUTTON_GLYPH = QColor("#d5dae3")
CLOSE_HOVER = QColor("#c42b1c")
CRASH_BG = QColor("#1b1e24")
CRASH_ICON = QColor("#eef1f6")
CRASH_TEXT = QColor("#f4f5f7")
CRASH_SUBTEXT = QColor("#b9bfca")

TITLES = (
    "серость",
    "серость.jpg",
    "серость.png",
    "серость — Loupe",
    "серость (копия)",
    "серость_2",
    "серость_финальная.png",
    "СЕРОСТЬ.pdf",
    "серость.exe",
    "серость_важная.png",
    "серость_не_закрывай.jpg",
    "серость_ультра.png",
    "ещё_одна_серость",
    "серость.png (2)",
    "серость_десант.png",
    "серость_навсегда.jpg",
    "пушистая_серость.png",
    "серость_и_точка.png",
    "серость_финал_2.jpg",
    "серость.txt",
)


def _run_quiet(cmd: list[str], timeout: float = 15.0) -> bool:
    try:
        result = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def apply_kde_wallpaper(image_path: Path) -> bool:
    tool = shutil.which("plasma-apply-wallpaperimage")
    if tool and _run_quiet([tool, "-f", "preserveAspectCrop", str(image_path)]):
        return True

    qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
    if not qdbus:
        return False
    uri = image_path.as_uri().replace('"', '\\"')
    script = (
        "var d = desktops();"
        f'var image = "{uri}";'
        "for (var i = 0; i < d.length; i++) {"
        '  d[i].wallpaperPlugin = "org.kde.image";'
        '  d[i].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];'
        '  d[i].writeConfig("Image", image);'
        '  d[i].writeConfig("FillMode", 2);'
        "}"
    )
    return _run_quiet(
        [
            qdbus,
            "org.kde.plasmashell",
            "/PlasmaShell",
            "org.kde.PlasmaShell.evaluateScript",
            script,
        ]
    )


def apply_gnome_wallpaper(image_path: Path) -> bool:
    gsettings = shutil.which("gsettings")
    if not gsettings:
        return False
    uri = image_path.as_uri()

    def set_key(key: str, value: str) -> bool:
        return _run_quiet([gsettings, "set", "org.gnome.desktop.background", key, value], timeout=10.0)

    primary_ok = set_key("picture-uri", uri)
    if not primary_ok:
        return False
    set_key("picture-uri-dark", uri)
    set_key("picture-options", "zoom")
    return True


def apply_windows_wallpaper(image_path: Path) -> bool:
    try:
        import ctypes
        import winreg
        from ctypes import wintypes

        target = image_path.resolve()
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            try:
                wallpaper_dir = Path(local_app_data) / "serost"
                wallpaper_dir.mkdir(parents=True, exist_ok=True)
                stable_path = wallpaper_dir / "kot.jpg"
                if target != stable_path.resolve():
                    shutil.copyfile(target, stable_path)
                target = stable_path
            except OSError:
                target = image_path.resolve()

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Control Panel\Desktop",
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            winreg.SetValueEx(key, "WallpaperStyle", 0, winreg.REG_SZ, "10")
            winreg.SetValueEx(key, "TileWallpaper", 0, winreg.REG_SZ, "0")

        spi_setdeskwallpaper = 0x0014
        spif_updateinifile = 0x01
        spif_sendchange = 0x02
        set_wallpaper = ctypes.windll.user32.SystemParametersInfoW
        set_wallpaper.argtypes = [
            wintypes.UINT,
            wintypes.UINT,
            wintypes.LPWSTR,
            wintypes.UINT,
        ]
        set_wallpaper.restype = wintypes.BOOL
        result = set_wallpaper(
            spi_setdeskwallpaper,
            0,
            str(target),
            spif_updateinifile | spif_sendchange,
        )
        return bool(result)
    except Exception:
        return False


def apply_wallpaper(image_path: Path) -> None:
    if os.name == "nt":
        apply_windows_wallpaper(image_path)
        return
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    if "KDE" in desktop:
        if apply_kde_wallpaper(image_path):
            return
    if apply_gnome_wallpaper(image_path):
        return
    if "KDE" not in desktop:
        apply_kde_wallpaper(image_path)


def _set_parent_death_signal() -> None:
    """Ask Linux to terminate the audio child if the prank process is killed."""
    if not sys.platform.startswith("linux"):
        return
    try:
        import ctypes

        libc = ctypes.CDLL("libc.so.6", use_errno=True)
        pr_set_pdeathsig = 1
        libc.prctl(pr_set_pdeathsig, signal.SIGTERM)
    except Exception:
        pass


def start_audio(audio_path: Path, volume: int) -> subprocess.Popen | None:
    if not audio_path.is_file():
        return None
    cmd: list[str] | None = None
    ffplay = shutil.which("ffplay")
    if ffplay:
        cmd = [
            ffplay,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nodisp",
            "-autoexit",
            "-loop",
            "0",
            "-volume",
            str(volume),
            str(audio_path),
        ]
    elif shutil.which("pw-play"):
        cmd = [shutil.which("pw-play"), str(audio_path)]
    elif shutil.which("paplay"):
        cmd = [shutil.which("paplay"), str(audio_path)]
    elif shutil.which("gst-play-1.0"):
        cmd = [shutil.which("gst-play-1.0"), str(audio_path)]
    elif shutil.which("mpv"):
        cmd = [
            shutil.which("mpv"),
            "--no-video",
            "--really-quiet",
            "--no-terminal",
            "--loop=inf",
            str(audio_path),
        ]
    elif shutil.which("cvlc"):
        cmd = [
            shutil.which("cvlc"),
            "--play-and-exit",
            "--loop",
            "--intf",
            "dummy",
            "--quiet",
            str(audio_path),
        ]
    elif shutil.which("gst-launch-1.0"):
        cmd = [
            shutil.which("gst-launch-1.0"),
            "-q",
            "playbin",
            f"uri={audio_path.as_uri()}",
        ]
    if not cmd:
        return None
    try:
        return subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
            preexec_fn=_set_parent_death_signal if os.name != "nt" else None,
        )
    except OSError:
        return None


def stop_audio(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=1.5)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass
    except OSError:
        pass


def acquire_lock() -> int | None:
    try:
        fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:
        return None
    try:
        if os.name == "nt":
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    try:
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode())
    except OSError:
        pass
    return fd


def make_title_font(app_font: QFont) -> QFont:
    font = QFont(app_font)
    font.setPixelSize(13)
    font.setWeight(QFont.Weight.Medium)
    return font


def pick_title(index: int) -> str:
    title = TITLES[index % len(TITLES)]
    if index >= len(TITLES):
        title = f"{title} ({index // len(TITLES) + 1})"
    return title


class CrashOverlay(QWidget):
    def __init__(self, geometry: QRect, base_font: QFont) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.X11BypassWindowManagerHint
            | Qt.WindowType.Tool
        )
        super().__init__(None, flags)
        self.setGeometry(geometry)
        heading_px = max(20, min(38, round(geometry.width() / 42.0)))
        self._heading_font = QFont(base_font)
        self._heading_font.setPixelSize(heading_px)
        self._heading_font.setWeight(QFont.Weight.DemiBold)
        self._sub_font = QFont(base_font)
        self._sub_font.setPixelSize(max(12, round(heading_px * 0.48)))
        self._sub_font.setWeight(QFont.Weight.Normal)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = float(self.width())
        height = float(self.height())
        painter.fillRect(self.rect(), CRASH_BG)

        icon_w = min(width * 0.17, 230.0)
        icon_h = icon_w * 0.70
        stroke = max(3.0, icon_w * 0.024)
        stand_h = icon_h * 0.17
        head_h = QFontMetrics(self._heading_font).height()
        sub_h = QFontMetrics(self._sub_font).height()
        gap_icon = max(20.0, height * 0.05)
        gap_text = max(8.0, height * 0.012)
        total = icon_h + stand_h + gap_icon + head_h + gap_text + sub_h
        top = (height - total) * 0.46
        center_x = width / 2.0
        icon_rect = QRectF(center_x - icon_w / 2.0, top, icon_w, icon_h)

        icon_pen = QPen(CRASH_ICON, stroke)
        icon_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        icon_pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        painter.setPen(icon_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        radius = icon_w * 0.09
        painter.drawRoundedRect(icon_rect, radius, radius)

        eye_radius = icon_w * 0.026
        eye_y = icon_rect.top() + icon_h * 0.40
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(CRASH_ICON)
        painter.drawEllipse(QPointF(center_x - icon_w * 0.17, eye_y), eye_radius, eye_radius)
        painter.drawEllipse(QPointF(center_x + icon_w * 0.17, eye_y), eye_radius, eye_radius)

        frown = QPainterPath()
        frown_y = icon_rect.top() + icon_h * 0.72
        frown.moveTo(center_x - icon_w * 0.15, frown_y)
        frown.quadTo(center_x, icon_rect.top() + icon_h * 0.46, center_x + icon_w * 0.15, frown_y)
        painter.setPen(icon_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(frown)

        bottom = icon_rect.bottom()
        painter.drawLine(QPointF(center_x, bottom), QPointF(center_x, bottom + stand_h * 0.62))
        painter.drawLine(
            QPointF(center_x - icon_w * 0.20, bottom + stand_h),
            QPointF(center_x + icon_w * 0.20, bottom + stand_h),
        )

        text_top = top + icon_h + stand_h + gap_icon
        painter.setFont(self._heading_font)
        painter.setPen(CRASH_TEXT)
        painter.drawText(
            QRectF(0, text_top, width, head_h),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
            "Oh no! Something has gone wrong.",
        )
        painter.setFont(self._sub_font)
        painter.setPen(CRASH_SUBTEXT)
        painter.drawText(
            QRectF(0, text_top + head_h + gap_text, width, sub_h),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
            "A problem has occurred and the system can’t recover.",
        )
        painter.end()


class SerostBackdrop(QWidget):
    """Fullscreen grey cat photo shown behind the bouncing windows."""

    def __init__(self, source: QPixmap, geometry: QRect) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.X11BypassWindowManagerHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setGeometry(geometry)
        self._pixmap = source
        self._cache_key: tuple[int, int, float] | None = None
        self._scaled: QPixmap | None = None
        self._offset_x = 0.0
        self._offset_y = 0.0

    def _update_cache(self) -> None:
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dpr)
        if key == self._cache_key and self._scaled is not None:
            return
        target_w = max(1, round(self.width() * dpr))
        target_h = max(1, round(self.height() * dpr))
        scaled = self._pixmap.scaled(
            target_w,
            target_h,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        scaled.setDevicePixelRatio(dpr)
        scaled_w = scaled.width() / dpr
        scaled_h = scaled.height() / dpr
        self._scaled = scaled
        self._offset_x = (scaled_w - self.width()) / 2.0
        self._offset_y = (scaled_h - self.height()) * 0.2
        self._cache_key = key

    def paintEvent(self, event) -> None:
        self._update_cache()
        if self._scaled is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(QPointF(-self._offset_x, -self._offset_y), self._scaled)
        painter.end()


class CatCursor(QWidget):
    def __init__(self, source: QPixmap) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.X11BypassWindowManagerHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        super().__init__(None, flags)
        self.setFixedSize(CAT_CURSOR_SIZE, CAT_CURSOR_SIZE)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._pixmap = source.scaled(
            CAT_CURSOR_SIZE,
            CAT_CURSOR_SIZE,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._position = QPoint(-10000, -10000)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 9.0, 9.0)
        painter.setClipPath(path)
        image_x = (self.width() - self._pixmap.width()) / 2.0
        image_y = (self.height() - self._pixmap.height()) / 2.0
        painter.drawPixmap(QPointF(image_x, image_y), self._pixmap)
        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 210), 1.5))
        painter.drawRoundedRect(rect, 9.0, 9.0)
        painter.end()

    def follow(self, cursor_pos: QPoint, bounds: QRect) -> None:
        x = cursor_pos.x() + CAT_CURSOR_GAP
        y = cursor_pos.y() + CAT_CURSOR_GAP
        max_x = bounds.x() + bounds.width() - self.width()
        max_y = bounds.y() + bounds.height() - self.height()
        x = max(bounds.x(), min(max_x, x))
        y = max(bounds.y(), min(max_y, y))
        position = QPoint(round(x), round(y))
        if position != self._position:
            self._position = position
            self.move(position)


class CatWindow(QWidget):
    closed = Signal(object)

    def __init__(
        self,
        source: QPixmap,
        icon: QPixmap,
        title: str,
        width: int,
        title_font: QFont,
        x: float,
        y: float,
        vx: float,
        vy: float,
        gravity: float,
        min_bounce_speed: float,
        jump_rng: random.Random,
        unit: float = 1.0,
    ) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.X11BypassWindowManagerHint
            | Qt.WindowType.Tool
        )
        super().__init__(None, flags)
        self.title = title
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self._gravity = gravity
        self._min_bounce = min_bounce_speed
        self._jump_rng = jump_rng
        self._unit = unit
        self._jump_in = jump_rng.uniform(0.06, 0.38)
        self._squash = 0.0
        self._title_font = title_font
        self._icon = icon
        self._close_hover = False

        content_height = max(1, round(width * source.height() / source.width()))
        self._content_height = content_height
        self._scaled = source.scaled(
            width,
            content_height,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.resize(width, CONTENT_TOP + content_height)

        self._close_cx = width - BUTTON_MARGIN_RIGHT - BUTTON_DIAMETER / 2
        self._max_cx = self._close_cx - (BUTTON_DIAMETER + BUTTON_GAP)
        self._min_cx = self._max_cx - (BUTTON_DIAMETER + BUTTON_GAP)
        self._close_hit = QRect(round(self._close_cx - 12), 0, 24, TITLE_HEIGHT)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setWindowTitle("Кот")
        self.move(round(x), round(y))

    def _button_rect(self, cx: float) -> QRectF:
        top = (TITLE_HEIGHT - BUTTON_DIAMETER) / 2
        return QRectF(cx - BUTTON_DIAMETER / 2, top, BUTTON_DIAMETER, BUTTON_DIAMETER)

    def _paint_buttons(self, painter: QPainter) -> None:
        cy = TITLE_HEIGHT / 2
        if self._close_hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(CLOSE_HOVER)
            painter.drawEllipse(self._button_rect(self._close_cx))

        pen = QPen(BUTTON_GLYPH, 1.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        cx = self._min_cx
        painter.drawLine(QPointF(cx - 5, cy), QPointF(cx + 5, cy))

        cx = self._max_cx
        painter.drawRoundedRect(QRectF(cx - 4.5, cy - 4.5, 9, 9), 1, 1)

        cx = self._close_cx
        if self._close_hover:
            painter.setPen(QPen(QColor("#ffffff"), 1.6))
        painter.drawLine(QPointF(cx - 4.5, cy - 4.5), QPointF(cx + 4.5, cy + 4.5))
        painter.drawLine(QPointF(cx - 4.5, cy + 4.5), QPointF(cx + 4.5, cy - 4.5))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        width = self.width()
        height = self.height()
        frame = QRectF(0, 0, width, height)
        clip = QPainterPath()
        clip.addRoundedRect(frame, CORNER_RADIUS, CORNER_RADIUS)
        painter.setClipPath(clip)

        painter.fillRect(frame, WINDOW_BG)
        painter.fillRect(QRectF(0, 0, width, TITLE_HEIGHT), TITLE_BG)

        content_h = self._content_height
        squash = self._squash
        if squash > 0.0:
            target_w = width * (1.0 + 0.03 * squash)
            target_h = content_h * (1.0 - 0.065 * squash)
            target = QRectF(
                (width - target_w) / 2.0,
                CONTENT_TOP + content_h - target_h,
                target_w,
                target_h,
            )
        else:
            target = QRectF(0.0, CONTENT_TOP, width, content_h)
        source_rect = QRectF(0.0, 0.0, float(self._scaled.width()), float(self._scaled.height()))
        painter.drawPixmap(target, self._scaled, source_rect)

        painter.setPen(QPen(SEPARATOR, 1))
        painter.drawLine(QPointF(0, TITLE_HEIGHT - 0.5), QPointF(width, TITLE_HEIGHT - 0.5))

        painter.drawPixmap(TITLE_LEFT, (TITLE_HEIGHT - APP_ICON_SIZE) // 2, self._icon)

        painter.setFont(self._title_font)
        painter.setPen(TITLE_TEXT)
        metrics = QFontMetrics(self._title_font)
        text_left = TITLE_LEFT + APP_ICON_SIZE + APP_ICON_GAP
        text_right = int(self._min_cx - BUTTON_DIAMETER / 2) - 8
        text_width = max(0, text_right - text_left)
        elided = metrics.elidedText(self.title, Qt.TextElideMode.ElideRight, text_width)
        painter.drawText(
            QRectF(text_left, 0, text_width, TITLE_HEIGHT),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            elided,
        )

        self._paint_buttons(painter)

        painter.setClipping(False)
        border_path = QPainterPath()
        border_path.addRoundedRect(
            QRectF(0.5, 0.5, width - 1.0, height - 1.0),
            CORNER_RADIUS - 0.5,
            CORNER_RADIUS - 0.5,
        )
        painter.setPen(QPen(BORDER, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(border_path)
        painter.end()

    def _hard_jump(self) -> None:
        rng = self._jump_rng
        unit = self._unit
        self.x += rng.uniform(-40.0, 40.0) * unit
        if rng.random() < 0.5:
            self.y += rng.uniform(-70.0, -10.0) * unit
            self.vy = -rng.uniform(560.0, 1000.0) * unit
        else:
            self.y += rng.uniform(10.0, 70.0) * unit
            self.vy = rng.uniform(520.0, 920.0) * unit
        self.vx = rng.uniform(420.0, 920.0) * unit * rng.choice((-1.0, 1.0))
        self._squash = 1.0
        self._jump_in = rng.uniform(0.15, 0.56)

    def step(self, dt: float, bounds: QRect) -> None:
        min_x = float(bounds.x())
        min_y = float(bounds.y())
        max_x = max(min_x, float(bounds.x() + bounds.width() - self.width()))
        max_y = max(min_y, float(bounds.y() + bounds.height() - self.height()))

        self._jump_in -= dt
        if self._jump_in <= 0.0:
            self._hard_jump()

        self.x += self.vx * dt
        if self.x <= min_x:
            self.x = min_x
            self.vx = abs(self.vx) * self._jump_rng.uniform(0.95, 1.35)
            self.vy += self._jump_rng.uniform(-150.0, 150.0) * self._unit
        elif self.x >= max_x:
            self.x = max_x
            self.vx = -abs(self.vx) * self._jump_rng.uniform(0.95, 1.35)
            self.vy += self._jump_rng.uniform(-150.0, 150.0) * self._unit

        self.vy += self._gravity * dt
        self.y += self.vy * dt

        if self.y <= min_y:
            self.y = min_y
            if self.vy < 0.0:
                self.vy = -self.vy * self._jump_rng.uniform(0.8, 1.05)
        elif self.y >= max_y:
            self.y = max_y
            if self.vy > 0.0:
                self.vy = -max(
                    abs(self.vy) * self._jump_rng.uniform(0.98, 1.22),
                    self._min_bounce,
                )
                self.vx += self._jump_rng.uniform(-340.0, 340.0) * self._unit
                self._squash = 1.0

        if self._squash > 0.0:
            self._squash = max(0.0, self._squash - dt / SQUASH_TIME_S)
            self.update()
        self.move(round(self.x), round(self.y))

    def mousePressEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._close_hit.contains(event.position().toPoint())
        ):
            self.close()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        hover = self._close_hit.contains(event.position().toPoint())
        if hover != self._close_hover:
            self._close_hover = hover
            if hover:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.unsetCursor()
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._close_hover:
            self._close_hover = False
            self.unsetCursor()
            self.update()
        super().leaveEvent(event)

    def closeEvent(self, event) -> None:
        self.closed.emit(self)
        event.accept()


class Prank:
    def __init__(self, app: QApplication, opts: argparse.Namespace, lock_fd: int) -> None:
        self.app = app
        self.opts = opts
        self._lock_fd: int | None = lock_fd
        self.windows: list[CatWindow] = []
        self.audio_proc: subprocess.Popen | None = None
        self._audio_enabled = False
        self._crash: CrashOverlay | None = None
        self._backdrop: SerostBackdrop | None = None
        self._cursor: CatCursor | None = None
        self._finishing = False
        self._bounds = QRect()
        self._full_geometry = QRect()
        self._elapsed = QElapsedTimer()
        self._source: QPixmap | None = None
        self._icon: QPixmap | None = None
        self._title_font: QFont | None = None
        self._unit = 1.0
        self._width_scale = 1.0
        self._gravity = 950.0
        self._title_index = 0
        self._spawn_rng = random.Random(None if self.opts.seed is None else self.opts.seed + 1)

        self._physics_timer = QTimer()
        self._physics_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._physics_timer.setInterval(FRAME_INTERVAL_MS)
        self._physics_timer.timeout.connect(self._tick)

        self._end_timer = QTimer()
        self._end_timer.setSingleShot(True)
        self._end_timer.timeout.connect(self.finish)

    def start(self) -> None:
        screen = self.app.primaryScreen()
        if screen is not None:
            self._bounds = screen.availableGeometry()
            self._full_geometry = screen.geometry()
        if self.opts.crash_seconds > 0.0 and not self._full_geometry.isEmpty():
            self._crash = CrashOverlay(self._full_geometry, self.app.font())
            self._crash.show()
            self._crash.raise_()
            QTimer.singleShot(int(self.opts.crash_seconds * 1000), self._launch_show)
        else:
            self._launch_show()

    def _start_audio(self) -> None:
        if os.name == "nt":
            try:
                import winsound

                winsound.PlaySound(
                    str(AUDIO_PATH),
                    winsound.SND_FILENAME
                    | winsound.SND_ASYNC
                    | winsound.SND_LOOP
                    | winsound.SND_NODEFAULT,
                )
                self._audio_enabled = True
            except Exception:
                self._audio_enabled = False
            return
        self.audio_proc = start_audio(AUDIO_PATH, self.opts.volume)
        self._audio_enabled = self.audio_proc is not None

    def _stop_audio(self) -> None:
        if os.name == "nt":
            try:
                import winsound

                winsound.PlaySound(None, 0)
            except Exception:
                pass
        stop_audio(self.audio_proc)
        self.audio_proc = None

    def _launch_show(self) -> None:
        if self._finishing:
            return
        if self._crash is not None:
            self._crash.close()
            self._crash.deleteLater()
            self._crash = None

        if not self.opts.no_sound:
            self._start_audio()
        if not self.opts.no_wallpaper:
            apply_wallpaper(IMAGE_PATH)

        source = QPixmap(str(IMAGE_PATH))
        if not source.isNull() and not self._full_geometry.isEmpty():
            self._backdrop = SerostBackdrop(source, self._full_geometry)
            self._backdrop.show()
            self._backdrop.raise_()

        self._create_windows(source)
        for window in self.windows:
            window.show()
        if self.windows:
            self.windows[0].raise_()
            self.windows[0].activateWindow()
            self.windows[0].setFocus()

        if not self.opts.no_cat_cursor and not source.isNull():
            self._cursor = CatCursor(source)
            self._cursor.follow(QCursor.pos(), self._bounds)
            self._cursor.show()
            self._cursor.raise_()

        self._elapsed.start()
        self._physics_timer.start()
        if self.opts.duration is not None:
            self._end_timer.start(int(self.opts.duration * 1000))

    def _window_height(self, width: int) -> int:
        if self._source is None:
            return CONTENT_TOP + 1
        return CONTENT_TOP + max(1, round(width * self._source.height() / self._source.width()))

    def _create_window(self, x: float, y: float, width: int, rng: random.Random) -> CatWindow | None:
        if self._source is None or self._icon is None or self._title_font is None:
            return None
        bounds = self._bounds
        max_width = max(120, min(int(bounds.width() * 0.34), bounds.height() - CONTENT_TOP))
        width = max(120, min(width, max_width))
        height = self._window_height(width)
        max_x = max(float(bounds.x()), float(bounds.x() + bounds.width() - width))
        max_y = max(float(bounds.y()), float(bounds.y() + bounds.height() - height))
        x = min(max(float(x), float(bounds.x())), max_x)
        y = min(max(float(y), float(bounds.y())), max_y)

        hop = rng.uniform(260.0, 480.0) * self._unit
        vy = -math.sqrt(2.0 * self._gravity * hop) * rng.uniform(1.0, 1.15)
        vx = rng.uniform(290.0, 660.0) * self._unit * rng.choice((-1.0, 1.0))
        min_hop = rng.uniform(90.0, 220.0) * self._unit
        min_bounce = math.sqrt(2.0 * self._gravity * min_hop)

        window = CatWindow(
            source=self._source,
            icon=self._icon,
            title=pick_title(self._title_index),
            width=width,
            title_font=self._title_font,
            x=x,
            y=y,
            vx=vx,
            vy=vy,
            gravity=self._gravity,
            min_bounce_speed=min_bounce,
            jump_rng=random.Random(rng.getrandbits(32)),
            unit=self._unit,
        )
        self._title_index += 1
        window.closed.connect(self._on_window_closed)
        self.windows.append(window)
        return window

    def _create_windows(self, source: QPixmap) -> None:
        if self._bounds.isEmpty() or source.isNull():
            return
        bounds = self._bounds
        self._source = source
        self._icon = source.scaled(
            APP_ICON_SIZE,
            APP_ICON_SIZE,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._title_font = make_title_font(self.app.font())
        self._width_scale = max(0.75, min(1.25, bounds.width() / 1280.0))
        self._unit = max(0.6, bounds.height() / 800.0)
        self._gravity = 950.0 * self._unit

        rng = random.Random(self.opts.seed)
        count = self.opts.windows
        cols = max(1, int(math.ceil(math.sqrt(count * bounds.width() / max(1, bounds.height())))))
        rows = max(1, int(math.ceil(count / cols)))
        cells = [(col, row) for row in range(rows) for col in range(cols)]
        rng.shuffle(cells)

        for index in range(count):
            max_width = max(120, min(int(bounds.width() * 0.34), bounds.height() - CONTENT_TOP))
            width = int(min(max_width, max(150.0, rng.uniform(150.0, 310.0) * self._width_scale)))
            height = self._window_height(width)
            col, row = cells[index]
            frac_x = col / (cols - 1) if cols > 1 else 0.5
            frac_y = row / (rows - 1) if rows > 1 else 0.5
            max_x = max(0, bounds.width() - width)
            max_y = max(0, bounds.height() - height)
            jitter = 28.0 * self._width_scale
            x = min(max(rng.uniform(-jitter, jitter) + frac_x * max_x, 0.0), float(max_x))
            y = min(max(rng.uniform(-jitter, jitter) + frac_y * max_y, 0.0), float(max_y))
            self._create_window(bounds.x() + x, bounds.y() + y, width, rng)

    def _keep_audio_alive(self) -> None:
        if not self._audio_enabled or self._finishing or os.name == "nt":
            return
        if self.audio_proc is not None and self.audio_proc.poll() is None:
            return
        self.audio_proc = start_audio(AUDIO_PATH, self.opts.volume)
        if self.audio_proc is None:
            self._audio_enabled = False

    def _tick(self) -> None:
        dt = self._elapsed.restart() / 1000.0
        if dt <= 0.0:
            return
        if dt > 0.05:
            dt = 0.05
        for window in list(self.windows):
            window.step(dt, self._bounds)
        if self._cursor is not None:
            self._cursor.follow(QCursor.pos(), self._bounds)
        self._keep_audio_alive()

    def _spawn_replacements(self, center_x: float, center_y: float, count: int) -> None:
        if (
            self._source is None
            or self._icon is None
            or self._title_font is None
            or self._bounds.isEmpty()
        ):
            return
        room = MAX_ACTIVE_WINDOWS - len(self.windows)
        spawn_count = min(count, max(0, room))
        if spawn_count <= 0:
            return
        bounds = self._bounds
        max_width = max(120, min(int(bounds.width() * 0.34), bounds.height() - CONTENT_TOP))
        for _ in range(spawn_count):
            width = int(
                min(max_width, max(150.0, self._spawn_rng.uniform(150.0, 310.0) * self._width_scale))
            )
            height = self._window_height(width)
            x = center_x + self._spawn_rng.uniform(-90.0, 90.0) * self._width_scale - width / 2.0
            y = center_y + self._spawn_rng.uniform(-70.0, 70.0) * self._unit - height / 2.0
            window = self._create_window(x, y, width, self._spawn_rng)
            if window is None:
                continue
            window.show()
            window.raise_()

    def _on_window_closed(self, window: CatWindow) -> None:
        if window in self.windows:
            self.windows.remove(window)
        center_x = window.x + window.width() / 2.0
        center_y = window.y + window.height() / 2.0
        window.deleteLater()
        if self._finishing:
            return
        self._spawn_replacements(center_x, center_y, 2)

    def finish(self) -> None:
        if self._finishing:
            return
        self._finishing = True
        self._end_timer.stop()
        self._physics_timer.stop()
        self._audio_enabled = False
        self._stop_audio()
        if self._crash is not None:
            self._crash.close()
            self._crash.deleteLater()
            self._crash = None
        if self._backdrop is not None:
            self._backdrop.close()
            self._backdrop.deleteLater()
            self._backdrop = None
        if self._cursor is not None:
            self._cursor.close()
            self._cursor.deleteLater()
            self._cursor = None
        for window in list(self.windows):
            window.close()
        self.app.quit()

    def cleanup(self) -> None:
        self._end_timer.stop()
        self._physics_timer.stop()
        self._audio_enabled = False
        self._stop_audio()
        if self._backdrop is not None:
            self._backdrop.close()
            self._backdrop = None
        if self._lock_fd is not None:
            try:
                os.close(self._lock_fd)
            except OSError:
                pass
            self._lock_fd = None


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bouncing cat windows prank.")
    parser.add_argument(
        "--test",
        action="store_true",
        help="short quiet run (4 seconds, low volume, wallpaper untouched)",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="optional auto-stop time in seconds (default: run until killed)",
    )
    parser.add_argument("--volume", type=int, default=None, help="audio volume 0-100")
    parser.add_argument("--windows", type=int, default=DEFAULT_WINDOWS, help="window count")
    parser.add_argument("--no-wallpaper", action="store_true", help="do not change wallpaper")
    parser.add_argument("--no-sound", action="store_true", help="do not play audio")
    parser.add_argument("--no-crash", action="store_true", help="skip the fake crash screen")
    parser.add_argument(
        "--crash-seconds",
        type=float,
        default=None,
        help="fake crash screen duration in seconds (0 disables)",
    )
    parser.add_argument(
        "--no-cat-cursor",
        action="store_true",
        help="do not show the cat companion near the cursor",
    )
    parser.add_argument("--seed", type=int, default=None, help="random seed for layout")
    args = parser.parse_args(argv)

    if args.test:
        if args.duration is None:
            args.duration = 4.0
        if args.volume is None:
            args.volume = 12
        args.no_wallpaper = True
        if args.crash_seconds is None:
            args.crash_seconds = 0.9
    else:
        if args.duration is None:
            args.duration = DEFAULT_DURATION_S
        if args.volume is None:
            args.volume = DEFAULT_VOLUME
        if args.crash_seconds is None:
            args.crash_seconds = DEFAULT_CRASH_S

    if args.no_crash:
        args.crash_seconds = 0.0
    args.crash_seconds = max(0.0, min(10.0, float(args.crash_seconds)))
    if args.duration is not None:
        args.duration = max(1.0, min(86400.0, float(args.duration)))
    args.volume = max(0, min(100, int(args.volume)))
    args.windows = max(1, min(40, int(args.windows)))
    return args


def main(argv: list[str] | None = None) -> int:
    opts = parse_args(sys.argv[1:] if argv is None else argv)
    if not IMAGE_PATH.is_file():
        print(f"Missing image: {IMAGE_PATH}", file=sys.stderr)
        return 1
    lock_fd = acquire_lock()
    if lock_fd is None:
        return 0

    app = QApplication([sys.argv[0]])
    prank = Prank(app, opts, lock_fd)
    app.aboutToQuit.connect(prank.cleanup)
    handled_signals = [signal.SIGINT, signal.SIGTERM]
    if hasattr(signal, "SIGHUP"):
        handled_signals.append(signal.SIGHUP)
    for sig in handled_signals:
        signal.signal(sig, lambda *_: prank.finish())
    prank.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

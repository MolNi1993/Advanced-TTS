"""Hell/Dunkel/System-Design im Stil von Windows 11 (Fusion + eigene Palette), unter Linux genauso."""
from __future__ import annotations

import shutil
import subprocess
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

from .. import i18n, paths
from ..proc import run_hidden

ACCENT = "#3b6fd8"


def system_theme_label() -> str:
    return i18n.tr("Windows-Einstellung übernehmen") if sys.platform == "win32" else i18n.tr("Systemeinstellung übernehmen")


def system_is_dark() -> bool:
    try:
        hints = QGuiApplication.styleHints()
        scheme = hints.colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        except Exception:
            pass
    elif sys.platform == "linux":
        return _gtk_prefers_dark()
    return False


def _gtk_prefers_dark() -> bool:
    """Falls Qt nichts meldet (kein XDG-Portal): GTK-Einstellung von GNOME, Cinnamon, MATE, Xfce …"""
    exe = shutil.which("gsettings")
    if not exe:
        return False
    for key in ("color-scheme", "gtk-theme"):
        try:
            value = run_hidden([exe, "get", "org.gnome.desktop.interface", key], timeout=2).stdout.lower()
        except (OSError, subprocess.SubprocessError):
            return False
        if "prefer-dark" in value or value.strip().strip("'").endswith("-dark"):
            return True
    return False


def _accent() -> QColor:
    # Feste Markenfarbe (passt zum App-Symbol); die Windows-Akzentfarbe ist oft grau
    return QColor(ACCENT)
    if sys.platform == "win32":  # pragma: no cover - bewusst deaktiviert
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as k:
                v = winreg.QueryValueEx(k, "AccentColor")[0]  # ABGR
                r, g, b = v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF
                c = QColor(r, g, b)
                if c.lightness() > 40:
                    return c
        except Exception:
            pass
    return QColor(ACCENT)


def apply_theme(app: QApplication, mode: str) -> bool:
    """mode: system | light | dark. Liefert True, wenn dunkel."""
    dark = system_is_dark() if mode == "system" else mode == "dark"
    app.setStyle("Fusion")
    accent = _accent()
    p = QPalette()
    if dark:
        bg, base, alt, text, mid = "#202020", "#2b2b2b", "#323232", "#f0f0f0", "#3a3a3a"
        p.setColor(QPalette.Window, QColor(bg))
        p.setColor(QPalette.WindowText, QColor(text))
        p.setColor(QPalette.Base, QColor(base))
        p.setColor(QPalette.AlternateBase, QColor(alt))
        p.setColor(QPalette.ToolTipBase, QColor("#2b2b2b"))
        p.setColor(QPalette.ToolTipText, QColor(text))
        p.setColor(QPalette.Text, QColor(text))
        p.setColor(QPalette.Button, QColor("#2d2d2d"))
        p.setColor(QPalette.ButtonText, QColor(text))
        p.setColor(QPalette.BrightText, QColor("#ff6b6b"))
        p.setColor(QPalette.Mid, QColor(mid))
        p.setColor(QPalette.Dark, QColor("#1a1a1a"))
        p.setColor(QPalette.Light, QColor("#404040"))
        p.setColor(QPalette.PlaceholderText, QColor("#9a9a9a"))
        for grp in (QPalette.Disabled,):
            p.setColor(grp, QPalette.WindowText, QColor("#7a7a7a"))
            p.setColor(grp, QPalette.Text, QColor("#7a7a7a"))
            p.setColor(grp, QPalette.ButtonText, QColor("#7a7a7a"))
        border, hover, card = "#3c3c3c", "#353535", "#272727"
    else:
        bg, base, alt, text = "#f3f3f3", "#ffffff", "#f7f7f7", "#1b1b1b"
        p.setColor(QPalette.Window, QColor(bg))
        p.setColor(QPalette.WindowText, QColor(text))
        p.setColor(QPalette.Base, QColor(base))
        p.setColor(QPalette.AlternateBase, QColor(alt))
        p.setColor(QPalette.ToolTipBase, QColor("#ffffff"))
        p.setColor(QPalette.ToolTipText, QColor(text))
        p.setColor(QPalette.Text, QColor(text))
        p.setColor(QPalette.Button, QColor("#fbfbfb"))
        p.setColor(QPalette.ButtonText, QColor(text))
        p.setColor(QPalette.PlaceholderText, QColor("#8a8a8a"))
        for grp in (QPalette.Disabled,):
            p.setColor(grp, QPalette.WindowText, QColor("#a0a0a0"))
            p.setColor(grp, QPalette.Text, QColor("#a0a0a0"))
            p.setColor(grp, QPalette.ButtonText, QColor("#a0a0a0"))
        border, hover, card = "#d9d9d9", "#f0f0f0", "#fbfbfb"
    p.setColor(QPalette.Highlight, accent)
    p.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.Link, accent)
    app.setPalette(p)

    font = QFont(app.font())
    fams = i18n.font_families()
    if fams:
        font.setFamilies(fams)
    font.setPointSizeF(9.75)
    app.setFont(font)

    a = accent.name()
    ui = (paths.resource_dir() / "assets" / "ui").as_posix()
    tone, box = ("dark", "#7d828a") if dark else ("light", "#9aa0a8")
    a_hover = accent.lighter(115).name() if dark else accent.darker(108).name()
    app.setStyleSheet(
        f"""
        QWidget {{ font-size: 9.75pt; }}
        QGroupBox {{
            border: 1px solid {border}; border-radius: 8px; margin-top: 14px; padding: 10px 8px 8px 8px;
            background: {card}; font-weight: 600;
        }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
        QPushButton {{
            border: 1px solid {border}; border-radius: 6px; padding: 5px 12px; background: palette(button);
        }}
        QPushButton:hover {{ background: {hover}; }}
        QPushButton:disabled {{ color: {"#7a7a7a" if dark else "#a0a0a0"}; }}
        QPushButton#primary {{ background: {a}; color: white; border: 1px solid {a}; font-weight: 600; padding: 7px 18px; }}
        QPushButton#primary:hover {{ background: {a_hover}; }}
        QPushButton#primary:disabled {{ background: {border}; border-color: {border}; color: {"#8a8a8a" if dark else "#9a9a9a"}; }}
        QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit, QTableView, QTreeView, QListWidget {{
            border: 1px solid {border}; border-radius: 6px; padding: 3px; background: palette(base);
        }}
        QComboBox {{ padding: 4px 8px; min-height: 20px; }}
        QComboBox::drop-down {{ border: none; width: 22px; }}
        QComboBox::down-arrow {{ image: url("{ui}/down-{tone}.png"); width: 12px; height: 12px; }}
        QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 20px; border: none; margin-top: 2px; }}
        QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 20px; border: none; margin-bottom: 2px; }}
        QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url("{ui}/up-{tone}.png"); width: 10px; height: 10px; }}
        QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url("{ui}/down-{tone}.png"); width: 10px; height: 10px; }}
        QCheckBox {{ spacing: 8px; }}
        QCheckBox::indicator, QTableView::indicator {{ width: 14px; height: 14px; border: 1px solid {box}; border-radius: 4px; background: palette(base); }}
        QCheckBox::indicator:hover, QTableView::indicator:hover {{ border-color: {a}; }}
        QCheckBox::indicator:checked, QTableView::indicator:checked {{ background: {a}; border-color: {a}; image: url("{ui}/check.png"); }}
        QCheckBox::indicator:disabled, QTableView::indicator:disabled {{ border-color: {border}; }}
        QCheckBox::indicator:checked:disabled {{ background: {box}; border-color: {box}; }}
        QPlainTextEdit {{ padding: 6px; }}
        QTabWidget::pane {{ border: 1px solid {border}; border-radius: 8px; top: -1px; background: {card}; }}
        QTabBar::tab {{ padding: 7px 16px; border: none; margin-right: 2px; }}
        QTabBar::tab:selected {{ border-bottom: 2px solid {a}; font-weight: 600; }}
        QProgressBar {{ border: 1px solid {border}; border-radius: 6px; text-align: center; background: palette(base); min-height: 16px; }}
        QProgressBar::chunk {{ background: {a}; border-radius: 5px; }}
        QHeaderView::section {{ border: none; border-bottom: 1px solid {border}; padding: 5px; background: {card}; font-weight: 600; }}
        QSlider::groove:horizontal {{ height: 4px; background: {border}; border-radius: 2px; }}
        QSlider::sub-page:horizontal {{ background: {a}; border-radius: 2px; }}
        QSlider::handle:horizontal {{ background: {a}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
        QDialogButtonBox, QMessageBox {{ dialogbuttonbox-buttons-have-icons: 0; }}
        QMenu {{ border: 1px solid {border}; padding: 4px; }}
        QMenu::item {{ padding: 5px 24px; border-radius: 4px; }}
        QMenu::item:selected {{ background: {a}; color: white; }}
        QToolTip {{ border: 1px solid {border}; padding: 4px; }}
        QLabel#hint {{ color: palette(placeholder-text); }}
        QLabel#title {{ font-size: 13pt; font-weight: 600; }}
        """
    )
    if sys.platform == "win32":
        _set_titlebar_dark(app, dark)
    return dark


def _set_titlebar_dark(app: QApplication, dark: bool) -> None:
    app.setProperty("_dark_titlebar", dark)
    for w in app.topLevelWidgets():
        apply_titlebar(w, dark)


def apply_titlebar(widget, dark: bool | None = None) -> None:
    """Dunkle Titelleiste unter Windows 10/11 (DWMWA_USE_IMMERSIVE_DARK_MODE)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        if dark is None:
            dark = bool(QApplication.instance().property("_dark_titlebar"))
        hwnd = int(widget.winId())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass

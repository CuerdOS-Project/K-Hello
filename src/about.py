#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# about.py — Diálogo "Acerca de" para K-Hello (CuerdOS GNU/Linux)
#
# Basado en la plantilla genérica AboutDialog de CuerdOS Project.
# Usa el sistema de traducciones T() y QIcon.fromTheme() en lugar de emojis.
#
# Los colores se derivan de la paleta activa de Qt (QApplication.palette()),
# la misma que usa el resto de K-Hello, por lo que el diálogo sigue el modo
# claro/oscuro del sistema automáticamente, sin valores fijos.

import os

from PySide6.QtCore    import Qt, QUrl
from PySide6.QtGui     import (QPixmap, QIcon, QDesktopServices, QPalette, QColor)
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDialogButtonBox,
    QFrame,
)

from core import (
    APP_NAME, APP_VERSION, APP_WEBSITE,
    find_asset,
)
from translations import T
from theme import scaled_font, set_text_color
from widgets import PrimaryButton, tinted_icon


# ══════════════════════════════════════════════════════════════════════════════
# ── Helpers ───────────────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _readable_variant(color: QColor, on_light: bool) -> QColor:
    """Variante del acento con luminosidad legible como texto sobre el fondo."""
    h, s, _l, a = color.getHsl()
    if h == -1:
        s = 0
    fixed = QColor()
    fixed.setHsl(h if h != -1 else 0, s, 95 if on_light else 190, a)
    return fixed


def _hsep() -> QFrame:
    """Separador horizontal estándar del estilo."""
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    return line


def _app_logo() -> QPixmap | None:
    path = find_asset("k-hello.svg") or find_asset("cuerdos.svg")
    if path:
        from widgets import render_svg_pixmap
        pm = render_svg_pixmap(path, 80)
        if not pm.isNull():
            return pm
    return None


def _svg_icon(name: str, color: QColor, size: int = 18) -> QIcon:
    """Icono SVG propio (icons.py), teñido con el color indicado."""
    return tinted_icon(find_asset(name), color, size)


# ══════════════════════════════════════════════════════════════════════════════
# AboutDialog — todo sobre el fondo de la ventana, sin superficies propias
# ══════════════════════════════════════════════════════════════════════════════

class AboutDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle(T("about_title"))
        self.setFixedWidth(460)
        self.setModal(True)

        pal = self.palette()
        light_bg = pal.color(QPalette.ColorRole.Window).lightness() >= 128
        accent = _readable_variant(pal.color(QPalette.ColorRole.Highlight),
                                   on_light=light_bg)
        self.setWindowIcon(_svg_icon("info", accent, 32))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── Cabecera: logo, nombre y copyright ────────────────────────────
        head = QVBoxLayout()
        head.setContentsMargins(28, 24, 28, 16)
        head.setSpacing(2)

        logo_pm = _app_logo()
        if logo_pm:
            lbl_icon = QLabel()
            lbl_icon.setPixmap(logo_pm)
            lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            head.addWidget(lbl_icon)
            head.addSpacing(6)

        lbl_name = QLabel(APP_NAME)
        lbl_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_name.setFont(scaled_font(lbl_name.font(), 1.7, bold=True))
        head.addWidget(lbl_name)

        lbl_sub = QLabel("\u00a9 2026 CuerdOS Project")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_sub.setFont(scaled_font(lbl_sub.font(), 0.9))
        set_text_color(lbl_sub, accent)
        head.addWidget(lbl_sub)
        outer.addLayout(head)
        outer.addWidget(_hsep())

        # ── Filas de información ──────────────────────────────────────────
        info_rows = [
            ("tag",     T("about_version"),  APP_VERSION),
            ("license", T("about_license"),  "GNU GPL v3.0"),
            ("authors", T("about_authors"),  "CuerdOS Dev. Team"),
        ]
        body = QVBoxLayout()
        body.setContentsMargins(40, 16, 40, 16)
        body.setSpacing(10)

        label_width = self.fontMetrics().horizontalAdvance("M" * 10)
        for icon_name, label, value in info_rows:
            row = QHBoxLayout()
            row.setSpacing(12)
            lbl_i = QLabel()
            lbl_i.setPixmap(_svg_icon(icon_name, accent).pixmap(18, 18))
            row.addWidget(lbl_i)
            lbl_l = QLabel(label)
            lbl_l.setFont(scaled_font(lbl_l.font(), 1.0, bold=True))
            lbl_l.setMinimumWidth(label_width)
            lbl_v = QLabel(value)
            lbl_v.setWordWrap(True)
            row.addWidget(lbl_l)
            row.addWidget(lbl_v, 1)
            body.addLayout(row)

        app_desc = T("about_description")
        if app_desc:
            body.addSpacing(6)
            lbl_desc = QLabel(app_desc)
            lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_desc.setWordWrap(True)
            lbl_desc.setFont(scaled_font(lbl_desc.font(), 0.9, italic=True))
            lbl_desc.setForegroundRole(QPalette.ColorRole.PlaceholderText)
            body.addWidget(lbl_desc)
        outer.addLayout(body)
        outer.addWidget(_hsep())

        # ── Botones estándar ──────────────────────────────────────────────
        buttons = QDialogButtonBox()
        close_btn = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        close_btn.setText(T("about_close"))
        close_btn.setIcon(_svg_icon("close", pal.color(QPalette.ColorRole.ButtonText)))
        if APP_WEBSITE:
            web_btn = PrimaryButton(T("visit_website"))
            buttons.addButton(web_btn, QDialogButtonBox.ButtonRole.ActionRole)
            web_btn.setIcon(_svg_icon(
                "globe", pal.color(QPalette.ColorRole.HighlightedText)))
            web_btn.clicked.connect(
                lambda: QDesktopServices.openUrl(QUrl(APP_WEBSITE)))
        buttons.rejected.connect(self.accept)

        foot = QHBoxLayout()
        foot.setContentsMargins(24, 12, 24, 14)
        foot.addWidget(buttons)
        outer.addLayout(foot)

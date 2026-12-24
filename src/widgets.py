#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
widgets.py — Componentes Qt reutilizables de K-Hello.
"""

from __future__ import annotations

import threading

from shiboken6 import isValid

from translations import get_language
import os

from PySide6.QtCore import (Qt, QByteArray, QEvent, QTimer, QSize, QPoint, QPointF, QRectF, QSizeF, QVariantAnimation, QEasingCurve, QObject, Signal,
                            QPropertyAnimation, QObject)
from PySide6.QtGui import QRegion, QPainter, QPen, QColor, QPixmap, QPolygonF, QIcon, QPalette, QPainterPath, QLinearGradient, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QHBoxLayout, QApplication,
    QDialog, QFrame, QGraphicsOpacityEffect,
)

from core import (resources_need_attention, get_available_commands, launch_first_available, display_name_for, icon_for, launch_app,
                  find_asset, count_pending_updates, TOOL_CARD_ICONS)
from translations import T
from icons import is_icon_ref, svg_bytes
from theme import INSTALL_ACCENT, scaled_font, semantic_color, HOME_COLORS, HOME_FG_DARK, HOME_FG_LIGHT, HOME_LIGHT_BACKGROUNDS, HOME_HALO_COLOR, HOME_LOGO_PADDING


def _lerp_color(a: QColor, b: QColor, t: float) -> QColor:
    """Interpola linealmente entre dos QColor (t entre 0 y 1)."""
    t = max(0.0, min(1.0, t))
    return QColor(
        round(a.red()   + (b.red()   - a.red())   * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue()  + (b.blue()  - a.blue())  * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


# =============================================================================
# Fondo animado de montañas geométricas
# =============================================================================

class GeometricMountainsWidget(QWidget):
    """Fondo animado de montañas geométricas que se desplazan de izquierda a derecha."""

    _LAYERS = [
        (0.20, 0.07, [
            (0.00, 0.58, 0.17), (0.17, 0.82, 0.15), (0.33, 0.48, 0.16),
            (0.50, 0.92, 0.20), (0.65, 0.63, 0.14), (0.80, 0.77, 0.18),
            (0.95, 0.53, 0.13), (1.10, 0.87, 0.17), (1.25, 0.68, 0.15),
        ]),
        (0.50, 0.13, [
            (0.04, 0.52, 0.14), (0.21, 0.78, 0.17), (0.37, 0.43, 0.12),
            (0.53, 0.88, 0.19), (0.68, 0.58, 0.14), (0.83, 0.72, 0.16),
            (0.98, 0.47, 0.11), (1.13, 0.83, 0.18),
        ]),
        (0.90, 0.20, [
            (0.02, 0.62, 0.15), (0.20, 0.86, 0.21), (0.38, 0.48, 0.13),
            (0.56, 0.94, 0.23), (0.73, 0.57, 0.15), (0.89, 0.78, 0.19),
            (1.06, 0.43, 0.12), (1.22, 0.82, 0.20),
        ]),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAutoFillBackground(False)

        self._offset = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self.setMinimumHeight(160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def _tick(self):
        self._offset += 0.7
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            painter.end()
            return

        bg = self.palette().window().color()
        painter.fillRect(0, 0, w, h, bg)

        hl = self.palette().highlight().color()
        r, g, b = hl.red(), hl.green(), hl.blue()
        painter.setPen(Qt.PenStyle.NoPen)

        for speed, alpha, peaks in self._LAYERS:
            painter.setBrush(QColor(r, g, b, int(alpha * 255)))
            shift = (self._offset * speed) % w

            for tile in (-1, 0, 1):
                x_base = tile * w - shift
                for cx_f, ph_f, hw_f in peaks:
                    cx = cx_f * w + x_base
                    peak_y = h - ph_f * h * 0.88
                    hw = hw_f * w
                    painter.drawPolygon(QPolygonF([
                        QPointF(cx - hw, h),
                        QPointF(cx, peak_y),
                        QPointF(cx + hw, h),
                    ]))

        painter.end()


# =============================================================================
# Fondo estático abstracto para primer arranque
# =============================================================================

class StaticSceneWidget(QWidget):
    """Fondo estático con círculos superpuestos en el color highlight del sistema."""

    # (centro_x, centro_y, radio_x, radio_y, alpha) — todo en ratio relativo al widget
    _SHAPES = [
        (0.10, 1.00, 0.80, 0.80, 0.18),
        (0.85, 0.10, 0.60, 0.60, 0.12),
        (0.45, 0.55, 0.50, 0.50, 0.22),
        (-0.05, 0.35, 0.42, 0.42, 0.14),
        (0.92, 0.80, 0.38, 0.38, 0.16),
        (0.60, -0.05, 0.30, 0.30, 0.10),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAutoFillBackground(False)
        self.setMinimumHeight(160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            painter.end()
            return

        bg = self.palette().window().color()
        painter.fillRect(0, 0, w, h, bg)

        hl = self.palette().highlight().color()
        r, g, b = hl.red(), hl.green(), hl.blue()
        base = min(w, h)
        painter.setPen(Qt.PenStyle.NoPen)

        for cx_f, cy_f, rx_f, ry_f, alpha in self._SHAPES:
            cx = int(cx_f * w)
            cy = int(cy_f * h)
            rx = int(rx_f * base)
            ry = int(ry_f * base)
            painter.setBrush(QColor(r, g, b, int(alpha * 255)))
            painter.drawEllipse(cx - rx, cy - ry, rx * 2, ry * 2)

        painter.end()


# =============================================================================
# Chip / etiqueta tipo pastilla
# =============================================================================

class ChipLabel(QLabel):
    """Etiqueta tipo chip con fondo redondeado pintado sin CSS."""

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.palette().highlight().color()
        c.setAlpha(45)
        painter.setBrush(c)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 12, 12)
        painter.end()
        super().paintEvent(event)


# =============================================================================
# Imagen que se reescala manteniendo proporción
# =============================================================================

class ScalingImageLabel(QLabel):
    """QLabel que conserva el pixmap original y lo reescala dinámicamente
    al cambiar de tamaño, ocupando un porcentaje fijo del ancho disponible
    (manteniendo la proporción de aspecto)."""

    def __init__(self, scale_ratio: float = 0.7, parent=None):
        super().__init__(parent)
        self._raw_pixmap: QPixmap | None = None
        self._scale_ratio = scale_ratio
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setMinimumSize(1, 1)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_source_pixmap(self, pixmap: QPixmap):
        self._raw_pixmap = pixmap
        self._refresh_pixmap()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_pixmap()

    def _refresh_pixmap(self):
        if not self._raw_pixmap or self._raw_pixmap.isNull():
            return
        target_w = max(1, int(self.width() * self._scale_ratio))
        target_h = max(1, int(self.height() * self._scale_ratio))
        scaled = self._raw_pixmap.scaled(
            target_w, target_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)


# =============================================================================
# Botón de navegación de la barra lateral
# =============================================================================

class NavButton(QPushButton):
    """Botón checkable de la barra de navegación: icono simbólico (SVG)
    siempre visible, con texto solo cuando está activo/marcado."""

    def __init__(self, text: str, icon_path: str | None, parent=None):
        super().__init__(parent)
        self._label_text = text
        self._icon_path = icon_path
        self._syncing = False
        self.setCheckable(True)
        self.setFlat(True)
        self.setMinimumHeight(40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(self._sync_state)
        self._sync_state(False)

    def _sync_state(self, checked: bool):
        # Texto: solo visible cuando la pestaña está activa.
        self.setText(self._label_text if checked else "")

        # Icono: se retiñe según el color de texto que corresponda al
        # estado (resaltado si está activo, normal si no).
        if self._syncing:
            return
        self._syncing = True
        try:
            src = QApplication.palette()
            color = src.highlightedText().color() if checked else src.buttonText().color()
            pal = self.palette()
            pal.setColor(QPalette.ColorRole.ButtonText, color)
            self.setPalette(pal)
        finally:
            self._syncing = False

        if self._icon_path:
            icon = tinted_icon(self._icon_path, color, size=18)
            if not icon.isNull():
                self.setIcon(icon)
                self.setIconSize(QSize(18, 18))

    def changeEvent(self, event):
        if (event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange)
                and not self._syncing):
            self._sync_state(self.isChecked())
        super().changeEvent(event)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(1, 1, -1, -1)

        if self.isChecked():
            painter.setBrush(self.palette().highlight())
            painter.setPen(Qt.PenStyle.NoPen)
        elif self.underMouse():
            painter.setBrush(self.palette().midlight())
            pen = painter.pen()
            pen.setColor(self.palette().mid().color())
            pen.setWidth(1)
            painter.setPen(pen)
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            pen = painter.pen()
            pen.setColor(self.palette().mid().color())
            pen.setWidth(1)
            painter.setPen(pen)

        painter.drawRoundedRect(r, 7, 7)
        painter.end()
        super().paintEvent(event)


class GhostButton(QPushButton):
    """Botón secundario: fondo neutro translúcido y borde fino, sin color
    vibrante. Al pasar el cursor se ilumina el borde con el color de énfasis
    y sube ligeramente el relleno. Todo sale de la paleta (sin QSS)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self._radius = 12.0
        self._hover = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_value)

    def _on_value(self, v):
        self._hover = v
        self.update()

    def _go(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, e):
        self._go(1.0); super().enterEvent(e)

    def leaveEvent(self, e):
        self._go(0.0); super().leaveEvent(e)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        fg = pal.color(QPalette.ColorRole.WindowText)
        hl = pal.color(QPalette.ColorRole.Highlight)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        fill = QColor(fg); fill.setAlpha(round(14 + 14 * self._hover))
        edge = _lerp_color(QColor(fg.red(), fg.green(), fg.blue(), 56),
                           QColor(hl.red(), hl.green(), hl.blue(), 230), self._hover)
        if not self.isEnabled():
            fill.setAlpha(8); edge.setAlpha(30)
        p.setPen(QPen(edge, 1.2 if self._hover > 0.5 else 1))
        p.setBrush(fill)
        p.drawRoundedRect(r, self._radius, self._radius)
        p.end()
        if not getattr(self, "_hide_text", False):   # juice.py anima el texto
            super().paintEvent(event)


def make_card(
    svg_path: str | None,
    theme_icon: str,
    title: str,
    desc: str,
    callback,
    enabled: bool = True,
    min_size: tuple[int, int] = (180, 160),
    icon_size: int = 52,
        tint: bool = False,
    tint_color: QColor | None = None,
    accent: bool = False,
    ghost: bool = False,
) -> QPushButton:
    """Tarjeta genérica reutilizable: icono + título + descripción.

    Si ``tint`` es True, ``svg_path`` se trata como un icono simbólico
    monocromo (igual que los de la barra lateral) y se retiñe con el
    color de texto actual de la paleta, de forma que se adapta solo
    al pasar de tema claro a oscuro (o viceversa). Pasa ``tint_color``
    para forzar un color de retinte concreto (p. ej. blanco sobre una
    tarjeta con fondo de acento propio) en lugar del de la paleta."""
    import os

    btn = AccentButton() if accent else (GhostButton() if ghost else QPushButton())
    btn.setEnabled(enabled)
    btn.setMinimumSize(*min_size)
    btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    btn.clicked.connect(callback)

    # Sin alignment global: así los textos usan todo el ancho de la tarjeta
    # (si no, las etiquetas se ajustan a su sizeHint y parten la línea).
    # El centrado vertical se logra con estiramientos arriba y abajo.
    lay = QVBoxLayout(btn)
    lay.setContentsMargins(14, 8, 14, 8)
    lay.setSpacing(6)
    lay.addStretch(1)

    icon_lbl = QLabel()
    icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_lbl.setObjectName("cardIcon")
    pix = None
    if _svg_exists(svg_path):
        if tint:
            color = tint_color or btn.palette().windowText().color()
            icon = tinted_icon(svg_path, color, size=icon_size)
            if not icon.isNull():
                pix = icon.pixmap(QSize(icon_size, icon_size))
        else:
            pix = render_svg_pixmap(svg_path, icon_size)
    if pix is None or pix.isNull():
        icon = QIcon.fromTheme(theme_icon)
        if not icon.isNull():
            pix = icon.pixmap(QSize(icon_size, icon_size))
    if pix and not pix.isNull():
        icon_lbl.setPixmap(pix)
    lay.addWidget(icon_lbl)

    title_lbl = QLabel(title)
    title_lbl.setObjectName("cardTitle")
    title_lbl.setFont(scaled_font(title_lbl.font(), 1.25, bold=True))
    title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    title_lbl.setWordWrap(True)
    lay.addWidget(title_lbl)

    desc_lbl = QLabel(desc)
    desc_lbl.setObjectName("cardDesc")
    desc_lbl.setWordWrap(True)
    desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    desc_lbl.setFont(scaled_font(desc_lbl.font(), 0.85))
    if accent:
        for lbl in (title_lbl, desc_lbl):
            _p = lbl.palette()
            for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
                _p.setColor(role, QColor(INSTALL_ACCENT["text"]))
            lbl.setPalette(_p)
    else:
        desc_lbl.setForegroundRole(QPalette.ColorRole.PlaceholderText)
    lay.addWidget(desc_lbl)
    lay.addStretch(1)

    return btn


def set_card_text(btn: QPushButton, title: str, desc: str):
    """Actualiza el texto de una tarjeta creada con make_card() sin reconstruirla."""
    for child in btn.findChildren(QLabel):
        if child.objectName() == "cardTitle":
            child.setText(title)
        elif child.objectName() == "cardDesc":
            child.setText(desc)


# =============================================================================
# Selector de aplicación para las tarjetas de "Herramientas"
# =============================================================================

class ToolPickerDialog(QDialog):
    """Miniventana que se muestra al pulsar una tarjeta de herramienta cuando
    hay más de una aplicación disponible para esa acción. Las opciones
    recomendadas (yl-soft / kontrol) siempre aparecen primero porque
    `available` ya llega ordenado así desde get_available_commands()."""

    def __init__(self, title: str, available: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        hint = QLabel(T("tool_picker_hint"))
        hint.setWordWrap(True)
        hint.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        layout.addWidget(hint)

        from core import _binary_id
        for cmd in available:
            binary = _binary_id(cmd)
            btn = QPushButton(display_name_for(binary))
            btn.setMinimumHeight(36)
            icon = icon_for(binary)
            if not icon.isNull():
                btn.setIcon(icon)
                btn.setIconSize(QSize(20, 20))
            btn.clicked.connect(lambda checked=False, c=cmd: self._launch_and_close(c))
            layout.addWidget(btn)

        cancel_btn = QPushButton(T("tool_picker_cancel"))
        cancel_btn.clicked.connect(self.reject)
        layout.addSpacing(4)
        layout.addWidget(cancel_btn)

    def _launch_and_close(self, cmd):
        launch_app(cmd)
        self.accept()


# =============================================================================
# Nueva página de Inicio — botones de color, logo e imágenes de personajes
# =============================================================================

def home_button_colors(color_key: str) -> tuple[QColor, QColor]:
    """Devuelve (color_fondo, color_frente) para un botón de la página de
    Inicio: el color de frente (icono/texto) se elige automáticamente
    según lo claro/oscuro que sea el fondo, para mantener el contraste."""
    bg_hex = HOME_COLORS.get(color_key, HOME_COLORS["navy"])
    bg = QColor(bg_hex)
    fg = QColor(HOME_FG_DARK if color_key in HOME_LIGHT_BACKGROUNDS else HOME_FG_LIGHT)
    return bg, fg


def _display_dpr() -> float:
    """Devuelve el devicePixelRatio de la pantalla principal, o 1.0 si no
    hay ninguna disponible todavía (p. ej. durante los tests)."""
    screen = QApplication.primaryScreen()
    return screen.devicePixelRatio() if screen else 1.0


def _svg_exists(ref: str | None) -> bool:
    """True si ``ref`` es un icono interno (icons.py) o un SVG en disco."""
    return bool(ref) and (is_icon_ref(ref) or os.path.isfile(ref))


def _svg_renderer(ref: str) -> QSvgRenderer:
    if is_icon_ref(ref):
        return QSvgRenderer(QByteArray(svg_bytes(ref)))
    return QSvgRenderer(ref)


def render_svg_pixmap(svg_path: str, size: int, dpr: float | None = None) -> QPixmap:
    """Renderiza un SVG vectorialmente al tamaño físico de destino (tamaño
    lógico x devicePixelRatio) usando QSvgRenderer.

    Cargar un SVG con ``QPixmap(svg_path)`` lo rasteriza una sola vez a su
    tamaño intrínseco (normalmente pequeño, p. ej. 24x24, el viewBox del
    archivo) y cualquier reescalado posterior amplía ese resultado ya
    pixelado, dando iconos borrosos. Renderizando directamente al tamaño
    final -y a la resolución física de la pantalla en HiDPI- el icono
    sale nítido a cualquier tamaño."""
    if not _svg_exists(svg_path):
        return QPixmap()
    renderer = _svg_renderer(svg_path)
    if not renderer.isValid():
        return QPixmap()
    dpr = dpr if dpr is not None else _display_dpr()
    side = max(1, round(size * dpr))
    pixmap = QPixmap(side, side)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def tinted_icon(svg_path: str, color: QColor, size: int = 22) -> QIcon:
    """Carga un SVG monocromo (dibujado en negro) y lo retiñe del color
    indicado, para que un mismo icono simbólico sirva sobre cualquiera de
    los cinco colores de la paleta de la página de Inicio."""
    if not _svg_exists(svg_path):
        return QIcon()
    src = render_svg_pixmap(svg_path, size)
    if src.isNull():
        return QIcon()
    tinted = QPixmap(src.size())
    tinted.setDevicePixelRatio(src.devicePixelRatio())
    tinted.fill(Qt.GlobalColor.transparent)
    painter = QPainter(tinted)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.drawPixmap(0, 0, src)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(tinted.rect(), color)
    painter.end()
    return QIcon(tinted)


class AccentButton(QPushButton):
    """Botón con el color de acento de "Instalar" (INSTALL_ACCENT), pintado
    con QPainter en lugar de QSS. Admite icono + texto propios o hijos
    (como las tarjetas de make_card). Hover, pressed y disabled se
    resuelven aquí con colores QColor definidos en theme.py."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._radius = 12.0

    def _fg_color(self) -> QColor:
        return QColor(INSTALL_ACCENT["text"])

    def _border_color(self) -> QColor:
        return QColor(INSTALL_ACCENT["border"] if self.isEnabled()
                      else INSTALL_ACCENT["disabled"])

    def _bg_color(self) -> QColor:
        if not self.isEnabled():
            return QColor(INSTALL_ACCENT["disabled"])
        if self.isDown():
            return QColor(INSTALL_ACCENT["pressed"])
        if self.underMouse():
            return QColor(INSTALL_ACCENT["hover"])
        return QColor(INSTALL_ACCENT["base"])

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setBrush(self._bg_color())
        painter.setPen(QPen(self._border_color(), 1))
        painter.drawRoundedRect(rect, self._radius, self._radius)

        text = "" if getattr(self, "_hide_text", False) else self.text()
        if text:  # modo botón: icono + texto centrados
            fg = self._fg_color()
            if not self.isEnabled():
                fg.setAlphaF(0.5)
            painter.setPen(fg)
            fm = painter.fontMetrics()
            icon = self.icon()
            isz = self.iconSize().width() if not icon.isNull() else 0
            gap = 6 if isz else 0
            total = isz + gap + fm.horizontalAdvance(text)
            x = (self.width() - total) / 2
            if isz:
                mode = QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled
                icon.paint(painter, int(x), (self.height() - isz) // 2, isz, isz,
                           Qt.AlignmentFlag.AlignCenter, mode)
            painter.drawText(QPointF(x + isz + gap,
                                     (self.height() + fm.ascent() - fm.descent()) / 2),
                             text)
        painter.end()

    def sizeHint(self) -> QSize:
        if not self.text():
            return super().sizeHint()
        fm = self.fontMetrics()
        isz = self.iconSize().width() if not self.icon().isNull() else 0
        w = fm.horizontalAdvance(self.text()) + isz + (6 if isz else 0) + 32
        return QSize(w, max(fm.height() + 14, 30))

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()


class PrimaryButton(AccentButton):
    """Botón primario con el color Highlight de la paleta activa, pintado
    con QPainter (sin QSS). Sigue el tema claro/oscuro y de acento."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._radius = 5.0

    def _fg_color(self) -> QColor:
        return self.palette().color(QPalette.ColorRole.HighlightedText)

    def _border_color(self) -> QColor:
        hl = self.palette().color(QPalette.ColorRole.Highlight)
        return hl.darker(125) if self.isEnabled() else self.palette().color(QPalette.ColorRole.Mid)

    def _bg_color(self) -> QColor:
        pal = self.palette()
        hl = pal.color(QPalette.ColorRole.Highlight)
        if not self.isEnabled():
            return pal.color(QPalette.ColorRole.Midlight)
        if self.isDown():
            return hl.darker(115)
        if self.underMouse():
            return hl.lighter(110)
        return hl

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self.update()
        super().changeEvent(event)


class HomeActionButton(QPushButton):
    """Botón de acción de color plano con icono simbólico + etiqueta,
    usado en las columnas izquierda/derecha de la nueva página de Inicio.
    El color no depende del tema del sistema (paleta fija de la marca)."""

    def __init__(self, text: str, svg_icon_path: str, color_key: str = "", parent=None):
        super().__init__(text, parent)
        # color_key se conserva por compatibilidad, pero ya no se usa: el
        # color sale del énfasis (Highlight) de la paleta activa de Qt.
        self._svg_path = svg_icon_path
        self._label = text
        self._icon_only = False
        self._scale = self._font_scale = 1.0
        self.setAccessibleName(text)
        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(56)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setIconSize(QSize(22, 22))
        self._apply_palette_colors()

        self.setFont(scaled_font(self.font(), 1.1, bold=True))

        self._hover = False
        # Animación suave del realce al pasar/quitar el ratón (en vez del
        # cambio instantáneo de color anterior).
        self._hover_progress = 0.0
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover_value)

    def _apply_palette_colors(self):
        pal = self.palette()
        self._bg = pal.color(QPalette.ColorRole.Highlight)
        self._fg = pal.color(QPalette.ColorRole.HighlightedText)
        self._updating_palette = True
        pal.setColor(QPalette.ColorRole.ButtonText, self._fg)
        self.setPalette(pal)
        self._updating_palette = False
        icon = tinted_icon(self._svg_path, self._fg, self.iconSize().width())
        self.setIcon(icon if not icon.isNull() else QIcon())

    def changeEvent(self, event):
        # Seguir al instante los cambios de tema o de color de énfasis.
        if (event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange)
                and not getattr(self, "_updating_palette", True)):
            self._apply_palette_colors()
        super().changeEvent(event)

    def sizeHint(self) -> QSize:
        # Con QSizePolicy.Fixed en vertical, el layout usa sizeHint() tal
        # cual (ignora setMinimumHeight), así que hay que fijar aquí la
        # altura real deseada del botón para que no se comprima.
        if self._icon_only:
            return QSize(round(72 * self._scale), round(76 * self._scale))
        hint = super().sizeHint()
        return QSize(max(hint.width(), 160), 56)

    def shout(self) -> str:
        """El nombre del botón, como exclamación para juice.py."""
        label = self._label.strip()
        if label.endswith(("!", "?", "！", "？")):
            return label
        return f"¡{label}!" if get_language() == "es" else f"{label}!"

    def set_icon_only(self, icon_only: bool):
        """Mosaico solo-icono (el nombre pasa al tooltip) o icono + texto."""
        self._icon_only = icon_only
        size = 30 if icon_only else 22
        # En mosaico el nombre no es texto del botón: se pinta al acercar el
        # cursor (ver _paint_tile).
        self.setText("" if icon_only else self._label)
        self.setMinimumHeight(76 if icon_only else 56)
        # Solo Tab da foco al mosaico: tras un clic el nombre no queda fijo.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus if icon_only
                            else Qt.FocusPolicy.StrongFocus)
        self.setIconSize(QSize(size, size))
        self._apply_palette_colors()
        self.updateGeometry()

    def set_scale(self, s: float, font_scale: float):
        """Escala el mosaico. ``s`` para píxeles; ``font_scale`` para el
        texto, que en puntos ya crece solo con el DPI."""
        self._scale = s
        self._font_scale = font_scale
        self.setMinimumHeight(round(76 * s))
        self.setIconSize(QSize(round(30 * s), round(30 * s)))
        self._apply_palette_colors()
        self.updateGeometry()

    def _on_hover_value(self, value):
        self._hover_progress = value
        self.update()

    def _animate_hover(self, target: float):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_progress)
        self._hover_anim.setEndValue(target)
        self._hover_anim.start()

    def enterEvent(self, event):
        self._hover = True
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(1, 1, -1, -1)

        color = QColor(self._bg)
        if self._hover_progress > 0.0:
            lighter = QColor(self._bg).lighter(112)
            color = _lerp_color(color, lighter, self._hover_progress)
        if not self.isEnabled():
            color.setAlpha(120)

        # Degradado vertical sutil (más claro arriba) + filo de luz fino:
        # da relieve sin romper la cohesión de un único color por lado.
        grad = QLinearGradient(0, r.top(), 0, r.bottom())
        grad.setColorAt(0.0, color.lighter(110))
        grad.setColorAt(1.0, color.darker(106))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawRoundedRect(r, 12 * self._scale, 12 * self._scale)
        edge = QColor(255, 255, 255, 34 if self.isEnabled() else 12)
        painter.setPen(QPen(edge, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5),
                                11.5 * self._scale, 11.5 * self._scale)
        if self._icon_only:
            self._paint_tile(painter)
            painter.end()
            return
        painter.end()
        super().paintEvent(event)

    def _paint_tile(self, painter: QPainter):
        """Icono centrado; con foco de teclado sube y muestra el nombre. Con el
        cursor, el nombre lo lanza juice.py."""
        t = 1.0 if self.hasFocus() else 0.0
        size = self.iconSize().width()
        x = (self.width() - size) // 2
        y = round((self.height() - size) / 2.0 - 14 * self._scale * t)
        self.icon().paint(painter, x, y, size, size)
        if t <= 0.0:
            return
        painter.setFont(scaled_font(self.font(), 0.8 * self._font_scale, bold=True))
        color = QColor(self._fg)
        color.setAlphaF(color.alphaF() * t)
        painter.setPen(color)
        area = QRectF(4, y + size + 2, self.width() - 8, self.height() - y - size - 4)
        painter.drawText(
            area, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
            | Qt.TextFlag.TextWordWrap, self._label)


class LogoBox(QLabel):
    """Alfalogo de la distro, sin fondo, recortado a su dibujo para que quede
    alineado con el saludo. Cabe en ``box_size`` x escala, sin deformarse."""

    def __init__(self, image_path: str, box_size: tuple[int, int], parent=None):
        super().__init__(parent)
        self._box = box_size
        source = QPixmap(image_path) if image_path and os.path.isfile(image_path) else QPixmap()
        if not source.isNull():
            ink = QRegion(source.mask()).boundingRect()
            if not ink.isEmpty():
                source = source.copy(ink)
        self._source = source
        self.set_scale(1.0)

    def set_scale(self, s: float):
        """Redibuja desde el original, a píxeles físicos (HiDPI)."""
        w, h = round(self._box[0] * s), round(self._box[1] * s)
        if self._source.isNull():
            self.setFixedSize(w, h)
            return
        dpr = self.devicePixelRatioF()
        scaled = self._source.scaled(
            round(w * dpr), round(h * dpr), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
        scaled.setDevicePixelRatio(dpr)
        self.setFixedSize(round(scaled.width() / dpr), round(scaled.height() / dpr))
        self.setPixmap(scaled)


class SloganStrip(QWidget):
    """Eslogan vectorizado (assets/branding/slogan.svg) con dos presentaciones:

    - Vertical (modo compacto): pegado al costado izquierdo y extendido a todo
      el alto de la ventana; el ancho crece con el alto (entre V_MIN_W y
      V_MAX_W) para conservar la proporción del SVG.
    - Horizontal (modo panorámico): girado 90° para leerse de izquierda a
      derecha, de alto fijo H_HEIGHT, pensado para ir bajo los personajes y
      antes del saludo.

    Se renderiza con QSvgRenderer al tamaño físico (HiDPI) y se tiñe con el
    color de texto de la paleta, así que pasa de negro a blanco al cambiar
    entre tema claro y oscuro."""

    V_MIN_W = 36
    V_MAX_W = 84
    V_MARGIN = 20
    H_HEIGHT = 24
    OPACITY = 0.9

    def __init__(self, svg_path: str, parent=None):
        super().__init__(parent)
        self._renderer = QSvgRenderer(svg_path) if svg_path and os.path.isfile(svg_path) else None
        if self._renderer is not None and not self._renderer.isValid():
            self._renderer = None
        size = self._renderer.defaultSize() if self._renderer else QSize(56, 370)
        self._aspect = size.width() / max(1, size.height())  # ancho/alto (vertical)
        self._cache_key = None
        self._cache: QPixmap | None = None
        self._horizontal = False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.set_horizontal(False)

    def set_horizontal(self, horizontal: bool):
        """True = horizontal (modo panorámico); False = vertical pegado al
        costado izquierdo, a todo el alto (modo compacto)."""
        self._horizontal = horizontal
        self._cache_key = None
        if horizontal:
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
            self.setFixedSize(round(self.H_HEIGHT / self._aspect), self.H_HEIGHT)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        else:
            self.setMinimumSize(0, 80)
            self.setMaximumSize(16777215, 16777215)
            self.setFixedWidth(self.V_MIN_W)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
            self._fit_width()
        self.update()

    def set_scale(self, s: float):
        self.V_MIN_W = round(SloganStrip.V_MIN_W * s)
        self.V_MAX_W = round(SloganStrip.V_MAX_W * s)
        self.V_MARGIN = round(SloganStrip.V_MARGIN * s)
        self._cache_key = None
        self.setFixedWidth(self.V_MIN_W)
        self._fit_width()
        self.update()

    def set_length(self, length: int):
        """Largo del eslogan horizontal (para igualarlo al del logo)."""
        if self._horizontal:
            self.setFixedSize(length, round(length * self._aspect))
            self.update()

    def _fit_width(self):
        # Vertical: ancho acorde al alto disponible (el dibujo ocupa todo el alto).
        if self._horizontal:
            return
        h = max(1.0, self.height() - 2.0 * self.V_MARGIN)
        w = round(max(self.V_MIN_W, min(self.V_MAX_W, h * self._aspect)))
        if w != self.width():
            self.setFixedWidth(w)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_width()

    def _target(self) -> QSizeF:
        """Tamaño lógico del dibujo ya orientado."""
        if self._horizontal:
            return QSizeF(self.width(), self.height())
        h = max(1.0, self.height() - 2.0 * self.V_MARGIN)
        w = h * self._aspect
        if w > self.width():
            w = float(self.width())
            h = w / self._aspect
        return QSizeF(w, h)

    def _pixmap(self, size: QSizeF, color: QColor) -> QPixmap:
        dpr = self.devicePixelRatioF()
        key = (round(size.width() * dpr), round(size.height() * dpr), color.rgba(), dpr, self._horizontal)
        if key == self._cache_key and self._cache is not None:
            return self._cache
        pix = QPixmap(key[0], key[1])
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._horizontal:
            # Girar 90° en sentido horario: el texto (que sube) pasa a leerse
            # de izquierda a derecha.
            p.translate(size.width(), 0)
            p.rotate(90)
            self._renderer.render(p, QRectF(0, 0, size.height(), size.width()))
            p.resetTransform()
        else:
            self._renderer.render(p, QRectF(0, 0, size.width(), size.height()))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(QRectF(0, 0, size.width(), size.height()), color)
        p.end()
        self._cache_key, self._cache = key, pix
        return pix

    def paintEvent(self, event):
        if self._renderer is None:
            return
        size = self._target()
        color = QColor(self.palette().color(QPalette.ColorRole.WindowText))
        color.setAlphaF(self.OPACITY)
        pix = self._pixmap(size, color)
        painter = QPainter(self)
        painter.drawPixmap(QPointF((self.width() - size.width()) / 2.0,
                                   (self.height() - size.height()) / 2.0), pix)
        painter.end()

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._cache_key = None
            self.update()
        super().changeEvent(event)


class HomeArtwork(QWidget):
    """Ilustración de las dos protagonistas de la distro (una sola imagen,
    ``assets/characters/yel_vera.webp``, 604x1000 recortada al contenido y con
    fondo transparente)
    con dos modos de presentación que decide la página de Inicio:

    - Panorámico (``compact=False``): cuerpo entero, ``KeepAspectRatio``,
      centrada en el widget, con una sombra elíptica bajo los pies.
    - Compacto (``compact=True``): escalada al ANCHO del widget y anclada
      arriba (``y = 0``); el borde inferior del widget recorta lo que sobra
      (plano medio largo) sin duplicar ni deformar la imagen. Si el widget
      fuera más alto que la imagen escalada, se escala por alto para que
      nunca quede un hueco vacío abajo.

    El resplandor de fondo NO se pinta aquí sino en la página de Inicio
    (ahí se anima entre ambos modos). Se escala en píxeles físicos
    (tamaño lógico x devicePixelRatio) para evitar dientes de sierra en
    pantallas HiDPI, y el resultado se cachea hasta que cambia el tamaño."""

    TOP_INSET = 8  # aire sobre la cabeza en modo compacto
    FADE_H = 90    # alto (px) del degradado que difumina el corte inferior

    def __init__(self, image_path: str, parent=None):
        super().__init__(parent)
        pix = QPixmap(image_path) if image_path and os.path.isfile(image_path) else QPixmap()
        self._source: QPixmap | None = None if pix.isNull() else pix
        self._compact = False
        self._cache_key = None
        self._cache: QPixmap | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(80, 120)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def sizeHint(self) -> QSize:
        return QSize(300, 500)

    @property
    def aspect(self) -> float:
        """alto/ancho de la ilustración (1000/604 ≈ 1.656)."""
        if not self._source:
            return 1.0
        return self._source.height() / max(1, self._source.width())

    def set_scale(self, s: float):
        self.TOP_INSET = round(HomeArtwork.TOP_INSET * s)
        self.FADE_H = round(HomeArtwork.FADE_H * s)
        self._cache_key = None
        self.update()

    def set_compact(self, compact: bool):
        if compact != self._compact:
            self._compact = compact
            self._cache_key = None
            self.update()

    # -- geometría lógica de la imagen según el modo -----------------------
    def _target_size(self) -> QSizeF:
        w, h = float(self.width()), float(self.height())
        ratio = self.aspect
        if self._compact:
            h_avail = max(1.0, h - self.TOP_INSET)
            tw = w
            th = tw * ratio
            if th < h_avail:               # hueco abajo: cubrir por alto
                th = h_avail
                tw = th / ratio
            return QSizeF(tw, th)
        # Panorámico: entera, con espacio bajo los pies para la sombra.
        th = h
        tw = th / ratio
        if tw > w:
            tw = w
            th = tw * ratio
        return QSizeF(tw, th)

    def _image_origin(self, size: QSizeF) -> QPointF:
        x = (self.width() - size.width()) / 2.0
        if self._compact:
            return QPointF(x, float(self.TOP_INSET))
        return QPointF(x, (self.height() - size.height()) / 2.0)

    def _scaled(self, size: QSizeF, dpr: float) -> QPixmap | None:
        if not self._source:
            return None
        key = (round(size.width() * dpr), round(size.height() * dpr))
        if key != self._cache_key or self._cache is None:
            self._cache = self._source.scaled(
                key[0], key[1], Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            self._cache.setDevicePixelRatio(dpr)
            self._cache_key = key
        return self._cache

    def paintEvent(self, event):
        if not self._source:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        dpr = self.devicePixelRatioF() or 1.0
        size = self._target_size()
        origin = self._image_origin(size)

        if not self._compact:
            # Sombra paralela al suelo, justo bajo los pies.
            sw = size.width() * 0.55
            sh = max(7.0, size.height() * 0.025)
            sgrad = QRadialGradient(QPointF(0, 0), 1.0)
            for pos, alpha in ((0.0, 120), (0.6, 56), (1.0, 0)):
                sgrad.setColorAt(pos, QColor(0, 0, 0, alpha))
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.translate(self.width() / 2.0, origin.y() + size.height() - sh * 0.6)
            painter.scale(sw, sh)
            painter.setBrush(sgrad)
            painter.drawEllipse(QPointF(0, 0), 1.0, 1.0)
            painter.restore()

        pix = self._scaled(size, dpr)
        if pix:
            # El clip del propio widget corta el excedente inferior (modo
            # compacto) de forma nativa; basta con dibujar desde el origen.
            painter.setClipRect(self.rect())
            if self._compact:
                # Difuminar el corte inferior: se dibuja la imagen en una
                # capa y se le aplica una máscara alfa que se desvanece
                # hacia el borde de abajo (solo en los últimos FADE_H px).
                layer = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
                layer.setDevicePixelRatio(dpr)
                layer.fill(Qt.GlobalColor.transparent)
                lp = QPainter(layer)
                lp.drawPixmap(origin, pix)
                fade_h = min(float(self.FADE_H), self.height() / 2.0)
                lp.end()
                lp = QPainter(layer)
                lp.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                full = QLinearGradient(0, 0, 0, self.height())
                top_stop = max(0.0, (self.height() - fade_h) / self.height())
                full.setColorAt(0.0, QColor(0, 0, 0, 255))
                full.setColorAt(top_stop, QColor(0, 0, 0, 255))
                full.setColorAt(1.0, QColor(0, 0, 0, 0))
                lp.fillRect(QRectF(0, 0, self.width(), self.height()), full)
                lp.end()
                painter.drawPixmap(0, 0, layer)
            else:
                painter.drawPixmap(origin, pix)
        painter.end()


class EntranceAnimator:
    """Animación de entrada escalonada: cada widget aparece con fundido y un
    uno tras otro (logo, personajes,
    botones laterales, texto). Se reproduce una sola vez, la primera vez que
    la página se muestra y ya tiene su geometría final.

    Uso: ``EntranceAnimator([(widget, retraso_ms), ...]).attach(contenedor)``.
    Los widgets arrancan invisibles (opacidad 0) para evitar un destello."""

    def __init__(self, steps, duration: int = 420):
        self._steps = list(steps)
        self._duration = duration
        self._played = False
        self._anims = []
        self._effects = {}
        for widget, _delay in self._steps:
            eff = QGraphicsOpacityEffect(widget)
            eff.setOpacity(0.0)
            widget.setGraphicsEffect(eff)
            self._effects[widget] = eff

    def attach(self, container: QWidget):
        self._container = container
        container.installEventFilter(_EntranceFilter(container, self))

    def play(self):
        if self._played:
            return
        self._played = True
        # Esperar un ciclo del bucle de eventos: así el layout ya ha
        # asignado la geometría definitiva y partimos de la posición real.
        QTimer.singleShot(0, self._start)

    def _start(self):
        for widget, delay in self._steps:
            QTimer.singleShot(delay, lambda w=widget: self._run_one(w))

    def _run_one(self, widget: QWidget):
        eff = self._effects.get(widget)
        if eff is None or not isValid(widget) or not isValid(eff):
            return   # la página se reconstruyó antes de que saltara el retardo
        group_fade = QPropertyAnimation(eff, b"opacity", widget)
        group_fade.setDuration(self._duration)
        group_fade.setStartValue(0.0)
        group_fade.setEndValue(1.0)
        group_fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _finish(w=widget):
            # Quitar el efecto al terminar: evita el coste de renderizado
            # offscreen y posibles artefactos con widgets pintados a mano.
            w.setGraphicsEffect(None)
            self._effects.pop(w, None)

        group_fade.finished.connect(_finish)
        self._anims.extend([group_fade])
        group_fade.start()


class _EntranceFilter(QObject):
    """Lanza la animación en el primer showEvent del contenedor."""

    def __init__(self, container: QWidget, animator: "EntranceAnimator"):
        super().__init__(container)
        self._animator = animator

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show:
            self._animator.play()
        return False


def _square_pixmap(pixmap: QPixmap, side_len: int, radius: int) -> QPixmap:
    """Recorta y escala un QPixmap a un cuadrado perfecto de ``side_len``
    píxeles lógicos con esquinas redondeadas de ``radius``, admite
    pixmaps HiDPI (devicePixelRatio > 1)."""
    dpr = _display_dpr()
    side = round(side_len * dpr)
    scaled = pixmap.scaled(
        side, side, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation)
    # Recorta el centro si el resultado no es cuadrado tras respetar proporción
    if scaled.width() != side or scaled.height() != side:
        x = max(0, (scaled.width() - side) // 2)
        y = max(0, (scaled.height() - side) // 2)
        scaled = scaled.copy(x, y, side, side)

    out = QPixmap(side, side)
    out.setDevicePixelRatio(dpr)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, side_len, side_len), radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(QRectF(0, 0, side_len, side_len), scaled, QRectF(scaled.rect()))
    painter.end()
    return out


class SquareImageLabel(QLabel):
    """Imagen cuadrada (1:1) con esquinas ligeramente redondeadas, usada
    como ilustración central del tour de bienvenida (sin borde propio,
    para que solo se vea la ilustración)."""

    def __init__(self, side_len: int = 220, radius: int = 24, parent=None):
        super().__init__(parent)
        self._side_len = side_len
        self._radius = radius
        self.setFixedSize(side_len, side_len)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_side(self, side: int, radius: int):
        self._side_len, self._radius = side, radius
        self.setFixedSize(side, side)
        self.set_image_path(getattr(self, "_path", None))

    def set_image_path(self, path: str | None):
        self._path = path
        if path and os.path.isfile(path):
            src = QPixmap(path)
            if not src.isNull():
                self.setPixmap(_square_pixmap(src, self._side_len, self._radius))
                return
        self.setPixmap(QPixmap())


class CircleIconButton(QPushButton):
    """Botón circular con una flecha dibujada (sin depender de iconos
    de tema), usado para navegar Atrás/Siguiente en el tour de
    bienvenida. Colores siempre tomados de la paleta activa, así que
    se adapta solo a claro/oscuro."""

    def __init__(self, direction: str = "right", diameter: int = 56, parent=None):
        super().__init__(parent)
        self._direction = direction
        self._diameter = diameter
        self.setFixedSize(diameter, diameter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self._hover = False
        self._highlighted = False

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def set_diameter(self, diameter: int):
        self._diameter = diameter
        self.setFixedSize(diameter, diameter)

    def set_highlighted(self, value: bool):
        """Marca el botón como la acción principal (p. ej. Siguiente en la
        última diapositiva del tour), pintándolo con el color de resalte
        de la paleta activa en vez del color de botón neutro."""
        if self._highlighted != value:
            self._highlighted = value
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(1, 1, -1, -1)

        if not self.isEnabled():
            painter.setBrush(self.palette().window().color())
        elif self._highlighted:
            hl = self.palette().highlight().color()
            painter.setBrush(hl.lighter(112) if self._hover else hl)
        elif self._hover:
            painter.setBrush(self.palette().midlight())
        else:
            painter.setBrush(self.palette().button().color())

        if self._highlighted and self.isEnabled():
            pen = QPen(self.palette().highlight().color().darker(120))
        else:
            pen = QPen(self.palette().mid().color())
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawEllipse(r)

        if self._highlighted and self.isEnabled():
            fg = self.palette().highlightedText().color()
        else:
            fg = self.palette().buttonText().color()
        if not self.isEnabled():
            fg.setAlpha(110)
        pen = QPen(fg)
        pen.setWidth(2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        cx, cy = r.center().x(), r.center().y()
        arm = self._diameter * 0.16
        if self._direction == "left":
            tip = QPointF(cx - arm * 0.7, cy)
            top = QPointF(cx + arm * 0.7, cy - arm)
            bot = QPointF(cx + arm * 0.7, cy + arm)
        else:
            tip = QPointF(cx + arm * 0.7, cy)
            top = QPointF(cx - arm * 0.7, cy - arm)
            bot = QPointF(cx - arm * 0.7, cy + arm)
        painter.drawLine(top, tip)
        painter.drawLine(tip, bot)

        painter.end()


# =============================================================================
# Tarjetas de la página de Herramientas
# =============================================================================

# Workers en ejecución: se guardan aquí, y no en la página, para que sigan
# vivos aunque la página se destruya (p. ej. al cambiar de idioma).
_RUNNING_WORKERS = set()


class _BackgroundWorker(QObject):
    """Ejecuta _work() en un hilo daemon y entrega el resultado por señal.

    No usa QThread: destruir uno en ejecución (al reconstruir las páginas o
    al cerrar la app) aborta el proceso."""
    _done = Signal(object)

    def __init__(self, signal_target):
        super().__init__()
        self._done.connect(signal_target)

    def start(self):
        _RUNNING_WORKERS.add(self)
        self._done.connect(self._release)   # se conecta al final: corre el último
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        self._done.emit(self._work())

    def _release(self, _result):
        _RUNNING_WORKERS.discard(self)


class UpdatesCountWorker(_BackgroundWorker):
    """Cuenta las actualizaciones pendientes fuera del hilo de la interfaz
    (xbps-install/apt pueden tardar unos segundos)."""
    def _work(self):
        return count_pending_updates()


class ResourcesStatusWorker(_BackgroundWorker):
    """Pregunta a Kontrol si el Área de Recursos necesita atención."""
    def _work(self):
        return resources_need_attention()


class ToolCard(QPushButton):
    """Tarjeta de herramienta: icono de línea unificado (SVG teñido con el
    color de texto del tema), título, sombra suave, transición animada de
    hover (borde iluminado con el color de acento) y badge opcional de
    notificación (p. ej. número de actualizaciones pendientes).

    Todo se pinta con la paleta nativa: no usa QSS."""

    _SHADOW = 8     # margen reservado alrededor de la tarjeta para la sombra
    _ICON   = 44

    def __init__(self, title: str, desc: str, tool_key: str, theme_icon: str, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(desc)
        self.setFixedSize(220 + 2 * self._SHADOW, 176 + 2 * self._SHADOW)
        self.setAccessibleName(title)

        self._tool_key = tool_key
        self._theme_icon = theme_icon
        self._badge = 0
        self._hover_progress = 0.0
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(160)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover_value)

        lay = QVBoxLayout(self)
        m = self._SHADOW
        lay.setContentsMargins(m + 20, m + 30, m + 20, m + 24)
        lay.setSpacing(18)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._icon_label = QLabel()
        self._icon_label.setFixedSize(self._ICON, self._ICON)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(self._icon_label, 0, Qt.AlignmentFlag.AlignHCenter)

        self._title = QLabel(title)
        self._title.setFont(scaled_font(self.font(), 1.2, bold=True))
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setWordWrap(True)
        self._title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._title.setForegroundRole(QPalette.ColorRole.ButtonText)
        lay.addWidget(self._title)

        self._status = QLabel()
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._status.hide()
        lay.addWidget(self._status)

        self._refresh_icon()

    # -- icono -----------------------------------------------------------
    def _refresh_icon(self):
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        path = find_asset(TOOL_CARD_ICONS.get(self._tool_key, ""))
        icon = tinted_icon(path, color, self._ICON) if path else QIcon()
        if icon.isNull():
            icon = QIcon.fromTheme(self._theme_icon)
        if icon.isNull():
            icon = QIcon.fromTheme("application-x-executable")
        if not icon.isNull():
            self._icon_label.setPixmap(icon.pixmap(QSize(self._ICON, self._ICON)))

    def changeEvent(self, event):
        # Reteñir el icono si el usuario cambia entre tema claro/oscuro.
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._refresh_icon()
        super().changeEvent(event)

    def set_attention(self, needs):
        if needs is None:
            return
        yes = T("tool_attention_yes") if needs else T("tool_attention_no")
        self._status.setText(T("tool_attention").replace("{answer}", yes))
        self._status.show()

    # -- badge -----------------------------------------------------------
    def set_badge(self, count: int, tooltip: str = ""):
        self._badge = max(0, int(count))
        if tooltip and self._badge:
            self.setToolTip(tooltip)
        self.update()

    # -- hover -----------------------------------------------------------
    def _on_hover_value(self, value):
        self._hover_progress = value
        self.update()

    def _animate_hover(self, target: float):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_progress)
        self._hover_anim.setEndValue(target)
        self._hover_anim.start()

    def enterEvent(self, event):
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_hover(0.0)
        super().leaveEvent(event)

    # -- pintado ---------------------------------------------------------
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        base   = pal.color(QPalette.ColorRole.Button)
        text   = pal.color(QPalette.ColorRole.ButtonText)
        accent = pal.color(QPalette.ColorRole.Highlight)
        t = self._hover_progress

        m = self._SHADOW
        card = QRectF(self.rect()).adjusted(m, m, -m, -m)
        if self.isDown():
            card.translate(0, 1)

        # Sombra paralela: capas translúcidas que crecen y se desplazan.
        dark = pal.color(QPalette.ColorRole.Window).lightness() < 128
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(6, 0, -1):
            c = QColor(0, 0, 0, round((38 if dark else 22) * (1 - i / 7) * (1 + 0.6 * t)))
            p.setBrush(c)
            p.drawRoundedRect(card.adjusted(-i * 0.6, -i * 0.2, i * 0.6, i) .translated(0, 2 + t),
                              12 + i, 12 + i)

        # Fondo: algo más claro (o más oscuro en tema claro) al pasar el ratón.
        bg = base.lighter(100 + round(8 * t)) if dark else base.darker(100 + round(4 * t))
        if self.isDown():
            bg = bg.darker(108)
        border = _lerp_color(_lerp_color(base, text, 0.16), accent, t)
        p.setBrush(bg)
        p.setPen(QPen(border, 1.0 + t))
        p.drawRoundedRect(card.adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)

        if self.hasFocus() and self.focusPolicy() != Qt.FocusPolicy.NoFocus:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 2))
            p.drawRoundedRect(card.adjusted(2, 2, -2, -2), 10, 10)

        # Badge de notificación (esquina superior derecha de la tarjeta).
        if self._badge:
            label = "99+" if self._badge > 99 else str(self._badge)
            f = scaled_font(self.font(), 0.9, bold=True)
            p.setFont(f)
            fm = p.fontMetrics()
            w = max(22, fm.horizontalAdvance(label) + 14)
            h = 22
            r = QRectF(card.right() - w - 12, card.top() + 12, w, h)
            warn = semantic_color("warning", self)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(warn)
            p.drawRoundedRect(r, h / 2, h / 2)
            p.setPen(QColor("#1B1B1B"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)
        p.end()


# =============================================================================
# Componentes de la página "Apoyar"
# =============================================================================

class GradientBanner(QWidget):
    """Contenedor con degradado suave de Highlight (izquierda) a transparente
    (derecha) y esquinas redondeadas; sirve de encabezado acogedor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        left, right = QColor(accent), QColor(accent)
        left.setAlpha(80)
        right.setAlpha(0)
        grad = QLinearGradient(0, 0, self.width(), 0)
        grad.setColorAt(0.0, left)
        grad.setColorAt(1.0, right)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(QRectF(self.rect()), 14, 14)
        p.end()


class SupportCard(QWidget):
    """Tarjeta sutil (fondo algo más claro que la ventana, bordes redondeados)
    con icono de línea unificado, título y una línea descriptiva."""

    def __init__(self, svg_path: str, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(14)

        accent = self.palette().color(QPalette.ColorRole.Highlight)
        icon = tinted_icon(svg_path, accent.lighter(130), 26)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(30, 30)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if not icon.isNull():
            icon_lbl.setPixmap(icon.pixmap(QSize(26, 26)))
        lay.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        t.setWordWrap(True)
        t.setFont(scaled_font(self.font(), 1.0, bold=True))
        col.addWidget(t)
        sub = QLabel(subtitle)
        sub.setWordWrap(True)
        sub.setFont(scaled_font(self.font(), 0.9))
        sub.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        col.addWidget(sub)
        lay.addLayout(col, 1)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        win, text = pal.color(QPalette.ColorRole.Window), pal.color(QPalette.ColorRole.WindowText)
        bg = _lerp_color(win, text, 0.07)
        border = _lerp_color(win, text, 0.14)
        p.setBrush(bg)
        p.setPen(QPen(border, 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
        p.end()


class CtaButton(QPushButton):
    """Botón de llamada a la acción: color de acento vivo (Highlight), texto
    e icono blancos, sombra suave y transición de hover. Ancho compacto."""

    def __init__(self, text: str, svg_icon_path: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(340, 54)
        self.setFont(scaled_font(self.font(), 1.1, bold=True))
        if svg_icon_path:
            icon = tinted_icon(svg_icon_path, QColor("#FFFFFF"), 22)
            if not icon.isNull():
                self.setIcon(icon)
                self.setIconSize(QSize(22, 22))
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_value)

    def _on_value(self, v):
        self._t = v
        self.update()

    def _go(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, e):
        self._go(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._go(0.0)
        super().leaveEvent(e)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        color = _lerp_color(accent, accent.lighter(115), self._t)
        if self.isDown():
            color = color.darker(110)
        r = QRectF(self.rect()).adjusted(6, 4, -6, -8)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(5, 0, -1):
            p.setBrush(QColor(0, 0, 0, round(34 * (1 - i / 6))))
            p.drawRoundedRect(r.adjusted(-i * 0.5, 0, i * 0.5, i).translated(0, 3), 12 + i, 12 + i)
        p.setBrush(color)
        p.drawRoundedRect(r, 12, 12)

        # Icono + texto centrados, pintados aquí (sin marco nativo del estilo).
        p.setFont(self.font())
        fm = p.fontMetrics()
        icon_w = self.iconSize().width() if not self.icon().isNull() else 0
        gap = 10 if icon_w else 0
        text_w = fm.horizontalAdvance(self.text())
        x = r.center().x() - (icon_w + gap + text_w) / 2
        if icon_w:
            pm = self.icon().pixmap(self.iconSize())
            p.drawPixmap(round(x), round(r.center().y() - self.iconSize().height() / 2), pm)
            x += icon_w + gap
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(x, r.top(), text_w + 2, r.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        p.end()


class PillLabel(QLabel):
    """Etiqueta tipo insignia/píldora (fondo verde muy oscuro, borde sutil)
    para destacar compromisos oficiales del proyecto."""

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setContentsMargins(18, 7, 18, 7)
        self.setFont(scaled_font(self.font(), 0.95))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor("#12301F"))
        p.setPen(QPen(QColor("#2C7A52"), 1))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(QColor("#BFEBD3"))
        p.setFont(self.font())
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.text())
        p.end()


# =============================================================================
# Componentes de la página "Nuevo usuario"
# =============================================================================

class ResponsiveGrid(QWidget):
    """Rejilla que muestra sus elementos en 2 columnas cuando hay ancho
    suficiente y vuelve automáticamente a 1 columna en ventanas estrechas."""

    def __init__(self, items: list, min_two_cols: int = 640, spacing: int = 10,
                 max_cols: int = 2, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QGridLayout
        self._items = items
        self._min_two = min_two_cols
        self._max_cols = max_cols
        self._cols = 0
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(spacing)
        self._relayout(2 if min_two_cols <= 0 else 1)

    def _relayout(self, cols: int):
        if cols == self._cols:
            return
        self._cols = cols
        for w in self._items:
            self._grid.removeWidget(w)
        for i, w in enumerate(self._items):
            self._grid.addWidget(w, i // cols, i % cols)
        for c in range(self._max_cols):
            self._grid.setColumnStretch(c, 1 if c < cols else 0)

    def resizeEvent(self, event):
        col_w = max(1, self._min_two // 2)
        self._relayout(max(1, min(self._max_cols, event.size().width() // col_w)))
        super().resizeEvent(event)


class GuideCard(QWidget):
    """Elemento de la guía: icono de línea, título, descripción y, de forma
    opcional, un botón de acción directa (convierte el consejo en acción)."""

    def __init__(self, svg_path: str, title: str, desc: str,
                 action_text: str = "", action=None, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        accent = self.palette().color(QPalette.ColorRole.Highlight)
        icon = tinted_icon(svg_path, accent.lighter(130), 22)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(26, 26)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if not icon.isNull():
            icon_lbl.setPixmap(icon.pixmap(QSize(22, 22)))
        lay.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(3)
        t = QLabel(title)
        t.setWordWrap(True)
        t.setFont(scaled_font(self.font(), 1.0, bold=True))
        col.addWidget(t)
        d = QLabel(desc)
        d.setWordWrap(True)
        d.setFont(scaled_font(self.font(), 0.9))
        d.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        col.addWidget(d)
        if action_text and action is not None:
            btn = QPushButton(action_text)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(action)
            col.addSpacing(4)
            col.addWidget(btn, 0, Qt.AlignmentFlag.AlignLeft)
        col.addStretch(1)
        lay.addLayout(col, 1)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        win, text = pal.color(QPalette.ColorRole.Window), pal.color(QPalette.ColorRole.WindowText)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_lerp_color(win, text, 0.07))
        p.drawRoundedRect(QRectF(self.rect()), 10, 10)
        p.end()


class SectionCard(QFrame):
    """Grupo de la guía (estilo listado de preferencias de Plasma/Libadwaita):
    fondo ligeramente distinto al lienzo, cabecera con icono y título y,
    opcionalmente, desplegable (acordeón)."""

    def __init__(self, svg_path: str, title: str, count: int = 0,
                 collapsible: bool = False, expanded: bool = True, parent=None):
        super().__init__(parent)
        self._collapsible = collapsible
        self._expanded = expanded or not collapsible
        self._chevron_path = find_asset("nu-chevron.svg")

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 14)
        root.setSpacing(10)

        self._header = QPushButton()
        self._header.setFlat(True)
        self._header.setFocusPolicy(Qt.FocusPolicy.TabFocus if collapsible else Qt.FocusPolicy.NoFocus)
        h = QHBoxLayout(self._header)
        h.setContentsMargins(4, 2, 4, 2)
        h.setSpacing(10)
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        icon = tinted_icon(svg_path, accent.lighter(130), 20)
        icon_lbl = QLabel()
        icon_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        if not icon.isNull():
            icon_lbl.setPixmap(icon.pixmap(QSize(20, 20)))
        h.addWidget(icon_lbl)
        title_lbl = QLabel(title)
        title_lbl.setFont(scaled_font(self.font(), 1.15, bold=True))
        title_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        h.addWidget(title_lbl)
        if count:
            cnt = QLabel(f"{count} {T('nu_items_unit')}")
            cnt.setFont(scaled_font(self.font(), 0.85))
            cnt.setForegroundRole(QPalette.ColorRole.PlaceholderText)
            cnt.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            h.addWidget(cnt)
        h.addStretch(1)
        self._chev = QLabel()
        self._chev.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._chev.setFixedSize(18, 18)
        self._chev.setVisible(collapsible)
        h.addWidget(self._chev)
        if collapsible:
            self._header.setCursor(Qt.CursorShape.PointingHandCursor)
            self._header.clicked.connect(self.toggle)
        root.addWidget(self._header)

        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(0, 0, 0, 0)
        self._body_layout.setSpacing(8)
        root.addWidget(self._body)
        self._apply_state()

    def add_widget(self, w: QWidget):
        self._body_layout.addWidget(w)

    def toggle(self):
        self._expanded = not self._expanded
        self._apply_state()

    def _apply_state(self):
        self._body.setVisible(self._expanded)
        if self._collapsible and self._chevron_path:
            color = self.palette().color(QPalette.ColorRole.WindowText)
            pm = tinted_icon(self._chevron_path, color, 18).pixmap(QSize(18, 18))
            if not self._expanded:
                from PySide6.QtGui import QTransform
                pm = pm.transformed(QTransform().rotate(-90), Qt.TransformationMode.SmoothTransformation)
            self._chev.setPixmap(pm)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        win, text = pal.color(QPalette.ColorRole.Window), pal.color(QPalette.ColorRole.WindowText)
        p.setBrush(_lerp_color(win, text, 0.035))
        p.setPen(QPen(_lerp_color(win, text, 0.10), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        p.end()


class SocialCard(QPushButton):
    """Tarjeta de red social: icono de marca, nombre, descripción corta y
    flecha de enlace externo. Al pasar el cursor se eleva ligeramente y el
    borde/fondo/flecha adoptan el color representativo de la plataforma."""

    _LIFT = 3

    def __init__(self, icon_path: str, title: str, subtitle: str, brand: str,
                 url: str = "", parent=None):
        super().__init__(parent)
        self._brand = QColor(brand)
        self._t = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(url)
        self.setAccessibleName(title)
        self.setMinimumHeight(72 + self._LIFT)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12 + self._LIFT, 40, 12)
        lay.setSpacing(14)

        # Icono monocromo (SVG dibujado en negro): no es un QLabel con
        # pixmap fijo, sino un hueco de 30x30 donde paintEvent pinta el
        # glifo teñido con el color de texto de la paleta activa (sirve en
        # tema claro y oscuro) que pasa al color de marca al hacer hover.
        self._icon_base = render_svg_pixmap(icon_path, 28) if icon_path else QPixmap()
        self._icon_slot = QWidget()
        self._icon_slot.setFixedSize(30, 30)
        self._icon_slot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(self._icon_slot)

        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        t.setFont(scaled_font(self.font(), 1.05, bold=True))
        t.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        t.setForegroundRole(QPalette.ColorRole.ButtonText)
        col.addWidget(t)
        d = QLabel(subtitle)
        d.setWordWrap(True)
        d.setFont(scaled_font(self.font(), 0.88))
        d.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        d.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        col.addWidget(d)
        lay.addLayout(col, 1)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_value)

    def _on_value(self, v):
        self._t = v
        self.update()

    def _go(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, e):
        self._go(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._go(0.0)
        super().leaveEvent(e)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        win  = pal.color(QPalette.ColorRole.Window)
        text = pal.color(QPalette.ColorRole.WindowText)
        t = self._t

        top = self._LIFT * (1 - t)
        r = QRectF(0.5, top + 0.5, self.width() - 1, self.height() - self._LIFT - 1)

        base = _lerp_color(win, text, 0.07)
        bg = _lerp_color(base, self._brand, 0.14 * t)
        border = _lerp_color(_lerp_color(win, text, 0.14), self._brand, t)
        if self.isDown():
            bg = bg.darker(108)

        if t > 0.01:   # sombra suave solo al elevarse
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(4, 0, -1):
                p.setBrush(QColor(0, 0, 0, round(28 * t * (1 - i / 5))))
                p.drawRoundedRect(r.adjusted(-i * 0.4, 0, i * 0.4, i).translated(0, 2), 12 + i, 12 + i)
        p.setBrush(bg)
        p.setPen(QPen(border, 1.0 + t * 0.5))
        p.drawRoundedRect(r, 12, 12)

        if self.hasFocus() and self.focusPolicy() != Qt.FocusPolicy.NoFocus:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(pal.color(QPalette.ColorRole.Highlight), 2))
            p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 10, 10)

        # Icono de la red: color de texto -> color de marca con el hover.
        if not self._icon_base.isNull():
            icon_col = _lerp_color(pal.color(QPalette.ColorRole.ButtonText), self._brand, t)
            tinted = QPixmap(self._icon_base.size())
            tinted.setDevicePixelRatio(self._icon_base.devicePixelRatio())
            tinted.fill(Qt.GlobalColor.transparent)
            tp = QPainter(tinted)
            tp.drawPixmap(0, 0, self._icon_base)
            tp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            tp.fillRect(tinted.rect(), icon_col)
            tp.end()
            slot = self._icon_slot.geometry()
            tdpr = tinted.devicePixelRatio() or 1.0
            p.drawPixmap(QPointF(slot.x() + (slot.width() - tinted.width() / tdpr) / 2.0,
                                 slot.y() + (slot.height() - tinted.height() / tdpr) / 2.0), tinted)

        # Flecha diagonal de "enlace externo" (↗) a la derecha.
        arrow = _lerp_color(pal.color(QPalette.ColorRole.PlaceholderText), self._brand, t)
        p.setPen(QPen(arrow, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        cx, cy = r.right() - 22, r.center().y()
        p.drawLine(QPointF(cx - 4, cy + 4), QPointF(cx + 4, cy - 4))
        p.drawLine(QPointF(cx - 1, cy - 4), QPointF(cx + 4, cy - 4))
        p.drawLine(QPointF(cx + 4, cy - 4), QPointF(cx + 4, cy + 1))
        p.end()


def open_tool(title: str, candidates: list, parent=None):
    """Punto de entrada usado por las tarjetas de herramientas: comprueba qué
    apps están instaladas en ese momento. Si hay más de una detectada, deja
    elegir con una miniventana (con las recomendadas primero); si solo hay
    una, la abre directamente; si ninguna está instalada, prioriza igual la
    primera de la lista configurada."""
    available = get_available_commands(candidates)
    if len(available) <= 1:
        launch_first_available(candidates)
        return
    dlg = ToolPickerDialog(title, available, parent)
    dlg.exec()


def make_about_button(parent=None) -> "QToolButton":
    """Botón solo-icono "Acerca de", con icono del tema o del estilo, que
    abre AboutDialog. Reutilizado en la barra principal, el tour y Live."""
    from PySide6.QtWidgets import QToolButton, QStyle
    from about import AboutDialog
    btn = QToolButton(parent)
    icon = QIcon.fromTheme("help-about")
    if icon.isNull():
        icon = btn.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
    btn.setIcon(icon)
    btn.setIconSize(QSize(18, 18))
    btn.setToolTip(T("menu_about"))
    btn.setAutoRaise(True)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(lambda: AboutDialog(btn.window()).exec())
    return btn

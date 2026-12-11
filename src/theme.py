#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
theme.py — Métricas de layout para K-Hello.
Los estilos visuales vienen del tema nativo del sistema (QPalette).
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QWidget

# Verde de marca fijo (no depende del tema claro/oscuro del sistema):
# se usa como fondo de la cabecera de la ventana Live para que el
# banner/logo de CuerdOS siempre resulte legible, sea cual sea el modo.
BRAND_GREEN = "#153E2C"
# Texto sobre la cabecera de marca (siempre claro, el fondo es oscuro).
BRAND_HEADER_FG = "#EAF6EF"

# Acento del botón "Instalar": mismo verde usado en la tarjeta de instalar
# del modo Live (live_window.py), para que la acción de instalar se
# reconozca por su color en cualquiera de las dos ventanas.
INSTALL_ACCENT = {
    "base":     "#1F9D6E",
    "hover":    "#24B67F",
    "pressed":  "#1A8760",
    "border":   "#167A54",
    "disabled": "#2A4A3D",
    "text":     "#F2FBF6",
}

METRIC = {
    "sidebar_width":   180,
    "radius_card":      12,
    "radius_btn":        8,
    "nav_btn_height":   44,
    "page_margin":      32,
}

# =============================================================================
# Paleta de la página de Inicio (rediseño)
# =============================================================================
# Colores fijos (no dependen del tema del sistema) para los botones de
# acción de la nueva página de Inicio. Cada botón usa uno de estos cinco
# colores; el color de icono/texto se elige automáticamente según el
# contraste (ver get_home_button_colors en widgets.py).

#
# Rediseño cohesivo: cada lado usa UN solo color de acento en tres tonos.
#   - Izquierda (Información):  degradado de morados.
#   - Derecha (Comunidad):      degradado de Dark Emerald de la marca.
# Las claves antiguas (lime, orange, mint, navy, pink) se conservan como
# alias para no romper código externo, pero apuntan a la nueva paleta.

HOME_COLORS = {
    # Lado izquierdo: morados
    "purple":   "#7B4CD8",
    "purple2":  "#6A3FC0",
    "purple3":  "#5A33A5",
    # Lado derecho: Dark Emerald
    "emerald":  "#1F9D6E",
    "emerald2": "#1A8760",
    "emerald3": "#157350",
}
HOME_COLORS.update({
    "lime":   HOME_COLORS["purple2"],
    "orange": HOME_COLORS["purple3"],
    "mint":   HOME_COLORS["emerald"],
    "navy":   HOME_COLORS["emerald2"],
    "pink":   HOME_COLORS["emerald3"],
})

# Color del halo ambiental tras los personajes (morado de marca, con alfa).
HOME_HALO_COLOR = "#8C5CE6"

# Colores de icono/texto oscuros vs. claros usados sobre HOME_COLORS.
HOME_FG_DARK  = "#1B2233"
HOME_FG_LIGHT = "#FFFFFF"

# Fondos que son lo bastante claros como para necesitar texto/iconos oscuros.
# (vacío a propósito: todos los botones de Inicio usan icono/texto blanco,
# incluido el rosa, para mantener buen contraste sobre la paleta oscura).
HOME_LIGHT_BACKGROUNDS = set()

# Página de Inicio adaptativa (ver pages.HomePage):
#   - ancho >= HOME_BREAKPOINT_W  -> modo panorámico (3 columnas)
#   - ancho <  HOME_BREAKPOINT_W  -> modo compacto (controles / ilustración)
HOME_BREAKPOINT_W = 900
# Panorámico: alto de la ilustración (cuerpo entero) según el alto de página.
HOME_ART_WIDE_H    = (340, 480)
HOME_ART_WIDE_FRAC = 0.62
# Compacto: ancho de la columna derecha de la ilustración.
HOME_ART_COMPACT_W = (300, 360)
# Ancho fijo de los botones en modo panorámico.
HOME_BTN_WIDE_W    = (180, 220)
# Resplandor de fondo (cx, cy, rx/ancho, ry/alto) por modo.
HOME_GLOW_WIDE    = (0.50, 0.52, 0.30, 0.42)
HOME_GLOW_COMPACT = (0.75, 0.70, 0.30, 0.42)
HOME_LOGO_BOX        = (240, 84)
# Relleno del panel translúcido (glassmorphism) alrededor del logo.
HOME_LOGO_PADDING    = (28, 10)


# =============================================================================
# Helpers de tema nativo (sin QSS): fuentes en puntos, colores por rol de
# paleta y colores semánticos. Ver GUIA_TEMA_NATIVO_QT6.md.
# =============================================================================

def scaled_font(base: QFont | None = None, scale: float = 1.0,
                bold: bool = False, italic: bool = False) -> QFont:
    """Fuente derivada de la del sistema, escalada en puntos (nunca píxeles)."""
    font = QFont(base if base is not None else QApplication.font())
    size = font.pointSizeF()
    if size <= 0:  # fuente definida en píxeles: caer a un tamaño razonable
        size = 9.0
    font.setPointSizeF(size * scale)
    font.setBold(bold)
    font.setItalic(italic)
    return font


def mono_font(base: QFont | None = None, scale: float = 1.0) -> QFont:
    """Fuente monoespaciada que el sistema tenga configurada."""
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    ref = (base if base is not None else QApplication.font()).pointSizeF()
    font.setPointSizeF((ref if ref > 0 else 9.0) * scale)
    return font


def muted_label(text: str, scale: float = 0.9, italic: bool = False) -> QLabel:
    """Etiqueta con texto atenuado, tomado de PlaceholderText."""
    label = QLabel(text)
    label.setWordWrap(True)
    label.setForegroundRole(QPalette.ColorRole.PlaceholderText)
    label.setFont(scaled_font(label.font(), scale, italic=italic))
    return label


def blend(a: QColor, b: QColor, t: float) -> QColor:
    """Mezcla lineal de dos colores (t entre 0 y 1)."""
    return QColor(
        round(a.red()   + (b.red()   - a.red())   * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue()  + (b.blue()  - a.blue())  * t),
    )


def semantic_color(kind: str, widget: QWidget) -> QColor:
    """Colores semánticos (aviso, error) ajustados a la luminosidad del tema."""
    palette = widget.palette()
    if kind == "paused":
        return palette.color(QPalette.ColorRole.PlaceholderText)
    dark = palette.color(QPalette.ColorRole.Window).lightness() < 128
    on_dark, on_light = {"recording": ("#e5484d", "#c4262e"),
                         "warning":   ("#f5a524", "#b45309")}[kind]
    return QColor(on_dark if dark else on_light)


def set_text_color(widget: QWidget, color: QColor) -> None:
    """Cambia el color del texto de un widget mediante su paleta."""
    palette = widget.palette()
    palette.setColor(QPalette.ColorRole.WindowText, color)
    palette.setColor(QPalette.ColorRole.ButtonText, color)
    widget.setPalette(palette)


def is_dark() -> bool:
    return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark

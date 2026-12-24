#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
live_window.py — Ventana de modo live de K-Hello.
"""

from __future__ import annotations

import math

from PySide6.QtCore import Qt, QElapsedTimer, QTimer, QRectF, QPointF
from PySide6.QtGui import QPixmap, QColor, QPalette, QPainter, QLinearGradient, QRadialGradient
from PySide6.QtWidgets import (
    QDialog, QApplication, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QSizePolicy, QWidget,
)

from translations import T, set_language, get_language_pref, AVAILABLE_LANGUAGES
from core import find_asset, launch_app
from widgets import make_card, set_card_text
from juice import juice
from theme import BRAND_GREEN, BRAND_HEADER_FG, INSTALL_ACCENT, scaled_font, fit_to_screen


class LiveLogoIntro(QWidget):
    """Banner de CuerdOS centrado con una entrada y flotación suave."""

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self._pixmap = pixmap
        self._elapsed_ms = 0
        self.setMinimumHeight(112)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.setAccessibleName("CuerdOS")

    def set_animation_time(self, elapsed_ms: int):
        self._elapsed_ms = elapsed_ms
        self.update()

    def paintEvent(self, event):
        if self._pixmap.isNull() or self.width() <= 0 or self.height() <= 0:
            return

        elapsed = self._elapsed_ms / 1000.0
        scale, opacity = 1.0, 1.0
        # El logo flota arriba y abajo en un ciclo de cinco segundos,
        # conservando siempre el centro horizontal.
        dy = 7.0 * math.sin(2.0 * math.pi * (elapsed % 5.0) / 5.0)

        # Breve entrada inicial; después queda únicamente el movimiento
        # flotante, sin cambiar de estilo ni desplazarse hacia los lados.
        if elapsed < 1.0:
            progress = min(1.0, elapsed / 0.8)
            eased = 1.0 - (1.0 - progress) ** 3
            scale = 0.90 + 0.10 * eased
            opacity = 0.18 + 0.82 * eased

        bounds = self.rect().adjusted(24, 12, -24, -12)
        fit = min(
            bounds.width() / self._pixmap.width(),
            bounds.height() / self._pixmap.height(),
        )
        width = self._pixmap.width() * fit * scale
        height = self._pixmap.height() * fit * scale
        target = QRectF(
            bounds.center().x() - width / 2,
            bounds.center().y() - height / 2 + dy,
            width,
            height,
        )

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(opacity)
        painter.drawPixmap(target, self._pixmap, QRectF(self._pixmap.rect()))


class FadingHeader(QWidget):
    """Cabecera sin corte brusco: el tono animado de marca se desvanece en
    degradado hacia el color de fondo de la ventana, con un resplandor suave
    tras el logo, de modo que el banner "respira" en vez de estar encerrado
    en una caja."""

    def __init__(self, tint: QColor, parent=None):
        super().__init__(parent)
        self._tint = QColor(tint)

    def set_tint(self, color: QColor):
        self._tint = QColor(color)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = self.palette().color(QPalette.ColorRole.Window)
        w, h = self.width(), self.height()

        # El tono se desvanece solo variando su opacidad (nunca mezclándose
        # con el fondo), con varias paradas que suavizan la curva: así no
        # queda ninguna línea visible donde termina la cabecera.
        p.fillRect(self.rect(), bg)
        grad = QLinearGradient(0, 0, 0, h)
        for pos, alpha in ((0.0, 255), (0.25, 235), (0.5, 175), (0.72, 95),
                           (0.88, 32), (1.0, 0)):
            c = QColor(self._tint); c.setAlpha(alpha)
            grad.setColorAt(pos, c)
        p.fillRect(self.rect(), grad)

        # Resplandor: elipse contenida dentro de la cabecera que llega a
        # opacidad 0 antes de tocar cualquier borde (sin cortes).
        rg = QRadialGradient(0.0, 0.0, 1.0)
        for pos, a in ((0.0, 30), (0.5, 14), (0.8, 4), (1.0, 0)):
            c = QColor(255, 255, 255); c.setAlpha(a); rg.setColorAt(pos, c)
        p.save()
        p.translate(w / 2.0, h * 0.48)
        p.scale(w * 0.45, h * 0.46)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
        p.restore()
        p.end()


class LiveModeWindow(QDialog):
    """Diálogo compacto de modo live: selector de idioma + dos botones de acción."""

    def __init__(self, installer_cmd, on_try_callback, install_label=None):
        super().__init__()
        self.installer_cmd = installer_cmd
        self.on_try_callback = on_try_callback
        self.install_label = install_label
        self._intro_clock = QElapsedTimer()
        self._header_colors = tuple(map(QColor, (
            BRAND_GREEN, "#12444A", "#1B3655", "#49345E", "#633A4C",
            "#31513F",
        )))

        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.setFixedSize(*fit_to_screen(710, 520))
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle(T("live_title"))

        root = QVBoxLayout(self)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)

        # Cabecera animada: el banner flota centrado; el selector vive junto
        # a la pregunta Live, debajo.
        header = FadingHeader(QColor(BRAND_GREEN))
        header.setObjectName("liveHeader")
        # Mantener legible el banner sobre todos los tonos oscuros del ciclo.
        _pal = header.palette()
        _header_fg = QColor(BRAND_HEADER_FG)
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                     QPalette.ColorRole.ButtonText):
            _pal.setColor(role, _header_fg)
        header.setPalette(_pal)
        header.setMinimumHeight(158)

        h_lay = QVBoxLayout(header)
        h_lay.setContentsMargins(16, 10, 16, 6)
        h_lay.setSpacing(0)

        # Barra superior minimalista: idioma a la izquierda, ayuda a la derecha.
        self._lang_combo = QComboBox()
        self._lang_combo.setMinimumWidth(130)
        for code, name in AVAILABLE_LANGUAGES.items():
            self._lang_combo.addItem(name, code)
        self._lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.addWidget(self._lang_combo, 0, Qt.AlignmentFlag.AlignVCenter)
        top_bar.addStretch(1)
        h_lay.addLayout(top_bar)

        self._banner_lbl = LiveLogoIntro(QPixmap())
        banner_path = find_asset("cuerdos-banner.webp")
        if banner_path:
            self._banner_lbl = LiveLogoIntro(QPixmap(banner_path))
        h_lay.addWidget(self._banner_lbl, 1)

        root.addWidget(header)
        self._header = header

        self._subtitle_lbl = QLabel()
        self._subtitle_lbl.setWordWrap(True)
        self._subtitle_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle_lbl.setFont(scaled_font(self._subtitle_lbl.font(), 1.15))

        # Pregunta centrada, justo encima de las acciones.
        question_row = QHBoxLayout()
        question_row.setContentsMargins(28, 4, 28, 0)
        question_row.addWidget(self._subtitle_lbl, 1)
        root.addLayout(question_row)

        cards_widget = QWidget()
        cards_lay = QHBoxLayout(cards_widget)
        cards_lay.setContentsMargins(40, 18, 40, 36)
        cards_lay.setSpacing(24)

        # El botón de instalar usa un color de acento propio (distinto del
        # resto de la GUI, que sigue el tema nativo) para diferenciarlo
        # claramente como la acción principal de esta ventana.
        self._install_btn = make_card(
            find_asset("install.svg"), "system-software-install", "", "",
            self._on_install, enabled=self.installer_cmd is not None,
            min_size=(220, 142), icon_size=48, tint=True,
            tint_color=QColor(INSTALL_ACCENT["text"]),
            accent=True,
        )
        cards_lay.addWidget(self._install_btn)

        self._try_btn = make_card(
            find_asset("live-try.svg"), "media-playback-start", "", "", self._on_try, enabled=True,
            min_size=(220, 142), icon_size=48, tint=True, ghost=True,
        )
        cards_lay.addWidget(self._try_btn)

        root.addWidget(cards_widget)
        juice(self._install_btn, "juice_install", INSTALL_ACCENT["hover"])
        juice(self._try_btn, "juice_try")
        self._refresh_texts()
        self._start_intro_animation()

    def _start_intro_animation(self):
        """Actualiza la flotación del logo y el tono a 30 cuadros por segundo."""
        self._intro_clock.start()
        self._intro_timer = QTimer(self)
        self._intro_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._intro_timer.setInterval(33)
        self._intro_timer.timeout.connect(self._advance_intro_frame)
        self._intro_timer.start()
        self._advance_intro_frame()

    def _advance_intro_frame(self):
        elapsed = self._intro_clock.elapsed()
        self._banner_lbl.set_animation_time(elapsed)

        # Transición continua entre tonos oscuros, con un nuevo color cada
        # cinco segundos; el mismo reloj mantiene logo y fondo sincronizados.
        segment_ms = 5000
        color_position = (elapsed % (len(self._header_colors) * segment_ms)) / segment_ms
        index = int(color_position)
        amount = color_position - index
        start = self._header_colors[index]
        end = self._header_colors[(index + 1) % len(self._header_colors)]
        color = QColor(
            round(start.red() + (end.red() - start.red()) * amount),
            round(start.green() + (end.green() - start.green()) * amount),
            round(start.blue() + (end.blue() - start.blue()) * amount),
        )
        self._header.set_tint(color)

    def _refresh_texts(self):
        self.setWindowTitle(T("live_title"))
        self._subtitle_lbl.setText(T("live_subtitle"))

        self._lang_combo.blockSignals(True)
        idx = self._lang_combo.findData(get_language_pref())
        if idx >= 0:
            self._lang_combo.setCurrentIndex(idx)
        self._lang_combo.blockSignals(False)

        install_label = self.install_label or T("live_install_label")
        set_card_text(self._install_btn, install_label, T("live_install_desc"))
        set_card_text(self._try_btn, T("live_try_label"), T("live_try_desc"))
        self._align_card_descriptions()

    def _align_card_descriptions(self):
        """Iguala la altura de los subtítulos de ambas tarjetas: aunque un
        idioma haga que uno ocupe dos líneas, iconos y títulos quedan
        alineados horizontalmente."""
        descs = [lbl for b in (self._install_btn, self._try_btn)
                 for lbl in b.findChildren(QLabel) if lbl.objectName() == "cardDesc"]
        for lbl in descs:
            lbl.setMinimumHeight(0)
        tallest = max((lbl.heightForWidth(max(200, lbl.width())) if lbl.hasHeightForWidth()
                       else lbl.sizeHint().height()) for lbl in descs) if descs else 0
        for lbl in descs:
            lbl.setMinimumHeight(tallest)

    def _on_lang_changed(self):
        code = self._lang_combo.currentData()
        if code:
            set_language(code)
            self._refresh_texts()

    def _on_install(self):
        if self.installer_cmd:
            launch_app(self.installer_cmd)
        self.accept()

    def _on_try(self):
        self.on_try_callback()
        self.accept()

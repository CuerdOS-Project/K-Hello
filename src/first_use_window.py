#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
first_use_window.py — Tour de bienvenida de primer arranque de K-Hello.

Intro de saludos (diapositiva 0) y cuatro diapositivas navegables con botones circulares Atrás/Siguiente a los
lados de una imagen 1:1 central, y un título + subtítulo debajo.
"""

from __future__ import annotations

from PySide6.QtCore import (Qt, QPropertyAnimation, QEasingCurve, QParallelAnimationGroup,
                            QPoint, QPointF, QTimer, QVariantAnimation,
                            QSequentialAnimationGroup, QPauseAnimation)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import (QPen, QFont, QFontMetrics, QPalette, QPixmap, QPainter, QColor,
                           QRadialGradient)
from PySide6.QtWidgets import (
    QDialog, QApplication, QGridLayout, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QWidget, QSizePolicy, QGraphicsOpacityEffect, QLayout,
)

from translations import T
from core import (APP_NAME, find_asset, mark_first_run_done,
                  autostart_is_enabled, autostart_enable)
from widgets import SquareImageLabel, CircleIconButton, GhostButton, PrimaryButton
from theme import scaled_font, fit_to_screen, ui_scale
from hello_intro import HelloIntro
from juice import juice
import math
from PySide6.QtCore import QRectF, QElapsedTimer, QSize


class OrbitWidget(QWidget):
    """CuerdOS (cuerdos.svg) como planeta y GNU, Linux y Void como lunas
    que lo orbitan en un círculo. Un único reloj; el timer solo corre
    mientras el widget es visible."""

    _MOONS = ("gnu.svg", "linux.svg", "void.svg")
    _PERIOD = 16.0          # segundos por vuelta

    def __init__(self, parent=None):
        super().__init__(parent)
        self._planet = self._load("cuerdos.svg")
        self._moons = [self._load(n) for n in self._MOONS]
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self.update)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    @staticmethod
    def _load(name):
        path = find_asset(name)
        r = QSvgRenderer(path) if path else None
        return r if r is not None and r.isValid() else None

    def showEvent(self, ev):
        super().showEvent(ev)
        self._clock.start()
        self._timer.start()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self._timer.stop()

    def paintEvent(self, _ev):
        w, h = self.width(), self.height()
        t = self._clock.elapsed() / 1000.0 if self._clock.isValid() else 0.0
        cx, cy = w / 2.0, h / 2.0
        radius = min(w, h) * 0.37
        moon = min(w, h) * 0.22
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Órbita: círculo tenue.
        ring = QColor(self.palette().color(QPalette.ColorRole.Highlight))
        ring.setAlpha(60)
        pen = QPen(ring, 1.5, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), radius, radius)

        # Planeta (flota apenas).
        if self._planet:
            pw = min(w, h) * 0.50
            ph = pw * 125.0181 / 230.997
            bob = math.sin(t * 1.3) * 2.5
            self._planet.render(p, QRectF(cx - pw / 2, cy - ph / 2 + bob, pw, ph))

        # Lunas: repartidas por igual, girando a la vez.
        n = len(self._moons)
        for i, r in enumerate(self._moons):
            if r is None:
                continue
            a = t * math.tau / self._PERIOD + i * math.tau / n - math.pi / 2
            mx, my = cx + math.cos(a) * radius, cy + math.sin(a) * radius
            r.render(p, QRectF(mx - moon / 2, my - moon / 2, moon, moon))
        p.end()


class HeartLabel(QLabel):
    """QLabel centrado que, si `heart` está activo, dibuja un corazón SVG
    básico justo después del texto."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.heart = False
        path = find_asset("heart.svg")
        self._svg = QSvgRenderer(path) if path else None

    def paintEvent(self, ev):
        if not (self.heart and self._svg and self._svg.isValid()):
            return super().paintEvent(ev)
        fm = self.fontMetrics()
        text = self.text()
        side = fm.height() * 1.05
        gap = fm.horizontalAdvance(" ")
        total = fm.horizontalAdvance(text) + gap + side
        x = (self.width() - total) / 2.0
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(self.font())
        p.setPen(self.palette().color(self.foregroundRole()))
        y0 = (self.height() - fm.height()) / 2.0
        p.drawText(QRectF(x, y0, total, fm.height()), Qt.AlignmentFlag.AlignLeft
                   | Qt.AlignmentFlag.AlignVCenter, text)
        self._svg.render(p, QRectF(x + fm.horizontalAdvance(text) + gap, y0, side, side))
        p.end()


VISUAL_H = 372      # alto del área visual (la ilustración de Vera es vertical)


class _VisualHost(QWidget):
    """Contenedor del área visual. Su alto preferido es VISUAL_H; si la
    ventana es más baja puede encogerse hasta ``min_h`` (cada diapositiva
    fija el suyo), así que la ilustración de Vera se adapta sin tocar las
    demás."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._min_h = 299
        self.k = 1.0
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)

    def set_min_h(self, h: int):
        if h != self._min_h:
            self._min_h = h
            self.updateGeometry()

    def sizeHint(self):
        return QSize(round(520 * self.k), round(VISUAL_H * self.k))

    def minimumSizeHint(self):
        return QSize(round(520 * self.k), round(self._min_h * self.k))


class VeraLabel(QWidget):
    """Ilustración vertical que llena el alto disponible (KeepAspectRatio,
    centrada, sin pasar de su tamaño natural: si hay espacio queda igual)."""

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self._src = pixmap
        self._cache_key = None
        self._cache = None
        self.k = 1.0
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

    def pixmap(self):
        return self._src

    def figure_rect(self) -> QRectF:
        """Dónde dibuja a Vera, en coordenadas del propio widget."""
        w, h = self.width(), self.height()
        ratio = self._src.width() / self._src.height()
        th = min(h - 2, (VISUAL_H - 6) * self.k)
        tw = th * ratio
        if tw > w:
            tw, th = w, w / ratio
        return QRectF((w - tw) / 2.0, (h - th) / 2.0, tw, th)

    def paintEvent(self, _ev):
        if self._src.isNull():
            return
        dpr = self.devicePixelRatioF()
        w, h = self.width(), self.height()
        ratio = self._src.width() / self._src.height()
        th = min(h - 2, (VISUAL_H - 6) * self.k)
        tw = th * ratio
        if tw > w:
            tw, th = w, w / ratio
        key = (round(tw * dpr), round(th * dpr))
        if key != self._cache_key:
            self._cache_key = key
            self._cache = self._src.scaled(
                key[0], key[1], Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            self._cache.setDevicePixelRatio(dpr)
        p = QPainter(self)
        p.drawPixmap(QPointF((w - tw) / 2.0, (h - th) / 2.0), self._cache)
        p.end()


class FlyingVera(QWidget):
    """Capa transparente que cubre toda la ventana y dibuja a Vera mientras
    se acerca: parte de donde estaba en la diapositiva del boleto (pose
    original) y crece hacia la columna derecha, donde queda a gran tamaño
    recortada por el borde inferior, ya entregando el boleto. Las dos poses
    se funden durante el trayecto."""

    _DURATION = 1300        # ms

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self._old = QPixmap()
        self._new = QPixmap()
        self._start = (0.0, 0.0, 1.0)      # cx, top, alto
        self._end = (0.0, 0.0, 1.0)
        self._t = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(self._DURATION)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.valueChanged.connect(self._on_tick)

    def _on_tick(self, v):
        self._t = float(v)
        self.update()

    def play(self, old_pm, new_pm, start, end):
        self._old, self._start, self._end = old_pm, start, end
        self._new = self._prescale(new_pm, end[2])
        self._anim.stop()
        self._t = 0.0
        self.update()
        self._anim.start()

    def _prescale(self, pm, height):
        dpr = self.devicePixelRatioF()
        if pm.isNull() or height * dpr >= pm.height():
            return pm
        return pm.scaledToHeight(round(height * dpr),
                                 Qt.TransformationMode.SmoothTransformation)

    def place(self, new_pm, end):
        """Recoloca sin animar (la ventana cambió de tamaño)."""
        self._anim.stop()
        self._new, self._end, self._t = self._prescale(new_pm, end[2]), end, 1.0
        self.update()

    def stop(self):
        self._anim.stop()

    def _draw(self, p, pm, opacity):
        if pm.isNull() or opacity <= 0.0:
            return
        t = self._t
        cx = self._start[0] + (self._end[0] - self._start[0]) * t
        top = self._start[1] + (self._end[1] - self._start[1]) * t
        h = self._start[2] + (self._end[2] - self._start[2]) * t
        w = h * pm.width() / pm.height()
        p.setOpacity(opacity)
        p.drawPixmap(QRectF(cx - w / 2.0, top, w, h), pm, QRectF(pm.rect()))

    def paintEvent(self, _ev):
        t = self._t
        fade = min(1.0, max(0.0, (t - 0.12) / 0.18))    # relevo de poses
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if fade < 1.0:                       # la vieja queda opaca debajo
            self._draw(p, self._old, 1.0)
        self._draw(p, self._new, fade)       # la nueva se impone encima
        p.end()


def _scale_pill(btn, s: float, k: float):
    """Botón «píldora»: fuente, alto, radio y ancho mínimo."""
    btn.setFont(scaled_font(QApplication.font(), 1.1 * s, bold=True))
    btn.setFixedHeight(round(44 * k))
    btn._radius = 22.0 * k
    btn.setMinimumWidth(btn.fontMetrics().horizontalAdvance(btn.text()) + round(64 * k))


class FinalPage(QWidget):
    """Layout de la última diapositiva: texto y controles a la izquierda; la
    columna derecha queda libre para Vera (la dibuja FlyingVera encima)."""

    def __init__(self, n_dots: int, on_back, on_finish, parent=None):
        super().__init__(parent)
        self.setAutoFillBackground(True)
        self._group = None
        self._font_scale = 1.0
        self._left = QWidget(self)

        col = QVBoxLayout(self._left)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(14)
        col.addStretch(1)
        self.title = QLabel()
        self.title.setWordWrap(True)
        self.title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.title.setFont(scaled_font(QApplication.font(), 2.0, bold=True))
        self.subtitle = QLabel()
        self.subtitle.setWordWrap(True)
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.subtitle.setFont(scaled_font(QApplication.font(), 1.15))
        self.subtitle.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        col.addWidget(self.title)
        col.addWidget(self.subtitle)
        col.addStretch(1)

        self.back_btn = CircleIconButton(direction="left", diameter=round(48 * ui_scale()))
        self.back_btn.setAccessibleName(T("first_back"))
        self.back_btn.setToolTip(T("first_back"))
        self.back_btn.clicked.connect(on_back)
        self.finish_btn = PrimaryButton(T("first_get_started"))
        self.finish_btn._radius = 22.0
        self.finish_btn.setFont(scaled_font(QApplication.font(), 1.1, bold=True))
        self.finish_btn.setFixedHeight(round(44 * ui_scale()))
        self.finish_btn.setMinimumWidth(
            self.finish_btn.fontMetrics().horizontalAdvance(T("first_get_started")) + 64)
        self.finish_btn.clicked.connect(on_finish)
        self.dots: list[QLabel] = []
        dots_row = QHBoxLayout()
        dots_row.setSpacing(10)
        for _ in range(n_dots):
            d = QLabel("●")
            d.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.dots.append(d)
            dots_row.addWidget(d)
        controls = QHBoxLayout()
        controls.setSpacing(12)
        controls.addWidget(self.back_btn)
        controls.addStretch(1)
        controls.addLayout(dots_row)
        controls.addStretch(1)
        controls.addWidget(self.finish_btn)
        col.addLayout(controls)
        juice(self.back_btn, "juice_words")
        juice(self.finish_btn, "juice_words")

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self._left, 1)
        self._right_gap = QWidget(self)
        root.addWidget(self._right_gap)

    def set_geometry_for(self, w: int, h: int, stage_x: int, stage_w: int):
        self.setGeometry(0, 0, w, h)
        self._right_gap.setFixedWidth(w - stage_x - int(stage_w * 0.50))
        self.layout().setContentsMargins(
            stage_x + int(stage_w * 0.057), int(h * 0.15), 0, int(h * 0.043))

    def set_scale(self, s: float, k: float):
        self._font_scale = s
        self.title.setFont(scaled_font(QApplication.font(), 2.0 * s, bold=True))
        self.subtitle.setFont(scaled_font(QApplication.font(), 1.15 * s))
        self.back_btn.set_diameter(round(48 * k))
        _scale_pill(self.finish_btn, s, k)

    def set_slide(self, current: int):
        for i, d in enumerate(self.dots):
            if i == current:
                d.setFont(scaled_font(QApplication.font(), 1.5 * self._font_scale))
                d.setForegroundRole(QPalette.ColorRole.Highlight)
            else:
                d.setFont(scaled_font(QApplication.font(), 0.9 * self._font_scale))
                d.setForegroundRole(QPalette.ColorRole.PlaceholderText)

    def stop(self):
        if self._group is not None:
            self._group.stop()
            self._group = None
        self.setGraphicsEffect(None)         # sin efecto: pinta normal

    def play_in(self):
        """Un único fundido de toda la página (fondo + texto + controles),
        que arranca cuando Vera ya va en camino. El efecto se retira al
        terminar: un efecto de opacidad dejado puesto no repinta los
        controles hijos hasta que se les pasa el cursor."""
        self.stop()
        fade = QGraphicsOpacityEffect(self)
        fade.setOpacity(0.0)
        self.setGraphicsEffect(fade)
        g = QSequentialAnimationGroup(self)
        g.addAnimation(QPauseAnimation(280, g))
        an = QPropertyAnimation(fade, b"opacity", g)
        an.setDuration(650)
        an.setStartValue(0.0)
        an.setEndValue(1.0)
        an.setEasingCurve(QEasingCurve.Type.OutCubic)
        g.addAnimation(an)
        g.finished.connect(lambda: self.setGraphicsEffect(None))
        self._group = g
        g.start()


class GlowBannerLabel(QLabel):
    """Banner de portada con un resplandor ambiental detrás: dos halos muy
    suaves (esmeralda a la izquierda, morado a la derecha) que se solapan al
    centro. Las elipses se desvanecen del todo antes de los bordes del
    widget, así que no hay cortes visibles."""

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        for cx, color in ((w * 0.40, QColor("#1F9D6E")),
                          (w * 0.62, self.palette().color(QPalette.ColorRole.Highlight))):
            rg = QRadialGradient(0.0, 0.0, 1.0)
            for pos, a in ((0.0, 70), (0.5, 34), (0.8, 10), (1.0, 0)):
                c = QColor(color); c.setAlpha(a); rg.setColorAt(pos, c)
            p.save()
            p.translate(cx, h * 0.5)
            p.scale(w * 0.40, h * 0.48)
            p.setBrush(rg)
            p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
            p.restore()
        p.end()
        super().paintEvent(event)


class FirstUseWindow(QDialog):
    """Tour de bienvenida de primer arranque con cuatro diapositivas."""

    # La primera diapositiva es una portada de marca; el resto usa arte 1:1.
    # Cada elemento: (recurso visual, clave de título, clave de subtítulo)
    _SLIDES = [
        ("cuerdos-banner.webp", "tour_s1_title", "tour_s1_subtitle"),
        ("orbit", "tour_s2_title", "tour_s2_subtitle"),
        ("fmt3.webp", "tour_s_love_title", "tour_s_love_subtitle"),
        ("vera-ticket.webp", "tour_s3_title", "tour_s3_subtitle"),
        ("vera-card.webp", "tour_s4_title", "tour_s4_subtitle"),
    ]

    def __init__(self, on_done_callback):
        super().__init__()
        self.on_done = on_done_callback
        self._current_slide = 0

        self.setWindowTitle(APP_NAME)
        # Tamaño de diseño 900x650; si la pantalla es más pequeña, se ajusta
        # (la ilustración de Vera se adapta al alto disponible).
        self._scale = 0.0
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )
        self._design = fit_to_screen(900, 650)
        self.setMinimumSize(*self._design)
        self.resize(*self._design)

        self._setup_ui()

    # ------------------------------------------------------------------
    def _setup_ui(self):
        # Todo el recorrido vive en un bloque que se escala y se centra.
        self._stage = QWidget(self)
        root = self._root = QVBoxLayout(self._stage)
        root.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        root.setContentsMargins(28, 20, 28, 28)
        root.setSpacing(0)

        # Fila superior: opción clara para entrar directamente a la app.
        top_row = QHBoxLayout()
        top_row.addStretch(1)
        # Botón fantasma: borde fino y relleno translúcido que se ilumina
        # al pasar el cursor, para que se lea como algo clicable.
        self._skip_btn = GhostButton()
        self._skip_btn.setText(T("tour_skip"))
        self._skip_btn._radius = 16.0
        self._skip_btn.setFixedSize(
            self._skip_btn.fontMetrics().horizontalAdvance(T("tour_skip")) + 40, 32)
        self._skip_btn.clicked.connect(self._finish_tour)
        top_row.addWidget(self._skip_btn)
        root.addLayout(top_row)

        # La imagen ocupa una fila propia: queda centrada en la ventana,
        # independiente de los controles de navegación.
        nav_row = QHBoxLayout()
        nav_row.addStretch(1)

        self._visual_host = _VisualHost()
        visual_grid = QGridLayout(self._visual_host)
        visual_grid.setContentsMargins(0, 0, 0, 0)
        visual_grid.setSpacing(0)

        self._banner_lbl = GlowBannerLabel()
        self._banner_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._banner_lbl.setFixedSize(520, 299)
        banner_path = find_asset("cuerdos-banner.webp")
        self._banner_pixmap = QPixmap(banner_path) if banner_path else QPixmap()
        if not self._banner_pixmap.isNull():
            dpr = self.devicePixelRatioF()
            banner = self._banner_pixmap.scaled(
                round(500 * dpr), round(190 * dpr),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            banner.setDevicePixelRatio(dpr)
            self._banner_lbl.setPixmap(banner)
            self._banner_lbl.setAccessibleName("CuerdOS")

        # 299 px mantiene el tamaño original de las ilustraciones del tour.
        self._image_lbl = SquareImageLabel(side_len=299)
        # Ambos recursos ocupan la misma celda. La cuadrícula los centra
        # explícitamente: el arte 1:1 queda centrado en los 520 px del host,
        # igual que el banner panorámico.
        visual_grid.addWidget(
            self._image_lbl, 0, 0, Qt.AlignmentFlag.AlignCenter
        )
        visual_grid.addWidget(
            self._banner_lbl, 0, 0, Qt.AlignmentFlag.AlignCenter
        )
        self._banner_lbl.hide()
        # Diapositiva de órbita: CuerdOS (planeta) + GNU / Linux / Void (lunas).
        self._orbit = OrbitWidget()
        self._orbit.setFixedSize(520, 299)
        # Vera con su boleto: ilustración vertical, escalada por altura.
        vera_path = find_asset("vera-ticket.webp")
        vera = QPixmap(vera_path) if vera_path else QPixmap()
        self._vera_lbl = VeraLabel(vera)
        self._vera_lbl.setAccessibleName("Vera")
        visual_grid.addWidget(self._vera_lbl, 0, 0)
        self._vera_lbl.hide()
        visual_grid.addWidget(self._orbit, 0, 0, Qt.AlignmentFlag.AlignCenter)
        self._orbit.hide()
        nav_row.addWidget(self._visual_host, 0, Qt.AlignmentFlag.AlignVCenter)
        nav_row.addStretch(1)
        root.addLayout(nav_row, 1)

        # Título + subtítulo de la diapositiva actual. Reservan siempre la
        # misma altura (2 líneas cada uno) para que la
        # fila visual central nunca se
        # desplace verticalmente al cambiar de diapositiva, aunque el
        # texto de una diapositiva concreta sea más corto o no tenga
        # subtítulo.
        self._title_lbl = QLabel()
        self._title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_lbl.setWordWrap(True)
        tf = scaled_font(QApplication.font(), 1.65, bold=True)
        self._title_lbl.setFont(tf)
        self._title_lbl.setMinimumHeight(QFontMetrics(tf).lineSpacing() * 2 + 4)
        root.addWidget(self._title_lbl)

        self._subtitle_lbl = HeartLabel()
        self._subtitle_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle_lbl.setWordWrap(True)
        sf = scaled_font(QApplication.font(), 1.1)
        self._subtitle_lbl.setFont(sf)
        self._subtitle_lbl.setMinimumHeight(QFontMetrics(sf).lineSpacing() * 2 + 4)
        self._subtitle_lbl.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        root.addWidget(self._subtitle_lbl)

        # La imagen y los textos entran suavemente en cada cambio de página.
        self._transition_group = None
        self._image_effect = self._make_fade_effect(self._visual_host)
        self._title_effect = self._make_fade_effect(self._title_lbl)
        self._subtitle_effect = self._make_fade_effect(self._subtitle_lbl)

        root.addSpacing(18)
        self._dots_gap = root.itemAt(root.count() - 1).spacerItem()

        # Puntos indicadores de progreso.
        dots_row = QHBoxLayout()
        dots_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dots_row.setSpacing(10)
        self._dots: list[QLabel] = []
        for _ in self._SLIDES:
            dot = QLabel("●")
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._dots.append(dot)
            dots_row.addWidget(dot)
        self._back_btn = CircleIconButton(direction="left", diameter=round(48 * ui_scale()))
        self._back_btn.setAccessibleName(T("first_back"))
        self._back_btn.setToolTip(T("first_back"))
        self._back_btn.clicked.connect(self._on_back)

        self._next_btn = CircleIconButton(direction="right", diameter=round(48 * ui_scale()))
        self._next_btn.clicked.connect(self._on_continue)

        # Última diapositiva: píldora con texto explícito en vez de flecha.
        self._finish_btn = PrimaryButton(T("first_get_started"))
        self._finish_btn._radius = 22.0
        self._finish_btn.setFont(scaled_font(QApplication.font(), 1.1, bold=True))
        self._finish_btn.setFixedHeight(round(44 * ui_scale()))
        self._finish_btn.setMinimumWidth(
            self._finish_btn.fontMetrics().horizontalAdvance(T("first_get_started")) + 64)
        self._finish_btn.clicked.connect(self._finish_tour)
        self._finish_btn.hide()

        # Los puntos indican el progreso (el texto "Paso x de y" sobraba;
        # queda como nombre accesible). Las dos ranuras laterales miden lo
        # mismo, así los puntos quedan centrados exactamente en la ventana.
        slot_w = max(150, self._finish_btn.minimumWidth() + 8)
        left_slot = self._left_slot = QWidget(); left_slot.setFixedWidth(slot_w)
        ll = QHBoxLayout(left_slot); ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(self._back_btn); ll.addStretch(1)
        right_slot = self._right_slot = QWidget(); right_slot.setFixedWidth(slot_w)
        rl = QHBoxLayout(right_slot); rl.setContentsMargins(0, 0, 0, 0)
        rl.addStretch(1); rl.addWidget(self._next_btn); rl.addWidget(self._finish_btn)

        self._dots_host = QWidget()
        self._dots_host.setLayout(dots_row)

        footer = QHBoxLayout()
        footer.setSpacing(0)
        footer.addWidget(left_slot)
        footer.addStretch(1)
        footer.addWidget(self._dots_host)
        footer.addStretch(1)
        footer.addWidget(right_slot)
        root.addLayout(footer)
        for btn in (self._skip_btn, self._back_btn, self._next_btn, self._finish_btn):
            juice(btn, "juice_words")

        # Última diapositiva: layout propio (texto + controles a la izquierda,
        # Vera grande a la derecha). Son capas hijas de la ventana, no del layout.
        self._final = FinalPage(len(self._SLIDES), self._on_back, self._finish_tour, self)
        self._final.hide()
        self._fly = FlyingVera(self)
        self._fly.setGeometry(0, 0, self.width(), self.height())
        self._fly.hide()
        card_path = find_asset("vera-card.webp")
        self._card_pixmap = QPixmap(card_path) if card_path else QPixmap()

        self._base_pos = {}
        self._slide_dir = 0
        self._transition_group = None
        self._apply_scale()
        self._refresh_slide()

        # Intro "Hola" en todos los idiomas: cubre el tour y se disuelve al
        # terminar (o al hacer clic / pulsar Esc). Solo en el primer arranque.
        # La intro se crea ya visible (tapa el tour desde el primer
        # fotograma) y el tour permanece transparente hasta que se
        # disuelve: así no hay parpadeo al abrir ni un salto al revelarlo.
        self._intro = HelloIntro(self)
        self._intro.revealing.connect(self._animate_transition)   # entra mientras la intro se disuelve
        self._intro.finished.connect(self._on_intro_finished)
        self._intro_started = False
        if self._transition_group:
            self._transition_group.stop()
        for effect in (self._image_effect, self._title_effect, self._subtitle_effect):
            effect.setOpacity(0.0)

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------

    def _make_fade_effect(self, widget):
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(1.0)
        widget.setGraphicsEffect(effect)
        return effect

    # ------------------------------------------------------------------
    # Escalado
    # ------------------------------------------------------------------
    def _apply_scale(self):
        """Ajusta todo el recorrido al tamaño actual de la ventana."""
        W, H = self.width(), self.height()
        base_w, base_h = self._design
        s = round(max(1.0, min(W / base_w, H / base_h)), 3)
        sw = min(W, round(base_w * s))
        self._stage.setGeometry((W - sw) // 2, 0, sw, H)
        if s != self._scale:
            self._scale = s
            self._scale_widgets(s, s * ui_scale())

        if self._transition_group:
            self._transition_group.stop()
            for effect in (self._image_effect, self._title_effect, self._subtitle_effect):
                effect.setOpacity(1.0)
        self._root.invalidate()
        self._root.activate()
        self._store_base_positions()

        self._final.set_geometry_for(W, H, self._stage.x(), sw)
        self._fly.setGeometry(0, 0, W, H)
        if not self._final.isHidden():
            self._final.set_slide(self._current_slide)
            if not self._card_pixmap.isNull():
                self._fly.place(self._card_pixmap, self._vera_target())

    def _scale_widgets(self, s: float, k: float):
        """``s`` escala las fuentes (en puntos); ``k`` las medidas en píxeles."""
        def px(v):
            return round(v * k)

        app_font = QApplication.font()
        self._root.setContentsMargins(px(28), px(20), px(28), px(28))
        self._skip_btn.setFont(scaled_font(app_font, s))
        self._skip_btn._radius = 16.0 * k
        self._skip_btn.setFixedSize(
            self._skip_btn.fontMetrics().horizontalAdvance(self._skip_btn.text()) + px(40),
            px(32))

        self._visual_host.k = self._vera_lbl.k = k
        self._visual_host.updateGeometry()
        self._banner_lbl.setFixedSize(px(520), px(299))
        if not self._banner_pixmap.isNull():
            dpr = self.devicePixelRatioF()
            banner = self._banner_pixmap.scaled(
                round(px(500) * dpr), round(px(190) * dpr),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            banner.setDevicePixelRatio(dpr)
            self._banner_lbl.setPixmap(banner)
        self._image_lbl.set_side(px(299), px(24))
        self._orbit.setFixedSize(px(520), px(299))

        for label, scale, bold in ((self._title_lbl, 1.65, True),
                                   (self._subtitle_lbl, 1.1, False)):
            font = scaled_font(app_font, scale * s, bold=bold)
            label.setFont(font)
            label.setMinimumHeight(QFontMetrics(font).lineSpacing() * 2 + px(4))

        self._dots_gap.changeSize(0, px(18))
        for i, dot in enumerate(self._dots):
            size = 1.5 if i == self._current_slide else 0.9
            dot.setFont(scaled_font(app_font, size * s))
        for btn in (self._back_btn, self._next_btn):
            btn.set_diameter(px(48))
        _scale_pill(self._finish_btn, s, k)
        slot_w = max(px(150), self._finish_btn.minimumWidth() + px(8))
        self._left_slot.setFixedWidth(slot_w)
        self._right_slot.setFixedWidth(slot_w)
        self._final.set_scale(s, k)

    def _vera_target(self):
        """(centro x, arriba, alto) de Vera en la última diapositiva."""
        stage = self._stage.geometry()
        fw = stage.width() * 0.42
        fh = fw * self._card_pixmap.height() / self._card_pixmap.width()
        cx = stage.x() + stage.width() * (1 - 0.057) - fw / 2.0
        return (cx, self.height() * 0.15, fh)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_scale()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._intro_started:
            self._intro_started = True
            self._intro.start()            # sin retardo: evita el parpadeo inicial
        # Guardar las posiciones finales una vez el layout ha cuajado:
        # las transiciones deslizan desde un desplazamiento hasta ellas.
        QTimer.singleShot(0, self._store_base_positions)

    def _on_intro_finished(self):
        self._intro.deleteLater()       # el tour ya entró durante el desvanecido
        self.setFocus()

    def _store_base_positions(self):
        for w in (self._visual_host, self._title_lbl, self._subtitle_lbl):
            self._base_pos[w] = QPoint(w.pos())

    def _animate_transition(self):
        if self._transition_group:
            self._transition_group.stop()
        widgets = (self._visual_host, self._title_lbl, self._subtitle_lbl)
        for w in widgets:                      # reponer si se interrumpió
            if w in self._base_pos:
                w.move(self._base_pos[w])
        effects = (self._image_effect, self._title_effect, self._subtitle_effect)
        for effect in effects:
            effect.setOpacity(0.0)
        group = QParallelAnimationGroup(self)
        for effect in effects:
            animation = QPropertyAnimation(effect, b"opacity", group)
            animation.setDuration(280)
            animation.setStartValue(0.0)
            animation.setEndValue(1.0)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            group.addAnimation(animation)
        # Deslizamiento horizontal: entra desde la derecha al avanzar y
        # desde la izquierda al retroceder, a la vez que se desvanece.
        if self._slide_dir and self._base_pos:
            for w in widgets:
                end = self._base_pos[w]
                slide = QPropertyAnimation(w, b"pos", group)
                slide.setDuration(340)
                slide.setStartValue(QPoint(end.x() + 48 * self._slide_dir, end.y()))
                slide.setEndValue(end)
                slide.setEasingCurve(QEasingCurve.Type.OutCubic)
                group.addAnimation(slide)
        self._transition_group = group
        # No usar DeleteWhenStopped: conservamos la referencia para poder
        # detener limpiamente una transición si el usuario pulsa varias
        # veces Atrás/Siguiente antes de que termine.
        group.start()

    def _refresh_slide(self):
        image_name, title_key, subtitle_key = self._SLIDES[self._current_slide]

        is_brand_cover = image_name == "cuerdos-banner.webp" and not self._banner_pixmap.isNull()
        is_orbit = image_name == "orbit"
        self._subtitle_lbl.heart = is_orbit and subtitle_key == "tour_s2_subtitle"
        self._subtitle_lbl.update()
        is_vera = image_name == "vera-ticket.webp" and self._vera_lbl.pixmap() is not None \
            and not self._vera_lbl.pixmap().isNull()
        is_card = image_name == "vera-card.webp"
        self._show_final(is_card)
        self._orbit.setVisible(is_orbit)
        self._vera_lbl.setVisible(is_vera)
        self._visual_host.set_min_h(150 if (is_vera or is_card) else 299)
        if is_orbit or is_vera or is_card:
            self._image_lbl.hide()
            self._banner_lbl.hide()
        elif is_brand_cover:
            self._image_lbl.hide()
            self._banner_lbl.show()
        else:
            self._image_lbl.set_image_path(
                find_asset("fmt1.webp") if image_name == "cuerdos-banner.webp"
                else find_asset(image_name)
            )
            self._banner_lbl.hide()
            self._image_lbl.show()
        self._title_lbl.setText(T(title_key))

        subtitle = T(subtitle_key) if subtitle_key else ""
        self._subtitle_lbl.setText(subtitle)

        for i, dot in enumerate(self._dots):
            if i == self._current_slide:
                dot.setFont(scaled_font(QApplication.font(), 1.5 * self._scale))
                dot.setForegroundRole(QPalette.ColorRole.Highlight)
            else:
                dot.setFont(scaled_font(QApplication.font(), 0.9 * self._scale))
                dot.setForegroundRole(QPalette.ColorRole.PlaceholderText)

        self._dots_host.setAccessibleName(T("tour_step").format(
            current=self._current_slide + 1, total=len(self._SLIDES)
        ))

        self._back_btn.setEnabled(self._current_slide > 0)
        is_last = self._current_slide == len(self._SLIDES) - 1
        self._next_btn.setToolTip(T("first_get_started") if is_last else T("first_continue"))
        self._next_btn.setAccessibleName(
            T("first_get_started") if is_last else T("first_continue")
        )
        self._next_btn.setVisible(not is_last)
        self._finish_btn.setVisible(is_last)
        self._animate_transition()

    def _show_final(self, show: bool):
        """Entra/sale del layout de la última diapositiva."""
        if not show:
            self._final.stop()
            self._final.hide()
            self._fly.stop()
            self._fly.hide()
            return
        if self._card_pixmap.isNull() or not self._final.isHidden():
            return
        W, H = self.width(), self.height()
        # Punto de partida: dónde está Vera en la diapositiva del boleto.
        host = self._visual_host
        o = host.mapTo(self, QPoint(0, 0))
        fr = self._vera_lbl.figure_rect()
        start = (o.x() + fr.center().x(), o.y() + fr.top(), fr.height())
        # Destino: columna derecha, grande, recortada por el borde inferior.
        end = self._vera_target()
        self._final.set_slide(self._current_slide)
        self._final.title.setText(T("tour_s4_title"))
        self._final.subtitle.setText(T("tour_s4_subtitle"))
        self._final.show()
        self._final.raise_()
        self._fly.setGeometry(0, 0, W, H)
        self._fly.show()
        self._fly.raise_()
        self._final.play_in()
        self._fly.play(self._vera_lbl.pixmap(), self._card_pixmap, start, end)

    def _on_back(self):
        if self._current_slide > 0:
            self._current_slide -= 1
            self._slide_dir = -1
            self._refresh_slide()

    def _on_continue(self):
        if self._current_slide < len(self._SLIDES) - 1:
            self._current_slide += 1
            self._slide_dir = 1
            self._refresh_slide()
        else:
            self._finish_tour()

    def _finish_tour(self):
        """Finaliza el primer recorrido y abre Inicio, incluso al omitirlo."""
        mark_first_run_done()
        # Primer arranque: activar el inicio automático (si aún no lo está,
        # ya sea por entrada de usuario o de sistema). La casilla de la
        # ventana principal lo detecta con autostart_is_enabled().
        try:
            if not autostart_is_enabled():
                autostart_enable()
        except OSError:
            pass
        self.on_done()
        self.accept()

    # Mantener nombre público antiguo por compatibilidad
    def on_continue(self):
        self._on_continue()

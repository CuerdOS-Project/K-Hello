#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hello_intro.py — Intro "Hola" de primer arranque de K-Hello.

Inspirada en la pantalla de bienvenida de macOS: un saludo grande que se
va escribiendo y se desvanece, y el siguiente idioma toma su lugar. Aquí en
tipografía Outfit (sin cursiva) y sobre un fondo de halos de marca.

Los saludos se repiten en bucle hasta que el usuario hace clic (o pulsa
Esc / Enter / Espacio). Por encima del texto vuela el avión de cuerdos.svg
describiendo trayectorias aleatorias (ondas, rizos, picados...).

Todo se dibuja en paintEvent a partir de un único reloj (QElapsedTimer),
así que la animación es determinista, no acumula animaciones sueltas y no
depende de widgets hijos.

Uso:
    intro = HelloIntro(parent)          # cubre todo el padre
    intro.finished.connect(...)
    intro.start()
"""

from __future__ import annotations

import math
import os
import random

from PySide6.QtCore import Qt, Signal, QTimer, QElapsedTimer, QEasingCurve, QPointF, QRectF
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QLinearGradient,
                           QPainter, QPainterPath, QPalette, QRadialGradient, QPen)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

from translations import (T, get_translation, get_language, _TRANSLATIONS_DIR,
                          AVAILABLE_LANGUAGES)
from core import find_asset

# Orden de los saludos: alterna escrituras (latino / CJK / cirílico) para que
# el ritmo visual cambie de una a otra, como en la intro de macOS.
_ORDER = ("en", "es", "ja", "fr", "ko", "de", "ru", "pt", "it", "tr",
          "eu", "pl", "gl", "ca")

_FONT_FAMILY = "Outfit"
_font_loaded = False


def load_outfit() -> str:
    """Registra la fuente Outfit incluida en assets/fonts (una sola vez).
    Si no está, Qt cae en la fuente del sistema sin romper nada."""
    global _font_loaded, _FONT_FAMILY
    if not _font_loaded:
        _font_loaded = True
        path = find_asset("Outfit.ttf")
        if path:
            fid = QFontDatabase.addApplicationFont(path)
            fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            if fams:
                _FONT_FAMILY = fams[0]
    return _FONT_FAMILY


def greetings(active_lang: str | None = None) -> list[str]:
    """Saludos de los idiomas disponibles en K-Hello, sin repetidos. El idioma
    activo va el último: el usuario termina leyendo su propio "Hola"."""
    active = active_lang or get_language()
    # Solo los idiomas que K-Hello ofrece (AVAILABLE_LANGUAGES) y que tienen
    # archivo de traducción. _ORDER fija el ritmo visual; los idiomas nuevos
    # que no estén en _ORDER se añaden al final.
    avail = [c for c in AVAILABLE_LANGUAGES
             if c != "auto" and (_TRANSLATIONS_DIR / f"{c}.json").is_file()]
    langs = [c for c in _ORDER if c in avail] + [c for c in avail if c not in _ORDER]
    if active in langs:
        langs.remove(active)
        langs.append(active)
    out: list[str] = []
    for code in langs:
        text = get_translation("intro_hello", code)
        if text == "intro_hello":
            continue
        if text in out:
            # El repetido se descarta, pero si es el del idioma activo
            # debe quedar al final.
            if code == active:
                out.remove(text)
                out.append(text)
            continue
        out.append(text)
    return out


def _smooth(x: float) -> float:
    return x * x * (3.0 - 2.0 * x)


_OUT_CUBIC = QEasingCurve(QEasingCurve.Type.OutCubic)
_IN_OUT = QEasingCurve(QEasingCurve.Type.InOutCubic)


class _Flight:
    """Una pasada del avión: trayectoria aleatoria de derecha a izquierda.

    El avión conserva su orientación original (morro a la izquierda, tal
    como está dibujado en cuerdos.svg): no se voltea, solo se inclina
    siguiendo la tangente de la trayectoria. Posición analítica en función
    del tiempo local, así que es determinista y barata de evaluar."""

    def __init__(self, rng: random.Random, w: int, h: int, t0: float):
        self.t0 = t0
        self.size = h * rng.uniform(0.10, 0.16)       # ancho del avión
        self.kind = rng.choice(("wave", "wave", "loop", "swoop"))
        self.v = w * rng.uniform(0.12, 0.19)           # px/s hacia la izquierda
        self.xs = w + self.size
        self.y0 = h * rng.uniform(0.18, 0.82)
        self.phi = rng.uniform(0, math.tau)
        self.phi2 = rng.uniform(0, math.tau)
        self.amp = h * rng.uniform(0.05, 0.16)
        self.freq = rng.uniform(0.9, 1.7)
        r = h * rng.uniform(0.08, 0.13)
        self.r = r
        self.omega = self.v * rng.uniform(1.7, 2.5) / r  # r·ω > v → hay rizo
        self.h = h
        self.w = w
        self.end_x = -self.size * 1.5

    def pos(self, s: float):
        if self.kind == "loop":
            x = self.xs - (self.v * s - self.r * math.sin(self.omega * s + self.phi) + self.r * math.sin(self.phi))
            y = (self.y0 + self.r * math.cos(self.omega * s + self.phi)
                 + self.amp * 0.35 * math.sin(self.freq * 0.5 * s + self.phi2))
        elif self.kind == "swoop":
            x = self.xs - self.v * s
            y = (self.y0 + self.amp * math.sin(self.freq * s + self.phi)
                 + self.amp * 0.6 * math.sin(self.freq * 2.3 * s + self.phi2))
        else:
            x = self.xs - self.v * s
            y = self.y0 + self.amp * math.sin(self.freq * s + self.phi)
        # Mantener el vuelo dentro de la ventana en vertical.
        lo, hi = self.size * 0.4, self.h - self.size * 0.4
        return x, min(hi, max(lo, y))

    def state(self, t: float):
        """(x, y, giro en radianes, terminado)"""
        s = max(0.0, t - self.t0)
        x, y = self.pos(s)
        x2, y2 = self.pos(s + 0.03)
        dx, dy = x2 - x, y2 - y
        rot = math.atan2(dy, dx) - math.pi if (dx or dy) else 0.0
        rot = (rot + math.pi) % math.tau - math.pi
        done = x < self.end_x and s > 0.5 or s > 40.0
        return x, y, rot, done


class HelloIntro(QWidget):
    finished = Signal()
    revealing = Signal()    # empieza el desvanecido final: el tour puede entrar

    # Segundos por saludo (más pausados que antes): los primeros se quedan
    # más, luego el ritmo sube un poco y el idioma del usuario cierra cada
    # vuelta con una pausa mayor.
    _FIRST, _MID, _LAST = 2.8, 2.1, 2.9
    _WRITE = 0.95          # tiempo que tarda en "escribirse"
    _FADE_OUT = 0.35       # desvanecido final de cada saludo
    _END_FADE = 0.55       # desvanecido de toda la intro al terminar

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self._family = load_outfit()
        self._words = greetings()
        n = len(self._words)
        self._durs = [self._FIRST if i < 2 else self._LAST if i == n - 1 else
                      max(1.6, self._MID - 0.03 * (i - 2))
                      for i in range(n)]
        self._starts = [sum(self._durs[:i]) for i in range(n)]
        self._total = sum(self._durs)           # duración de UNA vuelta

        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._done = False
        self._end_t = None          # instante del clic (None = en bucle)
        self._held = (0, 0.0)       # saludo congelado al hacer clic
        self._skip_text = T("intro_skip")
        self._mouse = (0.5, 0.5)    # posición relativa del cursor (paralaje)
        self.setMouseTracking(True)

        # Avión (cuerdos.svg) con vuelos aleatorios.
        self._plane = None
        path = find_asset("cuerdos.svg")
        if path:
            r = QSvgRenderer(path)
            if r.isValid():
                self._plane = r
        self._rng = random.Random()
        self._flight: _Flight | None = None
        self._next_flight_t = 0.35

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        parent.installEventFilter(self)
        self.setGeometry(parent.rect())
        # Visible desde el primer fotograma de la ventana (sin parpadeo del
        # tour debajo): el reloj arranca después, en start().
        self.show()
        self.raise_()

    # ------------------------------------------------------------------
    def start(self):
        if not self._words:
            self._finish()
            return
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.setFocus()
        self._clock.start()
        self._timer.start()

    def eventFilter(self, obj, ev):
        if obj is self.parentWidget() and ev.type() == ev.Type.Resize:
            self.setGeometry(self.parentWidget().rect())
        return super().eventFilter(obj, ev)

    def _t(self) -> float:
        return self._clock.elapsed() / 1000.0 if self._clock.isValid() else 0.0

    def _tick(self):
        if self._end_t is not None and self._t() - self._end_t >= self._END_FADE:
            self._finish()
        else:
            self.update()

    def _finish(self):
        if self._done:
            return
        self._done = True
        self._timer.stop()
        self.hide()
        self.finished.emit()

    def mouseMoveEvent(self, ev):
        w, h = max(1, self.width()), max(1, self.height())
        self._mouse = (ev.position().x() / w, ev.position().y() / h)

    # Salir con clic, Esc, Enter o Espacio
    def mousePressEvent(self, _ev):
        self._skip()

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter,
                        Qt.Key.Key_Space):
            self._skip()
        else:
            super().keyPressEvent(ev)

    def _skip(self):
        # El saludo actual queda congelado y visible mientras la intro se
        # disuelve y revela el tour.
        if self._end_t is not None or not self._clock.isValid():
            return
        t = self._t()
        i, lt = self._current(t % self._total)
        self._held = (i, min(lt, self._durs[i] - self._FADE_OUT))
        self._end_t = t
        self.revealing.emit()

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def paintEvent(self, _ev):
        t = self._t()
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        # Desvanecido global tras el clic: revela el tour que hay debajo.
        if self._end_t is not None:
            end = min(1.0, max(0.0, (t - self._end_t) / self._END_FADE))
            p.setOpacity(1.0 - _smooth(end))

        self._paint_background(p, w, h, t)
        if self._clock.isValid():
            self._paint_plane(p, w, h, t)
            if self._end_t is None:
                i, lt = self._current(t % self._total)
                self._paint_greeting(p, w, h, i, lt, held=False)
            else:
                self._paint_greeting(p, w, h, *self._held, held=True)
            self._paint_hint(p, w, h, t)
        p.end()

    def _accent_colors(self):
        """(base oscura A, base oscura B, halo 1, halo 2, halo 3) derivados del
        color de énfasis (Highlight) del sistema."""
        acc = self.palette().color(QPalette.ColorRole.Highlight)
        h, sat, val, _ = acc.getHsvF()
        h = 0.0 if h < 0 else h
        sat = max(0.45, sat)

        def hue(dh, s_=sat, v=1.0):
            return QColor.fromHsvF((h + dh) % 1.0, min(1.0, s_), v)

        base_a = QColor.fromHsvF(h, min(1.0, sat), 0.10)
        base_b = QColor.fromHsvF((h + 0.10) % 1.0, min(1.0, sat), 0.13)
        return (base_a, base_b,
                QColor(acc),
                hue(0.11, sat * 0.95, max(0.7, val)),
                hue(-0.09, sat * 0.9, max(0.7, val)))

    def _paint_background(self, p: QPainter, w: int, h: int, t: float):
        base_a, base_b, c1, c2, c3 = self._accent_colors()
        g = QLinearGradient(0, 0, w * 0.3, h)
        g.setColorAt(0.0, base_a)
        g.setColorAt(1.0, base_b)
        p.fillRect(self.rect(), g)

        # Tres halos del color de énfasis que se desplazan por la ventana y
        # se apartan un poco del cursor (paralaje suave).
        mx, my = self._mouse
        halos = ((c1, 0.28, 0.62, 0.0, 0.50, 0.42, 1.0),
                 (c2, 0.74, 0.34, 2.1, 0.40, 0.55, 0.9),
                 (c3, 0.52, 0.85, 4.2, 0.60, 0.35, 0.8))
        p.setPen(Qt.PenStyle.NoPen)
        for color, bx, by, ph, sx, sy, k in halos:
            cx = w * bx + math.sin(t * sx * 0.9 + ph) * w * 0.20 - (mx - 0.5) * w * 0.10 * k
            cy = h * by + math.cos(t * sy * 0.9 + ph) * h * 0.18 - (my - 0.5) * h * 0.10 * k
            r = max(w, h) * 0.55
            rg = QRadialGradient(cx, cy, r)
            c0 = QColor(color); c0.setAlpha(125)
            cm = QColor(color); cm.setAlpha(38)
            ce = QColor(color); ce.setAlpha(0)
            rg.setColorAt(0.0, c0)
            rg.setColorAt(0.55, cm)
            rg.setColorAt(1.0, ce)
            p.setBrush(rg)
            p.drawEllipse(QPointF(cx, cy), r, r)

    def _paint_plane(self, p: QPainter, w: int, h: int, t: float):
        if self._plane is None:
            return
        f = self._flight
        if f is not None and f.state(t)[3]:
            self._flight = f = None
            self._next_flight_t = t + self._rng.uniform(0.4, 1.4)
        if f is None:
            if t < self._next_flight_t:
                return
            self._flight = f = _Flight(self._rng, w, h, t)
        x, y, rot, _ = f.state(t)
        size = f.size
        ar = self._plane.defaultSize()
        ratio = ar.height() / ar.width() if ar.width() else 0.54
        p.save()
        p.translate(x, y)
        p.rotate(math.degrees(rot))
        p.setOpacity(p.opacity() * 0.92)
        self._plane.render(p, QRectF(-size / 2, -size * ratio / 2, size, size * ratio))
        p.restore()

    def _current(self, t: float):
        """(índice, tiempo local) del saludo activo en la vuelta actual."""
        for i in range(len(self._words) - 1, -1, -1):
            if t >= self._starts[i]:
                return i, t - self._starts[i]
        return 0, 0.0

    def _paint_greeting(self, p: QPainter, w: int, h: int, i: int, lt: float,
                        held: bool):
        if not self._words:
            return
        dur = self._durs[i]

        # Tamaño relativo a la ventana; el texto se ajusta a 80 % del ancho.
        font = QFont(self._family)
        font.setWeight(QFont.Weight.Light)
        try:   # Outfit es variable: fijar el eje de peso (Qt >= 6.7)
            font.setVariableAxis(QFont.Tag("wght"), 300.0)
        except Exception:
            pass
        font.setPixelSize(int(h * 0.20))
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        word = self._words[i]
        fm = QFontMetricsF(font)
        tw = fm.horizontalAdvance(word)
        if tw > w * 0.8:
            font.setPixelSize(max(12, int(font.pixelSize() * w * 0.8 / tw)))
            fm = QFontMetricsF(font)
            tw = fm.horizontalAdvance(word)

        # Fases: escritura (wipe suave) → pausa → salida (desvanecido+deriva).
        write = _OUT_CUBIC.valueForProgress(min(1.0, lt / self._WRITE))
        out_start = dur - self._FADE_OUT
        out = 0.0
        if lt > out_start and not held:
            out = _IN_OUT.valueForProgress(min(1.0, (lt - out_start) / self._FADE_OUT))

        alpha = 1.0 - out
        rise = (1.0 - write) * h * 0.025          # sube un poco mientras se escribe
        drift = -out * h * 0.02                   # y se eleva al salir
        scale = 1.0 + out * 0.04 + (1.0 - write) * -0.02

        x0 = (w - tw) / 2.0
        base = h * 0.5 + (fm.ascent() - fm.descent()) / 2.0 + rise + drift

        path = QPainterPath()
        # Outfit es variable y trae contornos solapados: relleno por
        # devanado, si no el solape queda como un hueco.
        path.setFillRule(Qt.FillRule.WindingFill)
        path.addText(QPointF(0, 0), font, word)
        p.save()
        p.translate(w / 2.0, base)
        p.scale(scale, scale)
        p.translate(-w / 2.0 + x0, 0)

        # Gradiente horizontal: opaco hasta el "frente" de escritura, con un
        # borde suave de ~28 % del ancho. Es lo que simula el trazo. Una vez
        # escrito del todo (frente fuera del texto) el relleno es sólido: antes
        # las posiciones coincidían en 1.0 y quedaba un degradado a la derecha
        # que oscurecía las últimas letras.
        feather = 0.28
        front = write * (1.0 + feather)
        white = QColor(255, 255, 255)
        if front - feather >= 1.0:
            solid = QColor(white); solid.setAlphaF(max(0.0, min(1.0, alpha)))
            grad = solid
        else:
            p1 = max(0.0, front - feather)
            grad = QLinearGradient(0, 0, tw, 0)
            c_on = QColor(white); c_on.setAlphaF(alpha)
            grad.setColorAt(0.0, c_on)
            grad.setColorAt(p1, c_on)
            if front < 1.0:
                c_off = QColor(white); c_off.setAlphaF(0.0)
                grad.setColorAt(max(front, p1 + 1e-4), c_off)
                grad.setColorAt(1.0, c_off)
            else:    # el borde suave llega a 1.0 sin cerrarse
                c_end = QColor(white)
                c_end.setAlphaF(max(0.0, 1.0 - (1.0 - p1) / feather) * alpha)
                grad.setColorAt(1.0, c_end)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawPath(path)
        p.restore()

    def _paint_hint(self, p: QPainter, w: int, h: int, t: float):
        # Aviso de salida, discreto, aparece a los 1.2 s.
        a = min(1.0, max(0.0, (t - 1.2) / 0.6)) * 0.7
        if a <= 0.0:
            return
        f = QFont(self._family)
        f.setPixelSize(max(11, int(h * 0.022)))
        f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 104)
        p.setFont(f)
        c = QColor(255, 255, 255); c.setAlphaF(a)
        p.setPen(c)
        p.drawText(QRectF(0, h - h * 0.085, w, h * 0.05),
                   Qt.AlignmentFlag.AlignCenter, self._skip_text)

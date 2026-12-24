#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
juice.py — Efecto «gelatina» al pasar el cursor por un botón: rebote,
letras en ola, rayitas que estallan y una palabra que salta.

Uso:  juice(boton, "juice_install")     (con el botón ya metido en su ventana)

El segundo argumento es una clave de traducción; si el texto trae varias
palabras separadas por «|», sale una al azar (sin repetir la anterior).
También admite una función que devuelva la palabra.

El botón real sigue en su sitio (recibe clics y foco); mientras dura el
efecto no se pinta y una capa transparente dibuja su copia animada, así
nunca se recorta aunque crezca o gire.
"""

from __future__ import annotations

import math
import random

from PySide6.QtCore import Qt, QEvent, QElapsedTimer, QObject, QPoint, QPointF, QTimer
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QPainter,
                           QPainterPath, QPalette, QPen, QPixmap, QRegion)
from PySide6.QtWidgets import QLabel, QWidget

from core import find_asset
from translations import T

DURATION = 0.95          # segundos
_family: str | None = None
_last_word = ""


def _pick_word(key) -> str:
    """Se resuelve en cada pasada, así sigue al idioma activo."""
    global _last_word
    if callable(key):        # p. ej. el nombre del propio botón
        return key()
    words = T(key).split("|")
    _last_word = random.choice([w for w in words if w != _last_word] or words)
    return _last_word


def _word_family() -> str:
    """Fuente mínima incluida: japonés y coreano se ven aunque el sistema no
    tenga fuentes CJK instaladas."""
    global _family
    if _family is None:
        path = find_asset("khello-juice.otf")
        fid = QFontDatabase.addApplicationFont(path) if path else -1
        names = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        _family = names[0] if names else ""
    return _family


class _Juice(QObject):
    def __init__(self, button, key: str, color: QColor | None):
        super().__init__(button)
        self.button, self.key, self.color = button, key, color
        self.word = ""
        self.title = next((c for c in button.findChildren(QLabel)
                           if c.objectName() == "cardTitle"), None)
        self.layer: _Layer | None = None
        self.active = False
        self.capturing = False
        for w in (button, *button.findChildren(QWidget)):
            w.installEventFilter(self)

    def eventFilter(self, obj, ev):
        kind = ev.type()
        if obj is self.button:
            if kind == QEvent.Type.Enter and self.button.isEnabled() and not self.active:
                self.start()
            elif kind == QEvent.Type.Hide:
                self.stop()
        # Mientras se anima, el original no se pinta (salvo al copiarlo).
        return kind == QEvent.Type.Paint and self.active and not self.capturing

    def start(self):
        window = self.button.window()
        if self.layer is None:
            self.layer = window.findChild(_Layer) or _Layer(window)
        self.word = _pick_word(self.key)
        self.active = True
        self.layer.add(self)
        self._repaint()

    def stop(self):
        if self.active:
            self.active = False
            self.layer.remove(self)
            self._repaint()

    def _repaint(self):
        self.button.update()
        for child in self.button.findChildren(QWidget):
            child.update()

    # -- texto que hace la ola -----------------------------------------
    def letters(self):
        """(texto, x, línea base, fuente, color) o None si no hay texto de
        una sola línea que animar."""
        b = self.button
        if self.title is not None:
            lbl = self.title
            text, font = lbl.text(), lbl.font()
            color = lbl.palette().color(lbl.foregroundRole())
            origin = lbl.mapTo(b, QPoint(0, 0))
            box_w, box_h = lbl.width(), lbl.height()
        else:
            text, font = b.text(), b.font()
            role = QPalette.ColorRole.WindowText
            color = b._fg_color() if hasattr(b, "_fg_color") else b.palette().color(role)
            origin = QPoint(0, 0)
            box_w, box_h = b.width(), b.height()
        fm = QFontMetricsF(font)
        if not text or fm.horizontalAdvance(text) > box_w:
            return None
        x = origin.x() + (box_w - fm.horizontalAdvance(text)) / 2.0
        y = origin.y() + (box_h + fm.ascent() - fm.descent()) / 2.0
        return text, x, y, font, color

    def snapshot(self, without_text: bool) -> QPixmap:
        b = self.button
        dpr = b.devicePixelRatioF()
        pix = QPixmap(round(b.width() * dpr), round(b.height() * dpr))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.GlobalColor.transparent)
        self.capturing = True
        if without_text:
            b._hide_text = True
            if self.title is not None:
                pal = self.title.palette()
                clear = QPalette(pal)
                clear.setColor(self.title.foregroundRole(), QColor(0, 0, 0, 0))
                self.title.setPalette(clear)
        b.render(pix, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
        if without_text:
            b._hide_text = False
            if self.title is not None:
                self.title.setPalette(pal)
        self.capturing = False
        return pix


class _Layer(QWidget):
    """Capa transparente sobre toda la ventana; una por ventana."""

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self._running: dict[_Juice, QElapsedTimer] = {}
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.hide()

    def add(self, juice: _Juice):
        clock = QElapsedTimer()
        clock.start()
        self._running[juice] = clock
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self._timer.start()

    def remove(self, juice: _Juice):
        self._running.pop(juice, None)
        if not self._running:
            self._timer.stop()
            self.hide()
        self.update()

    def _tick(self):
        for juice, clock in list(self._running.items()):
            if clock.elapsed() >= DURATION * 1000:
                juice.stop()
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing
                         | QPainter.RenderHint.TextAntialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        for juice, clock in list(self._running.items()):
            self._paint_one(p, juice, clock.elapsed() / 1000.0)
        p.end()

    def _paint_one(self, p: QPainter, juice: _Juice, t: float):
        b = juice.button
        w, h = b.width(), b.height()
        top_left = QPointF(b.mapTo(self.parentWidget(), QPoint(0, 0)))
        center = top_left + QPointF(w / 2.0, h / 2.0)
        accent = QColor(juice.color or self.palette().color(QPalette.ColorRole.Highlight))
        if accent.lightness() < 150:
            accent = accent.lighter(150)

        # Rebote: aplasta/estira, gira y salta, amortiguándose.
        env = math.exp(-4.2 * t) * max(0.0, 1.0 - t / DURATION)
        wave = math.sin(math.tau * 3.0 * t)
        squash = min(0.14, 16.0 / max(w, 1))      # los anchos se deforman menos
        rot = min(5.0, 500.0 / max(w, 1)) * env * math.sin(math.tau * 2.4 * t)
        lift = -7.0 * math.sin(math.pi * min(1.0, t / 0.55))

        p.save()
        p.translate(center.x(), center.y() + lift)
        p.rotate(rot)
        p.scale(1.0 + squash * env * wave, 1.0 - squash * env * wave)
        p.translate(-w / 2.0, -h / 2.0)
        letters = juice.letters()
        p.drawPixmap(QPointF(0, 0), juice.snapshot(without_text=letters is not None))
        if letters:
            text, x, base, font, color = letters
            fm = QFontMetricsF(font)
            p.setFont(font)
            p.setPen(color)
            step = min(0.045, 0.35 / len(text))
            for i, ch in enumerate(text):
                u = max(0.0, t - i * step)
                dy = -9.0 * math.exp(-4.5 * u) * math.sin(math.tau * 2.3 * u)
                dy *= max(0.0, 1.0 - t / DURATION)
                p.drawText(QPointF(x + fm.horizontalAdvance(text[:i]), base + dy), ch)
        p.restore()

        # Rayitas que salen disparadas.
        if t < 0.38:
            k = t / 0.38
            color = QColor(accent)
            color.setAlphaF(1.0 - k * k)
            p.setPen(QPen(color, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            out = 8.0 + 20.0 * (1.0 - (1.0 - k) ** 3)
            for n in range(12):
                a = math.tau * (n + 0.5) / 12
                edge = QPointF(math.cos(a) * w / 2.0, math.sin(a) * h / 2.0)
                length = math.hypot(edge.x(), edge.y()) or 1.0
                d = QPointF(edge.x() / length, edge.y() / length)
                start = center + edge + d * out
                p.drawLine(start, start + d * (11.0 * (1.0 - k) + 2.0))

        self._paint_word(p, juice.word, accent, top_left, w, h, t)

    def _paint_word(self, p, word, accent, top_left, w, juice_h, t):
        k = min(1.0, t / 0.2)
        grow = 0.35 + 0.65 * (1.0 + 2.70158 * (k - 1) ** 3 + 1.70158 * (k - 1) ** 2)
        alpha = 1.0 if t < 0.6 else max(0.0, 1.0 - (t - 0.6) / (DURATION - 0.6))
        font = QFont(self.font())
        family = _word_family()
        if family:
            font.setFamily(family)
        font.setPixelSize(25)
        font.setWeight(QFont.Weight.Black)
        path = QPainterPath()
        path.addText(0, 0, font, word)
        box = path.boundingRect()
        path.translate(-box.center())
        # Arriba a la derecha del botón, sin salirse de la ventana.
        half_w, half_h = box.width() * 0.65, box.height() * 0.8
        x = min(max(top_left.x() + w * 0.85, half_w), self.width() - half_w)
        y = top_left.y() - 18 - 8 * k
        if y < half_h:       # sin sitio arriba (p. ej. «Omitir»): va debajo
            y = top_left.y() + juice_h + 22 + 8 * k
        p.save()
        p.setOpacity(alpha)
        p.translate(x, y)
        p.rotate(8.0 - 3.0 * math.sin(math.tau * 2.0 * t) * math.exp(-3.0 * t))
        p.scale(grow, grow)
        p.strokePath(path, QPen(QColor(0, 0, 0, 170), 5, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.fillPath(path, accent)
        p.restore()


def juice(button: QWidget, key: str, color: QColor | str | None = None) -> None:
    """Activa el efecto en un botón."""
    _Juice(button, key, QColor(color) if color else None)

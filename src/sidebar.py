#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sidebar.py — Barra de navegación superior de K-Hello.

Pestañas de sección (INICIO/REDES/HERRAMIENTAS/NUEVO USUARIO/APOYAR) en
una fila horizontal arriba de la ventana, con el selector de idioma (menú
discreto) y el botón "Acerca de" a la derecha, ambos solo-icono.
La clase se sigue llamando `Sidebar` por compatibilidad con el resto de
módulos (main_window.py), aunque ahora vive en la parte superior en vez
de en un lateral.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QSize, QEvent, QTimer
from PySide6.QtGui import QActionGroup, QPalette
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QButtonGroup,
    QSizePolicy, QToolButton, QMenu,
)

from core import find_asset
from theme import ui_scale
from translations import (
    T, AVAILABLE_LANGUAGES, get_language_pref, detect_system_locale,
)
from widgets import NavButton, tinted_icon

# Secciones de navegación: (id, archivo_svg, clave_traducción)
# Orden acorde al diagrama de referencia: INICIO, REDES, HERRAMIENTAS,
# NUEVO USUARIO, APOYAR. Los iconos son símbolos propios en assets/ para
# no depender del tema de iconos del sistema.
NAV_SECTIONS = [
    ("home",    "nav-home.svg",    "tab_home"),
    ("social",  "nav-social.svg",  "tab_social"),
    ("tools",   "nav-tools.svg",   "tab_tools"),
    ("newuser", "nav-newuser.svg", "tab_newuser"),
    ("support", "nav-support.svg", "tab_support"),
]


class Sidebar(QWidget):
    """Barra superior con pestañas de navegación + idioma + acerca de."""

    def __init__(self, on_section_changed, on_settings, on_language_changed=None, parent=None):
        super().__init__(parent)
        self.on_section_changed = on_section_changed
        self.on_settings = on_settings
        self.on_language_changed = on_language_changed

        self.setFixedHeight(round(56 * ui_scale()))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 8)
        root.setSpacing(10)

        # Pestañas de navegación: icono siempre, texto solo si está activa.
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, NavButton] = {}

        for section_id, icon_file, key in NAV_SECTIONS:
            btn = NavButton(T(key), find_asset(icon_file))
            btn.clicked.connect(lambda checked, sid=section_id: self._on_nav_clicked(sid))
            self._nav_group.addButton(btn)
            self._nav_buttons[section_id] = btn
            root.addWidget(btn)

        root.addStretch(1)

        # Selector de idioma discreto: solo el código ("ES") en tono
        # atenuado; la lista completa se despliega al pulsarlo.
        self.lang_btn = QToolButton()
        self.lang_btn.setAutoRaise(True)
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.lang_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.lang_btn.setMenu(QMenu(self.lang_btn))
        self._populate_lang_menu()
        root.addWidget(self.lang_btn)

        # Ajustes / Acerca de (solo icono, sin texto)
        self.settings_btn = QToolButton()
        self.settings_btn.setIconSize(QSize(18, 18))
        self.settings_btn.setToolTip(T("menu_about"))
        self.settings_btn.setAutoRaise(True)
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_btn.clicked.connect(self.on_settings)
        root.addWidget(self.settings_btn)

        # Sección activa por defecto
        self.set_active_section(NAV_SECTIONS[0][0])
        self._apply_colors()

    def _apply_colors(self):
        pal = self.palette()
        self.settings_btn.setIcon(tinted_icon(
            find_asset("info"), pal.color(QPalette.ColorRole.WindowText), 18))
        muted = pal.color(QPalette.ColorRole.PlaceholderText)
        btn_pal = self.lang_btn.palette()
        btn_pal.setColor(QPalette.ColorRole.ButtonText, muted)
        self.lang_btn.setPalette(btn_pal)

    def changeEvent(self, event):
        if (event.type() == QEvent.Type.PaletteChange
                and hasattr(self, "settings_btn")):
            self._apply_colors()
        super().changeEvent(event)

    # ------------------------------------------------------------------
    def _on_nav_clicked(self, section_id: str):
        self.on_section_changed(section_id)

    def set_active_section(self, section_id: str):
        btn = self._nav_buttons.get(section_id)
        if btn:
            btn.setChecked(True)

    def refresh_texts(self):
        """Actualiza textos traducibles sin reconstruir la barra."""
        for section_id, icon_file, key in NAV_SECTIONS:
            btn = self._nav_buttons[section_id]
            btn._label_text = T(key)
            btn._sync_state(btn.isChecked())
        self.settings_btn.setToolTip(T("menu_about"))
        self._populate_lang_menu()

    # ------------------------------------------------------------------
    # Selector de idioma (menú)
    # ------------------------------------------------------------------

    def _populate_lang_menu(self):
        """(Re)llena el menú. "Auto" muestra entre paréntesis el idioma
        detectado; el botón muestra solo el código del idioma en uso."""
        menu = self.lang_btn.menu()
        menu.clear()
        group = QActionGroup(menu)

        current = get_language_pref()
        detected = detect_system_locale()
        detected_name = AVAILABLE_LANGUAGES.get(detected, detected.upper())
        for code, name in AVAILABLE_LANGUAGES.items():
            label = f"{T('lang_auto')} ({detected_name})" if code == "auto" else name
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(code == current)
            group.addAction(action)
            action.triggered.connect(
                lambda _checked, c=code: self._on_lang_selected(c))

        shown = detected if current == "auto" else current
        self.lang_btn.setText(shown.split("_")[0].upper())
        self.lang_btn.setToolTip(T("lang_dialog_title"))

    def _on_lang_selected(self, code: str):
        if self.on_language_changed:
            # Diferido: el cambio vacía el menú que está emitiendo la señal.
            QTimer.singleShot(0, lambda: self.on_language_changed(code))

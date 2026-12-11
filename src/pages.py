#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pages.py — Construcción de las páginas de contenido de K-Hello.

Cada función build_*_page() recibe un objeto "window" (la ventana
principal) para conectar callbacks y devuelve un QWidget listo para
insertarse en el QStackedWidget central. La lógica de datos (qué
herramientas/enlaces mostrar) sigue viviendo en core.py / data.kn,
nunca hardcodeada aquí salvo las claves de traducción.
"""

from __future__ import annotations

import getpass
from datetime import datetime

from PySide6.QtCore import Qt, QSize, QPointF, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QFont, QIcon, QPixmap, QPalette, QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy, QApplication, QStyle,
)

from core import (
    APP_NAME, APP_WEBSITE, APP_WIKI, APP_CHANGELOG, APP_KOFI, APP_NEWS,
    SOCIAL_LINKS, find_asset, open_url, launch_app, launch_first_available, get_tools,
    apply_font, dim_widget, highlight_widget, home_artwork_path,
)
from translations import T
from theme import (
    HOME_LOGO_BOX, HOME_BREAKPOINT_W, HOME_ART_WIDE_H, HOME_ART_WIDE_FRAC,
    HOME_ART_COMPACT_W, HOME_BTN_WIDE_W, HOME_GLOW_WIDE, HOME_GLOW_COMPACT,
    scaled_font,
)
from widgets import (
    SloganStrip,
    open_tool, HomeActionButton, LogoBox, HomeArtwork, render_svg_pixmap,
    EntranceAnimator, ToolCard, UpdatesCountWorker, ResourcesStatusWorker, ResponsiveGrid, SocialCard, GuideCard, SectionCard, GradientBanner, SupportCard, CtaButton, PillLabel,
)

# URL usada como canal de feedback/comunidad (el mismo Telegram que se usa
# como foro en la página de "Nuevo usuario").
FEEDBACK_URL = "https://t.me/CuerdOS_Feedback"


# =============================================================================
# Helpers compartidos (separadores, listas de info, enlaces)
# =============================================================================

def _separator() -> QFrame:
    sep = QFrame()
    sep.setFrameShape(QFrame.Shape.HLine)
    sep.setFrameShadow(QFrame.Shadow.Sunken)
    return sep


def _section_header(icon_name: str, text: str) -> QWidget:
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 4, 0, 4)
    icon_label = QLabel()
    icon = QIcon.fromTheme(icon_name)
    if not icon.isNull():
        icon_label.setPixmap(icon.pixmap(16, 16))
    title = QLabel(f"<b>{text}</b>")
    layout.addWidget(icon_label)
    layout.addWidget(title)
    layout.addStretch()
    return widget


def _info_card(title: str, desc: str, icon_name: str = "text-x-generic") -> QWidget:
    card = QWidget()
    layout = QHBoxLayout(card)
    layout.setContentsMargins(8, 6, 8, 6)

    icon_label = QLabel()
    icon = QIcon.fromTheme(icon_name) or QIcon.fromTheme("text-x-generic")
    if not icon.isNull():
        icon_label.setPixmap(icon.pixmap(20, 20))
    layout.addWidget(icon_label)

    text_layout = QVBoxLayout()
    title_label = QLabel(f"<b>{title}</b>")
    title_label.setWordWrap(True)
    desc_label = QLabel(desc)
    desc_label.setWordWrap(True)
    apply_font(desc_label, 0.9); dim_widget(desc_label)
    text_layout.addWidget(title_label)
    text_layout.addWidget(desc_label)
    layout.addLayout(text_layout, 1)
    return card


def _info_list(items: list) -> QWidget:
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setSpacing(6)
    layout.setContentsMargins(0, 0, 0, 0)
    for item in items:
        icon_name = item[2] if len(item) > 2 else "text-x-generic"
        layout.addWidget(_info_card(item[0], item[1], icon_name))
    return widget


def _link_row(name: str, desc: str, url: str) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(8, 6, 8, 6)

    icon_label = QLabel()
    icon = QIcon.fromTheme("emblem-web") or QIcon.fromTheme("internet-web-browser")
    if not icon.isNull():
        icon_label.setPixmap(icon.pixmap(20, 20))
    layout.addWidget(icon_label)

    text_layout = QVBoxLayout()
    name_label = QLabel(f"<b>{name}</b>")
    desc_label = QLabel(desc)
    apply_font(desc_label, 0.9); dim_widget(desc_label)
    text_layout.addWidget(name_label)
    text_layout.addWidget(desc_label)
    layout.addLayout(text_layout, 1)

    open_btn = QPushButton(T("nu_btn_open"))
    open_btn.clicked.connect(lambda: open_url(url))
    layout.addWidget(open_btn)
    return row


# =============================================================================
# Página: Inicio (adaptativa: modo panorámico / modo compacto)
# =============================================================================
#
# Un único umbral (theme.HOME_BREAKPOINT_W = 900 px, ancho de la página):
#
#   Panorámico (>= 900):  [botones izq] [ilustración cuerpo entero] [botones der]
#       - logo arriba (centrado) y saludo abajo (centrado)
#       - ilustración de 340-480 px de alto (según el alto de la página)
#       - dos columnas de 3 botones de ancho fijo (180-220 px)
#
#   Compacto (< 900):     [logo / saludo / rejilla 3x2 de iconos | ilustración]
#       - controles a la izquierda, ilustración (300-360 px de ancho) a la
#         derecha, escalada al ancho y anclada al borde inferior de la página
#         (el borde recorta las piernas: plano medio largo)
#       - todo alineado a la izquierda
#
# Los widgets se crean UNA sola vez; al cruzar el umbral solo se reubican en
# un layout nuevo (sin recrear ni destruir nada), con las actualizaciones de
# pintado suspendidas para evitar parpadeos. El cambio solo se hace cuando el
# modo realmente cambia, no en cada resizeEvent.
#
# El resplandor de fondo se pinta en la propia página y se anima entre la
# posición central (panorámico) y la esquina inferior derecha (compacto).

def _clamp(value: float, bounds: tuple) -> float:
    return max(bounds[0], min(bounds[1], value))


class HomePage(QWidget):
    def __init__(self, on_navigate=None, parent=None):
        super().__init__(parent)
        self._on_navigate = on_navigate
        self._compact: bool | None = None  # aún sin decidir
        self._content: QWidget | None = None
        self._glow = list(HOME_GLOW_WIDE)
        self._glow_anim: QVariantAnimation | None = None

        self._build_widgets()
        self._apply_mode(compact=False)

        # Animación de entrada escalonada: logo -> ilustración -> botones ->
        # texto. Se reproduce una sola vez al mostrarse la página.
        steps = [(self.logo_box, 0), (self.slogan, 60), (self.artwork, 140)]
        steps += [(b, 320 + i * 90) for i, b in enumerate(self.left_btns)]
        steps += [(b, 380 + i * 90) for i, b in enumerate(self.right_btns)]
        steps += [(self.text_block, 700)]
        EntranceAnimator(steps).attach(self)

    # ------------------------------------------------------------------
    # Widgets (se crean una vez)
    # ------------------------------------------------------------------
    def _build_widgets(self):
        # Alfalogo (logo + texto), caja estándar.
        logo_path = find_asset("cuerdos-banner.webp") or find_asset("cuerdos.svg")
        self.logo_box = LogoBox(logo_path, HOME_LOGO_BOX)

        def _make_button(text_key, icon_file, color_key, action):
            btn = HomeActionButton(T(text_key), find_asset(icon_file), color_key)
            btn.clicked.connect(action)
            return btn

        on_navigate = self._on_navigate
        # Izquierda = Información y novedades (tonos de morado).
        # Derecha   = Interacción y comunidad (tonos de Dark Emerald).
        left_specs = [
            ("home_btn_news",      "news.svg",        "purple",   lambda: open_url(APP_NEWS)),
            ("home_btn_changelog", "updates.svg",     "purple2",  lambda: open_url(APP_CHANGELOG)),
            ("home_btn_official",  "official.svg",    "purple3",  lambda: open_url(APP_WEBSITE)),
        ]
        right_specs = [
            ("home_btn_feedback",  "feedback.svg",    "emerald",  lambda: open_url(FEEDBACK_URL)),
            ("home_btn_support",   "nav-support.svg", "emerald2", lambda: on_navigate("support") if on_navigate else None),
            ("home_btn_moresoft",  "yl-soft.svg",     "emerald3", lambda: launch_app(["yl-soft"])),
        ]
        self.left_btns = [_make_button(*spec) for spec in left_specs]
        self.right_btns = [_make_button(*spec) for spec in right_specs]
        self.all_btns = self.left_btns + self.right_btns

        # Ancho uniforme (el del texto más largo) acotado a 180-220 px en
        # modo panorámico; en modo compacto se estiran con su celda.
        self._btn_wide_w = round(_clamp(
            max(b.sizeHint().width() for b in self.all_btns) + 8, HOME_BTN_WIDE_W))

        # Encabezados de las columnas (solo en modo panorámico).
        self.col_titles = []
        for key in ("home_col_info", "home_col_community"):
            title = QLabel(T(key))
            apply_font(title, 1.45, bold=True)
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.col_titles.append(title)

        self.artwork = HomeArtwork(home_artwork_path())
        # Eslogan vertical (SVG autoadaptable) en el costado izquierdo.
        self.slogan = SloganStrip(find_asset("slogan.svg"))

        # Texto: lema (destacado) / saludo personalizado / descripción.
        hour = datetime.now().hour
        if hour < 6:
            tod_text = T("tod_night")
        elif hour < 12:
            tod_text = T("tod_morning")
        elif hour < 18:
            tod_text = T("tod_afternoon")
        else:
            tod_text = T("tod_evening")

        try:
            username = getpass.getuser()
        except Exception:
            username = ""

        slogan_line2 = T("home_slogan_line2").format(user=f"<b>{username}</b>", tod=tod_text)

        # Separar el saludo personal ("Hola leo, buenas noches") de la
        # descripción ("K-Hello es una herramienta...") cortando justo antes
        # de "K-Hello", que aparece en todas las traducciones.
        cut = slogan_line2.find("K-Hello")
        if cut > 0:
            # Artículo portugués ("..., o K-Hello é"): pertenece a la descripción.
            if slogan_line2[:cut].endswith(", o "):
                cut -= 2
            greeting = slogan_line2[:cut].rstrip(" ,，、")
            tool_desc = slogan_line2[cut:]
        else:
            greeting, tool_desc = "", slogan_line2
        tool_desc = tool_desc.replace("K-Hello", "<b>K-Hello</b>")

        def _text_label(html: str, scale: float, dim: bool = False) -> QLabel:
            # Interlineado compacto: deja más alto libre para la ilustración.
            lbl = QLabel(f'<p style="line-height:100%; margin:0;">{html}</p>')
            lbl.setTextFormat(Qt.TextFormat.RichText)
            lbl.setWordWrap(True)
            apply_font(lbl, scale)
            if dim:
                dim_widget(lbl)
            return lbl

        self.text_block = QWidget()
        text_lay = QVBoxLayout(self.text_block)
        text_lay.setContentsMargins(0, 0, 0, 0)
        text_lay.setSpacing(0)
        self._text_labels = []
        if greeting:
            self._text_labels.append(_text_label(greeting, 1.2))
        self._text_labels.append(_text_label(tool_desc, 1.1, dim=True))
        for lbl in self._text_labels:
            text_lay.addWidget(lbl)
        self.text_block.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

    # ------------------------------------------------------------------
    # Reubicación de widgets entre modos
    # ------------------------------------------------------------------
    def _movables(self) -> list[QWidget]:
        return [self.logo_box, self.artwork, self.slogan, self.text_block,
                *self.col_titles, *self.all_btns]

    def _apply_mode(self, compact: bool):
        """Reorganiza (sin recrear) los widgets para el modo indicado."""
        self.setUpdatesEnabled(False)
        try:
            # Sacar los widgets del contenedor viejo antes de destruirlo.
            for w in self._movables():
                w.setParent(self)
            if self._content is not None:
                self._content.hide()
                self._content.deleteLater()

            self._content = QWidget(self)
            root = self.layout()
            if root is None:
                root = QVBoxLayout(self)
                root.setContentsMargins(0, 0, 0, 0)
                root.setSpacing(0)
            root.addWidget(self._content, 1)

            if compact:
                self._layout_compact(self._content)
            else:
                self._layout_wide(self._content)

            align = (Qt.AlignmentFlag.AlignLeft if compact
                     else Qt.AlignmentFlag.AlignHCenter) | Qt.AlignmentFlag.AlignVCenter
            for lbl in self._text_labels:
                lbl.setAlignment(align)

            for btn in self.all_btns:
                btn.set_icon_only(compact)
                if compact:
                    btn.setMinimumWidth(0)
                    btn.setMaximumWidth(16777215)  # QWIDGETSIZE_MAX
                else:
                    btn.setFixedWidth(self._btn_wide_w)

            self.artwork.set_compact(compact)
            self.slogan.set_horizontal(not compact)
            # Panorámico: logo sin fondo y lema con su mismo ancho.
            self.logo_box.set_framed(compact)
            self.slogan.set_length(self.logo_box.logo_width)
            self._compact = compact

            self._update_artwork_size()

            self._content.show()
            for w in self._movables():
                w.setVisible(not (compact and w in self.col_titles))
        finally:
            self.setUpdatesEnabled(True)
        self._animate_glow(HOME_GLOW_COMPACT if compact else HOME_GLOW_WIDE)

    def _layout_wide(self, content: QWidget):
        outer = QHBoxLayout(content)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(1)

        central = QWidget()
        central.setMaximumWidth(880)
        lay = QVBoxLayout(central)
        lay.setContentsMargins(32, 24, 32, 8)
        lay.setSpacing(10)

        lay.addStretch(1)
        logo_row = QHBoxLayout()
        logo_row.addStretch(1)
        logo_row.addWidget(self.logo_box, alignment=Qt.AlignmentFlag.AlignCenter)
        logo_row.addStretch(1)
        lay.addLayout(logo_row)
        # Eslogan horizontal, pequeño, justo debajo del logo.
        lay.addWidget(self.slogan, 0, Qt.AlignmentFlag.AlignHCenter)

        def _side_column(title: QLabel, buttons: list) -> QWidget:
            box = QWidget()
            box.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
            col = QVBoxLayout(box)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(12)
            col.addWidget(title)
            for btn in buttons:
                col.addWidget(btn, alignment=Qt.AlignmentFlag.AlignHCenter)
            return box

        # Grupo centrado: columna - ilustración - columna, con separación
        # fija; el espacio sobrante queda alrededor y no entre ellos.
        main_row = QHBoxLayout()
        main_row.setSpacing(36)
        main_row.addStretch(1)
        main_row.addWidget(_side_column(self.col_titles[0], self.left_btns),
                           0, Qt.AlignmentFlag.AlignVCenter)
        main_row.addWidget(self.artwork, 100)
        main_row.addWidget(_side_column(self.col_titles[1], self.right_btns),
                           0, Qt.AlignmentFlag.AlignVCenter)
        main_row.addStretch(1)
        lay.addSpacing(8)
        lay.addLayout(main_row, 100)
        lay.addSpacing(8)
        lay.addWidget(self.text_block, 0)
        # El sobrante va arriba y abajo: logo, lema y saludo quedan junto a
        # la ilustración en vez de pegados a los bordes de la ventana.
        lay.addStretch(1)

        # Stretch alto: el contenido ocupa todo el ancho hasta su máximo
        # (880 px) y solo el sobrante se reparte en los márgenes laterales.
        outer.addWidget(central, 1000)
        outer.addStretch(1)

    def _layout_compact(self, content: QWidget):
        outer = QHBoxLayout(content)
        outer.setContentsMargins(14, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.slogan)

        # Zona izquierda (~60 %): logo, saludo y rejilla 3x2 de iconos.
        left = QVBoxLayout()
        left.setContentsMargins(24, 20, 12, 12)
        left.setSpacing(14)
        left.addWidget(self.logo_box, alignment=Qt.AlignmentFlag.AlignLeft)
        left.addWidget(self.text_block)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        # 3 columnas x 2 filas: información arriba, comunidad abajo.
        for row, buttons in enumerate((self.left_btns, self.right_btns)):
            for col, btn in enumerate(buttons):
                grid.addWidget(btn, row, col)
        for col in range(3):
            grid.setColumnStretch(col, 1)
        left.addLayout(grid)
        left.addStretch(1)
        outer.addLayout(left, 1)

        # Zona derecha (~40 %): ilustración pegada al borde inferior de la
        # página (sin márgenes), de modo que ese borde recorte las piernas.
        outer.addWidget(self.artwork, 0)

    # ------------------------------------------------------------------
    # Tamaño de la ilustración según el modo
    # ------------------------------------------------------------------
    def _update_artwork_size(self):
        art = self.artwork
        if self._compact:
            w = round(_clamp(self.width() * 0.40, HOME_ART_COMPACT_W))
            art.setMinimumSize(w, 120)
            art.setMaximumSize(w, 16777215)
        else:
            h = round(_clamp(self.height() * HOME_ART_WIDE_FRAC, HOME_ART_WIDE_H))
            art.setMinimumSize(80, 200)  # puede encogerse en ventanas bajas
            # Ancho ceñido al dibujo, para que las columnas queden cerca.
            art.setMaximumSize(max(200, round(h / art.aspect) + 24), h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = event.size().width() < HOME_BREAKPOINT_W
        if compact != self._compact:
            self._apply_mode(compact)
        else:
            self._update_artwork_size()


    # ------------------------------------------------------------------
    # Resplandor de fondo (pintado en la página, animado entre modos)
    # ------------------------------------------------------------------
    def _animate_glow(self, target):
        if self._glow_anim is None:
            self._glow_anim = QVariantAnimation(self)
            self._glow_anim.setDuration(260)
            self._glow_anim.setStartValue(0.0)
            self._glow_anim.setEndValue(1.0)
            self._glow_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
            self._glow_anim.valueChanged.connect(self._on_glow_step)
        anim = self._glow_anim
        anim.stop()
        self._glow_from = list(self._glow)
        self._glow_to = list(target)
        if not self.isVisible():
            self._glow = list(target)
            self.update()
            return
        anim.start()

    def _on_glow_step(self, t):
        self._glow = [a + (b - a) * t for a, b in zip(self._glow_from, self._glow_to)]
        self.update()

    def paintEvent(self, event):
        cx, cy, rxf, ryf = self._glow
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        halo = self.palette().color(QPalette.ColorRole.Highlight)
        grad = QRadialGradient(QPointF(0, 0), 1.0)
        for pos, alpha in ((0.0, 120), (0.45, 66), (0.75, 22), (1.0, 0)):
            c = QColor(halo)
            c.setAlpha(alpha)
            grad.setColorAt(pos, c)
        painter.translate(cx * w, cy * h)
        painter.scale(min(rxf * w, 420.0), ryf * h)
        painter.setBrush(grad)
        painter.drawEllipse(QPointF(0, 0), 1.0, 1.0)
        painter.end()


def build_home_page(on_navigate=None) -> QWidget:
    return HomePage(on_navigate)


# =============================================================================
# Página: Redes (redes sociales)
# =============================================================================

# Color representativo de cada plataforma (acento en hover) y agrupación por
# tipo de canal: (clave de grupo, [claves de red en SOCIAL_LINKS]).
SOCIAL_BRAND_COLORS = {
    "social_bluesky":   "#1185FE",
    "social_github":    "#9ABF2E",
    "social_reddit":    "#FF4500",
    "social_telegram":  "#2AABEE",
    "social_facebook":  "#1877F2",
    "social_instagram": "#E1306C",
    "social_mastodon":  "#6364FF",
}
SOCIAL_GROUPS = [
    ("social_grp_community", "nu-sec-help.svg",
     ["social_telegram", "social_reddit", "social_mastodon", "social_bluesky"]),
    ("social_grp_dev", "tool-control.svg", ["social_github"]),
    ("social_grp_broadcast", "nu-sec-start.svg", ["social_facebook", "social_instagram"]),
]


def build_social_page() -> QWidget:
    widget = QWidget()
    outer = QVBoxLayout(widget)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)

    page = QWidget()
    page_lay = QHBoxLayout(page)
    page_lay.setContentsMargins(24, 16, 24, 16)

    content = QWidget()
    content.setMaximumWidth(920)
    layout = QVBoxLayout(content)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(16)

    title = QLabel(T("social_page_title"))
    apply_font(title, 1.65, bold=True)
    title.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(title)

    subtitle = QLabel(T("social_title"))
    subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
    apply_font(subtitle, 1.0)
    dim_widget(subtitle)
    layout.addWidget(subtitle)

    links = {key: (icon_file, url) for key, icon_file, url in SOCIAL_LINKS}
    for grp_key, grp_icon, keys in SOCIAL_GROUPS:
        keys = [k for k in keys if k in links]
        if not keys:
            continue
        group = SectionCard(find_asset(grp_icon), T(grp_key), 0)
        cards = []
        for key in keys:
            icon_file, url = links[key]
            card = SocialCard(find_asset(icon_file), T(key), T(key + "_sub"),
                              SOCIAL_BRAND_COLORS.get(key, "#8A5CD6"), url)
            card.clicked.connect(lambda checked=False, u=url: open_url(u))
            cards.append(card)
        # Con 4 elementos se usan 2 columnas (evita un elemento huérfano en la
        # segunda fila); con 1-3, hasta 3 columnas.
        group.add_widget(ResponsiveGrid(cards, min_two_cols=480, spacing=12,
                                        max_cols=2 if len(cards) == 4 else 3))
        layout.addWidget(group)

    layout.addStretch()
    page_lay.addStretch(1)
    page_lay.addWidget(content, 100)
    page_lay.addStretch(1)
    scroll.setWidget(page)
    outer.addWidget(scroll, 1)
    return widget


# =============================================================================
# Página: Herramientas
# =============================================================================

def _tool_card(label_key: str, title: str, desc: str, icon_name: str, candidates: list) -> ToolCard:
    card = ToolCard(title, desc, label_key, icon_name)
    card.clicked.connect(lambda: open_tool(title, candidates, card.window()))
    return card


def build_tools_page() -> QWidget:
    widget = QWidget()
    outer = QVBoxLayout(widget)
    outer.setContentsMargins(32, 24, 32, 24)

    # Título de sección: indica en qué pantalla está el usuario más allá de
    # la pestaña activa del menú superior.
    heading = QLabel(T("tools_title"))
    apply_font(heading, 1.5, bold=True)
    heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
    outer.addWidget(heading)

    grid = QGridLayout()
    grid.setHorizontalSpacing(16)
    grid.setVerticalSpacing(16)
    grid.setAlignment(Qt.AlignmentFlag.AlignCenter)

    cards = {}
    row, col = 0, 0
    for label_key, desc_key, icon_name, candidates in get_tools():
        card = _tool_card(label_key, T(label_key), T(desc_key), icon_name, candidates)
        cards[label_key] = card
        grid.addWidget(card, row, col)
        col += 1
        if col >= 3:
            col = 0
            row += 1

    outer.addStretch(1)
    outer.addLayout(grid)
    outer.addStretch(1)

    # Badge con las actualizaciones pendientes (cálculo en segundo plano).
    update_card = cards.get("tool_update")
    if update_card is not None:
        worker = UpdatesCountWorker(widget)

        def _apply(count):
            if count:
                update_card.set_badge(count, T("tool_badge_updates").replace("{n}", str(count)))

        worker.finished_count.connect(_apply)
        widget._updates_worker = worker   # evita que el GC destruya el hilo
        worker.start()

    resources_card = cards.get("tool_resources")
    if resources_card is not None:
        res_worker = ResourcesStatusWorker(widget)
        res_worker.finished_status.connect(resources_card.set_attention)
        widget._resources_worker = res_worker
        res_worker.start()

    return widget


# =============================================================================
# Página: Nuevo usuario
# =============================================================================

# Por defecto, las secciones secundarias de la guía empiezan plegadas para no
# abrumar a un usuario nuevo; cámbialo a True para mostrarlas desplegadas.
NEWUSER_SECONDARY_EXPANDED = False

# Alternativas para las acciones directas que no vienen de la pestaña
# Herramientas (se lanza la primera que esté instalada).
_PRINTER_CMDS  = [["kontrol", "--resources", "printing"], ["system-config-printer"],
                  ["kcmshell6", "kcm_printer_manager"], ["kcmshell5", "kcm_printer_manager"],
                  ["gnome-control-center", "printers"], ["systemsettings"]]
_DATETIME_CMDS = [["kontrol", "--datetime"], ["kcmshell6", "kcm_clock"], ["kcmshell5", "clock"],
                  ["gnome-control-center", "datetime"], ["systemsettings"]]


def _tool_candidates(label_key: str) -> list:
    for key, _desc, _icon, candidates in get_tools():
        if key == label_key:
            return candidates
    return []


def build_newuser_page() -> QWidget:
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(24, 16, 24, 16)
    layout.setSpacing(12)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)

    content = QWidget()
    content_layout = QVBoxLayout(content)
    content_layout.setContentsMargins(0, 0, 8, 0)
    content_layout.setSpacing(16)

    title = QLabel(T("nu_title"))
    apply_font(title, 1.5, bold=True)
    content_layout.addWidget(title)

    subtitle = QLabel(T("nu_subtitle"))
    subtitle.setWordWrap(True)
    content_layout.addWidget(subtitle)

    def _tool_action(label_key: str, text_key: str):
        cands = _tool_candidates(label_key)
        name = T(label_key)
        return T(text_key), (lambda: open_tool(name, cands, widget.window())) if cands else None

    def _cmd_action(cands: list, text_key: str):
        return T(text_key), (lambda: launch_first_available(cands))

    def _url_action(url: str):
        return T("nu_btn_open"), (lambda: open_url(url))

    def _icon(name: str) -> str:
        return find_asset(f"nu-{name}.svg")

    def _group(icon: str, title_key: str, items: list, collapsible=False, expanded=True):
        """items: (icono, título, descripción, (texto_botón, callback) | None)."""
        group = SectionCard(_icon(icon), T(title_key), len(items), collapsible, expanded)
        cards = []
        for svg, name, desc, act in items:
            text, cb = act if act else ("", None)
            cards.append(GuideCard(svg, name, desc, text, cb))
        group.add_widget(ResponsiveGrid(cards))
        content_layout.addWidget(group)

    # 1) Primeros pasos: cada consejo lleva su acción directa.
    _group("sec-start", "nu_sec_firststeps", [
        (find_asset("tool-update.svg"), T("nu_fs_update"), T("nu_fs_update_d"),
         _tool_action("tool_update", "nu_btn_update")),
        (find_asset("tool-store.svg"), T("nu_fs_store"), T("nu_fs_store_d"),
         _tool_action("tool_store", "nu_btn_store")),
        (_icon("printer"), T("nu_fs_printer"), T("nu_fs_printer_d"),
         _cmd_action(_PRINTER_CMDS, "nu_btn_configure")),
        (_icon("clock"), T("nu_fs_datetime"), T("nu_fs_datetime_d"),
         _cmd_action(_DATETIME_CMDS, "nu_btn_configure")),
    ])

    # 2) Aplicaciones recomendadas (plegable).
    _group("sec-apps", "nu_sec_apps", [
        (find_asset("tool-browser.svg"), T("nu_app_browser"), T("nu_app_browser_d"), None),
        (_icon("office"), T("nu_app_office"), T("nu_app_office_d"), None),
        (_icon("media"),  T("nu_app_media"),  T("nu_app_media_d"),  None),
        (_icon("photos"), T("nu_app_photos"), T("nu_app_photos_d"), None),
        (_icon("mail"),   T("nu_app_email"),  T("nu_app_email_d"),  None),
        (_icon("files"),  T("nu_app_files"),  T("nu_app_files_d"),  None),
    ], collapsible=True, expanded=NEWUSER_SECONDARY_EXPANDED)

    # 3) Mantente seguro (plegable). "Actualiza regularmente" se eliminó: ya
    #    está en Primeros pasos, así que aquí solo copias, root y contraseñas.
    _group("sec-safety", "nu_sec_safety", [
        (_icon("backup"),   T("nu_sa_backup"),    T("nu_sa_backup_d"),
         _cmd_action([["timeshift-launcher"]], "nu_btn_backup")),
        (_icon("root"),     T("nu_sa_root"),      T("nu_sa_root_d"),      None),
        (_icon("password"), T("nu_sa_passwords"), T("nu_sa_passwords_d"), None),
    ], collapsible=True, expanded=NEWUSER_SECONDARY_EXPANDED)

    # 4) Ayuda: un icono representativo por enlace.
    _group("sec-help", "nu_sec_help", [
        (find_asset("tool-browser.svg"), T("other_web"),       T("nu_h_web_d"),       _url_action(APP_WEBSITE)),
        (_icon("wiki"),                  T("nu_h_wiki"),       T("nu_h_wiki_d"),      _url_action(APP_WIKI)),
        (_icon("changelog"),             T("other_changelog"), T("nu_h_changelog_d"), _url_action(APP_CHANGELOG)),
        (_icon("telegram"),              T("nu_h_forum"),      T("nu_h_forum_d"),     _url_action(FEEDBACK_URL)),
    ])

    content_layout.addStretch()
    scroll.setWidget(content)
    layout.addWidget(scroll)
    return widget


# =============================================================================
# Página: Soporte (Ko-fi)
# =============================================================================

def _emphasize_brand(text: str) -> str:
    """Resalta en negrita los nombres de marca (válido en cualquier idioma)."""
    import re
    return re.sub(r"(CuerdOS(?: Crusader)?)", r"<b>\1</b>", text)


def build_support_page() -> QWidget:
    widget = QWidget()
    outer = QVBoxLayout(widget)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)

    content = QWidget()
    layout = QVBoxLayout(content)
    layout.setContentsMargins(40, 28, 40, 28)
    layout.setSpacing(20)

    # --- Encabezado: banner con degradado suave (sin línea divisoria) ---
    banner = GradientBanner()
    header_row = QHBoxLayout(banner)
    header_row.setContentsMargins(20, 16, 20, 16)
    header_row.setSpacing(16)

    kofi_icon_path = find_asset("kofi.svg")
    icon_lbl = QLabel()
    if kofi_icon_path:
        icon_lbl.setPixmap(render_svg_pixmap(kofi_icon_path, 56))
    else:
        fb_icon = QIcon.fromTheme("emblem-favorite")
        if not fb_icon.isNull():
            icon_lbl.setPixmap(fb_icon.pixmap(56, 56))
    header_row.addWidget(icon_lbl)

    title_lbl = QLabel(T("kofi_title"))
    title_lbl.setFont(scaled_font(QApplication.font(), 1.8, bold=True))
    header_row.addWidget(title_lbl, 1)
    layout.addWidget(banner)

    # --- Texto introductorio escaneable (marcas / ideas clave en negrita) ---
    for key in ("kofi_subtitle", "kofi_working"):
        lbl = QLabel(_emphasize_brand(T(key)))
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setWordWrap(True)
        apply_font(lbl, 1.0)
        layout.addWidget(lbl)

    # --- Destinos del apoyo: tarjetas con icono de línea + subtítulo ---
    dest_title = QLabel(f"<b>{T('kofi_dest_title')}</b>")
    apply_font(dest_title, 1.1)
    layout.addWidget(dest_title)

    dest_items = [
        ("dest-infra.svg",     "kofi_infra"),
        ("dest-testing.svg",   "kofi_testing"),
        ("dest-tools.svg",     "kofi_tools"),
        ("dest-ecosystem.svg", "kofi_ecosystem"),
    ]
    dest_grid = QGridLayout()
    dest_grid.setSpacing(12)
    for i, (svg, key) in enumerate(dest_items):
        card = SupportCard(find_asset(svg), T(key), T(key + "_sub"))
        dest_grid.addWidget(card, i // 2, i % 2)
    layout.addLayout(dest_grid)

    # Única línea divisoria que se conserva: separa el contenido de la acción.
    layout.addWidget(_separator())

    cta_lbl = QLabel(T("kofi_cta"))
    cta_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    apply_font(cta_lbl, 1.1, bold=True)
    layout.addWidget(cta_lbl)

    kofi_main_btn = CtaButton(T("kofi_btn"), find_asset("nav-support.svg"))
    kofi_main_btn.clicked.connect(lambda: open_url(APP_KOFI))
    layout.addWidget(kofi_main_btn, 0, Qt.AlignmentFlag.AlignHCenter)

    nopaywall = PillLabel("\U0001f49a  " + T("kofi_nopaywall"))
    layout.addWidget(nopaywall, 0, Qt.AlignmentFlag.AlignHCenter)

    layout.addStretch()
    scroll.setWidget(content)
    outer.addWidget(scroll, 1)
    return widget

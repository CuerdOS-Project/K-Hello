"""Iconos simbólicos de K-Hello (viewBox 24x24, trazo único de 1.75).

Antes cada icono era un .svg suelto en assets/ con su propio <svg> y atributos
repetidos. Ahora viven aquí como simples fragmentos de trazado y se envuelven
con una sola cabecera común. Los iconos que son el mismo dibujo se reutilizan
mediante ``ALIASES`` (p. ej. tool-browser, nav-social y official son «globe»).

Se tiñen en tiempo de ejecución (ver widgets.tinted_icon), así que el color
base es irrelevante. Los SVG de marca (k-hello, yl-soft, kofi, redes sociales,
ctoken, eclair, kontrol) siguen como archivos en assets/.
"""

from __future__ import annotations

ICON_PREFIX = "icon:"

_HEAD = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
         'viewBox="0 0 24 24" fill="none" stroke="#000" stroke-width="1.75" '
         'stroke-linecap="round" stroke-linejoin="round">')

ICONS: dict[str, str] = {
    "home": (
        '<path d="M4 11 12 4l8 7"/><path d="M6 10v9a1 1 0 0 0 1 1h3v-6h4v6h3a1 1 0 0 0 1-1v-9"/>'),
    "newuser": (
        '<circle cx="9" cy="8" r="3.3"/><path d="M3.5 20c0-3.3 2.5-5.7 5.5-5.7s5.5 2.4 5.5 5.7"/><path d="M19 8v6M16 11h6"/>'),
    "globe": (
        '<circle cx="12" cy="12" r="8.5"/><path d="M3.7 12h16.6"/><path d="M12 3.5c2.6 2.4 4 5.4 4 8.5s-1.4 6.1-4 8.5c-2.6-2.4-4-5.4-4-8.5s1.4-6.1 4-8.5z"/>'),
    "tools": (
        '<path d="M14.7 6.3a4 4 0 0 0-5.4 4.9L4 16.5V20h3.5l5.3-5.3a4 4 0 0 0 4.9-5.4l-2.6 2.6-2.1-2.1z"/>'),
    "support": (
        '<path d="M3 8h13v7a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V8z"/><path d="M16 9.5h1.5a2.5 2.5 0 0 1 0 5H16"/><path d="M7 3.2c-.5.6-.5 1.2 0 1.8"/><path d="M11 3.2c-.5.6-.5 1.2 0 1.8"/>'),
    "backup": (
        '<rect x="3" y="4" width="18" height="5" rx="1.5"/><path d="M5 9v9a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V9"/><path d="M10 13h4"/>'),
    "list": (
        '<path d="M9 6h11"/><path d="M9 12h11"/><path d="M9 18h11"/><path d="M4 6h.01"/><path d="M4 12h.01"/><path d="M4 18h.01"/>'),
    "chevron": (
        '<path d="m6 9 6 6 6-6"/>'),
    "clock": (
        '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>'),
    "files": (
        '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H10l2 2.5h6.5A2.5 2.5 0 0 1 21 10v7.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>'),
    "mail": (
        '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m3.5 7 8.5 6.5L20.5 7"/>'),
    "media": (
        '<rect x="3" y="4.5" width="18" height="15" rx="3"/><path d="m10 9.5 5 2.5-5 2.5z"/>'),
    "office": (
        '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6"/><path d="M9 17h6"/>'),
    "password": (
        '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9"/><path d="m16 7 3 3"/><path d="m14 9 2 2"/>'),
    "photos": (
        '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.6"/><path d="m4 18 5-5 4 4 3-3 4.5 4.5"/>'),
    "printer": (
        '<path d="M7 9V3.5h10V9"/><rect x="3.5" y="9" width="17" height="8" rx="2"/><path d="M7 14h10v6.5H7z"/>'),
    "root": (
        '<path d="M12 3.5 2.8 19.5h18.4z"/><path d="M12 10v4.5"/><path d="M12 17.2v.01"/>'),
    "apps": (
        '<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>'),
    "community": (
        '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3.5"/><path d="m5.6 5.6 3.9 3.9"/><path d="m14.5 14.5 3.9 3.9"/><path d="m18.4 5.6-3.9 3.9"/><path d="m9.5 14.5-3.9 3.9"/>'),
    "safety": (
        '<path d="M12 3 4.5 6v5.5c0 4.6 3.1 8.3 7.5 9.5 4.4-1.2 7.5-4.9 7.5-9.5V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>'),
    "start": (
        '<path d="M5 21V4"/><path d="M5 4h12l-2.5 4.5L17 13H5"/>'),
    "telegram": (
        '<path d="M21.5 3 2.5 10.5l6 2.2L10.8 20l3.2-4.2 4.7 3.5z"/><path d="m8.5 12.7 9-6.7"/>'),
    "wiki": (
        '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/><path d="M9 8h6"/>'),
    "close": (
        '<path d="M6 6l12 12M18 6 6 18"/>'),
    "tag": (
        '<path d="M3.5 12.5V4.5a1 1 0 0 1 1-1h8l8 8-9 9z"/><path d="M8 8h.01"/>'),
    "license": (
        '<path d="M12 4v16M7 20h10M5 7h14"/><path d="m5 7-3 6a3 3 0 0 0 6 0zM19 7l-3 6a3 3 0 0 0 6 0z"/>'),
    "authors": (
        '<circle cx="9" cy="8" r="3.3"/><path d="M3.5 20c0-3.3 2.5-5.7 5.5-5.7s5.5 2.4 5.5 5.7"/><path d="M15.5 5a3.3 3.3 0 0 1 0 6.2M17.5 14.8c1.9.8 3 2.7 3 5.2"/>'),
    "info": (
        '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5"/><path d="M12 7.6v.01"/>'),
    "sliders": (
        '<path d="M4 7h9"/><path d="M17 7h3"/><circle cx="15" cy="7" r="2"/><path d="M4 17h3"/><path d="M11 17h9"/><circle cx="9" cy="17" r="2"/>'),
    "resources": (
        '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><path d="M17 13.5v7"/><path d="M13.5 17h7"/>'),
    "store": (
        '<path d="M3.5 9.5 5 4h14l1.5 5.5"/><path d="M3.5 9.5a2.8 2.8 0 0 0 5.5 0 2.8 2.8 0 0 0 6 0 2.8 2.8 0 0 0 5.5 0"/><path d="M5 12.5V20h14v-7.5"/><path d="M10 20v-4.5h4V20"/>'),
    "update": (
        '<path d="M21 12a9 9 0 0 1-15.5 6.2"/><path d="M3 12A9 9 0 0 1 18.5 5.8"/><path d="M18.5 2v3.8h-3.8"/><path d="M5.5 22v-3.8h3.8"/><path d="M12 16V8"/><path d="m9 11 3-3 3 3"/>'),
    "install": (
        '<path d="M12 3v11"/><path d="M7.5 10.5 12 15l4.5-4.5"/><path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>'),
    "play": (
        '<path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z"/><path fill="#000" stroke="none" d="M10 8.5v7l6-3.5-6-3.5Z"/>'),
    "ecosystem": (
        '<path d="M12 21v-8"/><path d="M12 13c0-4-2.5-6.5-7-6.5 0 4 2.5 6.5 7 6.5z"/><path d="M12 15c0-3.3 2-5.5 6-5.5 0 3.3-2 5.5-6 5.5z"/>'),
    "infra": (
        '<rect x="3" y="3.5" width="18" height="7" rx="2"/><rect x="3" y="13.5" width="18" height="7" rx="2"/><path d="M7 7h.01"/><path d="M7 17h.01"/><path d="M12 7h5"/><path d="M12 17h5"/>'),
    "testing": (
        '<path d="M9.5 3h5"/><path d="M10.5 3v6L5 18.5A2 2 0 0 0 6.7 21.5h10.6a2 2 0 0 0 1.7-3L13.5 9V3"/><path d="M7.8 15h8.4"/>'),
    "news": (
        '<path fill="#000" stroke="none" d="M3 4a1 1 0 0 1 1-1h11a1 1 0 0 1 1 1v3h4a1 1 0 0 1 1 1v11a2.5 2.5 0 0 1-2.5 2.5H5.5A2.5 2.5 0 0 1 3 19V4Zm2 1v14a.5.5 0 0 0 .5.5h12a.5.5 0 0 0 .5-.5V9h-3V5H5Zm2 2h7v2H7V7Zm0 4h7v2H7v-2Zm0 4h5v2H7v-2Z"/>'),
    "feedback": (
        '<path fill="#000" stroke="none" d="M4 4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h3v3.2a.8.8 0 0 0 1.34.6L12.9 18H20a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2H4Zm8 4.6c1.9-1.9 4.6-.5 4.6 1.6 0 2.2-2.4 3.8-4.6 5.6-2.2-1.8-4.6-3.4-4.6-5.6 0-2.1 2.7-3.5 4.6-1.6Z"/>'),
}

# Nombres antiguos de archivo (sin .svg) -> icono canónico. Varios nombres
# pueden apuntar al mismo dibujo.
ALIASES: dict[str, str] = {
    "nav-home": "home",
    "nav-newuser": "newuser",
    "nav-social": "globe",
    "nav-tools": "tools",
    "nav-support": "support",
    "tool-browser": "globe",
    "official": "globe",
    "dest-tools": "tools",
    "tool-info": "info",
    "tool-control": "sliders",
    "tool-resources": "resources",
    "tool-store": "store",
    "tool-update": "update",
    "updates": "update",
    "changelog": "list",
    "nu-backup": "backup",
    "nu-changelog": "list",
    "nu-chevron": "chevron",
    "nu-clock": "clock",
    "nu-files": "files",
    "nu-mail": "mail",
    "nu-media": "media",
    "nu-office": "office",
    "nu-password": "password",
    "nu-photos": "photos",
    "nu-printer": "printer",
    "nu-root": "root",
    "nu-sec-apps": "apps",
    "nu-sec-help": "community",
    "nu-sec-safety": "safety",
    "nu-sec-start": "start",
    "nu-telegram": "telegram",
    "nu-wiki": "wiki",
    "dest-ecosystem": "ecosystem",
    "dest-infra": "infra",
    "dest-testing": "testing",
    "live-try": "play",
}


def canonical(name: str) -> str | None:
    """Acepta «nav-home», «nav-home.svg» o «home» y devuelve la clave de
    ICONS, o None si no es un icono interno."""
    key = name[:-4] if name.endswith(".svg") else name
    key = ALIASES.get(key, key)
    return key if key in ICONS else None


def icon_ref(name: str) -> str:
    """Referencia (``"icon:<clave>"``) que puede circular por el código en
    lugar de una ruta de archivo; "" si el icono no existe."""
    key = canonical(name)
    return ICON_PREFIX + key if key else ""


def is_icon_ref(ref: str) -> bool:
    return bool(ref) and ref.startswith(ICON_PREFIX) and ref[len(ICON_PREFIX):] in ICONS


def svg_bytes(ref: str) -> bytes:
    """SVG completo (UTF-8) de una referencia devuelta por icon_ref()."""
    return (_HEAD + ICONS[ref[len(ICON_PREFIX):]] + "</svg>").encode("utf-8")

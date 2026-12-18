"""Stroke icons for the inspection workspace."""

import re

_PATHS = {
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 1.5V4m0 16v2.5M1.5 12H4m16 0h2.5M4.6 4.6l1.75 1.75m11.3 11.3 1.75 1.75m0-14.8-1.75 1.75m-11.3 11.3L4.6 19.4",
    "moon": "M20.8 14A9.1 9.1 0 0 1 10 3.2 9.05 9.05 0 1 0 20.8 14Z",
    "scan": "M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m13-5v3a2 2 0 0 1-2 2h-3M3 12h18",
    "history": "M3 12a9 9 0 1 0 2-5.7L3 8.5M3 3v5.5h5.5M12 7v5l3.5 2",
    "book": "M12 6C9 4 5 4 2 4.5v15C5 19 9 19 12 21c3-2 7-2 10-1.5v-15C19 4 15 4 12 6Zm0 0v15",
    "help": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9.2 9a2.9 2.9 0 0 1 5.7.5c0 2.4-2.9 2.6-2.9 4.3M12 17h.01",
    "info": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v5m0-9h.01",
    "upload": "M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
    "switch": "M4 8h16l-4-4m4 12H4l4 4",
    "x": "M6 6l12 12M18 6 6 18",
    "tune": "M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M11 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0m6 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0m-6 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
    "reset": "M3 4v6h6M3 10a9 9 0 1 1 1 7",
    "frame": "M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m13-5v3a2 2 0 0 1-2 2h-3M8 8h8v8H8z",
    "grid": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "images": "M10 3h10a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h2M2 7v12a3 3 0 0 0 3 3h12M6 14l4-4 3 3 4-5 5 6M11 7h.01",
    "db": "M3 6a9 3.5 0 1 0 18 0 9 3.5 0 1 0-18 0Zm0 0v12a9 3.5 0 0 0 18 0V6M3 12a9 3.5 0 0 0 18 0",
    "arrow": "M5 19 19 5M6 5h13v13",
    "cpu": "M7 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM9 9h6v6H9zM9 2v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M9 19v3m6-3v3",
    "layers": "M12 3 2 8l10 5 10-5-10-5ZM2 12l10 5 10-5M2 16l10 5 10-5",
    "disk": "M3 13 6 5h12l3 8m-18 0h18v6H3zm4 3h.01m3 0h.01",
    "chip": "M2 6h20v12H2zM6 10v4m4-4v4m4-4v4m4-4v4M6 18v2m6-2v2m6-2v2",
    "check": "M4 12l5 5L20 6",
}


def icon(name: str) -> str:
    return (
        '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f'<path d="{_PATHS[name]}"/></svg>'
    )


def expand_icons(template: str) -> str:
    return re.sub(r"@icon\((\w+)\)", lambda match: icon(match[1]), template)

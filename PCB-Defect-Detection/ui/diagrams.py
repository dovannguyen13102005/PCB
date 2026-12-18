"""Small schematic examples for the PCB defect reference library."""

# Keep these fragments free of element IDs so several diagrams can share a DOM.
_BOARD = (
    '<rect width="100" height="68" rx="8" fill="#121418"/>'
    '<path d="M5 7h90M5 16h90M5 25h90M5 34h90M5 43h90M5 52h90M5 61h90" '
    'stroke="#36383d" stroke-width="1.4" stroke-linecap="round" stroke-dasharray="0 9"/>'
)
_PAIR = (
    '<path d="M0 11h19l9 9h72v9H24L15 20H0zM0 39h76l9 9h15v9H81l-9-9H0z"/>'
)
_WIDE = (
    '<path d="M0 34h19l11-11h70v22H36L25 56H0z"/>'
    '<path opacity=".6" d="M0 13h12L25 0h9L15 19H0zM100 53H83L68 68h9l9-9h14z"/>'
)
_PARTICLE = (
    '<path d="m43 34 3-5 6-1 2 3 4 3-3 6-7 1-1-3z" fill="#666d7b" '
    'stroke="#121418" stroke-width="1.5" stroke-linejoin="round"/>'
    '<path d="m44 34 3-4 4-1 2 3-4 4z" fill="#dce2eb"/>'
    '<circle cx="56" cy="27" r="1.4" fill="#b9c0c9"/>'
)

# Each drawing is paired with the location and radius of its inspection ring.
_EXAMPLES = {
    "SH": (_PAIR + '<path d="M45 28h10l-2 4 2 8h-9l2-6z"/>', 50, 34, 15),
    "SP": (
        _PAIR + '<path d="M43 28h11l-4 3-3 6-1-5z"/>',
        48, 32, 13,
    ),
    "SC": (
        '<path d="M0 31h20L34 7h66v9H39L25 40H0zM0 51h65l12-21h23v9H82L70 60H0z"/>'
        '<path d="m41 37 4-8 7-1 2 4 6 2-3 6-9 1z"/>',
        50, 34, 15,
    ),
    "OP": (
        '<path d="M0 46h17l18-18h11l-2 5 3 7h-7L22 58H0z'
        'M54 28h6L78 10h22v12H83L65 40H55l-3-6z"/>'
        '<path opacity=".6" d="M0 21h13L34 0h9L16 27H0zM100 47H87L66 68h-9l27-27h16z"/>',
        50, 34, 15,
    ),
    "MB": (
        _WIDE + '<path d="M41 22C42 32 45 35 51 35S59 29 60 22z" fill="#121418"/>',
        50, 29, 15,
    ),
    "HB": (
        '<path d="M0 29h44v10H0zM100 29H86L72 15h-5V7h9l14 14h10z"/>'
        '<circle cx="44" cy="34" r="17"/>'
        '<circle cx="55" cy="34" r="10" fill="#121418" stroke="#78797d" stroke-width="1.5"/>'
        '<circle cx="15" cy="34" r="8"/><circle cx="15" cy="34" r="4" fill="#121418"/>',
        58, 34, 16,
    ),
    "CS": (
        _WIDE + '<path d="m37 43 10-11 2 1 15-9-13 12-2-1z" fill="#72452f"/>'
        '<path d="m40 43 10-7 12-9-10 10zM41 36l10-9-7 8z" fill="#ffe1bd"/>',
        50, 34, 16,
    ),
    "CFO": (_WIDE + _PARTICLE, 50, 34, 15),
    "BMFO": (
        '<path d="M0 15h75l12 12h13v9H83L71 24H0zM100 44H30L17 31H0v9h13l13 13h74z"/>'
        + _PARTICLE,
        50, 34, 15,
    ),
}


def defect_diagram(code: str) -> str:
    """Return an inline SVG for a known class, or no markup for an unknown one."""
    example = _EXAMPLES.get(code.strip().upper())
    if example is None:
        return ""
    copper, x, y, radius = example
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="68" '
        'viewBox="0 0 100 68" aria-hidden="true" focusable="false">'
        f'{_BOARD}<g fill="#e8ad7a">{copper}</g>'
        f'<circle cx="{x}" cy="{y}" r="{radius}" fill="none" stroke="#ff6728" '
        'stroke-width="1.7" stroke-linecap="round" stroke-dasharray="5 3.5"/></svg>'
    )

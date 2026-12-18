"""The UI and canvas iframe share the same offline variable font."""

import base64
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def font_css() -> str:
    folder = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    faces = []
    for subset, coverage in (
        ("latin", ""),
        ("vietnamese", "unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,"
                       "U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,"
                       "U+0323,U+0329,U+1EA0-1EF9,U+20AB;"),
    ):
        data = base64.b64encode((folder / f"inter-{subset}.woff2").read_bytes()).decode()
        faces.append(
            "@font-face{font-family:Inter;font-style:normal;font-weight:100 900;font-display:swap;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2');{coverage}}}"
        )
    return "\n".join(faces)

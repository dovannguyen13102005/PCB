"""High-DPI bounding-box annotation rendering, preview encoding, and report exports."""

from __future__ import annotations

import base64
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from ui.theme import get_class_color, hex_to_rgb

_FONT_CANDIDATES = (
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/consolab.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "DejaVuSans-Bold.ttf",
)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in _FONT_CANDIDATES:
        try:
            if Path(candidate).is_file() or "/" not in candidate:
                return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _text_color_for_bg(rgb: tuple[int, int, int]) -> tuple[int, int, int, int]:
    luminance = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0
    return (16, 25, 22, 255) if luminance > 0.62 else (255, 255, 255, 255)


def render_annotated_image(
    image: Image.Image,
    rows: list[dict[str, Any]],
    *,
    show_labels: bool = True,
    show_conf: bool = True,
) -> Image.Image:
    """Render crisp, color-coded bounding boxes and non-clipped pills onto a copy of `image`."""
    base = image.convert("RGBA")
    if not rows:
        return base.convert("RGB")

    width, height = base.size
    ref_dim = max(min(width, height), 320)
    stroke = max(2, min(7, round(ref_dim / 260)))
    font_size = max(12, min(32, round(ref_dim / 42)))
    pad_x = max(5, round(font_size * 0.42))
    pad_y = max(3, round(font_size * 0.24))
    radius = max(3, round(stroke * 1.4))
    font = _load_font(font_size)

    fill_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fill_draw = ImageDraw.Draw(fill_layer)

    for row in rows:
        label = str(row["class"])
        conf = float(row["confidence"])
        x1 = max(0.0, min(float(width), float(row["x1"])))
        y1 = max(0.0, min(float(height), float(row["y1"])))
        x2 = max(0.0, min(float(width), float(row["x2"])))
        y2 = max(0.0, min(float(height), float(row["y2"])))
        if x2 <= x1 or y2 <= y1:
            continue

        rgb = hex_to_rgb(get_class_color(label))
        fill_draw.rectangle([x1, y1, x2, y2], fill=(*rgb, 28))

    composed = Image.alpha_composite(base, fill_layer)
    draw = ImageDraw.Draw(composed)

    for row in rows:
        label = str(row["class"])
        conf = float(row["confidence"])
        x1 = max(0.0, min(float(width), float(row["x1"])))
        y1 = max(0.0, min(float(height), float(row["y1"])))
        x2 = max(0.0, min(float(width), float(row["x2"])))
        y2 = max(0.0, min(float(height), float(row["y2"])))
        if x2 <= x1 or y2 <= y1:
            continue

        rgb = hex_to_rgb(get_class_color(label))
        draw.rectangle([x1, y1, x2, y2], outline=(*rgb, 255), width=stroke)

        if show_labels:
            tag_text = f"{label} {conf * 100:.0f}%" if show_conf else label
            bbox = draw.textbbox((0, 0), tag_text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            pill_w = tw + pad_x * 2
            pill_h = th + pad_y * 2

            px1 = min(max(0.0, x1), max(0.0, width - pill_w))
            if y1 >= pill_h + 2:
                py1 = y1 - pill_h - 1
            elif y2 + pill_h + 2 <= height:
                py1 = y2 + 1
            else:
                py1 = min(max(0.0, y1 + stroke), max(0.0, height - pill_h))

            draw.rounded_rectangle(
                [px1, py1, px1 + pill_w, py1 + pill_h],
                radius=radius,
                fill=(*rgb, 240),
            )
            draw.text(
                (px1 + pad_x - bbox[0], py1 + pad_y - bbox[1]),
                tag_text,
                font=font,
                fill=_text_color_for_bg(rgb),
            )

    return composed.convert("RGB")


def encode_preview_data_uri(
    image: Image.Image,
    *,
    max_edge: int = 2048,
    quality: int = 90,
) -> str:
    """Encode an RGB image as a compact JPEG data URI for smooth 60 FPS canvas viewing."""
    preview = image.convert("RGB")
    if max(preview.size) > max_edge:
        preview = preview.copy()
        preview.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
    buf = BytesIO()
    preview.save(buf, format="JPEG", quality=quality, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def encode_png_bytes(image: Image.Image) -> bytes:
    """Serialize an RGB PIL image into lossless PNG bytes."""
    buf = BytesIO()
    image.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def build_csv_bytes(rows: list[dict[str, Any]]) -> bytes:
    """Serialize detection rows into UTF-8-SIG CSV preserving the canonical 6-column schema."""
    from io import StringIO

    table = StringIO(newline="")
    writer = csv.DictWriter(
        table,
        fieldnames=["class", "confidence", "x1", "y1", "x2", "y2"],
        extrasaction="ignore",
    )
    writer.writeheader()
    writer.writerows(rows)
    return table.getvalue().encode("utf-8-sig")


def build_json_report_bytes(
    *,
    filename: str,
    width: int,
    height: int,
    confidence: float,
    tiled: bool,
    tile_size: int,
    overlap: float,
    tile_count: int,
    elapsed: float,
    rows: list[dict[str, Any]],
) -> bytes:
    """Serialize a structured JSON inspection report for downstream QA tooling."""
    counts = dict(sorted(Counter(str(r["class"]) for r in rows).items()))
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": "YOLO11s (models/best.pt)",
        "image": {
            "filename": filename,
            "width_px": width,
            "height_px": height,
        },
        "inference": {
            "mode": "tiled" if tiled else "full_image",
            "confidence_threshold": round(confidence, 4),
            "tile_size_px": tile_size if tiled else None,
            "overlap_ratio": round(overlap, 4) if tiled else None,
            "tile_count": tile_count,
            "nms_iou_threshold": 0.5 if tiled else None,
            "elapsed_seconds_cpu": round(elapsed, 4),
        },
        "summary": {
            "total_defects": len(rows),
            "class_counts": counts,
        },
        "detections": [
            {
                "class": r["class"],
                "confidence": r["confidence"],
                "x1": r["x1"],
                "y1": r["y1"],
                "x2": r["x2"],
                "y2": r["y2"],
            }
            for r in rows
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")

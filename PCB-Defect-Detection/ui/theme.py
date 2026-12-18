"""Shared palette, real sample catalog and inspection readouts for PCB Vision."""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path
from typing import Any

import streamlit as st

from ui.fonts import font_css

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "assets" / "samples"

# High-contrast, distinct defect palette readable on both dark PCB imagery and light surfaces.
CLASS_COLOR_MAP: dict[str, str] = {
    "SH": "#DC2626",    # Short circuit (signal red)
    "SP": "#D97706",    # Spur (amber copper)
    "SC": "#EA580C",    # Spurious copper (vermilion)
    "OP": "#2563EB",    # Open circuit (precision blue)
    "MB": "#7C3AED",    # Mouse bite (violet)
    "HB": "#0891B2",    # Hole breakout (cyan)
    "CS": "#DB2777",    # Copper scratch (magenta)
    "CFO": "#059669",   # Copper foreign object (emerald)
    "BMFO": "#4F46E5",  # Base material foreign object (indigo)
}

_FALLBACK_COLORS: tuple[str, ...] = (
    "#DC2626",
    "#2563EB",
    "#D97706",
    "#7C3AED",
    "#0891B2",
    "#EA580C",
    "#DB2777",
    "#059669",
    "#4F46E5",
    "#0D9488",
)

CLASS_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "SH": ("Chập mạch (Short)", "Hai đường mạch đồng nối liền ngoài thiết kế"),
    "SP": ("Gai đồng (Spur)", "Phần đồng nhô ra bất thường từ cạnh đường mạch"),
    "SC": ("Đồng thừa (Spurious Copper)", "Mảng đồng sót lại trên vùng cách điện"),
    "OP": ("Đứt mạch (Open)", "Đường dẫn đồng bị ngắt quãng hoặc hở mạch"),
    "MB": ("Khuyết mép (Mouse Bite)", "Vết lõm ăn khuyết vào cạnh đường dẫn đồng"),
    "HB": ("Lỗi lỗ khoan (Hole Breakout)", "Lỗ xuyên lệch tâm hoặc vỡ vòng đồng bao quanh"),
    "CS": ("Trầy bề mặt đồng (Copper Scratch)", "Vết xước làm suy giảm tiết diện lớp đồng"),
    "CFO": ("Dị vật trên đồng (Copper Foreign Object)", "Hạt hoặc vật thể lạ bám trực tiếp trên mạch đồng"),
    "BMFO": ("Dị vật trên nền (Base Material Foreign Object)", "Dị vật bám trên lớp nền cách điện FR-4"),
}

_SAMPLE_TITLES_VI: tuple[tuple[str, str], ...] = (
    ("Trầy xước bề mặt", "Mẫu DsPCBSD+ nổi bật vết xước lớp đồng và lỗi chập"),
    ("Đứt đường mạch", "Đường mạch đồng chéo có điểm đứt hở và vết khuyết"),
    ("Chập mạch", "Hai đường dẫn song song xuất hiện cầu nối và gai đồng"),
    ("Lỗi lỗ khoan", "Vùng lỗ xuyên trên nền FR-4 kèm dị vật và đồng thừa"),
)


def compact_html(markup: str) -> str:
    """Strip leading indentation and blank lines so Streamlit markdown never renders code blocks."""
    lines = [line.strip() for line in markup.splitlines() if line.strip()]
    return "\n".join(lines)


def render_html(markup: str) -> None:
    """Render a HTML readout without a Markdown paragraph wrapper."""
    st.html(compact_html(markup))


def get_class_color(label: str, class_id: int | None = None) -> str:
    """Return a deterministic hex color for a PCB defect class."""
    key = str(label).strip().upper()
    if key in CLASS_COLOR_MAP:
        return CLASS_COLOR_MAP[key]
    idx = class_id if class_id is not None else sum(ord(ch) for ch in key)
    return _FALLBACK_COLORS[idx % len(_FALLBACK_COLORS)]


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert a #RRGGBB hex string into an (R, G, B) tuple."""
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Invalid hex color: {hex_color}")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def get_class_meta(label: str) -> tuple[str, str]:
    """Return (Vietnamese title, brief description) for a defect code."""
    key = str(label).strip().upper()
    return CLASS_DESCRIPTIONS.get(key, (f"Nhóm lỗi {key}", "Vùng bất thường trên bề mặt bảng mạch"))


@st.cache_data(show_spinner=False)
def load_sample_catalog() -> list[dict[str, Any]]:
    """Load curated real PCB sample metadata and base64 thumbnails from assets/samples."""
    manifest_path = SAMPLES_DIR / "manifest.json"
    if not manifest_path.is_file():
        return []
    raw_items = json.loads(manifest_path.read_text(encoding="utf-8"))
    catalog: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_items):
        img_path = SAMPLES_DIR / item["file"]
        if not img_path.is_file():
            continue
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        title_vi, desc_vi = (
            _SAMPLE_TITLES_VI[idx]
            if idx < len(_SAMPLE_TITLES_VI)
            else (f"Mẫu PCB {idx + 1}", "Ảnh bảng mạch thực tế từ tập DsPCBSD+")
        )
        catalog.append(
            {
                "id": f"sample_{idx + 1}",
                "file": item["file"],
                "path": str(img_path),
                "orig_name": item.get("orig_name", item["file"]),
                "width": int(item.get("width", 0)),
                "height": int(item.get("height", 0)),
                "classes": list(item.get("classes", [])),
                "count": int(item.get("count", 0)),
                "title": title_vi,
                "desc": desc_vi,
                "data_uri": f"data:image/jpeg;base64,{b64}",
            }
        )
    return catalog


def inject_styles() -> None:
    folder = Path(__file__).parent
    styles = (folder / "results.css").read_text(encoding="utf-8")
    traces = base64.b64encode((folder / "traces.svg").read_bytes()).decode("ascii")
    styles = styles.replace("__PCB_TRACES__", traces)
    st.html(f"<style>{font_css()}\n{styles}</style>")


def render_kpi_strip(
    *,
    total_defects: int,
    distinct_classes: int,
    total_classes: int,
    top_class: tuple[str, int] | None,
    avg_conf: float | None,
    max_conf: float | None,
    elapsed: float,
    tiled: bool,
    tile_count: int,
) -> None:
    """Render a clean 4-column metric band for detection summary."""
    defect_cls = "alert" if total_defects > 0 else "accent"
    defect_sub = (
        f"Phổ biến nhất: {html.escape(top_class[0])} ({top_class[1]})"
        if top_class is not None
        else "Không ghi nhận lỗi vượt ngưỡng"
    )
    avg_str = f"{avg_conf * 100:.1f}%" if avg_conf is not None else "—"
    max_str = f"Cao nhất: {max_conf * 100:.1f}%" if max_conf is not None else "Không có dự đoán"
    mode_sub = f"{tile_count} vùng ảnh" if tiled else "Toàn ảnh"

    render_html(
        f"""
        <section class="metric-band" aria-label="Tóm tắt kết quả phát hiện lỗi">
          <div class="metric-cell">
            <div class="metric-label">Lỗi phát hiện</div>
            <div class="metric-value {defect_cls}">{total_defects}</div>
            <div class="metric-sub">{defect_sub}</div>
          </div>
          <div class="metric-cell">
            <div class="metric-label">Loại lỗi</div>
            <div class="metric-value">{distinct_classes} / {total_classes}</div>
            <div class="metric-sub">Trong {total_classes} loại có thể nhận diện</div>
          </div>
          <div class="metric-cell">
            <div class="metric-label">Tin cậy trung bình</div>
            <div class="metric-value">{avg_str}</div>
            <div class="metric-sub">{max_str}</div>
          </div>
          <div class="metric-cell">
            <div class="metric-label">Thời gian xử lý</div>
            <div class="metric-value">{elapsed:.2f} s</div>
            <div class="metric-sub">{html.escape(mode_sub)}</div>
          </div>
        </section>
        """
    )


def render_distribution_bars(counts: dict[str, int], total: int) -> None:
    """Render horizontal class distribution bars with animated growth."""
    if not counts or total <= 0:
        return
    rows_html: list[str] = []
    for code, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        pct = (count / total) * 100.0
        color = get_class_color(code)
        title, _ = get_class_meta(code)
        rows_html.append(
            f"""
            <div class="dist-row">
              <div class="dist-top">
                <div class="dist-label">
                  <span class="defect-swatch" style="background:{color}; margin-top:0;" aria-hidden="true"></span>
                  <span>{html.escape(code)}</span>
                  <span class="dist-label-sub">{html.escape(title.split(" (")[0])}</span>
                </div>
                <div class="dist-count">{count} ({pct:.1f}%)</div>
              </div>
              <div class="dist-track" role="progressbar" aria-valuenow="{pct:.0f}" aria-valuemin="0" aria-valuemax="100" aria-label="{html.escape(code)} {count} lỗi">
                <div class="dist-fill" style="width:{max(pct, 2.0):.1f}%; background:{color};"></div>
              </div>
            </div>
            """
        )

    render_html(
        f"""
        <div class="dist-panel">
          {''.join(rows_html)}
        </div>
        """
    )

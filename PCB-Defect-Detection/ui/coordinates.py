"""Interactive, browser-local display of inspection coordinates."""

from pathlib import Path

import streamlit as st

from ui.theme import get_class_color, get_class_meta

_TABLE = st.components.v2.component(
    "pcb_coordinates",
    html="""
    <section class="coordinates" aria-label="Tọa độ lỗi">
      <div class="toolbar">
        <div class="filters" role="group" aria-label="Lọc theo loại lỗi"></div>
        <div class="actions">
          <button id="csv" title="Tải các hàng đã lọc (CSV)" aria-label="Tải các hàng đã lọc (CSV)">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/></svg>
          </button>
          <button id="expand" title="Mở rộng bảng" aria-label="Mở rộng bảng">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"/></svg>
          </button>
        </div>
      </div>
      <div class="viewport" tabindex="0" role="region" aria-label="Bảng tọa độ theo pixel">
        <table aria-label="Chi tiết phát hiện">
          <thead><tr></tr></thead>
          <tbody></tbody>
        </table>
      </div>
      <footer>
        <span role="status"></span>
        <div class="pagination" hidden>
          <button id="prev" aria-label="Trang trước"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg></button>
          <button id="next" aria-label="Trang sau"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button>
        </div>
      </footer>
    </section>
    <dialog aria-label="Bảng tọa độ lỗi mở rộng"></dialog>
    """,
    css=Path(__file__).with_suffix(".css").read_text(encoding="utf-8"),
    js=Path(__file__).with_suffix(".js").read_text(encoding="utf-8"),
)


def render_coordinates(rows: list[dict]) -> None:
    """Filter or sort without re-running inference or resetting the optical viewer."""
    labels = dict.fromkeys(str(row["class"]) for row in rows)
    _TABLE(
        key="coordinates",
        data={
            "rows": rows,
            "classes": [
                {"code": code, "color": get_class_color(code), "title": get_class_meta(code)[0]}
                for code in labels
            ],
        },
    )

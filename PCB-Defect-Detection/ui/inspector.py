"""Interactive, high-DPI optical viewer for PCB previews and detected defects."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import streamlit as st

from ui.fonts import font_css
from ui.theme import get_class_color, get_class_meta


_ICON_PATHS = {
    "preview": "M3 4h18v16H3z M3 16l5-5 4 4 3-3 6 6 M14 8h.8",
    "annotated": "M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5 M8 8h8v8H8z",
    "original": "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0z",
    "compare": "M12 2v20 M8 5H3v14h5 M16 5h5v14h-5",
    "boxes": "M3 3h4v4H3z M17 3h4v4h-4z M17 17h4v4h-4z M3 17h4v4H3z M7 5h10 M7 19h10 M5 7v10 M19 7v10",
    "labels": "M3 3h9l9 9-9 9-9-9z M9 8a1 1 0 1 1-2 0 1 1 0 0 1 2 0z",
    "tiles": "M3 3h18v18H3z M3 9h18M3 15h18M9 3v18M15 3v18",
    "minus": "M5 12h14",
    "plus": "M5 12h14M12 5v14",
    "fit": "M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5",
    "split": "M9 7l-5 5 5 5m6-10 5 5-5 5",
    "pointer": "M3 3l7 18 2-8 9-3z M13 13l7 7",
    "coordinate": "M12 2v5m0 10v5M2 12h5m10 0h5M19 12a7 7 0 1 1-14 0 7 7 0 0 1 14 0z",
}


def _icon(name: str) -> str:
    return (
        '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
        f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="{_ICON_PATHS[name]}"/></svg>'
    )


def render_optical_inspector(
    *,
    image_data_uri: str,
    orig_width: int,
    orig_height: int,
    rows: list[dict[str, Any]] | None,
    tile_regions: list[tuple[int, int, int, int]] | None,
    has_prediction: bool,
    filename: str,
    height: int = 620,
) -> None:
    """Show the inspector in a self-contained iframe without rerunning inference during navigation."""
    tiles = tile_regions or []
    detections = []
    for idx, row in enumerate(rows or [], start=1):
        code = str(row["class"])
        title, _ = get_class_meta(code)
        detections.append(
            {
                "id": idx,
                "class": code,
                "title": title.split(" (", 1)[0],
                "color": get_class_color(code),
                "confidence": float(row["confidence"]),
                "x1": float(row["x1"]),
                "y1": float(row["y1"]),
                "x2": float(row["x2"]),
                "y2": float(row["y2"]),
            }
        )

    payload = {
        "imageUri": image_data_uri,
        "origWidth": int(orig_width),
        "origHeight": int(orig_height),
        "rows": detections,
        "tiles": tiles,
        "hasPrediction": has_prediction,
    }
    payload_json = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    safe_filename = html.escape(filename)
    css = Path(__file__).with_suffix(".css").read_text(encoding="utf-8")
    layer_buttons = []
    side_panel = ""
    if has_prediction and detections:
        mode_controls = f"""
        <div class="segmented" role="group" aria-label="Chế độ hiển thị">
          <button class="seg-btn" data-mode="annotated" aria-pressed="true">{_icon("annotated")} Kết quả</button>
          <button class="seg-btn" data-mode="original" aria-pressed="false">{_icon("original")} Ảnh gốc</button>
          <button class="seg-btn" data-mode="compare" aria-pressed="false">{_icon("compare")} So sánh</button>
        </div>"""
        layer_buttons.extend([
            f'<button id="btnBoxes" aria-pressed="true" title="Hiện khung lỗi" aria-label="Hiện khung lỗi">{_icon("boxes")}<span>Khung lỗi</span></button>',
            f'<button id="btnLabels" aria-pressed="true" title="Hiện nhãn" aria-label="Hiện nhãn">{_icon("labels")}<span>Nhãn</span></button>',
        ])
        side_panel = f"""
        <aside class="side-panel" aria-label="Danh sách lỗi phát hiện">
          <div class="side-head">Vị trí lỗi <span class="side-count">{len(detections)}</span>
            <span class="side-metric">Độ tin cậy</span></div>
          <div class="defect-list" id="defectList"></div>
        </aside>"""
    else:
        title = "Ảnh kết quả" if has_prediction else "Xem trước ảnh PCB"
        mode_controls = f'<div class="preview-title">{_icon("preview")} {title}</div>'

    if tiles:
        label = f"Lưới chia vùng ({len(tiles)})"
        layer_buttons.append(
            f'<button id="btnTiles" aria-pressed="{str(not has_prediction).lower()}" '
            f'title="{label}" aria-label="{label}">{_icon("tiles")}<span>Lưới ({len(tiles)})</span></button>'
        )

    document = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kiểm tra {safe_filename}</title>
<script>{_THEME_JS}</script>
<style>{font_css()}
{css}</style>
</head>
<body>
  <div class="toolbar" role="group" aria-label="Công cụ kiểm tra ảnh">
    {mode_controls}
    <div class="tool-group layers" role="group" aria-label="Lớp hiển thị">{''.join(layer_buttons)}</div>
    <div class="tool-group zoom" role="group" aria-label="Thu phóng">
      <button id="btnZoomOut" title="Thu nhỏ (−)" aria-label="Thu nhỏ">{_icon("minus")}</button>
      <output id="zoomReadout" aria-live="off" aria-label="Tỉ lệ ảnh">100%</output>
      <button id="btnZoomIn" title="Phóng to (+)" aria-label="Phóng to">{_icon("plus")}</button>
      <span class="divider"></span>
      <button id="btnFit" title="Vừa khung (0)" aria-label="Vừa khung">{_icon("fit")}</button>
      <button id="btnOneToOne" title="Kích thước gốc" aria-label="Kích thước gốc">1:1</button>
    </div>
  </div>
  <div class="body-grid">
    <div class="stage-wrap" id="stageWrap">
      <canvas id="pcbCanvas" tabindex="0" aria-label="Ảnh PCB {safe_filename}. Dùng phím mũi tên để di chuyển, cộng và trừ để thu phóng, phím 0 để vừa khung."></canvas>
      <div class="split-overlay" id="splitOverlay" hidden>
        <span class="split-label left">Ảnh gốc</span>
        <span class="split-label right">Kết quả</span>
        <div class="split-line">
          <button class="split-handle" id="splitHandle" role="slider" aria-valuemin="5" aria-valuemax="95"
                  aria-valuenow="50" aria-label="Độ rộng phần ảnh gốc">{_icon("split")}</button>
        </div>
      </div>
    </div>
    {side_panel}
  </div>
  <div class="statusbar">
    <span>{_icon("coordinate")}<output id="cursorStatus" aria-live="off">{orig_width} × {orig_height} px</output></span>
    <span id="hintStatus">{_icon("pointer")}Lăn để thu phóng · Kéo để di chuyển · Nhấp đúp để vừa khung</span>
  </div>
  <script>
    const DATA = {payload_json};
    {_VIEWER_JS}
  </script>
</body>
</html>
"""
    st.iframe(document, height=height, alt=f"Khung kiểm tra ảnh PCB {filename}")


# Resolve the palette before paint. Keep all view transforms and selection in the viewer.
_THEME_JS = r"""
(() => {
  const root = document.documentElement;
  const key = 'pcb-vision:theme';
  function apply(theme) {
    if (theme !== 'light' && theme !== 'dark') return;
    if (root.dataset.pcbTheme === theme) return;
    root.dataset.pcbTheme = theme;
    document.dispatchEvent(new Event('pcb-theme-change'));
  }

  let host;
  try { host = parent.document.documentElement; } catch { /* Sandboxed embed. */ }
  if (host && host !== root) {
    const observer = new MutationObserver(() => apply(host.dataset.pcbTheme));
    observer.observe(host, {attributes: true, attributeFilter: ['data-pcb-theme']});
    window.addEventListener('pagehide', () => observer.disconnect(), {once: true});
    apply(host.dataset.pcbTheme);
  }
  if (!root.dataset.pcbTheme) {
    try { apply(localStorage.getItem(key)); } catch { /* Storage disabled. */ }
  }
  if (!root.dataset.pcbTheme) apply('dark');
  window.addEventListener('storage', event => {
    if (event.key === key && !host?.dataset.pcbTheme) apply(event.newValue);
  });
  const hostOrigin = new URL(document.baseURI).origin;
  window.addEventListener('message', event => {
    if (event.source !== parent || event.origin !== hostOrigin) return;
    if (event.data?.type === key) apply(event.data.theme);
  });
})();
"""


_VIEWER_JS = r"""
(() => {
  const $ = id => document.getElementById(id);
  const canvas = $('pcbCanvas');
  const ctx = canvas.getContext('2d');
  const stage = $('stageWrap');
  const readout = $('zoomReadout');
  const cursor = $('cursorStatus');
  const dimensions = cursor.textContent;
  const splitOverlay = $('splitOverlay');
  const splitHandle = $('splitHandle');
  const list = $('defectList');
  const buttons = document.querySelectorAll('[data-mode]');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const image = new Image();
  let light = document.documentElement.dataset.pcbTheme === 'light';
  document.addEventListener('pcb-theme-change', () => {
    light = document.documentElement.dataset.pcbTheme === 'light';
    draw();
  });
  const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
  const confidence = row => (row.confidence * 100).toFixed(1) + '%';
  const view = {
    mode: DATA.hasPrediction ? 'annotated' : 'original',
    boxes: true, labels: true, tiles: !DATA.hasPrediction && DATA.tiles.length > 0,
    scale: 1, x: 0, y: 0, split: .5,
    selected: null, hover: null,
  };
  let width = 0, height = 0, dpr = 1, fitScale = 1, animation = 0;

  function moveTo(scale, x, y, smooth = true) {
    cancelAnimationFrame(animation);
    const from = { ...view };
    const start = performance.now();
    function step(now) {
      const t = smooth && !reduce.matches ? clamp((now - start) / 260, 0, 1) : 1;
      const ease = 1 - (1 - t) ** 3;
      view.scale = from.scale + (scale - from.scale) * ease;
      view.x = from.x + (x - from.x) * ease;
      view.y = from.y + (y - from.y) * ease;
      draw();
      if (t < 1) animation = requestAnimationFrame(step);
    }
    step(start);
  }

  function center(scale, smooth = true) {
    moveTo(scale, (width - DATA.origWidth * scale) / 2, (height - DATA.origHeight * scale) / 2, smooth);
  }

  function fit() {
    select(null);
    center(fitScale);
  }

  function resize() {
    width = stage.clientWidth;
    height = stage.clientHeight;
    dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    const margin = width < 480 ? 17 : 28;
    fitScale = Math.max(.0001, Math.min(
      (width - 2 * margin) / DATA.origWidth,
      (height - 2 * margin) / DATA.origHeight
    ));
    center(fitScale, false);
  }

  function zoom(factor, x = width / 2, y = height / 2, smooth = true) {
    const scale = clamp(view.scale * factor, Math.min(fitScale * .5, 1), Math.max(16, fitScale * 18));
    moveTo(scale, x - (x - view.x) * scale / view.scale, y - (y - view.y) * scale / view.scale, smooth);
  }

  function select(row) {
    if (view.selected) list.children[view.selected.id - 1].setAttribute('aria-pressed', 'false');
    view.selected = row;
    if (!row) return;
    const button = list.children[row.id - 1];
    button.setAttribute('aria-pressed', 'true');
    const box = button.getBoundingClientRect();
    const area = list.getBoundingClientRect();
    if (box.top < area.top || box.bottom > area.bottom) {
      const distance = box.top < area.top ? box.top - area.top : box.bottom - area.bottom;
      list.scrollBy({ top: distance, behavior: reduce.matches ? 'auto' : 'smooth' });
    }
    const scale = Math.max(fitScale, Math.min(
      Math.max(12, fitScale * 6),
      width * .42 / Math.max(1, row.x2 - row.x1),
      height * .42 / Math.max(1, row.y2 - row.y1)
    ));
    moveTo(scale, (width - (row.x1 + row.x2) * scale) / 2, (height - (row.y1 + row.y2) * scale) / 2);
  }

  // Draw all overlays in screen pixels so box strokes and labels stay legible at every zoom.
  function drawRow(row) {
    const x = view.x + row.x1 * view.scale;
    const y = view.y + row.y1 * view.scale;
    const w = (row.x2 - row.x1) * view.scale;
    const h = (row.y2 - row.y1) * view.scale;
    if (x > width || y > height || x + w < 0 || y + h < 0 || w <= 0 || h <= 0) return;
    const active = view.hover === row || view.selected === row;
    ctx.fillStyle = row.color + (active ? '28' : '10');
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = '#0008';
    ctx.lineWidth = active ? 5 : 3.5;
    ctx.strokeRect(x, y, w, h);
    ctx.strokeStyle = row.color;
    ctx.lineWidth = active ? 3 : 1.9;
    ctx.strokeRect(x, y, w, h);
    if (active) brackets(x, y, w, h, 5, '#fff');
    if (!view.labels) return;
    const tag = `${row.class} ${Math.round(row.confidence * 100)}%`;
    const tagWidth = ctx.measureText(tag).width + 14;
    const tx = clamp(x - 1, 0, width - tagWidth);
    const ty = clamp(y >= 23 ? y - 21 : y + h + 2, 0, height - 20);
    ctx.fillStyle = light ? '#fffffffa' : '#101113f5';
    ctx.beginPath();
    ctx.roundRect(tx, ty, tagWidth, 20, 4);
    ctx.fill();
    if (light) {
      ctx.strokeStyle = '#17202c55';
      ctx.lineWidth = 1;
      ctx.stroke();
    }
    ctx.fillStyle = row.color;
    ctx.fillRect(tx, ty + 3, 3, 14);
    ctx.fillStyle = light ? '#17202c' : '#fff';
    ctx.fillText(tag, tx + 8, ty + 10.5);
  }

  function brackets(x, y, w, h, gap, color) {
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = color;
    ctx.beginPath();
    for (const dx of [-1, 1]) {
      for (const dy of [-1, 1]) {
        const a = x + (dx === 1 ? w : 0) + dx * gap;
        const b = y + (dy === 1 ? h : 0) + dy * gap;
        ctx.moveTo(a - dx * 10, b);
        ctx.lineTo(a, b);
        ctx.lineTo(a, b - dy * 10);
      }
    }
    ctx.stroke();
  }

  function draw() {
    if (!image.naturalWidth) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const { x, y, scale, mode, hover, selected } = view;
    const w = DATA.origWidth * scale;
    const h = DATA.origHeight * scale;
    readout.textContent = (scale < .1 ? (scale * 100).toFixed(1) : Math.round(scale * 100)) + '%';
    ctx.imageSmoothingEnabled = w / image.naturalWidth < 3;
    ctx.drawImage(image, x, y, w, h);
    brackets(x, y, w, h, 7, light ? '#596474aa' : '#a3a4aea8');
    ctx.save();
    if (mode === 'compare') {
      const boundary = Math.round(width * view.split);
      splitOverlay.style.setProperty('--split', boundary + 'px');
      splitHandle.setAttribute('aria-valuenow', Math.round(view.split * 100));
      ctx.beginPath();
      ctx.rect(boundary, 0, width - boundary, height);
      ctx.clip();
    }
    if (view.tiles) {
      ctx.strokeStyle = '#68dfff';
      ctx.lineWidth = 1.25;
      ctx.setLineDash([6, 4]);
      for (const [left, top, right, bottom] of DATA.tiles) {
        ctx.strokeRect(x + left * scale, y + top * scale, (right - left) * scale, (bottom - top) * scale);
      }
      ctx.setLineDash([]);
    }
    if (mode !== 'original' && view.boxes) {
      ctx.font = '600 11.5px Inter, "Segoe UI", sans-serif';
      ctx.textBaseline = 'middle';
      for (const row of DATA.rows) {
        if (row !== hover && row !== selected) drawRow(row);
      }
      if (selected && selected !== hover) drawRow(selected);
      if (hover) drawRow(hover);
    }
    ctx.restore();
  }

  // Crop each thumbnail directly from the shared preview, only as it enters the list.
  function buildList() {
    const thumbs = new IntersectionObserver(entries => {
      for (const {target, isIntersecting} of entries) {
        if (!isIntersecting) continue;
        const row = DATA.rows[Number(target.parentElement.dataset.id) - 1];
        const side = Math.max(8, row.x2 - row.x1, row.y2 - row.y1) * 1.65;
        const x = clamp((row.x1 + row.x2 - side) / 2, 0, Math.max(0, DATA.origWidth - side));
        const y = clamp((row.y1 + row.y2 - side) / 2, 0, Math.max(0, DATA.origHeight - side));
        const ratio = target.width / side;
        target.getContext('2d').drawImage(image, -x * ratio, -y * ratio, DATA.origWidth * ratio, DATA.origHeight * ratio);
        thumbs.unobserve(target);
      }
    }, {root: list});
    for (const row of DATA.rows) {
      const btn = document.createElement('button');
      btn.className = 'defect-item';
      btn.dataset.id = row.id;
      btn.setAttribute('aria-pressed', 'false');
      btn.style.setProperty('--swatch', row.color);
      const size = `${Math.round(row.x2 - row.x1)} × ${Math.round(row.y2 - row.y1)} px`;
      btn.title = `#${row.id} · ${row.title} · ${size}`;
      btn.innerHTML = '<canvas width="96" height="96" aria-hidden="true"></canvas><span><span class="item-title"></span><span class="item-sub"></span></span><span class="item-conf"></span>';
      btn.querySelector('.item-title').textContent = `${row.class} · ${row.title}`;
      btn.querySelector('.item-sub').textContent = `#${row.id} · ${size}`;
      btn.querySelector('.item-conf').textContent = confidence(row);
      btn.addEventListener('click', () => select(row));
      btn.addEventListener('mouseenter', () => highlight(row));
      btn.addEventListener('mouseleave', () => highlight(null));
      list.appendChild(btn);
      thumbs.observe(btn.firstElementChild);
    }
  }

  function highlight(row) {
    if (row !== view.hover) {
      view.hover = row;
      draw();
    }
  }

  function updateControls() {
    for (const button of buttons) button.setAttribute('aria-pressed', button.dataset.mode === view.mode);
    splitOverlay.hidden = view.mode !== 'compare';
    if ($('btnBoxes')) {
      $('btnBoxes').disabled = view.mode === 'original';
      $('btnLabels').disabled = view.mode === 'original' || !view.boxes;
    }
    draw();
  }

  for (const button of buttons) {
    button.addEventListener('click', () => {
      view.mode = button.dataset.mode;
      updateControls();
    });
  }
  for (const [id, layer] of [['btnBoxes', 'boxes'], ['btnLabels', 'labels'], ['btnTiles', 'tiles']]) {
    $(id)?.addEventListener('click', () => {
      view[layer] = !view[layer];
      $(id).setAttribute('aria-pressed', view[layer]);
      updateControls();
    });
  }
  $('btnZoomIn').addEventListener('click', () => zoom(1.35));
  $('btnZoomOut').addEventListener('click', () => zoom(1 / 1.35));
  $('btnFit').addEventListener('click', fit);
  $('btnOneToOne').addEventListener('click', () => center(1));

  function locate(event) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left, y = event.clientY - rect.top;
    const ix = (x - view.x) / view.scale, iy = (y - view.y) / view.scale;
    const overlay = view.mode === 'annotated' || (view.mode === 'compare' && x >= width * view.split);
    const hit = overlay && view.boxes
      ? DATA.rows.find(row => ix >= row.x1 && ix <= row.x2 && iy >= row.y1 && iy <= row.y2)
      : null;
    return { x, y, ix, iy, hit };
  }

  canvas.addEventListener('wheel', event => {
    event.preventDefault();
    const {x, y} = locate(event);
    zoom(event.deltaY < 0 ? 1.14 : 1 / 1.14, x, y, false);
  }, { passive: false });
  canvas.addEventListener('dblclick', fit);
  canvas.addEventListener('keydown', event => {
    const byKey = {
      '+': () => zoom(1.35), '=': () => zoom(1.35), '-': () => zoom(1 / 1.35), '0': fit,
      ArrowUp: () => moveTo(view.scale, view.x, view.y + 36),
      ArrowDown: () => moveTo(view.scale, view.x, view.y - 36),
      ArrowLeft: () => moveTo(view.scale, view.x + 36, view.y),
      ArrowRight: () => moveTo(view.scale, view.x - 36, view.y),
    };
    if (Object.hasOwn(byKey, event.key)) {
      event.preventDefault();
      byKey[event.key]();
    }
  });

  // One pointer pans. Two pointers zoom around their moving midpoint.
  const pointers = new Map();
  let tap = null;
  function gesture() {
    const [a, b = a] = pointers.values();
    return {
      x: (a.x + b.x) / 2, y: (a.y + b.y) / 2,
      distance: Math.hypot(a.x - b.x, a.y - b.y),
    };
  }
  canvas.addEventListener('pointerdown', event => {
    if (event.button !== 0 || pointers.size >= 2) return;
    cancelAnimationFrame(animation);
    canvas.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, locate(event));
    tap = pointers.size === 1 ? gesture() : null;
    canvas.classList.add('dragging');
  });
  canvas.addEventListener('pointermove', event => {
    const pos = locate(event);
    if (pointers.has(event.pointerId)) {
      const before = gesture();
      pointers.set(event.pointerId, pos);
      const after = gesture();
      if (tap && Math.hypot(after.x - tap.x, after.y - tap.y) > 4) tap = null;
      view.x += after.x - before.x;
      view.y += after.y - before.y;
      if (before.distance) zoom(after.distance / before.distance, after.x, after.y, false);
      else draw();
      return;
    }
    highlight(pos.hit);
    canvas.classList.toggle('hit', Boolean(pos.hit));
    const {ix, iy, hit} = pos;
    const label = hit ? `#${hit.id} ${hit.class} · ${confidence(hit)} · ` : '';
    cursor.textContent = ix < 0 || iy < 0 || ix > DATA.origWidth || iy > DATA.origHeight
      ? dimensions : `${label}X ${Math.round(ix)}   Y ${Math.round(iy)} px`;
  });
  canvas.addEventListener('pointerleave', () => {
    cursor.textContent = dimensions;
    highlight(null);
  });
  function release(event) {
    if (!pointers.delete(event.pointerId)) return;
    canvas.classList.toggle('dragging', pointers.size > 0);
    if (tap && event.type === 'pointerup') {
      const {hit} = locate(event);
      if (hit) select(hit);
    }
    tap = null;
  }
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) canvas.addEventListener(type, release);

  function splitAt(ratio) {
    view.split = clamp(ratio, .05, .95);
    draw();
  }
  splitHandle.addEventListener('pointerdown', event => splitHandle.setPointerCapture(event.pointerId));
  splitHandle.addEventListener('pointermove', event => {
    if (splitHandle.hasPointerCapture(event.pointerId)) {
      splitAt((event.clientX - stage.getBoundingClientRect().left) / width);
    }
  });
  splitHandle.addEventListener('keydown', event => {
    const targets = {ArrowLeft: view.split - .04, ArrowRight: view.split + .04, Home: .05, End: .95};
    if (Object.hasOwn(targets, event.key)) {
      event.preventDefault();
      splitAt(targets[event.key]);
    }
  });

  image.onload = () => {
    if (list) buildList();
    resize();
    new ResizeObserver(resize).observe(stage);
    document.fonts.ready.then(draw);
  };
  image.onerror = () => { cursor.textContent = 'Không thể tải ảnh xem trước.'; };
  image.src = DATA.imageUri;
})();
"""

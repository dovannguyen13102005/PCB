"""PCB Vision · YOLO11s inspection and reporting workspace."""

from __future__ import annotations

import hashlib
from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path
from threading import Lock
from time import perf_counter

import streamlit as st
from PIL import Image, ImageOps, UnidentifiedImageError

from tiled_inference import predict_tiled, tile_regions
from ui.coordinates import render_coordinates
from ui.inspector import render_optical_inspector
from ui.rendering import (
    build_csv_bytes,
    build_json_report_bytes,
    encode_png_bytes,
    encode_preview_data_uri,
    render_annotated_image,
)
from ui.theme import (
    inject_styles,
    load_sample_catalog,
    render_distribution_bars,
    render_html,
    render_kpi_strip,
)
from ui.studio import DEFAULTS, render_studio

MODEL_PATH = Path(__file__).resolve().parent / "models" / "best.pt"
MAX_IMAGE_PIXELS = 40_000_000
DEFAULT_CLASS_NAMES: dict[int, str] = {
    0: "SH",
    1: "SP",
    2: "SC",
    3: "OP",
    4: "MB",
    5: "HB",
    6: "CS",
    7: "CFO",
    8: "BMFO",
}


@st.cache_resource(show_spinner=False)
def load_model(path: str, modified_ns: int):
    """Load YOLO weights with mtime-based cache invalidation and an inference lock."""
    from ultralytics import YOLO

    return YOLO(path), Lock()


def _format_file_size(num_bytes: int) -> str:
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def _get_preview_uri(image: Image.Image, image_hash: str) -> str:
    cache = st.session_state.setdefault("preview_uri_cache", {})
    if image_hash not in cache:
        if len(cache) >= 6:
            cache.clear()
        cache[image_hash] = encode_preview_data_uri(image)
    return cache[image_hash]


def main() -> None:
    st.set_page_config(
        page_title="PCB Vision · Phát hiện lỗi PCB",
        page_icon=":material/memory:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    inject_styles()
    model_exists = MODEL_PATH.is_file()
    model_stat = MODEL_PATH.stat() if model_exists else None
    model_size_mb = model_stat.st_size / (1024 * 1024) if model_stat else None
    class_names = st.session_state.get("model_names", DEFAULT_CLASS_NAMES)
    samples = load_sample_catalog()
    settings = st.session_state.get("controls", DEFAULTS)
    confidence = settings["conf"] / 100
    tiled = settings["tiled"]
    tile_size = settings["size"] if tiled else 640
    overlap_pct = settings["overlap"] if tiled else 20
    overlap = overlap_pct / 100

    # Keep the native upload protocol so large photos are never serialized into JS events.
    source_id = st.session_state.setdefault("source_id", 0)
    with st.container(key="source"):
        uploaded = st.file_uploader(
            "Chọn ảnh PCB", type=["jpg", "jpeg", "png"], label_visibility="collapsed",
            key=f"picture_{source_id}",
        )

    def workspace(file=None):
        render_studio(
            settings=settings, samples=samples, file=file,
            class_names=class_names, model_size_mb=model_size_mb,
        )

    run_detect = st.session_state.pop("run_request", False)
    auto_run = st.session_state.pop("auto_run_sample", False)
    raw = None
    using_sample = False
    if uploaded is not None:
        st.session_state.pop("active_sample_id", None)
        raw, active_filename = uploaded.getvalue(), uploaded.name
        auto_run = False
    else:
        sample_id = st.session_state.get("active_sample_id")
        selected = next((s for s in samples if s["id"] == sample_id), None)
        if selected:
            raw = Path(selected["path"]).read_bytes()
            active_filename = selected["orig_name"]
            using_sample = True

    if raw is None or not model_stat:
        st.session_state.pop("prediction", None)
        workspace()
        return

    file = dict(name=active_filename, sample=using_sample, meta=_format_file_size(len(raw)), thumb="")
    problem = None
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                problem = "Ảnh vượt giới hạn 40 triệu điểm ảnh. Hãy giảm độ phân giải rồi thử lại."
            else:
                image = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        problem = "Không đọc được tệp. Hãy chọn một ảnh JPG hoặc PNG hợp lệ."

    if problem:
        st.session_state.pop("prediction", None)
        workspace(dict(file, error=True, notice=problem))
        return

    image_hash = hashlib.sha256(raw).hexdigest()
    mtime_ns = model_stat.st_mtime_ns
    identity = (image_hash, confidence, mtime_ns, tiled, tile_size, overlap)
    planned_tiles = []
    tile_budget_error = None
    if tiled:
        try:
            planned_tiles = tile_regions(image.width, image.height, tile_size, overlap)
        except ValueError as exc:
            tile_budget_error = str(exc)

    previous = st.session_state.get("prediction")
    if previous and previous["identity"] != identity:
        st.session_state.pop("prediction")
    done = "prediction" in st.session_state
    notice = "Ảnh sẵn sàng để kiểm tra."
    if previous and not done:
        notice = "Ảnh hoặc cấu hình đã đổi. Hãy chạy lại để cập nhật kết quả."
    if tiled and not tile_budget_error:
        notice += f" Lưới chia ảnh gồm {len(planned_tiles)} vùng."
    workspace(dict(
        file, done=done, error=bool(tile_budget_error), notice=tile_budget_error or notice,
        thumb=encode_preview_data_uri(image, max_edge=176),
        meta=f"{image.width} × {image.height} px · {image.width * image.height / 1e6:.2f} MP · {_format_file_size(len(raw))}",
    ))
    should_run = (run_detect or auto_run) and not tile_budget_error

    with st.container(key="results"):
        inspect_image(
            image, image_hash, active_filename, class_names, identity, planned_tiles,
            should_run, confidence, tiled, tile_size, overlap, mtime_ns,
        )


def inspect_image(
    image, image_hash, active_filename, class_names, identity, planned_tiles,
    should_run, confidence, tiled, tile_size, overlap, mtime_ns,
):
    # Model Inference Execution
    if should_run:
        st.session_state.pop("prediction", None)
        progress = None
        try:
            loading = st.empty()
            with loading.container(key="processing"):
                st.html("""
                    <div class="busy" role="status"><i></i><div><strong>Đang kiểm tra bảng mạch</strong>
                    <span>YOLO11s đang phân tích ảnh…</span></div></div>
                """)
                model, lock = load_model(str(MODEL_PATH), mtime_ns)
                st.session_state["model_names"] = {int(k): str(v) for k, v in model.names.items()}
                class_names = st.session_state["model_names"]

                start = perf_counter()
                with lock:
                    tile_count = 1
                    used_tiles: list[tuple[int, int, int, int]] = []
                    rows: list[dict[str, float | str]] = []

                    if tiled:
                        used_tiles = list(planned_tiles)
                        progress = st.progress(0.0, text="Đang chuẩn bị chia vùng ảnh PCB…")

                        def update_progress(done: int, count: int) -> None:
                            progress.progress(done / count, text=f"Đang kiểm tra vùng {done}/{count}…")

                        boxes, tile_count = predict_tiled(
                            model, image, confidence, tile_size, overlap, update_progress
                        )
                        progress.progress(1.0, text="Đang gộp các vị trí trùng nhau và vẽ khung lỗi…")
                        for x1, y1, x2, y2, score, cls_id in boxes:
                            rows.append(
                                {
                                    "class": str(model.names[int(cls_id)]),
                                    "confidence": round(float(score), 4),
                                    "x1": round(float(x1), 2),
                                    "y1": round(float(y1), 2),
                                    "x2": round(float(x2), 2),
                                    "y2": round(float(y2), 2),
                                }
                            )
                    else:
                        result = model.predict(image, conf=confidence, device="cpu", verbose=False)[0]
                        if result.boxes is not None:
                            for box in result.boxes.cpu():
                                x1, y1, x2, y2 = box.xyxy[0].tolist()
                                rows.append(
                                    {
                                        "class": str(result.names[int(box.cls.item())]),
                                        "confidence": round(float(box.conf.item()), 4),
                                        "x1": round(float(x1), 2),
                                        "y1": round(float(y1), 2),
                                        "x2": round(float(x2), 2),
                                        "y2": round(float(y2), 2),
                                    }
                                )

                    rows.sort(key=lambda r: float(r["confidence"]), reverse=True)
                    annotated = render_annotated_image(image, rows)
                    png_bytes = encode_png_bytes(annotated)
                elapsed = perf_counter() - start

                st.session_state["prediction"] = {
                    "identity": identity,
                    "png_bytes": png_bytes,
                    "rows": rows,
                    "elapsed": elapsed,
                    "tile_count": tile_count,
                    "tile_regions": used_tiles,
                }

                history = st.session_state.setdefault("inspection_history", [])
                history.insert(0, {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "name": active_filename,
                    "resolution": f"{image.width} × {image.height}",
                    "mode": f"{tile_count} vùng" if tiled else "Toàn ảnh",
                    "confidence": confidence,
                    "total": len(rows),
                    "elapsed": round(elapsed, 2),
                })
                del history[12:]
                # Refresh the header history and file controls with the completed run.
                st.rerun()
        except Exception as exc:
            loading.empty()
            st.error("Không thể chạy mô hình. Hãy kiểm tra tệp trọng số `models/best.pt` và các thư viện đã cài đặt.")
            with st.expander("Chi tiết lỗi kỹ thuật"):
                st.code(str(exc))
            return
        finally:
            if progress is not None:
                progress.empty()

    preview_uri = _get_preview_uri(image, image_hash)
    prediction = st.session_state.get("prediction")

    # Pre-Detection Optical Staging View
    if prediction is None:
        render_optical_inspector(
            image_data_uri=preview_uri,
            orig_width=image.width,
            orig_height=image.height,
            rows=None,
            tile_regions=planned_tiles if tiled else None,
            has_prediction=False,
            filename=active_filename,
            height=610,
        )
        return

    # Post-Detection Summary & Optical Inspection Stage
    rows: list[dict] = prediction["rows"]
    counts = Counter(str(r["class"]) for r in rows)
    top_class = counts.most_common(1)[0] if counts else None
    confs = [float(r["confidence"]) for r in rows]
    avg_conf = (sum(confs) / len(confs)) if confs else None
    max_conf = max(confs) if confs else None

    render_kpi_strip(
        total_defects=len(rows),
        distinct_classes=len(counts),
        total_classes=len(class_names),
        top_class=top_class,
        avg_conf=avg_conf,
        max_conf=max_conf,
        elapsed=float(prediction["elapsed"]),
        tiled=tiled,
        tile_count=int(prediction["tile_count"]),
    )

    render_optical_inspector(
        image_data_uri=preview_uri,
        orig_width=image.width,
        orig_height=image.height,
        rows=rows,
        tile_regions=prediction["tile_regions"],
        has_prediction=True,
        filename=active_filename,
        height=680,
    )

    # Analytics & Detailed Coordinate Table
    if rows:
        render_html(
            """
            <div class="section-head">
              <h2 class="section-h2">Phân bố và tọa độ lỗi</h2>
              <p class="section-desc">Chọn loại lỗi để lọc các vùng phát hiện trong bảng tọa độ.</p>
            </div>
            """
        )

        col_dist, col_table = st.columns([1.0, 1.65], gap="large")
        with col_dist:
            render_distribution_bars(dict(counts), len(rows))

        with col_table:
            render_coordinates(rows)
    else:
        render_html(
            """
            <div class="pass-notice">
              <div class="pass-notice-title">Không ghi nhận lỗi ở ngưỡng đã chọn</div>
              <p class="pass-notice-desc">
                Kết quả này chưa loại trừ mọi lỗi trên bảng mạch. Bạn có thể hạ ngưỡng tin cậy hoặc chọn chế độ Chia vùng để kiểm tra ảnh lớn.
              </p>
            </div>
            """
        )

    # Export & Report Download Bar
    stem = Path(active_filename).stem
    csv_bytes = build_csv_bytes(rows)
    json_bytes = build_json_report_bytes(
        filename=active_filename,
        width=image.width,
        height=image.height,
        confidence=confidence,
        tiled=tiled,
        tile_size=tile_size,
        overlap=overlap,
        tile_count=int(prediction["tile_count"]),
        elapsed=float(prediction["elapsed"]),
        rows=rows,
    )

    render_html(
        """
        <section class="export-wrap">
          <h2 class="export-h2">Xuất kết quả kiểm tra</h2>
          <p class="export-sub">Ảnh giữ nguyên độ phân giải gốc. Bảng CSV và báo cáo JSON chứa tất cả vùng đã phát hiện.</p>
        </section>
        """
    )
    dl1, dl2, dl3 = st.columns(3, gap="small")
    with dl1:
        st.download_button(
            "Ảnh đánh dấu · PNG",
            data=prediction["png_bytes"],
            file_name=f"{stem}_detected.png",
            mime="image/png",
            icon=":material/image:",
            on_click="ignore",
            width="stretch",
        )
    with dl2:
        st.download_button(
            "Bảng tọa độ · CSV",
            data=csv_bytes,
            file_name=f"{stem}_detections.csv",
            mime="text/csv",
            icon=":material/table_view:",
            on_click="ignore",
            width="stretch",
        )
    with dl3:
        st.download_button(
            "Báo cáo · JSON",
            data=json_bytes,
            file_name=f"{stem}_report.json",
            mime="application/json",
            icon=":material/data_object:",
            on_click="ignore",
            width="stretch",
        )



if __name__ == "__main__":
    main()

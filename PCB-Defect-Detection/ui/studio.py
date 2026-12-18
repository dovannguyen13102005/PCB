"""Streamlit bridge for the inspection controls, themed artwork and reference dialogs."""

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

from ui.diagrams import defect_diagram
from ui.icons import expand_icons
from ui.theme import get_class_meta

UI = Path(__file__).resolve().parent
DEFAULTS = {"conf": 25, "tiled": False, "size": 640, "overlap": 20}
_COMPONENT = st.components.v2.component(
    "pcb_vision",
    html=expand_icons((UI / "studio.html").read_text(encoding="utf-8")),
    css=(UI / "studio.css").read_text(encoding="utf-8"),
    js=(UI / "studio.js").read_text(encoding="utf-8"),
)


def valid_settings(values: dict) -> dict:
    """Accept only the supported controls before passing values to inference."""
    if not isinstance(values, dict):
        return DEFAULTS.copy()
    allowed = {"conf": range(5, 101, 5), "size": (320, 480, 640, 960, 1280), "overlap": range(0, 41, 5)}
    clean = {"tiled": values.get("tiled") is True}
    for key, options in allowed.items():
        value = values.get(key)
        clean[key] = value if type(value) is int and value in options else DEFAULTS[key]
    return clean


def _on_action() -> None:
    action = st.session_state["studio"].get("action")
    if not isinstance(action, dict):
        return
    st.session_state["controls"] = valid_settings(action.get("settings"))
    if action.get("kind") == "clear":
        st.session_state.pop("active_sample_id", None)
        st.session_state.pop("prediction", None)
        st.session_state["source_id"] += 1
    elif action.get("kind") == "sample":
        # Only sample IDs are accepted. The file path comes from the local catalog.
        st.session_state["active_sample_id"] = action.get("sample")
        st.session_state["auto_run_sample"] = True
    elif action.get("kind") == "run":
        st.session_state["run_request"] = True


@lru_cache(maxsize=4)
def _hero_url(filename: str, static_enabled: bool) -> str:
    if static_enabled:
        return f"app/static/{filename}"
    # streamlit run path/to/app.py from outside the project skips .streamlit/config.toml.
    raw = (UI.parent / "static" / filename).read_bytes()
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def render_studio(*, settings, file, samples, class_names, model_size_mb):
    library = []
    static_enabled = st.get_option("server.enableStaticServing")
    for code in class_names.values():
        title, desc = get_class_meta(code)
        library.append(dict(code=code, name=title, desc=desc, diagram=defect_diagram(code)))
    _COMPONENT(
        key="studio",
        data={
            "settings": settings, "defaults": DEFAULTS, "file": file,
            "maxUpload": st.get_option("server.maxUploadSize"),
            "ready": model_size_mb is not None,
            "error": "" if model_size_mb is not None else "Không tìm thấy trọng số YOLO11s tại models/best.pt.",
            "weights": f"{model_size_mb:.2f} MB" if model_size_mb is not None else "Thiếu trọng số",
            "hero": {
                "dark": _hero_url("pcb-macro.png", static_enabled),
                "light": _hero_url("pcb-daylight.png", static_enabled),
            } if not file else None,
            "samples": [
                dict(id=s["id"], title=s["title"], name=s["orig_name"], image=s["data_uri"], classes=s["classes"])
                for s in samples
            ] if not file else [],
            "library": library,
            "history": st.session_state.get("inspection_history", []),
        },
        on_action_change=_on_action,
    )

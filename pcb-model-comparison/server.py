#!/usr/bin/env python3
r"""Local web server & dynamic parser for PCB_runs 6-model evaluation dashboard.

Zero external dependencies (Python 3 standard library only).
Reads directly from D:\DATN2\PCB_runs (or --runs-dir) and serves the comparison web app.
"""

from __future__ import annotations

import argparse
import csv
import json
import mimetypes
import re
import sys
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

DEFAULT_RUNS_DIR = Path(__file__).resolve().parent.parent / "PCB_runs"
WEB_DIR = Path(__file__).resolve().parent / "web"

DEFAULT_CLASS_NAMES = ["SH", "SP", "SC", "OP", "MB", "HB", "CS", "CFO", "BMFO"]

MODEL_META: dict[str, dict[str, Any]] = {
    "yolo11m": {
        "id": "yolo11m",
        "name": "YOLO11m",
        "shortName": "YOLO11m",
        "family": "One-Stage Anchor-Free (Ultralytics)",
        "architecture": "C3k2 + SPPF + C2PSA (Medium)",
        "color": "#DC2626",
        "colorSoft": "rgba(220, 38, 38, 0.14)",
        "paramsM": 20.06,
        "paramsExact": 20059947,
        "layers": 231,
        "gflops": 68.3,
        "batchSize": 8,
        "optimizer": "AdamW (auto, lr=7.69e-4)",
        "inputSize": "640×640",
        "pretrained": "COCO (yolo11m.pt)",
    },
    "yolo11s": {
        "id": "yolo11s",
        "name": "YOLO11s",
        "shortName": "YOLO11s",
        "family": "One-Stage Anchor-Free (Ultralytics)",
        "architecture": "C3k2 + SPPF + C2PSA (Small)",
        "color": "#0284C7",
        "colorSoft": "rgba(2, 132, 199, 0.14)",
        "paramsM": 9.43,
        "paramsExact": 9431275,
        "layers": 181,
        "gflops": 21.7,
        "batchSize": 8,
        "optimizer": "AdamW (auto, lr=7.69e-4)",
        "inputSize": "640×640",
        "pretrained": "COCO (yolo11s.pt)",
    },
    "resnet50": {
        "id": "resnet50",
        "name": "Faster R-CNN ResNet50-FPN",
        "shortName": "ResNet50-FPN",
        "family": "Two-Stage (Torchvision)",
        "architecture": "Faster R-CNN + ResNet-50 + FPN",
        "color": "#0D6B57",
        "colorSoft": "rgba(13, 107, 87, 0.14)",
        "paramsM": 41.35,
        "gflops": None,
        "batchSize": 2,
        "optimizer": "SGD (Warmup + StepLR)",
        "inputSize": "640×640",
        "pretrained": "COCO (fasterrcnn_resnet50_fpn)",
    },
    "yolo11": {
        "id": "yolo11",
        "name": "YOLO11n",
        "shortName": "YOLO11n",
        "family": "One-Stage Anchor-Free (Ultralytics)",
        "architecture": "C3k2 + SPPF + C2PSA",
        "color": "#C26A27",
        "colorSoft": "rgba(194, 106, 39, 0.14)",
        "paramsM": 2.59,
        "gflops": 6.5,
        "batchSize": 8,
        "optimizer": "AdamW (auto, lr=7.69e-4)",
        "inputSize": "640×640",
        "pretrained": "COCO (yolo11n.pt)",
    },
    "yolov8": {
        "id": "yolov8",
        "name": "YOLOv8n",
        "shortName": "YOLOv8n",
        "family": "One-Stage Anchor-Free (Ultralytics)",
        "architecture": "C2f + SPPF + Decoupled Head",
        "color": "#2563EB",
        "colorSoft": "rgba(37, 99, 235, 0.14)",
        "paramsM": 3.01,
        "gflops": 8.2,
        "batchSize": 8,
        "optimizer": "AdamW (auto, lr=7.69e-4)",
        "inputSize": "640×640",
        "pretrained": "COCO (yolov8n.pt)",
    },
    "mobilenet": {
        "id": "mobilenet",
        "name": "Faster R-CNN MobileNetV3-FPN",
        "shortName": "MobileNetV3-FPN",
        "family": "Two-Stage Lightweight (Torchvision)",
        "architecture": "Faster R-CNN + MobileNetV3-Large + FPN",
        "color": "#7C3AED",
        "colorSoft": "rgba(124, 58, 237, 0.14)",
        "paramsM": 19.04,
        "gflops": None,
        "batchSize": 2,
        "optimizer": "SGD (Warmup + StepLR)",
        "inputSize": "640×640",
        "pretrained": "COCO (fasterrcnn_mobilenet_v3_large_fpn)",
    },
}

MODEL_ORDER = ["yolo11m", "yolo11s", "resnet50", "yolo11", "yolov8", "mobilenet"]

ARTIFACT_FILENAMES = [
    "confusion_matrix_normalized.png",
    "confusion_matrix.png",
    "BoxPR_curve.png",
    "BoxF1_curve.png",
    "BoxP_curve.png",
    "BoxR_curve.png",
    "results.png",
    "labels.jpg",
    "val_batch0_labels.jpg",
    "val_batch0_pred.jpg",
    "val_batch1_labels.jpg",
    "val_batch1_pred.jpg",
    "val_batch2_labels.jpg",
    "val_batch2_pred.jpg",
    "train_batch0.jpg",
    "train_batch1.jpg",
    "train_batch2.jpg",
    "train_batch20520.jpg",
    "train_batch20522.jpg",
]


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _parse_class_names(run_dir: Path) -> list[str]:
    candidates = (
        "yolo11m/data_absolute.yaml",
        "yolo11s/data_absolute.yaml",
        "yolo11/data_absolute.yaml",
        "yolov8/data_absolute.yaml",
    )
    for candidate in candidates:
        yaml_path = run_dir / candidate
        if yaml_path.is_file():
            text = yaml_path.read_text(encoding="utf-8", errors="replace")
            matches = re.findall(r"^\s+(\d+):\s*(\S+)\s*$", text, flags=re.MULTILINE)
            if matches:
                ordered = sorted(((int(idx), name) for idx, name in matches), key=lambda x: x[0])
                return [name for _, name in ordered]
    return list(DEFAULT_CLASS_NAMES)


def _parse_yolo_results_csv(csv_path: Path) -> list[dict[str, Any]]:
    if not csv_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cleaned = {k.strip(): v.strip() for k, v in row.items() if k is not None}
            try:
                epoch = int(float(cleaned["epoch"]))
                train_box = float(cleaned.get("train/box_loss", 0.0))
                train_cls = float(cleaned.get("train/cls_loss", 0.0))
                train_dfl = float(cleaned.get("train/dfl_loss", 0.0))
                val_box = float(cleaned.get("val/box_loss", 0.0))
                val_cls = float(cleaned.get("val/cls_loss", 0.0))
                val_dfl = float(cleaned.get("val/dfl_loss", 0.0))
                rows.append(
                    {
                        "epoch": epoch,
                        "elapsedSec": float(cleaned.get("time", 0.0)),
                        "loss": round(train_box + train_cls + train_dfl, 5),
                        "trainBoxLoss": train_box,
                        "trainClsLoss": train_cls,
                        "trainDflLoss": train_dfl,
                        "valBoxLoss": val_box,
                        "valClsLoss": val_cls,
                        "valDflLoss": val_dfl,
                        "precision": float(cleaned.get("metrics/precision(B)", 0.0)),
                        "recall": float(cleaned.get("metrics/recall(B)", 0.0)),
                        "valMap50": float(cleaned.get("metrics/mAP50(B)", 0.0)),
                        "valMap50_95": float(cleaned.get("metrics/mAP50-95(B)", 0.0)),
                        "lr": float(cleaned.get("lr/pg0", 0.0)),
                    }
                )
            except (KeyError, ValueError):
                continue
    return rows


def _find_best_yolo_results_csv(run_dir: Path, model_id: str, model_dir: Path) -> Path | None:
    candidates = [
        run_dir / f"{model_id}_training" / "results.csv",
        model_dir / "fit" / "results.csv",
    ]
    existing = [p for p in candidates if p.is_file()]
    if not existing:
        return None
    if len(existing) == 1:
        return existing[0]
    # Prefer whichever CSV has more recorded epochs (e.g. if full 30-epoch results.csv is dropped in).
    return max(existing, key=lambda p: len(_parse_yolo_results_csv(p)))


def _parse_torch_history_jsonl(jsonl_path: Path, lr_by_epoch: dict[int, float]) -> list[dict[str, Any]]:
    if not jsonl_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
                ep = int(item["epoch"])
                rows.append(
                    {
                        "epoch": ep,
                        "elapsedSec": float(item.get("elapsed_sec", 0.0)),
                        "loss": float(item.get("loss", 0.0)),
                        "valMap50_95": float(item.get("map", 0.0)),
                        "valMap50": float(item.get("map_50", 0.0)),
                        "valMap75": float(item.get("map_75", 0.0)),
                        "valMar100": float(item.get("mar_100", 0.0)),
                        "lr": lr_by_epoch.get(ep),
                    }
                )
            except (json.JSONDecodeError, KeyError, ValueError):
                continue
    return rows


def _parse_torch_log(log_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "lrByEpoch": {},
        "vramCapText": None,
        "stepsPerEpoch": None,
        "pretrainedUrl": None,
        "pretrainedMb": None,
    }
    if not log_path.is_file():
        return info
    text = log_path.read_text(encoding="utf-8", errors="replace")

    cap_match = re.search(r"memory cap set to ([0-9.]+)\s*\(([^)]+)\)", text)
    if cap_match:
        info["vramCapText"] = cap_match.group(2)

    dl_match = re.search(r'Downloading:\s*"([^"]+)"', text)
    if dl_match:
        info["pretrainedUrl"] = dl_match.group(1)

    for m in re.finditer(r"epoch\s+(\d+)/\d+\s+step\s+(\d+)/(\d+)\s+loss=[0-9.]+\s+lr=([0-9.]+)", text):
        ep = int(m.group(1))
        step = int(m.group(2))
        total_steps = int(m.group(3))
        lr = float(m.group(4))
        info["stepsPerEpoch"] = total_steps
        if step >= 500 or ep not in info["lrByEpoch"]:
            info["lrByEpoch"][ep] = lr

    return info


def _parse_yolo_log(log_path: Path, class_names: list[str]) -> dict[str, Any]:
    info: dict[str, Any] = {
        "environment": {},
        "layers": None,
        "params": None,
        "gflops": None,
        "trainImages": None,
        "valImages": None,
        "valInstances": None,
        "speedMs": None,
        "nativeValPerClass": [],
        "nativeValAll": None,
    }
    if not log_path.is_file():
        return info
    text = log_path.read_text(encoding="utf-8", errors="replace")

    env_match = re.search(
        r"Ultralytics\s+([\d.]+).*?Python-([\d.]+)\s+torch-([^\s]+)\s+CUDA:0\s*\(([^)]+)\)",
        text,
    )
    if env_match:
        info["environment"] = {
            "ultralytics": env_match.group(1),
            "python": env_match.group(2),
            "torch": env_match.group(3),
            "gpu": env_match.group(4),
        }

    sum_match = re.search(
        r"summary:\s*(\d+)\s+layers,\s*([\d,]+)\s+parameters,\s*[\d,]+\s+gradients,\s*([\d.]+)\s+GFLOPs",
        text,
    )
    if sum_match:
        info["layers"] = int(sum_match.group(1))
        info["params"] = int(sum_match.group(2).replace(",", ""))
        info["gflops"] = float(sum_match.group(3))

    ds_match = re.search(r"Using\s+(\d+)\s+train,\s+(\d+)\s+val\s+images", text)
    if ds_match:
        info["trainImages"] = int(ds_match.group(1))
        info["valImages"] = int(ds_match.group(2))

    tail = text[-12000:]
    speed_match = re.search(
        r"Speed:\s*([\d.]+)ms preprocess,\s*([\d.]+)ms inference,\s*([\d.]+)ms loss,\s*([\d.]+)ms postprocess",
        tail,
    )
    if speed_match:
        pre = float(speed_match.group(1))
        inf = float(speed_match.group(2))
        post = float(speed_match.group(4))
        info["speedMs"] = {
            "preprocess": pre,
            "inference": inf,
            "postprocess": post,
            "total": round(pre + inf + post, 2),
            "fpsInference": round(1000.0 / inf, 1) if inf > 0 else None,
            "fpsTotal": round(1000.0 / (pre + inf + post), 1) if (pre + inf + post) > 0 else None,
        }

    all_match = re.search(
        r"^\s*all\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$",
        tail,
        flags=re.MULTILINE,
    )
    if all_match:
        info["valImages"] = int(all_match.group(1))
        info["valInstances"] = int(all_match.group(2))
        info["nativeValAll"] = {
            "images": int(all_match.group(1)),
            "instances": int(all_match.group(2)),
            "precision": float(all_match.group(3)),
            "recall": float(all_match.group(4)),
            "mAP50": float(all_match.group(5)),
            "mAP50_95": float(all_match.group(6)),
        }

    for cls_name in class_names:
        cm = re.search(
            rf"^\s*{re.escape(cls_name)}\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$",
            tail,
            flags=re.MULTILINE,
        )
        if cm:
            info["nativeValPerClass"].append(
                {
                    "className": cls_name,
                    "images": int(cm.group(1)),
                    "instances": int(cm.group(2)),
                    "precision": float(cm.group(3)),
                    "recall": float(cm.group(4)),
                    "mAP50": float(cm.group(5)),
                    "mAP50_95": float(cm.group(6)),
                }
            )

    return info


def _find_checkpoint_size_bytes(run_dir: Path, model_id: str, model_dir: Path) -> int | None:
    candidates = (
        run_dir / f"{model_id}_training" / "weights" / "best.pt",
        model_dir / "best.pt",
        model_dir / "fit" / "weights" / "best.pt",
        run_dir / f"{model_id}_training" / "weights" / "last.pt",
        model_dir / "fit" / "weights" / "last.pt",
    )
    for p in candidates:
        if p.is_file():
            return p.stat().st_size
    return None


def _collect_visual_artifacts(run_name: str, run_dir: Path, model_id: str, model_dir: Path) -> dict[str, str]:
    search_dirs = [
        (model_dir / "fit", f"{model_id}/fit"),
        (run_dir / f"{model_id}_training", f"{model_id}_training"),
    ]
    found: dict[str, str] = {}
    for folder, rel_prefix in search_dirs:
        if not folder.is_dir():
            continue
        for fname in ARTIFACT_FILENAMES:
            if fname not in found and (folder / fname).is_file():
                found[fname] = f"/runs/{run_name}/{rel_prefix}/{fname}"
        for extra in sorted(folder.glob("train_batch*.jpg")) + sorted(folder.glob("val_batch*.jpg")):
            if extra.is_file() and extra.name not in found:
                found[extra.name] = f"/runs/{run_name}/{rel_prefix}/{extra.name}"
    return found


def list_real_runs(runs_dir: Path) -> list[str]:
    if not runs_dir.is_dir():
        return []
    return [
        p.name
        for p in sorted(runs_dir.iterdir())
        if p.is_dir() and not p.name.startswith(".") and p.name != "all"
    ]


def list_runs(runs_dir: Path) -> list[str]:
    real_runs = list_real_runs(runs_dir)
    if len(real_runs) >= 2:
        return ["all", *real_runs]
    return real_runs


def _parse_single_run(runs_dir: Path, run_name: str) -> dict[str, Any]:
    run_dir = runs_dir / run_name
    if not run_dir.is_dir():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")

    class_names = _parse_class_names(run_dir)
    models_data: list[dict[str, Any]] = []
    environment: dict[str, Any] = {}
    dataset_info: dict[str, Any] = {
        "numClasses": len(class_names),
        "classNames": class_names,
        "trainImages": None,
        "valImages": None,
        "valInstances": None,
        "valClassDistribution": [],
    }

    discovered = [p.name for p in run_dir.iterdir() if p.is_dir() and (p / "run_summary.json").is_file()]
    ordered_ids = [m for m in MODEL_ORDER if m in discovered] + [
        m for m in sorted(discovered) if m not in MODEL_ORDER
    ]

    for model_id in ordered_ids:
        model_dir = run_dir / model_id
        summary = _read_json(model_dir / "run_summary.json") or {}
        val_m = _read_json(model_dir / "val_metrics.json") or {}
        test_m = _read_json(model_dir / "test_metrics.json") or {}
        meta = dict(MODEL_META.get(model_id, {"id": model_id, "name": model_id, "shortName": model_id}))

        yolo_csv = _find_best_yolo_results_csv(run_dir, model_id, model_dir)
        is_yolo = yolo_csv is not None or model_id.startswith("yolo")
        log_path = run_dir / f"{model_id}.log"

        if is_yolo:
            log_info = _parse_yolo_log(log_path, class_names)
            history = _parse_yolo_results_csv(yolo_csv) if yolo_csv is not None else []
            if log_info.get("environment") and not environment:
                environment = log_info["environment"]
            if log_info.get("trainImages") and not dataset_info["trainImages"]:
                dataset_info["trainImages"] = log_info["trainImages"]
            if log_info.get("valImages") and not dataset_info["valImages"]:
                dataset_info["valImages"] = log_info["valImages"]
            if log_info.get("valInstances") and not dataset_info["valInstances"]:
                dataset_info["valInstances"] = log_info["valInstances"]
            if log_info.get("nativeValPerClass") and not dataset_info["valClassDistribution"]:
                dataset_info["valClassDistribution"] = [
                    {
                        "className": c["className"],
                        "images": c["images"],
                        "instances": c["instances"],
                    }
                    for c in log_info["nativeValPerClass"]
                ]
            if log_info.get("params"):
                meta["paramsM"] = round(log_info["params"] / 1e6, 2)
                meta["paramsExact"] = log_info["params"]
            if log_info.get("layers"):
                meta["layers"] = log_info["layers"]
            if log_info.get("gflops"):
                meta["gflops"] = log_info["gflops"]
            speed_ms = log_info.get("speedMs")
            native_val: dict[str, Any] | None = {
                "all": log_info.get("nativeValAll"),
                "perClass": log_info.get("nativeValPerClass", []),
            }
            history_evaluator = "Ultralytics Native Val"
        else:
            log_info = _parse_torch_log(log_path)
            history = _parse_torch_history_jsonl(model_dir / "history.jsonl", log_info["lrByEpoch"])
            speed_ms = None
            native_val = None
            history_evaluator = "TorchMetrics COCO Val"
            if log_info.get("vramCapText") and "vramCap" not in environment:
                environment["vramCap"] = log_info["vramCapText"]

        ckpt_bytes = _find_checkpoint_size_bytes(run_dir, model_id, model_dir)
        ckpt_mb = round(ckpt_bytes / (1024 * 1024), 2) if ckpt_bytes is not None else None

        best_epoch = None
        best_hist_map = None
        best_row = None
        if history:
            best_row = max(history, key=lambda r: r.get("valMap50_95", 0.0))
            best_epoch = best_row["epoch"]
            best_hist_map = best_row["valMap50_95"]

        if is_yolo and native_val is not None and native_val.get("all") is None and best_row is not None:
            native_val["all"] = {
                "images": dataset_info.get("valImages") or 1026,
                "instances": dataset_info.get("valInstances") or 2044,
                "precision": best_row.get("precision"),
                "recall": best_row.get("recall"),
                "mAP50": best_row.get("valMap50"),
                "mAP50_95": best_row.get("valMap50_95"),
            }

        def _format_metrics(m: dict[str, Any]) -> dict[str, Any]:
            per_cls_map = m.get("map_per_class", [])
            per_cls_mar = m.get("mar_100_per_class", [])
            per_class: dict[str, dict[str, float]] = {}
            for idx, cls_name in enumerate(class_names):
                per_class[cls_name] = {
                    "mAP50_95": float(per_cls_map[idx]) if idx < len(per_cls_map) else 0.0,
                    "mAR100": float(per_cls_mar[idx]) if idx < len(per_cls_mar) else 0.0,
                }
            return {
                "mAP50_95": float(m.get("map", 0.0)),
                "mAP50": float(m.get("map_50", 0.0)),
                "mAP75": float(m.get("map_75", 0.0)),
                "mAR1": float(m.get("mar_1", 0.0)),
                "mAR10": float(m.get("mar_10", 0.0)),
                "mAR100": float(m.get("mar_100", 0.0)),
                "perClass": per_class,
            }

        val_formatted = _format_metrics(val_m)
        test_formatted = _format_metrics(test_m)

        elapsed_sec = float(summary.get("elapsed_sec", 0.0))
        epochs = int(summary.get("epochs", len(history) or 30))

        checkpoint_note = summary.get("checkpoint_note")
        if checkpoint_note and (run_dir / f"{model_id}_training" / "weights" / "best.pt").is_file():
            checkpoint_note = None

        models_data.append(
            {
                **meta,
                "sourceRun": run_name,
                "checkpointNote": checkpoint_note,
                "isYolo": is_yolo,
                "epochs": epochs,
                "elapsedSec": elapsed_sec,
                "elapsedHours": round(elapsed_sec / 3600.0, 2),
                "secPerEpoch": round(elapsed_sec / epochs, 1) if epochs else 0.0,
                "device": summary.get("device", "cuda:0"),
                "vramFraction": summary.get("vram_fraction", 0.225),
                "checkpointBytes": ckpt_bytes,
                "checkpointMb": ckpt_mb,
                "bestValEpoch": best_epoch,
                "bestHistoryValMap": best_hist_map,
                "valTestGap": round(val_formatted["mAP50_95"] - test_formatted["mAP50_95"], 5),
                "val": val_formatted,
                "test": test_formatted,
                "speedMs": speed_ms,
                "nativeVal": native_val,
                "historyEvaluator": history_evaluator,
                "history": history,
                "artifacts": _collect_visual_artifacts(run_name, run_dir, model_id, model_dir),
            }
        )

    return {
        "runName": run_name,
        "runsDir": str(runs_dir),
        "availableRuns": list_runs(runs_dir),
        "environment": {
            "gpu": environment.get("gpu", "Tesla T4, 14913MiB"),
            "vramCap": environment.get("vramCap", "~3355/14913 MiB (22.5%)"),
            "python": environment.get("python", "3.13.16"),
            "torch": environment.get("torch", "2.14.1+cu130"),
            "ultralytics": environment.get("ultralytics", "8.4.230"),
            "unifiedEvaluator": "TorchMetrics MeanAveragePrecision (COCO IoU 0.50:0.95)",
        },
        "dataset": dataset_info,
        "models": models_data,
    }


def _merge_dataset_and_env(parsed_runs: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    merged_dataset: dict[str, Any] = {
        "numClasses": len(DEFAULT_CLASS_NAMES),
        "classNames": list(DEFAULT_CLASS_NAMES),
        "trainImages": 8208,
        "valImages": 1026,
        "valInstances": 2044,
        "valClassDistribution": [],
    }
    merged_env: dict[str, Any] = {
        "gpu": "Tesla T4, 14913MiB",
        "vramCap": "~3355/14913 MiB (22.5%)",
        "python": "3.13.16",
        "torch": "2.14.1+cu130",
        "ultralytics": "8.4.230",
        "unifiedEvaluator": "TorchMetrics MeanAveragePrecision (COCO IoU 0.50:0.95)",
    }
    for pr in parsed_runs:
        ds = pr.get("dataset") or {}
        if ds.get("classNames"):
            merged_dataset["classNames"] = ds["classNames"]
            merged_dataset["numClasses"] = len(ds["classNames"])
        for k in ("trainImages", "valImages", "valInstances"):
            if ds.get(k):
                merged_dataset[k] = ds[k]
        if ds.get("valClassDistribution"):
            merged_dataset["valClassDistribution"] = ds["valClassDistribution"]
        env = pr.get("environment") or {}
        for k in ("gpu", "vramCap", "python", "torch", "ultralytics"):
            if env.get(k):
                merged_env[k] = env[k]
    return merged_dataset, merged_env


def parse_run(runs_dir: Path, run_name: str) -> dict[str, Any]:
    real_runs = list_real_runs(runs_dir)
    if run_name == "all":
        if not real_runs:
            raise FileNotFoundError(f"No run directories found in: {runs_dir}")
        parsed_list = [_parse_single_run(runs_dir, r) for r in real_runs]
        models_by_id: dict[str, dict[str, Any]] = {}
        for pr in parsed_list:
            for m in pr["models"]:
                # Later runs override earlier runs if a model_id exists in both
                models_by_id[m["id"]] = m
        ordered_ids = [m for m in MODEL_ORDER if m in models_by_id] + [
            m for m in sorted(models_by_id) if m not in MODEL_ORDER
        ]
        merged_dataset, merged_env = _merge_dataset_and_env(parsed_list)
        return {
            "runName": "all",
            "sourceRuns": real_runs,
            "runsDir": str(runs_dir),
            "availableRuns": list_runs(runs_dir),
            "environment": merged_env,
            "dataset": merged_dataset,
            "models": [models_by_id[mid] for mid in ordered_ids],
        }

    single = _parse_single_run(runs_dir, run_name)
    sibling_cache: dict[str, dict[str, Any]] = {}

    def _get_sibling(r_name: str) -> dict[str, Any]:
        if r_name not in sibling_cache:
            sibling_cache[r_name] = _parse_single_run(runs_dir, r_name)
        return sibling_cache[r_name]

    # Include YOLO11n (yolo11 from run_01) inside run_02 so all 3 YOLO11 scales (m, s, n) compare side-by-side
    existing_ids = {m["id"] for m in single["models"]}
    if run_name == "run_02" and "yolo11" not in existing_ids and "run_01" in real_runs:
        r01 = _get_sibling("run_01")
        yolo11_model = next((m for m in r01["models"] if m["id"] == "yolo11"), None)
        if yolo11_model is not None:
            models_by_id = {m["id"]: m for m in single["models"]}
            models_by_id["yolo11"] = yolo11_model
            ordered_ids = [m for m in MODEL_ORDER if m in models_by_id] + [
                m for m in sorted(models_by_id) if m not in MODEL_ORDER
            ]
            single["models"] = [models_by_id[mid] for mid in ordered_ids]
            single["sourceRuns"] = ["run_02", "run_01"]

    # Backfill dataset summary stats from sibling runs on the shared DsPCBSD+ split if needed
    if not single["dataset"].get("valClassDistribution") or not single["dataset"].get("trainImages"):
        sibling_parsed = [single] + [_get_sibling(r) for r in real_runs if r != run_name]
        merged_dataset, _ = _merge_dataset_and_env(sibling_parsed)
        single["dataset"] = merged_dataset
    return single


def make_handler(runs_dir: Path, web_dir: Path):
    class BenchmarkRequestHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web_dir), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:
            sys.stderr.write(f"[PCB-Eval] {self.address_string()} - {format % args}\n")

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/runs":
                self._send_json({"runs": list_runs(runs_dir), "runsDir": str(runs_dir)})
                return

            if path == "/api/data":
                qs = parse_qs(parsed.query)
                available = list_runs(runs_dir)
                default_run = available[0] if available else "run_01"
                run_name = (qs.get("run", [default_run])[0] or default_run).strip()
                if "/" in run_name or "\\" in run_name or ".." in run_name:
                    self._send_json({"error": "Invalid run name"}, status=HTTPStatus.BAD_REQUEST)
                    return
                try:
                    data = parse_run(runs_dir, run_name)
                    self._send_json(data)
                except FileNotFoundError as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return

            if path.startswith("/runs/"):
                rel_path = unquote(path[len("/runs/") :]).lstrip("/")
                target = (runs_dir / rel_path).resolve()
                runs_root = runs_dir.resolve()
                allowed_ext = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
                if (
                    runs_root not in target.parents
                    or not target.is_file()
                    or target.suffix.lower() not in allowed_ext
                ):
                    self.send_error(HTTPStatus.NOT_FOUND, "Artifact not found")
                    return
                ctype, _ = mimetypes.guess_type(str(target))
                data = target.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype or "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=3600")
                self.end_headers()
                self.wfile.write(data)
                return

            return super().do_GET()

    return BenchmarkRequestHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="PCB_runs 6-Model Comparison Web Dashboard")
    parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR, help="Path to PCB_runs directory")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8088, help="Bind port (default: 8088)")
    parser.add_argument("--export-json", type=Path, default=None, help="Export parsed run JSON and exit")
    parser.add_argument("--export-run", type=str, default=None, help="Run name to export (default: first in list_runs, i.e. 'all')")
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args()

    runs_dir = args.runs_dir.resolve()
    if not runs_dir.is_dir():
        print(f"ERROR: PCB_runs directory not found: {runs_dir}", file=sys.stderr)
        sys.exit(1)

    if args.export_json is not None:
        runs = list_runs(runs_dir)
        if not runs:
            print("ERROR: No run directories found.", file=sys.stderr)
            sys.exit(1)
        target_run = args.export_run or runs[0]
        payload = parse_run(runs_dir, target_run)
        args.export_json.parent.mkdir(parents=True, exist_ok=True)
        args.export_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Exported {target_run} -> {args.export_json} ({len(payload['models'])} models)")
        return

    handler_cls = make_handler(runs_dir, WEB_DIR)
    server = ThreadingHTTPServer((args.host, args.port), handler_cls)
    url = f"http://{args.host}:{args.port}"
    print(f"PCB Multi-Model Evaluation Dashboard running at {url}")
    print(f"Reading runs live from: {runs_dir}")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    main()

"""Dataset-specific CAD-to-real assembly inspection prototype.

This prototype localizes selected fasteners from the supplied pixel-label mask,
then uses simple local image texture/edge features to assess whether those
fasteners appear in the corresponding real-image locations.

It is not a trained general-purpose detector. See README.md for scope/limits.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = PROJECT_ROOT / "datasets"
OUTPUT_ROOT = PROJECT_ROOT / "outputs"

# These are the visible fastener instances that can be evaluated in the
# supplied camera views. StencilValue/name/centroid are read from the JSON/mask.
DATASET_CONFIG = {
    "Dataset1": {
        "image_name": "real_reference.webp",
        "mask_key": "Mask_00_00.bmp",
        "visible_values": [22, 23, 24, 25, 26],
        "roi_radius": 45,
        "missing_std_threshold": 8.0,
        "review_std_threshold": 18.0,
        "description": "Front face: five large fastener positions",
        "images": {
            "reference": "real_reference.webp",
            "test1": "test_images/test_1_missing.webp",
            "test2": "test_images/test_2_altered.webp",
            "test3": "test_images/test_3_modified.webp",
        },
    },
    "TestCase2": {
        "image_name": "real_reference.webp",
        "mask_key": "0000_00.bmp",
        "visible_values": [28, 29, 30, 31],
        "roi_radius": 45,
        "missing_std_threshold": 18.0,
        "review_std_threshold": 23.0,
        "description": "Rear plate: four M8 bolt positions",
        "images": {"reference": "real_reference.webp"},
    },
}


COLORS = {
    "PRESENT": (35, 170, 75),          # BGR green
    "PRESENT_REVIEW": (0, 180, 235),  # BGR amber
    "NOT_DETECTED": (35, 45, 225),    # BGR red
    "NOT_ASSESSED": (145, 145, 145),  # BGR gray
}


def load_rgb(path: Path) -> np.ndarray:
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")
    return np.array(Image.open(path).convert("RGB"))


def load_mask(path: Path) -> np.ndarray:
    if not path.exists():
        raise FileNotFoundError(f"Mask not found: {path}")
    arr = np.array(Image.open(path).convert("RGB"))
    # In the supplied BMP masks, the stencil labels are stored in R; G and B
    # are zero. Do not convert to grayscale because that changes label values.
    return arr[:, :, 0].astype(np.uint8)


def load_part_map(path: Path) -> tuple[str, list[dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        raise ValueError(f"Unexpected part-map JSON structure: {path}")
    mask_key = next(iter(data.keys()))
    parts = data[mask_key]
    if not isinstance(parts, list):
        raise ValueError("Expected a list of parts in the JSON file")
    return mask_key, parts


def mask_centroid(mask: np.ndarray, value: int) -> tuple[float, float] | None:
    ys, xs = np.where(mask == value)
    if len(xs) == 0:
        return None
    return float(xs.mean() / mask.shape[1]), float(ys.mean() / mask.shape[0])


def bbox_for_value(mask: np.ndarray, value: int) -> tuple[int, int, int, int] | None:
    ys, xs = np.where(mask == value)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def local_features(image_rgb: np.ndarray, cx: int, cy: int, radius: int) -> dict[str, float]:
    h, w = image_rgb.shape[:2]
    x1, x2 = max(0, cx-radius), min(w, cx+radius+1)
    y1, y2 = max(0, cy-radius), min(h, cy+radius+1)
    patch = image_rgb[y1:y2, x1:x2]
    if patch.size == 0:
        return {"gray_mean": 0.0, "gray_std": 0.0, "edge_fraction": 0.0}
    gray = cv2.cvtColor(patch, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 40, 100)
    return {
        "gray_mean": float(np.mean(gray)),
        "gray_std": float(np.std(gray)),
        "edge_fraction": float(np.count_nonzero(edges) / edges.size),
    }


def draw_text(img: np.ndarray, text: str, xy: tuple[int, int], color: tuple[int, int, int], scale: float = 0.55) -> None:
    x, y = xy
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), baseline = cv2.getTextSize(text, font, scale, 2)
    x = max(4, min(x, img.shape[1] - tw - 8))
    y = max(th + 6, min(y, img.shape[0] - baseline - 4))
    cv2.rectangle(img, (x-3, y-th-5), (x+tw+4, y+baseline+2), (20, 20, 20), -1)
    cv2.putText(img, text, (x, y), font, scale, color, 2, cv2.LINE_AA)


def create_cad_map(cad_rgb: np.ndarray, mask: np.ndarray, parts: list[dict[str, Any]], visible_values: list[int], out_path: Path) -> None:
    h, w = cad_rgb.shape[:2]
    resized = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
    base = cv2.cvtColor(cad_rgb, cv2.COLOR_RGB2BGR)
    overlay = base.copy()

    palette = [
        (45, 140, 245), (50, 190, 120), (220, 120, 55), (180, 80, 210),
        (40, 210, 220), (210, 190, 50), (150, 120, 235), (75, 175, 245),
    ]
    for idx, part in enumerate(parts):
        value = int(part["StencilValue"])
        selected = resized == value
        if not np.any(selected):
            continue
        color = palette[idx % len(palette)]
        overlay[selected] = color
    blended = cv2.addWeighted(base, 0.66, overlay, 0.34, 0)

    # Prominent labels only for the instances evaluated in this prototype.
    part_by_value = {int(p["StencilValue"]): p for p in parts}
    for value in visible_values:
        center = mask_centroid(mask, value)
        if center is None:
            continue
        x, y = int(center[0] * w), int(center[1] * h)
        name = str(part_by_value.get(value, {}).get("Name", f"Part {value}"))
        cv2.circle(blended, (x, y), 25, (255, 255, 255), 2, cv2.LINE_AA)
        draw_text(blended, f"{value}: {name[:25]}", (x+25, y-20), (255, 255, 255), 0.45)

    cv2.putText(blended, "CAD MASK - labelled components", (28, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255,255,255), 2, cv2.LINE_AA)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), blended)


def inspect_image(dataset_name: str, image_key: str, output_root: Path = OUTPUT_ROOT) -> dict[str, Any]:
    if dataset_name not in DATASET_CONFIG:
        raise ValueError(f"Unknown dataset: {dataset_name}")
    cfg = DATASET_CONFIG[dataset_name]
    dataset_dir = DATA_ROOT / dataset_name
    if image_key not in cfg["images"]:
        raise ValueError(f"Image '{image_key}' is not available for {dataset_name}. Options: {list(cfg['images'])}")

    real_path = dataset_dir / cfg["images"][image_key]
    cad_path = dataset_dir / "cad_reference.webp"
    mask_path = dataset_dir / "component_mask.bmp"
    json_path = dataset_dir / "part_map.json"

    real_rgb = load_rgb(real_path)
    cad_rgb = load_rgb(cad_path)
    mask = load_mask(mask_path)
    mask_key, parts = load_part_map(json_path)

    # Use the CAD mask's normalized centroids. The source files use the same
    # object view/aspect ratio; resizing preserves pixel-label identity.
    out_dir = output_root / dataset_name / image_key
    out_dir.mkdir(parents=True, exist_ok=True)

    create_cad_map(cad_rgb, mask, parts, cfg["visible_values"], out_dir / "01_cad_component_map.png")

    real_bgr = cv2.cvtColor(real_rgb, cv2.COLOR_RGB2BGR)
    part_by_value = {int(p["StencilValue"]): p for p in parts}
    inspected: dict[int, dict[str, Any]] = {}
    component_rows: list[dict[str, Any]] = []

    for value in cfg["visible_values"]:
        part = part_by_value.get(value)
        if part is None:
            continue
        center = mask_centroid(mask, value)
        area = int(np.count_nonzero(mask == value))
        if center is None:
            inspected[value] = {"status": "NOT_ASSESSED", "reason": "Stencil value has no pixels in the supplied mask"}
            continue
        cx, cy = int(round(center[0] * real_rgb.shape[1])), int(round(center[1] * real_rgb.shape[0]))
        radius = int(cfg["roi_radius"])
        features = local_features(real_rgb, cx, cy, radius)
        texture = features["gray_std"]
        if texture < cfg["missing_std_threshold"]:
            status = "NOT_DETECTED"
            reason = "Low local texture/edge response at expected fastener position"
        elif texture < cfg["review_std_threshold"]:
            status = "PRESENT_REVIEW"
            reason = "Some local structure is present; visual review recommended"
        else:
            status = "PRESENT"
            reason = "Local texture/edge response is consistent with a visible fastener"
        inspected[value] = {
            "status": status,
            "reason": reason,
            "center_x": cx,
            "center_y": cy,
            "mask_area_pixels": area,
            **features,
        }
        component_rows.append({
            "stencil_value": value,
            "component_name": part["Name"],
            "status": status,
            "center_x": cx,
            "center_y": cy,
            "gray_std": round(texture, 3),
            "edge_fraction": round(features["edge_fraction"], 4),
            "gray_mean": round(features["gray_mean"], 3),
            "reason": reason,
        })

    # Annotate the real image. Green=detected, red=not detected, amber=review.
    annotated = real_bgr.copy()
    for row in component_rows:
        value = int(row["stencil_value"])
        status = row["status"]
        color = COLORS[status]
        cx, cy = int(row["center_x"]), int(row["center_y"])
        cv2.circle(annotated, (cx, cy), int(cfg["roi_radius"]), color, 4, cv2.LINE_AA)
        cv2.circle(annotated, (cx, cy), 5, color, -1, cv2.LINE_AA)
        label = f"{value} {row['component_name'][:18]}: {status.replace('_', ' ')}"
        draw_text(annotated, label, (cx+cfg["roi_radius"]+6, cy-8), color, 0.44)
    cv2.putText(annotated, "REAL IMAGE - automatic fastener screening", (25, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255,255,255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_dir / "02_real_inspection.png"), annotated)

    # Side-by-side deliverable image.
    cad_bgr = cv2.cvtColor(cad_rgb, cv2.COLOR_RGB2BGR)
    max_w = 1100
    scale = min(max_w / cad_bgr.shape[1], 1.0)
    out_h = int(cad_bgr.shape[0] * scale)
    left = cv2.resize(cad_bgr, (max_w, out_h), interpolation=cv2.INTER_AREA)
    right = cv2.resize(annotated, (max_w, out_h), interpolation=cv2.INTER_AREA)
    header_h = 65
    canvas = np.full((out_h + header_h, max_w*2 + 30, 3), 248, dtype=np.uint8)
    canvas[header_h:, :max_w] = left
    canvas[header_h:, max_w+30:] = right
    cv2.putText(canvas, "CAD REFERENCE + MASK", (20, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (35,35,35), 2, cv2.LINE_AA)
    cv2.putText(canvas, "REAL IMAGE INSPECTION", (max_w+50, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (35,35,35), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_dir / "03_side_by_side.png"), canvas)

    missing = sum(1 for r in component_rows if r["status"] == "NOT_DETECTED")
    review = sum(1 for r in component_rows if r["status"] == "PRESENT_REVIEW")
    present = sum(1 for r in component_rows if r["status"] == "PRESENT")
    total_in_json = len(parts)
    not_assessed = total_in_json - len(component_rows)
    summary = {
        "dataset": dataset_name,
        "image": image_key,
        "description": cfg["description"],
        "json_mask_key": mask_key,
        "total_parts_in_json": total_in_json,
        "automatically_screened_instances": len(component_rows),
        "present": present,
        "not_detected": missing,
        "present_review": review,
        "not_assessed": not_assessed,
        "method": "Mask-centroid local grayscale texture standard deviation + Canny edge fraction; dataset/view-specific thresholds",
        "warning": "Prototype only. It screens selected visible fastener positions and does not certify all 32 parts. Confirm results visually; hidden/occluded parts are not assessed.",
        "components": component_rows,
    }
    (out_dir / "04_inspection_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with (out_dir / "05_inspection_report.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(component_rows[0].keys()) if component_rows else ["stencil_value", "component_name", "status"])
        writer.writeheader()
        writer.writerows(component_rows)

    # Compact dashboard screenshot. Draw status labels AFTER thumbnail resizing
    # so they remain legible in a screenshot or one-page PDF submission.
    dashboard = np.full((920, 1600, 3), 248, dtype=np.uint8)
    cv2.putText(dashboard, "CAD ASSEMBLY INSPECTION - PROTOTYPE", (55, 65), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (25,25,25), 2, cv2.LINE_AA)
    cv2.putText(dashboard, f"{dataset_name} / {image_key} | {cfg['description']}", (55, 108), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (70,70,70), 2, cv2.LINE_AA)
    thumb_w, thumb_h = 720, 540
    cad_map_bgr = cv2.imread(str(out_dir / "01_cad_component_map.png"))
    cad_thumb = cv2.resize(cad_map_bgr, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
    real_thumb = cv2.resize(real_bgr, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
    sx, sy = thumb_w / real_rgb.shape[1], thumb_h / real_rgb.shape[0]
    for row in component_rows:
        value = int(row["stencil_value"])
        status = row["status"]
        color = COLORS[status]
        px, py = int(row["center_x"] * sx), int(row["center_y"] * sy)
        cv2.circle(real_thumb, (px, py), 17, color, 3, cv2.LINE_AA)
        cv2.circle(real_thumb, (px, py), 3, color, -1, cv2.LINE_AA)
        # CAD marker is the expected position; label number matches the JSON stencil.
        center = mask_centroid(mask, value)
        if center is not None:
            qx, qy = int(center[0] * thumb_w), int(center[1] * thumb_h)
            cv2.circle(cad_thumb, (qx, qy), 17, (255,255,255), 2, cv2.LINE_AA)
            cv2.putText(cad_thumb, str(value), (qx+15, qy-12), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255,255,255), 2, cv2.LINE_AA)
        short_status = {"PRESENT": "PRESENT", "NOT_DETECTED": "MISSING", "PRESENT_REVIEW": "REVIEW"}.get(status, status)
        tag = f"{value} {short_status}"
        draw_text(real_thumb, tag, (min(px+20, thumb_w-110), py-22), color, 0.38)
    dashboard[150:150+thumb_h, 55:55+thumb_w] = cad_thumb
    dashboard[150:150+thumb_h, 825:825+thumb_w] = real_thumb
    cv2.putText(dashboard, "CAD: numbered expected instances", (55, 715), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (50,50,50), 1, cv2.LINE_AA)
    cv2.putText(dashboard, "REAL: green=present, red=not detected, amber=review", (825, 715), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (50,50,50), 1, cv2.LINE_AA)
    cv2.putText(dashboard, f"SCREENED: {len(component_rows)} / {total_in_json} JSON parts", (55, 755), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (40,40,40), 2, cv2.LINE_AA)
    cv2.putText(dashboard, f"PRESENT: {present}", (55, 805), cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLORS["PRESENT"], 2, cv2.LINE_AA)
    cv2.putText(dashboard, f"NOT DETECTED: {missing}", (350, 805), cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLORS["NOT_DETECTED"], 2, cv2.LINE_AA)
    cv2.putText(dashboard, f"REVIEW: {review}", (720, 805), cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLORS["PRESENT_REVIEW"], 2, cv2.LINE_AA)
    cv2.putText(dashboard, f"NOT ASSESSED: {not_assessed}", (1010, 805), cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLORS["NOT_ASSESSED"], 2, cv2.LINE_AA)
    cv2.putText(dashboard, "Prototype only: selected visible fasteners are screened; all remaining parts need further detection / views.", (55, 875), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (80,80,80), 1, cv2.LINE_AA)
    cv2.imwrite(str(out_dir / "06_dashboard_screenshot.png"), dashboard)
    return summary


def run_all(output_root: Path = OUTPUT_ROOT) -> list[dict[str, Any]]:
    results = []
    for dataset_name, cfg in DATASET_CONFIG.items():
        for image_key in cfg["images"]:
            results.append(inspect_image(dataset_name, image_key, output_root))
    return results

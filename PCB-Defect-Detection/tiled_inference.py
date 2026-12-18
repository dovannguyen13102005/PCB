"""Sequential tiled detection. Boxes use [x1, y1, x2, y2, confidence, class_id]."""

from collections import defaultdict


def axis_starts(length, tile_size, overlap):
    if length <= 0 or tile_size <= 0 or not 0 <= overlap <= 0.4:
        raise ValueError("Invalid image size, tile size or overlap")
    if length <= tile_size:
        return [0]
    stride = max(1, int(tile_size * (1 - overlap)))
    starts = list(range(0, length - tile_size + 1, stride))
    if starts[-1] != length - tile_size:
        starts.append(length - tile_size)
    return starts


def tile_regions(width, height, tile_size=640, overlap=0.2):
    xs = axis_starts(width, tile_size, overlap)
    ys = axis_starts(height, tile_size, overlap)
    if len(xs) * len(ys) > 2048:
        raise ValueError("Ảnh cần hơn 2048 tile. Hãy tăng kích thước tile hoặc giảm kích thước ảnh.")
    return [(x, y, min(x + tile_size, width), min(y + tile_size, height))
            for y in ys for x in xs]


def offset_box(box, region, width, height):
    """Clip to the crop before translating, then clip to the original image."""
    left, top, right, bottom = region
    x1, y1, x2, y2, score, class_id = box
    x1, x2 = [min(width, left + max(0, min(x, right - left))) for x in (x1, x2)]
    y1, y2 = [min(height, top + max(0, min(y, bottom - top))) for y in (y1, y2)]
    if x2 <= x1 or y2 <= y1:
        return None
    return [x1, y1, x2, y2, score, class_id]


def box_iou(a, b):
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1]))
    union = ((a[2] - a[0]) * (a[3] - a[1])
             + (b[2] - b[0]) * (b[3] - b[1]) - intersection)
    return intersection / union if union > 0 else 0


def class_aware_nms(boxes, iou_threshold=0.5):
    groups = defaultdict(list)
    for box in boxes:
        groups[int(box[5])].append(box)
    kept = []
    for group in groups.values():
        candidates = sorted(group, key=lambda box: box[4], reverse=True)
        while candidates:
            best = candidates.pop(0)
            kept.append(best)
            candidates = [box for box in candidates if box_iou(best, box) <= iou_threshold]
    return sorted(kept, key=lambda box: box[4], reverse=True)


def predict_tiled(model, image, confidence, tile_size=640, overlap=0.2, progress=None):
    regions = tile_regions(*image.size, tile_size, overlap)
    boxes = []
    for index, region in enumerate(regions, 1):
        # PIL crops stay RGB; retain only detections, never a list of image tiles.
        with image.crop(region) as tile:
            result = model.predict(tile, conf=confidence, device="cpu", verbose=False)[0]
            if result.boxes is not None:
                for box in result.boxes.data.cpu().tolist():
                    translated = offset_box(box, region, *image.size)
                    if translated is not None:
                        boxes.append(translated)
        del result
        if progress:
            progress(index, len(regions))
    return class_aware_nms(boxes), len(regions)

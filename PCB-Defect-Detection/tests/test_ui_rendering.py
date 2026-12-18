import csv
import json
import unittest
from io import StringIO

from PIL import Image

from ui.rendering import (
    build_csv_bytes,
    build_json_report_bytes,
    encode_png_bytes,
    encode_preview_data_uri,
    render_annotated_image,
)
from ui.theme import CLASS_COLOR_MAP, compact_html, get_class_color, hex_to_rgb


class UiRenderingTests(unittest.TestCase):
    def test_compact_html_prevents_indented_markdown_code_blocks(self):
        raw = """
            <div class="dist-card">
                <div class="dist-row">A</div>

                <div class="dist-row">B</div>
            </div>
        """
        cleaned = compact_html(raw)
        self.assertTrue(all(not line.startswith(" ") for line in cleaned.splitlines()))
        self.assertNotIn("\n\n", cleaned)

    def test_class_colors_are_unique_and_valid_hex(self):
        colors = list(CLASS_COLOR_MAP.values())
        self.assertEqual(len(colors), len(set(colors)))
        for label in CLASS_COLOR_MAP:
            hex_color = get_class_color(label)
            rgb = hex_to_rgb(hex_color)
            self.assertEqual(len(rgb), 3)
            self.assertTrue(all(0 <= ch <= 255 for ch in rgb))
        # Unknown classes fall back cleanly without raising
        self.assertTrue(get_class_color("NEW_CLASS", class_id=12).startswith("#"))

    def test_render_annotated_image_preserves_size_and_handles_edge_boxes(self):
        img = Image.new("RGB", (640, 480), color=(14, 72, 48))
        rows = [
            {"class": "SH", "confidence": 0.9123, "x1": 0, "y1": 0, "x2": 50, "y2": 40},
            {"class": "SC", "confidence": 0.77, "x1": 595, "y1": 445, "x2": 640, "y2": 480},
            {"class": "OP", "confidence": 0.55, "x1": 100, "y1": 100, "x2": 90, "y2": 80},
        ]
        annotated = render_annotated_image(img, rows)
        self.assertEqual(annotated.size, img.size)
        self.assertEqual(annotated.mode, "RGB")
        self.assertNotEqual(annotated.tobytes(), img.tobytes())

        empty_out = render_annotated_image(img, [])
        self.assertEqual(empty_out.size, img.size)
        self.assertEqual(empty_out.tobytes(), img.tobytes())

    def test_preview_uri_and_png_encoding(self):
        large = Image.new("RGB", (3000, 1500), color=(12, 60, 40))
        uri = encode_preview_data_uri(large, max_edge=1024)
        self.assertTrue(uri.startswith("data:image/jpeg;base64,"))
        png = encode_png_bytes(Image.new("RGB", (64, 64), color=(10, 20, 30)))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_csv_and_json_report_exports(self):
        rows = [
            {"class": "SH", "confidence": 0.885, "x1": 10.5, "y1": 20.0, "x2": 55.25, "y2": 60.75},
            {"class": "OP", "confidence": 0.64, "x1": 100.0, "y1": 120.0, "x2": 150.0, "y2": 180.0},
        ]
        csv_raw = build_csv_bytes(rows)
        self.assertTrue(csv_raw.startswith(b"\xef\xbb\xbf"))
        parsed = list(csv.DictReader(StringIO(csv_raw.decode("utf-8-sig"))))
        self.assertEqual(len(parsed), 2)
        self.assertEqual(list(parsed[0].keys()), ["class", "confidence", "x1", "y1", "x2", "y2"])
        self.assertEqual(parsed[0]["class"], "SH")

        report_raw = build_json_report_bytes(
            filename="board_01.png",
            width=1280,
            height=960,
            confidence=0.25,
            tiled=True,
            tile_size=640,
            overlap=0.2,
            tile_count=6,
            elapsed=0.84,
            rows=rows,
        )
        report = json.loads(report_raw.decode("utf-8"))
        self.assertEqual(report["summary"]["total_defects"], 2)
        self.assertEqual(report["summary"]["class_counts"], {"OP": 1, "SH": 1})
        self.assertEqual(report["inference"]["mode"], "tiled")
        self.assertEqual(report["inference"]["tile_count"], 6)


if __name__ == "__main__":
    unittest.main()

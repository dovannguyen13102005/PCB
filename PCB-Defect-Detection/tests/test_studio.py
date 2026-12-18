import unittest
from xml.etree import ElementTree

from ui.studio import DEFAULTS, valid_settings
from ui.diagrams import defect_diagram
from ui.theme import CLASS_DESCRIPTIONS


class StudioTests(unittest.TestCase):
    def test_settings_preserve_valid_limits(self):
        for confidence in (5, 25, 100):
            settings = {"conf": confidence, "tiled": True, "size": 1280, "overlap": 40}
            self.assertEqual(valid_settings(settings), settings)

    def test_settings_reject_unsupported_browser_values(self):
        for settings in (
            None,
            {},
            {"conf": 200, "tiled": "false", "size": 0, "overlap": -10},
            {"conf": 0.05, "size": "320", "overlap": 101},
            {"conf": 21, "tiled": 1, "size": 650, "overlap": 32},
        ):
            self.assertEqual(valid_settings(settings), DEFAULTS)

    def test_defect_library_illustrations(self):
        drawings = {defect_diagram(code) for code in CLASS_DESCRIPTIONS}
        self.assertEqual(len(drawings), 9)
        for drawing in drawings:
            svg = ElementTree.fromstring(drawing)
            self.assertEqual(svg.get("viewBox"), "0 0 100 68")
        self.assertEqual(defect_diagram("OTHER"), "")


if __name__ == "__main__":
    unittest.main()

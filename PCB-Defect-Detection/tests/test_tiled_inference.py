import unittest
from types import SimpleNamespace

from tiled_inference import class_aware_nms, offset_box, predict_tiled, tile_regions


class FakeImage:
    def __init__(self, size, region=None):
        self.size = size
        self.region = region

    def crop(self, region):
        return FakeImage((region[2] - region[0], region[3] - region[1]), region)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class FakeData:
    def __init__(self, boxes):
        self.boxes = boxes

    def cpu(self):
        return self

    def tolist(self):
        return self.boxes


class TiledTests(unittest.TestCase):
    def test_complete_coverage_and_edges(self):
        for width, height in [(1501, 997), (640, 640), (35, 75), (650, 100)]:
            for overlap in [0, 0.2, 0.4]:
                regions = tile_regions(width, height, overlap=overlap)
                self.assertEqual(max(r[2] for r in regions), width)
                self.assertEqual(max(r[3] for r in regions), height)
                for axis, length in [(0, width), (1, height)]:
                    covered = set()
                    for region in regions:
                        covered.update(range(region[axis], region[axis + 2]))
                    self.assertEqual(covered, set(range(length)))
        self.assertEqual(tile_regions(35, 75), [(0, 0, 35, 75)])

    def test_offset_and_clipping_at_bottom_right(self):
        self.assertEqual(offset_box([-5, 10, 700, 700, .8, 2],
                                    (861, 357, 1501, 997), 1501, 997),
                         [861, 367, 1501, 997, .8, 2])
        self.assertIsNone(offset_box([20, 20, 10, 10, .9, 0], (0, 0, 640, 640), 640, 640))

    def test_nms_preserves_classes_and_distinct_defects(self):
        boxes = [[10, 10, 50, 50, .95, 0], [11, 11, 51, 51, .8, 0],
                 [10, 10, 50, 50, .7, 1], [100, 100, 140, 140, .6, 0]]
        self.assertEqual(class_aware_nms(boxes), [boxes[0], boxes[2], boxes[3]])
        self.assertEqual(class_aware_nms([]), [])
        many = [[i * 20, 0, i * 20 + 10, 10, .8, 0] for i in range(500)]
        self.assertEqual(len(class_aware_nms(many)), 500)

    def test_sequential_inference_merges_overlap_and_passes_confidence(self):
        calls, updates = [], []

        def predict(tile, **kwargs):
            calls.append(kwargs)
            x, y, _, _ = tile.region
            # The same physical defect seen in both overlapping tiles.
            data = FakeData([[550 - x, 20 - y, 600 - x, 60 - y, .9, 3]])
            return [SimpleNamespace(boxes=SimpleNamespace(data=data))]

        boxes, count = predict_tiled(SimpleNamespace(predict=predict), FakeImage((1000, 640)),
                                     .35, progress=lambda *args: updates.append(args))
        self.assertEqual(count, 2)
        self.assertEqual(boxes, [[550, 20, 600, 60, .9, 3]])
        self.assertEqual(updates, [(1, 2), (2, 2)])
        self.assertTrue(all(call == dict(conf=.35, device="cpu", verbose=False) for call in calls))

    def test_single_tile_and_no_detections(self):
        model = SimpleNamespace(predict=lambda *args, **kwargs: [SimpleNamespace(boxes=None)])
        self.assertEqual(predict_tiled(model, FakeImage((100, 50)), .25), ([], 1))

    def test_invalid_settings_and_excessive_tiles(self):
        for args in [(0, 50, 640, .2), (100, 100, 0, .2), (100, 100, 640, .5),
                     (100000, 100000, 320, .4)]:
            with self.assertRaises(ValueError):
                tile_regions(*args)


if __name__ == "__main__":
    unittest.main()

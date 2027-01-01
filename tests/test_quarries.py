import tempfile
import unittest
from pathlib import Path

import numpy as np

from kartograd import config, formats, quarries
from kartograd.config import CELL, GRID, HALF, MapConfig

RAW = {
    "center": {"lat": 50.0, "lon": 18.0}, "horizontal_scale": 4, "height_scale": 500, "sea_floor": -12,
    "quarries": {"Test": {"lat": 50.0, "lon": 18.0, "radius_m": 1200}},
}


class QuarryTests(unittest.TestCase):
    def test_rock_lies_at_the_quarry_and_nowhere_else(self):
        rock = quarries.rock(MapConfig(RAW))
        middle = int(round(HALF / CELL))
        self.assertEqual(rock[middle, middle], 1)
        row, column = np.nonzero(rock)
        self.assertLess(np.hypot(row - middle, column - middle).max() * CELL, 300 * 1.25 + quarries.EDGE)
        self.assertFalse(quarries.rock(MapConfig(RAW | {"quarries": {}})).any())

    def test_adding_keeps_other_colours_water_and_trees_outside(self):
        with tempfile.TemporaryDirectory() as folder:
            files = Path(folder)
            height = np.full((GRID, GRID), 0.1)
            height[: GRID // 2] = 0                                     # water in the south
            mask = np.zeros((GRID, GRID, 4), "u1")
            mask[..., 1] = 7
            mask[0, 0, 2] = 200
            (files / "heightmap.dds").write_bytes(formats.write_heightmap(height))
            (files / "mask.dds").write_bytes(formats.write_mask(np.zeros((GRID, GRID)))[:128] + mask.tobytes())
            (files / "trees.bin").write_bytes(formats.write_trees({"pine1": np.array([[0, 38, 50.0], [3000, 38, 3000]])}))
            self.assertEqual(quarries.add(MapConfig(RAW), files), 1)
            result = formats.read_dds((files / "mask.dds").read_bytes(), "u1")
            self.assertTrue((result[..., 1] == 7).all())
            self.assertEqual(result[0, 0, 2], 200)
            self.assertEqual(result[GRID // 2 + 5, GRID // 2, 2], 255)
            self.assertFalse(result[1 : GRID // 2, :, 2].any())
            self.assertEqual(formats.read_trees((files / "trees.bin").read_bytes())["pine1"]["p"].tolist(), [[3000, 38, 3000]])
            self.assertEqual(quarries.add(MapConfig(RAW), files), 0)    # nothing changes the second time
            self.assertTrue((formats.read_dds((files / "mask.dds").read_bytes(), "u1") == result).all())

    def test_bad_quarry_is_reported(self):
        raw = config.load("opole").raw
        for quarry in ({"lat": 50}, {"lat": 50, "lon": 18, "radius_m": 9000}):
            self.assertEqual(len(config.validate(raw | {"quarries": {"Test": quarry}})), 1)


if __name__ == "__main__":
    unittest.main()

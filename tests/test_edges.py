import unittest

import numpy as np

from kartograd import config, edges
from kartograd.config import CELL, GRID


class EdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.height = np.full((GRID, GRID), 5, "f4")
        cls.height[:, 1000:1004] = -3           # a river that leaves through the north edge
        cls.rise, cls.wooded = edges.build(config.MapConfig({"edge_hills": {"north": 90}}), cls.height)

    def test_hills_stay_at_the_chosen_edge(self):
        first = GRID - 1 - int(edges.FOOT / CELL)
        self.assertEqual(self.rise[:first].max(), 0)
        self.assertFalse(self.wooded[:first].any())
        skyline = self.rise[first:].max(0)
        self.assertGreater(np.median(skyline), 75)
        self.assertLess(skyline.max(), 90 * 1.72)
        self.assertGreater(skyline[skyline > 0].std(), 12)      # summits and passes, not a rampart

    def test_rivers_keep_their_water_and_banks(self):
        reach = int(edges.BANK / CELL)
        self.assertEqual(self.rise[:, 1000 - reach : 1004 + reach].max(), 0)

    def test_no_hills_unless_asked(self):
        rise, wooded = edges.build(config.MapConfig({}), self.height)
        self.assertFalse(rise.any() or wooded.any())

    def test_real_mountains_get_no_extra_hills(self):
        high = np.full((GRID, GRID), 200, "f4")
        rise, _ = edges.build(config.MapConfig({"edge_hills": {"north": 90}}), high)
        self.assertEqual(rise.max(), 0)

    def test_water_distance(self):
        water = np.zeros((60, 60), bool)
        water[30, 30] = True
        distance = edges.water_distance(water, 20)
        self.assertEqual(distance[30, 30], 0)
        self.assertAlmostEqual(distance[33, 34], 5 * CELL, places=3)
        self.assertGreater(distance[0, 0], 20 * CELL)


if __name__ == "__main__":
    unittest.main()

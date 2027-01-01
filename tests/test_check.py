import struct
import unittest

import numpy as np

from kartograd import check, formats
from kartograd.config import GRID


class QuadtreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stored = np.full((GRID, GRID), 0.1, "<f4")
        stored[700:760, 900:960] = 0.3
        cls.expected = formats.write_quadtree(stored, 500, -12)

    def with_range(self, low, high):
        tree = bytearray(self.expected)
        struct.pack_into("<f", tree, formats.QUADTREE_HEADER + 21 + 4, low)
        struct.pack_into("<f", tree, formats.QUADTREE_HEADER + 21 + 16, high)
        return bytes(tree)

    def test_accepts_the_tight_range_written_by_the_editor(self):
        self.assertTrue(check.quadtree_covers(self.expected, self.expected))
        self.assertTrue(check.quadtree_covers(self.with_range(38, 138), self.expected))

    def test_rejects_a_node_that_cuts_off_terrain(self):
        self.assertFalse(check.quadtree_covers(self.with_range(38, 130), self.expected))
        self.assertFalse(check.quadtree_covers(self.with_range(45, 138), self.expected))


if __name__ == "__main__":
    unittest.main()

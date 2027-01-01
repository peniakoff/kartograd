import struct
import unittest

import numpy as np

from kartograd import formats
from kartograd.config import GRID


class FormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, columns = np.mgrid[0:GRID, 0:GRID] / GRID
        cls.height = (0.2 + 0.5 * rows * columns).astype("<f4")     # different along both axes

    def test_dds_round_trip(self):
        for data, dtype in ((formats.write_heightmap(self.height), "<f4"), (formats.write_mask(self.height), "u1")):
            self.assertEqual(data[:4], b"DDS ")
            self.assertEqual(len(data), 128 + GRID * GRID * 4)
            self.assertEqual(formats.read_dds(data, dtype).shape[:2], (GRID, GRID))
        np.testing.assert_array_equal(formats.read_dds(formats.write_heightmap(self.height), "<f4"), self.height)

    def test_mask_uses_only_the_rock_channel(self):
        mask = formats.read_dds(formats.write_mask(np.ones((GRID, GRID))), "u1")
        self.assertEqual(mask.reshape(-1, 4).max(0).tolist(), [0, 0, 255, 0])

    def test_collision_is_transposed(self):
        collision = formats.collision(self.height)
        self.assertEqual(collision[100, 900], int(float(self.height[900, 100]) * 60000))

    def test_quadtree_layout(self):
        data = formats.write_quadtree(self.height, 500.0, -12.0)
        self.assertEqual(len(data), formats.QUADTREE_HEADER + formats.NODE_COUNT * formats.NODE_SIZE)
        samples = formats.collision(self.height)
        for index in range(formats.NODE_COUNT):
            offset = formats.QUADTREE_HEADER + index * formats.NODE_SIZE
            self.assertEqual(struct.unpack_from("<I", data, offset + 6)[0], index)
        root = formats.QUADTREE_HEADER
        self.assertEqual(struct.unpack_from("<HH", data, root + 17), (samples.min(), samples.max()))

    def test_tree_round_trip_and_leaf(self):
        points = np.array([[-9990.0, 1.0, -9990.0], [9990.0, 2.0, 9990.0]])
        groups = formats.read_trees(formats.write_trees({"pine1": points, "strom": points[:0]}))
        self.assertEqual(list(groups), ["pine1", "strom"])
        np.testing.assert_allclose(groups["pine1"]["p"], points)
        leaves = formats.leaf_index()
        self.assertEqual(groups["pine1"]["cell"].tolist(), [leaves[0, 0], leaves[63, 63]])


if __name__ == "__main__":
    unittest.main()

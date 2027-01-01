"""Writers and readers for the game's terrain files. See docs/FORMAT.md."""

from __future__ import annotations

import struct

import numpy as np

from .config import CELL, GRID, HALF, WORLD

LEAF_CELLS = 64                     # the quadtree has 64 x 64 leaves
LEAF_SAMPLES = GRID // LEAF_CELLS   # 32 height samples per leaf
LEAF_SIZE = WORLD / LEAF_CELLS
NODE_COUNT = 5461
NODE_SIZE = 61
QUADTREE_HEADER = 120
TREE_DTYPE = np.dtype([("p", "<f4", 3), ("cell", "<i4"), ("flag", "u1")])


def dds_header(size: int, *, fourcc: int = 0, pitch: int = 0) -> bytes:
    """A 128-byte DDS header: R32F when ``fourcc`` is given, otherwise RGBA8."""
    if fourcc:
        pixel_format = struct.pack("<8I", 32, 4, fourcc, 0, 0, 0, 0, 0)
    else:
        pixel_format = struct.pack("<8I", 32, 0x41, 0, 32, 0xFF, 0xFF00, 0xFF0000, 0xFF000000)
    head = struct.pack("<4s7I44x", b"DDS ", 124, 0x2100F, size, size, pitch, 0, 1)
    return (head + pixel_format + struct.pack("<I", 0x1000)).ljust(128, b"\0")


def write_heightmap(height: np.ndarray) -> bytes:
    """``height`` is 0..1, row 0 in the south, column 0 in the west."""
    return dds_header(GRID, fourcc=0x72, pitch=GRID * 4) + height.astype("<f4").tobytes()


def write_mask(rock: np.ndarray) -> bytes:
    """Terrain texture mask. Only the blue channel (rock) is used."""
    mask = np.zeros((GRID, GRID, 4), "u1")
    mask[..., 2] = (rock * 255).astype("u1")
    return dds_header(GRID, pitch=GRID * 4) + mask.tobytes()


def read_dds(data: bytes, dtype: str) -> np.ndarray:
    height, width = struct.unpack_from("<II", data, 12)
    return np.frombuffer(data, dtype, offset=128).reshape(height, width, -1).squeeze()


def collision(height: np.ndarray) -> np.ndarray:
    """Collision heights: 0..60000, stored transposed."""
    return np.floor(height.T.astype("f8") * 60000).astype("<u2")


def quadtree_nodes() -> list[tuple[int, int, int, int, int, tuple[int, ...]]]:
    """All nodes in file order: index, depth, x, y, size (in leaves), children."""
    nodes: list = []

    def visit(x: int, y: int, size: int, depth: int) -> int:
        index = len(nodes)
        nodes.append(None)
        children = ()
        if size > 1:
            half = size // 2
            children = tuple(
                visit(x + dx, y + dy, half, depth + 1) for dx, dy in ((0, 0), (half, 0), (0, half), (half, half))
            )
        nodes[index] = (index, depth, x, y, size, children)
        return index

    visit(0, 0, LEAF_CELLS, 0)
    return nodes


def leaf_index() -> np.ndarray:
    """Quadtree node index of every leaf, addressed as [row, column]."""
    index = np.zeros((LEAF_CELLS, LEAF_CELLS), "i4")
    for node, _, x, y, size, _ in quadtree_nodes():
        if size == 1:
            index[y, x] = node
    return index


def write_quadtree(height: np.ndarray, height_scale: float, world_y: float) -> bytes:
    levels = [55000.0 / 2**k for k in range(8)]
    out = bytearray(QUADTREE_HEADER + NODE_COUNT * NODE_SIZE)
    struct.pack_into("<6f", out, 0, -HALF, world_y, -HALF, WORLD, WORLD, 55000.0)
    struct.pack_into("<4If", out, 24, GRID, GRID, GRID, LEAF_SAMPLES, height_scale)
    struct.pack_into("<2I2f5I", out, 44, 1, 0, 15.0, 10.0, NODE_COUNT, NODE_COUNT, 1, 8, 3)
    struct.pack_into("<10f", out, 80, 0.0, *levels, 0.0)
    samples = collision(height)
    for index, depth, x, y, size, children in quadtree_nodes():
        block = samples[x * LEAF_SAMPLES : (x + size) * LEAF_SAMPLES, y * LEAF_SAMPLES : (y + size) * LEAF_SAMPLES]
        low, high = int(block.min()), int(block.max())
        x0, z0 = x * LEAF_SAMPLES, y * LEAF_SAMPLES
        span = size * LEAF_SAMPLES
        offset = QUADTREE_HEADER + index * NODE_SIZE
        struct.pack_into("<3HI", out, offset, 1, 1, int(size == 1), index)
        struct.pack_into("<B5H", out, offset + 10, depth, x0, z0, span, low, high)
        struct.pack_into(
            "<6f", out, offset + 21,
            x0 * CELL - HALF, low / 60000 * height_scale + world_y - 10, z0 * CELL - HALF,
            (x0 + span) * CELL - HALF, high / 60000 * height_scale + world_y + 10, (z0 + span) * CELL - HALF,
        )
        if children:
            struct.pack_into("<4I", out, offset + 45, *children)
    return bytes(out)


def tree_cells(x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Quadtree leaf that each tree belongs to."""
    row = ((z + HALF) / LEAF_SIZE).astype(int).clip(0, LEAF_CELLS - 1)
    column = ((x + HALF) / LEAF_SIZE).astype(int).clip(0, LEAF_CELLS - 1)
    return leaf_index()[row, column]


def write_trees(groups: dict[str, np.ndarray]) -> bytes:
    """``groups`` maps a game tree model to an array of x, y, z positions."""
    records = {}
    for name, points in groups.items():
        record = records[name] = np.zeros(len(points), TREE_DTYPE)
        record["p"] = points
        record["cell"] = tree_cells(points[:, 0].astype("f8"), points[:, 2].astype("f8"))
    return pack_trees(records)


def pack_trees(groups: dict[str, np.ndarray]) -> bytes:
    """The opposite of ``read_trees``."""
    total = sum(len(record) for record in groups.values())
    parts = [struct.pack("<II", len(groups), 20 * total + 68 * len(groups))]
    for name, record in groups.items():
        parts.append(name.encode("ascii").ljust(64, b"\0") + struct.pack("<I", len(record)) + record.tobytes())
    parts.append(struct.pack("<I", 0))
    return b"".join(parts)


def read_trees(data: bytes) -> dict[str, np.ndarray]:
    count, _ = struct.unpack_from("<II", data)
    offset, groups = 8, {}
    for _ in range(count):
        name = data[offset : offset + 64].split(b"\0")[0].decode("ascii")
        number = struct.unpack_from("<I", data, offset + 64)[0]
        offset += 68
        groups[name] = np.frombuffer(data, TREE_DTYPE, number, offset)
        offset += number * TREE_DTYPE.itemsize
    if offset + 4 != len(data):
        raise ValueError("unexpected length of trees.bin")
    return groups

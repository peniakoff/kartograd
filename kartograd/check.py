"""Compare a finished package with its source data. Reads the package files, not intermediates."""

from __future__ import annotations

import pickle

import numpy as np

from . import formats
from .config import CELL, GRID, HALF, MapConfig
from .landscape import cover_index, sample
from .sources import transformer
from .terrain import TREES

PEAK_SEARCH = 14        # cells
PEAK_TOLERANCE = 0.06   # share of the real elevation
TREE_GAP, TREE_GAP_MAX = 0.05, 0.5      # metres; ground works in the editor leave a few trees slightly off


def quadtree_covers(tree: bytes, expected: bytes, padding: float = 10) -> bool:
    """Whether every node still encloses its terrain. The generator pads nodes, the game's editor does not."""
    def ranges(data: bytes) -> tuple[np.ndarray, np.ndarray]:
        nodes = np.frombuffer(data, "u1", offset=formats.QUADTREE_HEADER).reshape(-1, formats.NODE_SIZE)
        return tuple(nodes[:, 21:45].copy().view("<f4")[:, [1, 4]].T)

    if len(tree) != len(expected):
        return False
    (low, high), (expected_low, expected_high) = ranges(tree), ranges(expected)
    slack = 0.05
    return bool(
        (low <= expected_low + padding + slack).all() and (high >= expected_high - padding - slack).all()
        and (low >= expected_low - slack).all() and (high <= expected_high + slack + padding).all()
    )


def run(config: MapConfig) -> None:
    files = config.package_dir / "files"
    stored = formats.read_dds((files / "heightmap.dds").read_bytes(), "<f4")
    height = stored * config.height_scale + config.sea_floor
    ground = np.load(config.build_dir / "ground.npy")
    cover = np.load(config.build_dir / "cover.npy")
    problems = []

    project, scale = transformer(config), config.horizontal_scale
    print("  peak                 real  source  game height  offset in the field")
    for name, peak in config.raw.get("peaks", {}).items():
        x, y = project.transform(peak["lon"], peak["lat"])
        column, row = (int(round((v / scale + HALF) / CELL)) for v in (x, y))
        r0, c0 = row - PEAK_SEARCH, column - PEAK_SEARCH
        window = ground[r0 : row + PEAK_SEARCH + 1, c0 : column + PEAK_SEARCH + 1]
        i, j = np.unravel_index(window.argmax(), window.shape)
        offset = np.hypot(i - PEAK_SEARCH, j - PEAK_SEARCH) * CELL * scale
        print(f"  {name:20s}{peak['elevation_m']:5d}  {window[i, j]:6.0f}  {height[r0 + i, c0 + j]:11.0f}  {offset:6.0f} m")
        if abs(window[i, j] - peak["elevation_m"]) > PEAK_TOLERANCE * peak["elevation_m"]:
            problems.append(f"{name}: elevation differs by more than {PEAK_TOLERANCE:.0%}")

    for river in pickle.loads((config.build_dir / "rivers.pkl").read_bytes()):
        inside = (abs(river["x"]) < HALF - 50) & (abs(river["y"]) < HALF - 50)
        cells = (((river[axis][inside] + HALF) / CELL).round().astype(int) for axis in ("y", "x"))
        wet = (height[tuple(cells)] < 0).mean()
        if wet < 1:
            problems.append(f"{river['name']}: only {wet:.1%} of the course has water")

    trees = np.concatenate([group["p"] for group in formats.read_trees((files / "trees.bin").read_bytes()).values()])
    x, y, z = trees.T.astype("f8")
    gap = abs(sample(height, x, z) - y)
    wooded = np.load(config.build_dir / "hills.npz")["wooded"]
    added = wooded[cover_index(z, 1), cover_index(x, 1)]
    forest = ((cover[cover_index(z), cover_index(x)] == TREES) | added).mean()
    print(f"  {len(trees):,} trees, at most {gap.max():.3f} m off the ground, {forest:.1%} on mapped forest or added hills")
    if np.quantile(gap, 0.9999) > TREE_GAP or gap.max() > TREE_GAP_MAX or (y < 0).any() or forest < 0.99:
        problems.append("trees do not match the terrain or the land cover")

    if (np.fromfile(files / "collision.dta", "<u2").reshape(GRID, GRID) != formats.collision(stored)).any():
        problems.append("collision.dta does not match heightmap.dds")
    tree, expected = (files / "quadtree.dta").read_bytes(), formats.write_quadtree(stored, config.height_scale, config.sea_floor)
    if not quadtree_covers(tree, expected):
        problems.append("quadtree.dta does not match heightmap.dds")
    if problems:
        raise SystemExit("FAILED\n  " + "\n  ".join(problems))
    print("  all checks passed")

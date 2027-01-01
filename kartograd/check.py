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
    gap = abs(sample(height, x, z) - y).max()
    forest = (cover[cover_index(z), cover_index(x)] == TREES).mean()
    print(f"  {len(trees):,} trees, at most {gap:.3f} m off the ground, {forest:.1%} on mapped forest")
    if gap > 0.05 or (y < 0).any() or forest < 0.99:
        problems.append("trees do not match the terrain or the land cover")

    if (np.fromfile(files / "collision.dta", "<u2").reshape(GRID, GRID) != formats.collision(stored)).any():
        problems.append("collision.dta does not match heightmap.dds")
    tree = (files / "quadtree.dta").read_bytes()
    if tree != formats.write_quadtree(stored, config.height_scale, config.sea_floor):
        problems.append("quadtree.dta does not match heightmap.dds")
    if problems:
        raise SystemExit("FAILED\n  " + "\n  ".join(problems))
    print("  all checks passed")

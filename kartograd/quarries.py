"""Rocky ground at real quarries. The game's gravel quarries need it, also where the land is almost flat."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import formats
from .config import CELL, GRID, HALF, MapConfig

EDGE = 60.0         # game metres over which rock turns into grass
CLEARED = 0.5       # no trees where the ground is at least this rocky


def rock(config: MapConfig) -> np.ndarray:
    """Rock weight 0..1 from the ``quarries`` of the map, with uneven edges."""
    from .landscape import noise
    from .sources import transformer

    weight = np.zeros((GRID, GRID))
    quarries = config.raw.get("quarries", {})
    if not quarries:
        return weight
    project, scale = transformer(config), config.raw["horizontal_scale"]
    for quarry in quarries.values():
        x0, z0 = (value / scale for value in project.transform(quarry["lon"], quarry["lat"]))
        radius = quarry["radius_m"] / scale
        reach = int((radius * 1.3 + EDGE) / CELL) + 2
        column, row = (int(round((value + HALF) / CELL)) for value in (x0, z0))
        part = np.s_[max(row - reach, 0) : row + reach + 1, max(column - reach, 0) : column + reach + 1]
        z, x = (grid[part] * CELL - HALF for grid in np.indices((GRID, GRID), sparse=False))
        outline = radius * (0.75 + 0.5 * noise(x, z, 140, 31))
        inside = (outline - np.hypot(x - x0, z - z0)) / EDGE + 0.5
        weight[part] = np.maximum(weight[part], np.clip(inside, 0, 1))
    return weight


def add(config: MapConfig, files: Path) -> int:
    """Add the quarries to a finished map. Keeps everything else. Returns the number of trees removed."""
    weight = rock(config)
    if not weight.any():
        return 0
    height = formats.read_dds((files / "heightmap.dds").read_bytes(), "<f4") * config.raw["height_scale"] + config.raw["sea_floor"]
    weight[height < 0.7] = 0
    data = (files / "mask.dds").read_bytes()
    mask = np.frombuffer(data, "u1", offset=128).reshape(GRID, GRID, 4).copy()
    mask[..., 2] = np.maximum(mask[..., 2], (weight * 255).astype("u1"))
    (files / "mask.dds").write_bytes(data[:128] + mask.tobytes())

    groups = formats.read_trees((files / "trees.bin").read_bytes())
    kept = {name: trees[~cleared(weight, trees["p"][:, 0], trees["p"][:, 2])] for name, trees in groups.items()}
    (files / "trees.bin").write_bytes(formats.pack_trees(kept))
    return sum(map(len, groups.values())) - sum(map(len, kept.values()))


def cleared(weight: np.ndarray, x: np.ndarray, z: np.ndarray) -> np.ndarray:
    row, column = (np.clip(np.rint((value + HALF) / CELL).astype(int), 0, GRID - 1) for value in (z, x))
    return weight[row, column] >= CLEARED

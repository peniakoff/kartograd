"""Terrain: remove the forest canopy, bring valley floors to water level, cut channels."""

from __future__ import annotations

import pickle

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import Affine
from shapely.geometry import LineString, mapping
from shapely.ops import polygonize, unary_union

from . import edges
from .config import CELL, GRID, HALF, MapConfig
from .sources import osm, transformer

TREES, BUILT = 10, 50       # ESA WorldCover classes
COARSE = 8                  # the base surface is solved on a grid 8 times coarser
FLOWING = ("river", "canal", "stream", "wastewater", "oxbow")


def _blur(a: np.ndarray, sigma: float) -> np.ndarray:
    radius = int(3 * sigma) + 1
    kernel = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2).astype("f4")
    kernel /= kernel.sum()
    for axis in (0, 1):
        padded = np.pad(a, [(radius, radius) if i == axis else (0, 0) for i in (0, 1)], mode="edge")
        out = np.zeros_like(a)
        for i, weight in enumerate(kernel):
            out += weight * (padded[i : i + a.shape[0]] if axis == 0 else padded[:, i : i + a.shape[1]])
        a = out
    return a


def _reduce(a: np.ndarray, factor: int) -> np.ndarray:
    return a.reshape(a.shape[0] // factor, factor, a.shape[1] // factor, factor).mean((1, 3))


def _ground(config: MapConfig, dem: np.ndarray, cover: np.ndarray) -> np.ndarray:
    """Estimate the bare ground from the surface model."""
    step = CELL * config.horizontal_scale
    trees = (cover == TREES).astype("f4")
    built = _reduce((cover == BUILT).astype("f4"), 5)
    index = (np.arange(GRID * 2) * 2.5).astype(int)
    fraction = _blur(0.5 * (trees[np.ix_(index, index)] + trees[np.ix_(index + 1, index + 1)]), 1.0)

    # Canopy height: how much the surface rises with tree cover on flat land.
    relief, contrast = dem - _blur(dem, 8), fraction - _blur(fraction, 8)
    gy, gx = np.gradient(_blur(_reduce(dem, 2), 6), step)
    slope = np.hypot(gx, gy)
    flat = np.kron((slope >= 0) & (slope < 0.02), np.ones((2, 2), bool))
    canopy = (relief[flat] * contrast[flat]).sum() / (contrast[flat] ** 2).sum()
    print(f"  canopy height measured on flat land: {canopy:.1f} m")
    height = np.kron(canopy + np.clip((slope - 0.02) / 0.05, 0, 1) * 2.7, np.ones((2, 2))).astype("f4")
    ground = _reduce(dem - height * fraction, 2).astype("f4")

    # Smooth leftover noise on plains and in towns, but keep isolated hills sharp.
    local = np.hypot(*np.gradient(_blur(ground, 2.5), step))
    reach = 4
    padded = np.pad(local, reach, mode="edge")
    shifts = (-reach, 0, reach)
    steepest = np.max(
        [padded[reach + a : reach + a + GRID, reach + b : reach + b + GRID] for a in shifts for b in shifts], 0
    )
    weight = np.clip((0.09 - np.maximum(slope, steepest)) / 0.04, 0, 1)
    weight = np.maximum(weight, np.clip(built * 1.5, 0, 1) * 0.8 * np.clip((0.12 - steepest) / 0.06, 0, 1))
    return ground * (1 - weight) + _blur(ground, 1.8) * weight


def _lakes(config: MapConfig) -> list[tuple[str, object]]:
    project, scale = transformer(config), config.horizontal_scale
    skip = [word.lower() for word in config.raw.get("lakes", {}).get("skip_names", [])]
    smallest = config.raw.get("lakes", {}).get("min_km2", 0.25)
    lakes = []
    for element in osm(config, "water.json"):
        tags = element.get("tags", {})
        name = tags.get("name", "?")
        if any(word in name.lower() for word in skip) or tags.get("water") in FLOWING:
            continue
        if element["type"] == "way":
            outlines = [element["geometry"]]
        else:
            outlines = [m["geometry"] for m in element.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
        lines = []
        for outline in outlines:
            x, y = project.transform([p["lon"] for p in outline], [p["lat"] for p in outline])
            if len(x) > 1:
                lines.append(LineString(np.c_[x, y] / scale))
        for polygon in polygonize(unary_union(lines)) if lines else []:
            if polygon.area * scale**2 / 1e6 >= smallest:
                lakes.append((name, polygon))
    return lakes


def _base(ground: np.ndarray, rivers: list[dict], lake_id: np.ndarray, lakes: list) -> tuple[np.ndarray, set[int]]:
    """Water level everywhere: equal to the rivers, smooth between them, never above a valley floor."""
    n = GRID // COARSE
    total, count = np.zeros((n, n)), np.zeros((n, n))
    for river in rivers:
        i = np.clip((river["y"] + HALF) / CELL / COARSE, 0, n - 1).astype(int)
        j = np.clip((river["x"] + HALF) / CELL / COARSE, 0, n - 1).astype(int)
        np.add.at(total, (i, j), river["z"])
        np.add.at(count, (i, j), 1)
    used = set()
    for number in range(len(lakes)):
        cells = lake_id == number + 1
        if cells.sum() < 30:
            continue
        level = np.median(ground[cells])
        for a, b in zip(*np.nonzero(_reduce(cells.astype("f4"), COARSE) > 0.3)):
            if count[a, b] == 0:
                total[a, b] += level
                count[a, b] += 1
        used.add(number)
    fixed = count > 0
    value = np.where(fixed, total / np.maximum(count, 1), 0)

    lowest = ground.reshape(n, COARSE, n, COARSE).min((1, 3))
    radius = 9
    padded, ceiling = np.pad(lowest, radius, mode="edge"), lowest.copy()
    for a in range(-radius, radius + 1):
        for b in range(-radius, radius + 1):
            if a * a + b * b <= radius * radius:
                ceiling = np.minimum(ceiling, padded[radius + a : radius + a + n, radius + b : radius + b + n])

    base = None
    for level in (32, 16, 8, 4, 2, 1):          # coarse to fine relaxation of the Laplace equation
        m = n // level
        blocks = (m, level, m, level)
        known = fixed.reshape(blocks).sum((1, 3))
        levels = np.where(known > 0, (value * fixed).reshape(blocks).sum((1, 3)) / np.maximum(known, 1), 0)
        limit = ceiling.reshape(blocks).min((1, 3))
        base = np.full((m, m), value[fixed].mean()) if base is None else np.kron(base, np.ones((2, 2)))
        for _ in range(1500 if m <= 64 else 500):
            q = np.pad(base, 1, mode="edge")
            base = 0.25 * (q[2:, 1:-1] + q[:-2, 1:-1] + q[1:-1, 2:] + q[1:-1, :-2])
            base = np.where(known > 0, levels, np.minimum(base, limit))
    base = _blur(base.astype("f4"), 1.5)
    t = np.clip((np.arange(GRID) + 0.5) / COARSE - 0.5, 0, n - 1.001)
    i = t.astype(int)
    f = (t - i).astype("f4")
    base = base[i] * (1 - f)[:, None] + base[i + 1] * f[:, None]
    return base[:, i] * (1 - f) + base[:, i + 1] * f, used


def _bank_distance(rivers: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    """Distance to the nearest river bank (negative inside the channel) and its width."""
    distance, width = np.full((GRID, GRID), 1e9, "f4"), np.full((GRID, GRID), 24, "f4")
    reach = 9
    for river in rivers:
        x, y = (river["x"] + HALF) / CELL, (river["y"] + HALF) / CELL
        axis = np.full((GRID, GRID), 1e9, "f4")
        column, row = np.round(x).astype(int), np.round(y).astype(int)
        for a in range(-reach, reach + 1):
            for b in range(-reach, reach + 1):
                i, j = row + a, column + b
                ok = (i >= 0) & (i < GRID) & (j >= 0) & (j < GRID)
                np.minimum.at(axis, (i[ok], j[ok]), (np.hypot(i[ok] - y[ok], j[ok] - x[ok]) * CELL).astype("f4"))
        edge = axis - river["width"] / 2
        closer = edge < distance
        distance[closer], width[closer] = edge[closer], river["width"]
    return distance, width


def build(config: MapConfig) -> None:
    out = config.build_dir
    cover, dem = np.load(out / "cover.npy"), np.load(out / "dem.npy")
    rivers = pickle.loads((out / "rivers.pkl").read_bytes())
    ground = _ground(config, dem, cover)
    lakes = _lakes(config)
    grid = Affine(CELL, 0, -HALF - CELL / 2, 0, CELL, -HALF - CELL / 2)
    lake_id = np.zeros((GRID, GRID), "i4")
    for number, (_, polygon) in enumerate(lakes):
        lake_id[rasterize([(mapping(polygon), 1)], out_shape=(GRID, GRID), transform=grid).astype(bool)] = number + 1
    base, used = _base(ground, rivers, lake_id, lakes)

    height = (ground - base) * (1 / config.vertical_scale) + 1.2
    low = height < 1.2
    height[low] = 0.6 + 0.6 * np.exp((height[low] - 1.2) / 0.6)     # no accidental puddles
    distance, width = _bank_distance(rivers)
    near = distance < 1e8
    height[near] = np.minimum(height[near], (0.7 + np.maximum(distance, 0) * 0.5)[near])
    channel = distance < 0
    height[channel] = -np.minimum(1.2 + (-distance) * 0.45, 2.5 + width * 0.09)[channel]
    edge = (distance >= 0) & (distance < CELL * 0.6)
    height[edge] = np.minimum(height[edge], 0.7)
    for number in used:
        cells = lake_id == number + 1
        p = np.pad(cells, 1)
        inner = cells & p[2:, 1:-1] & p[:-2, 1:-1] & p[1:-1, 2:] & p[1:-1, :-2]
        height[cells] = np.minimum(height[cells], -1.5)
        height[inner] = np.minimum(height[inner], -4)
    print(f"  {len(used)} lakes, game height {height.min():.1f} to {height.max():.1f} m, water {100 * (height < 0).mean():.1f}%")
    rise, wooded = edges.build(config, height)
    if rise.any():
        print(f"  hills along the map edge, up to {rise.max():.0f} m")
    np.savez_compressed(out / "hills.npz", rise=rise, wooded=wooded)
    np.save(out / "height.npy", height.astype("f4"))
    np.save(out / "ground.npy", ground)

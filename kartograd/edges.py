"""Hills along a map edge. They are not in the source data: they hide the sea that the game draws around every map."""

from __future__ import annotations

import numpy as np

from .config import CELL, GRID, HALF, MapConfig

FOOT = 1450                         # the hills begin at most this far from the edge
WANDER, FLANK = 1000, 480           # how much the foot line winds, and the width of the slope
BANK, VALLEY = 30, 240              # distance from water where the slope begins and ends


def smoothstep(a: np.ndarray, start: float, stop: float) -> np.ndarray:
    t = np.clip((a - start) / (stop - start), 0, 1)
    return t * t * (3 - 2 * t)


def water_distance(water: np.ndarray, reach: int = int(VALLEY / CELL) + 2) -> np.ndarray:
    """Distance to the nearest water cell in game metres, exact up to ``reach`` cells."""
    far = reach + 1
    along = np.where(water, 0, far).astype("f4")
    for step in range(1, reach + 1):
        along[step:][water[:-step]] = np.minimum(along[step:][water[:-step]], step)
        along[:-step][water[step:]] = np.minimum(along[:-step][water[step:]], step)
    squared = along**2
    for step in range(1, reach + 1):
        squared[:, step:] = np.minimum(squared[:, step:], along[:, :-step] ** 2 + step * step)
        squared[:, :-step] = np.minimum(squared[:, :-step], along[:, step:] ** 2 + step * step)
    return np.sqrt(squared) * CELL


def build(config: MapConfig, height: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Height to add and where the added hills are wooded. Water and the map interior stay as they are."""
    from .landscape import noise

    rise, wooded = np.zeros((GRID, GRID), "f4"), np.zeros((GRID, GRID), bool)
    sides = config.raw.get("edge_hills", {})
    if not sides:
        return rise, wooded
    row, column = np.mgrid[0:GRID, 0:GRID]
    inset = {"south": row, "north": GRID - 1 - row, "west": column, "east": GRID - 1 - column}
    x, z = column * CELL - HALF, row * CELL - HALF
    foot = FOOT - WANDER * (0.7 * noise(x, z, 1100, 14) + 0.3 * noise(x, z, 380, 15))     # spurs and side valleys
    shape = np.zeros((GRID, GRID), "f4")
    for side, top in sides.items():
        from_edge = inset[side] * CELL
        profile = smoothstep(foot - from_edge, 0, FLANK) * (0.75 + 0.25 * smoothstep(from_edge, 0, 120))
        shape = np.maximum(shape, top * profile)
    # Long waves make separate summits and passes; without them the belt looks like a rampart.
    relief = 0.5 + 0.75 * noise(x, z, 1300, 11) + 0.35 * noise(x, z, 420, 12) + 0.12 * noise(x, z, 200, 16)
    away = water_distance(height < 0)
    lowland = 1 - smoothstep(height, 45, 120)         # real hills need no help
    rise = (shape * relief * lowland * smoothstep(away, BANK, VALLEY)).astype("f4")
    wooded = (rise > 0.12 * max(sides.values())) & (noise(x, z, 420, 13) > 0.22)
    return rise, wooded

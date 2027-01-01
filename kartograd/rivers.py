"""Turn OpenStreetMap waterways into river axes with a downstream water profile."""

from __future__ import annotations

import pickle

import numpy as np

from .config import CELL, HALF, MapConfig
from .sources import osm, transformer

STEP = 2.0              # spacing of axis points in game metres
MAX_GRADIENT = 0.011    # steeper headwaters stay dry
MARGIN = HALF + 100


def _smooth(values: np.ndarray, sigma: float) -> np.ndarray:
    radius = int(4 * sigma) + 1
    kernel = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    kernel /= kernel.sum()
    if len(values) > radius:
        padded = np.pad(values, radius, mode="reflect", reflect_type="odd")
    else:
        padded = np.pad(values, radius, mode="edge")
    return np.convolve(padded, kernel, "valid")


def _lowest(dem: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Lowest elevation in a 5 x 5 window around every point."""
    column = np.round((x + HALF) / CELL * 2 + 0.5).astype(int)
    row = np.round((y + HALF) / CELL * 2 + 0.5).astype(int)
    limit = dem.shape[0] - 1
    lowest = np.full(len(x), 9999.0)
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            lowest = np.minimum(lowest, dem[np.clip(row + dr, 0, limit), np.clip(column + dc, 0, limit)])
    return lowest


def _paths(elements: list[dict], name: str) -> list[list[tuple[float, float]]]:
    """Longest downstream paths of a river; OSM ways are drawn in flow direction."""
    follows: dict = {}
    for way in elements:
        if way["tags"].get("name") != name:
            continue
        nodes = [(round(p["lon"], 7), round(p["lat"], 7)) for p in way["geometry"]]
        for a, b in zip(nodes, nodes[1:]):
            follows.setdefault(a, []).append(b)
    if not follows:
        return []
    targets = {b for following in follows.values() for b in following}
    starts = [a for a in follows if a not in targets] or list(follows)[:1]

    order, seen = [], set()
    for start in starts:                        # iterative depth-first search
        if start in seen:
            continue
        seen.add(start)
        stack = [(start, iter(follows.get(start, [])))]
        while stack:
            node, following = stack[-1]
            for nxt in following:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append((nxt, iter(follows.get(nxt, []))))
                    break
            else:
                order.append(node)
                stack.pop()
    position = {node: i for i, node in enumerate(order)}
    length, best = {}, {}
    for node in order:
        length[node] = 0
        for nxt in follows.get(node, []):
            if position[nxt] < position[node]:
                distance = np.hypot((node[0] - nxt[0]) * 70.5, (node[1] - nxt[1]) * 111.2) + length[nxt]
                if distance > length[node]:
                    length[node], best[node] = distance, nxt

    used, paths = set(), []
    for start in sorted(starts, key=lambda node: -length[node]):
        path = [start]
        while path[-1] in best and path[-1] not in used:
            used.add(path[-1])
            path.append(best[path[-1]])
        if length[start] - length[path[-1]] >= 3:       # ignore side channels shorter than 3 km
            paths.append(path)
    return paths


def build(config: MapConfig) -> None:
    dem = np.load(config.build_dir / "dem.npy")
    elements = osm(config, "rivers.json")
    project = transformer(config)
    scale = config.horizontal_scale
    result = []
    for name, width in config.rivers.items():
        paths = _paths(elements, name)
        if not paths:
            raise SystemExit(f"River not found in OpenStreetMap data: {name}")
        for path in paths:
            x, y = project.transform([p[0] for p in path], [p[1] for p in path])
            x, y = np.array(x) / scale, np.array(y) / scale
            along = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
            points = np.arange(0, along[-1], STEP)
            x, y = np.interp(points, along, x), np.interp(points, along, y)
            if len(points) > 60:
                x, y = _smooth(x, 6), _smooth(y, 6)
            inside = np.flatnonzero((abs(x) < MARGIN) & (abs(y) < MARGIN))
            if len(inside) < 200:
                continue
            for part in np.split(inside, np.flatnonzero(np.diff(inside) > 1) + 1):
                if len(part) < 200:
                    continue
                px, py = x[part], y[part]
                z = _lowest(dem, px, py)
                z = 0.5 * (np.minimum.accumulate(z) + np.maximum.accumulate(z[::-1])[::-1])
                z = np.minimum.accumulate(_smooth(z, min(140, len(z) / 9)))     # spreads the drop at dams
                window = min(270, len(z) // 3)
                gradient = (z[:-window] - z[window:]) / (window * STEP * scale)
                steep = np.flatnonzero(gradient > MAX_GRADIENT)
                cut = int(steep[-1] + window * 0.6) if len(steep) else 0
                if len(px) - cut < 250:
                    continue
                result.append({"name": name, "width": width, "x": px[cut:], "y": py[cut:], "z": z[cut:]})
                km = STEP * scale / 1000
                print(f"  {name:16s} {(len(px) - cut) * km:6.1f} km with water, {z[cut]:.0f} to {z[-1]:.0f} m")
    (config.build_dir / "rivers.pkl").write_bytes(pickle.dumps(result))

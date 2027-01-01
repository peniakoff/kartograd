"""Forests, rock texture, border and the final package."""

from __future__ import annotations

import json
import random
import shutil

import numpy as np
from PIL import Image

from . import formats, quarries
from .config import CELL, GRID, HALF, ROOT, MapConfig
from .terrain import TREES

BARE = 60
SPACING = 10.0
MODELS = ("pine1", "pine2", "pine3", "pine4", "topol", "strom", "kriak", "kriak3")


def sample(grid: np.ndarray, x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Bilinear sample of a height grid at game coordinates."""
    column = np.clip((x + HALF) / CELL, 0, GRID - 1.001)
    row = np.clip((z + HALF) / CELL, 0, GRID - 1.001)
    i, j = row.astype(int), column.astype(int)
    f, g = row - i, column - j
    return (grid[i, j] * (1 - g) + grid[i, j + 1] * g) * (1 - f) + (grid[i + 1, j] * (1 - g) + grid[i + 1, j + 1] * g) * f


def cover_index(a: np.ndarray, factor: int = 5) -> np.ndarray:
    return np.clip(((a + HALF + CELL / 2) / CELL * factor).astype(int), 0, GRID * factor - 1)


def noise(x, z, size: float, seed: int) -> np.ndarray:
    """Value noise that groups tree species into patches."""
    n = int(2 * HALF / size) + 3
    values = np.frombuffer(random.Random(seed).randbytes(4 * n * n), "<u4").reshape(n, n) / 2**32
    u, v = (x + HALF) / size, (z + HALF) / size
    i, j = v.astype(int), u.astype(int)
    f, g = v - i, u - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    return (values[i, j] * (1 - g) + values[i, j + 1] * g) * (1 - f) + (
        values[i + 1, j] * (1 - g) + values[i + 1, j + 1] * g
    ) * f


def _forest(config: MapConfig, natural, height, ground, cover, wooded) -> dict[str, np.ndarray]:
    settings = config.raw.get("forest", {})
    conifer_from, conifer_range = settings.get("conifer_from_m", 250), settings.get("conifer_range_m", 450)
    treeline = settings.get("treeline_m", 1230)
    generator = random.Random(config.raw.get("seed", 1))

    def uniform(n: int) -> np.ndarray:
        return np.frombuffer(generator.randbytes(4 * n), "<u4") / 2**32

    edge = HALF - 100
    n = int(2 * edge / SPACING)
    column, row = (a.ravel() for a in np.meshgrid(np.arange(n), np.arange(n)))
    x = -edge + (column + 0.5 + (uniform(n * n) - 0.5) * 0.95) * SPACING
    z = -edge + (row + 0.5 + (uniform(n * n) - 0.5) * 0.95) * SPACING
    y, elevation = sample(height, x, z), sample(ground, x, z)
    mapped = (cover[cover_index(z), cover_index(x)] == TREES) & (sample(natural, x, z) > 0.7)
    added = ~mapped & wooded[cover_index(z, 1), cover_index(x, 1)] & (y > 0.7)

    def species(x, z, elevation) -> np.ndarray:
        patch = 0.65 * noise(x, z, 400, 1) + 0.35 * noise(x, z, 120, 2)
        conifers = np.clip((elevation - conifer_from) / conifer_range, 0, 1) * 0.62 + 0.32
        conifer = patch * 0.75 + uniform(len(x)) * 0.25 < conifers
        pick = uniform(len(x))
        pines = np.array(MODELS[:4])[(pick * 4).astype(int)]
        kind = np.where(conifer, pines, np.where(pick < 0.8, "strom", np.where(pick < 0.88, "topol", "kriak")))
        shrub = (elevation > treeline) & (uniform(len(x)) < np.clip((elevation - treeline) / 120, 0, 1))
        return np.where(shrub, np.where(pick < 0.5, "kriak", "kriak3"), kind)

    # Added trees draw their random numbers last, so edge hills do not change the other forests.
    groups = [(np.c_[x, y, z][keep], species(x[keep], z[keep], elevation[keep])) for keep in (mapped, added)]
    return {name: np.concatenate([points[kind == name] for points, kind in groups]) for name in MODELS}


def _rock(config: MapConfig, height, ground, cover) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    settings = config.raw.get("rock", {})
    gy, gx = np.gradient(height, CELL)
    slope = np.hypot(gy, gx)
    bare = (cover == BARE).reshape(GRID, 5, GRID, 5).mean((1, 3))
    alpine = np.clip((ground - settings.get("alpine_from_m", 1250)) / 150, 0, 1)
    rock = np.maximum(
        np.clip((slope - 0.75) / 0.45, 0, 1),
        np.maximum(
            np.clip(bare * 1.5, 0, 1) * (ground > settings.get("bare_from_m", 600)),
            alpine * np.clip((slope - 0.3) / 0.4, 0, 1),
        ),
    )
    rock = np.maximum(rock, quarries.rock(config))
    rock[height < 0.7] = 0
    return rock, gx, gy


def border(height: np.ndarray, western: list[str]) -> list[str]:
    """A slightly irregular border near the map edge, listed clockwise. The last number: 0 west, 1 east."""
    sides, points = ("west", "north", "east", "south"), []
    for k in range(120):
        side = k // 30
        u = (k / 30 - side) * 2 - 1
        w = 8700 + 260 * np.sin(k * 1.7) + 170 * np.sin(k * 0.61 + 1)
        x, z = [(-w, u * 8700), (u * 8700, w), (w, -u * 8700), (-u * 8700, -w)][side]
        x, z = float(np.clip(x, -9300, 9300)), float(np.clip(z, -9300, 9300))
        y = float(sample(height, np.array([x]), np.array([z]))[0])
        points.append(f"{x:.1f} {y:.1f} {z:.1f} {0 if sides[side] in western else 1}")
    return points


def _picture(height, rock, gx, gy, trees: dict[str, np.ndarray]) -> Image.Image:
    density = np.zeros((GRID, GRID))
    for points in trees.values():
        cells = (((points[:, axis] + HALF) / CELL).astype(int).clip(0, GRID - 1) for axis in (2, 0))
        np.add.at(density, tuple(cells), 1)
    density = np.clip(density, 0, 1)[..., None]
    light = np.clip(0.75 + (gx * 0.9 - gy * 0.9) / np.sqrt(1 + np.hypot(gy, gx) ** 2) * 0.8, 0.25, 1.15)[..., None]
    colour = np.array([142, 158, 96.0]) * (1 - density) + np.array([52, 88, 48.0]) * density
    colour = colour * (1 - rock[..., None]) + np.array([170, 165, 155.0]) * rock[..., None]
    image = colour * light
    image[height < 0] = [60, 110, 170]
    return Image.fromarray(image.clip(0, 255).astype("u1")[::-1])


def build(config: MapConfig) -> None:
    source = config.build_dir
    natural, ground, cover = (np.load(source / f"{name}.npy") for name in ("height", "ground", "cover"))
    hills = np.load(source / "hills.npz")
    height = natural + hills["rise"]
    floor, scale = float(config.sea_floor), float(config.height_scale)
    height[[0, -1]] = floor                 # the game needs a zero line around the heightmap
    height[:, [0, -1]] = floor
    stored = ((height - floor) / scale).astype("<f4")
    if stored.min() < 0 or stored.max() >= 1:
        raise SystemExit("Terrain does not fit: increase height_scale or lower sea_floor")
    trees = _forest(config, natural, height, ground, cover, hills["wooded"])
    rock, gx, gy = _rock(config, height, ground, cover)
    dug = quarries.rock(config)
    trees = {name: points[~quarries.cleared(dug, points[:, 0], points[:, 2])] for name, points in trees.items()}

    package = config.package_dir
    shutil.rmtree(package, ignore_errors=True)
    files = package / "files"
    files.mkdir(parents=True)
    (files / "heightmap.dds").write_bytes(formats.write_heightmap(stored))
    (files / "mask.dds").write_bytes(formats.write_mask(rock))
    (files / "collision.dta").write_bytes(formats.collision(stored).tobytes())
    (files / "quadtree.dta").write_bytes(formats.write_quadtree(stored, scale, floor))
    (files / "trees.bin").write_bytes(formats.write_trees(trees))
    picture = _picture(height, rock, gx, gy, trees)
    picture.resize((512, 512), Image.LANCZOS).save(files / "previewimage.png")
    picture.resize((1400, 1400), Image.LANCZOS).save(source / "preview.jpg", quality=88)
    centre = config.center
    install = {
        "title": config.title,
        "worldY": f"{floor:.6f}",
        "heightScale": f"{scale:.6f}",
        "gps": f"{centre['lon']} {centre['lat']}",
        "border": border(height, config.raw.get("western_sides", ["west"])),
    }
    (package / "map.json").write_text(json.dumps(install, indent=1), encoding="utf-8")
    shutil.copy(ROOT / "tools" / "install.ps1", package)
    for name in ("LICENSE", "NOTICE.md"):
        shutil.copy(ROOT / name, package)
    print(f"  {sum(map(len, trees.values())):,} trees, package: {package}")

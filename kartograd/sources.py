"""Reproject source rasters to the game grid. Row 0 is the south edge."""

from __future__ import annotations

import json

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject

from .config import CELL, GRID, HALF, MapConfig

COVER_FACTOR = 5     # land cover cells per height sample
DEM_FACTOR = 2       # elevation cells per height sample


def _warp(files, config: MapConfig, factor: int, resampling: Resampling, dtype: str) -> np.ndarray:
    size = GRID * factor
    scale = config.horizontal_scale
    step = CELL * GRID / size * scale
    left = (-HALF - CELL / 2) * scale
    top = (-HALF + (GRID - 0.5) * CELL) * scale
    floating = dtype == "f4"
    empty = -9999 if floating else 0
    out = np.zeros((size, size), dtype)
    for path in files:
        with rasterio.open(path) as source:
            tile = np.full((size, size), empty, dtype)
            reproject(
                rasterio.band(source, 1), tile, dst_transform=Affine(step, 0, left, 0, -step, top),
                dst_crs=config.crs, resampling=resampling, dst_nodata=empty, num_threads=4,
            )
        valid = tile > (-9000 if floating else 0)
        out[valid] = tile[valid]
    return out[::-1]


def prepare(config: MapConfig) -> None:
    config.build_dir.mkdir(parents=True, exist_ok=True)
    dem_files = sorted((config.data_dir / "dem").glob("*.tif"))
    cover_files = sorted((config.data_dir / "cover").glob("*.tif"))
    if not dem_files or not cover_files:
        raise SystemExit(f"No source data. Run: python -m kartograd fetch {config.id}")
    np.save(config.build_dir / "cover.npy", _warp(cover_files, config, COVER_FACTOR, Resampling.nearest, "u1"))
    dem = _warp(dem_files, config, DEM_FACTOR, Resampling.bilinear, "f4")
    np.save(config.build_dir / "dem.npy", dem)
    print(f"  elevation {dem.min():.0f} to {dem.max():.0f} m")


def transformer(config: MapConfig) -> Transformer:
    return Transformer.from_crs("EPSG:4326", config.crs, always_xy=True)


def osm(config: MapConfig, name: str) -> list[dict]:
    return json.loads((config.data_dir / "osm" / name).read_text(encoding="utf-8"))["elements"]

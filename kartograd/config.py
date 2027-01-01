"""Map configuration and the shared game grid."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

GRID = 2048                 # heightmap size required by the game
WORLD = 20000.0             # map size in game metres
HALF = WORLD / 2
CELL = WORLD / GRID         # distance between heightmap samples in game metres

REQUIRED = {"id", "title", "center", "horizontal_scale", "vertical_scale", "height_scale", "sea_floor", "rivers"}


@dataclass(frozen=True)
class MapConfig:
    """One map, read from ``maps/<id>/map.json``."""

    raw: dict

    def __getattr__(self, name: str):
        try:
            return self.raw[name]
        except KeyError as error:
            raise AttributeError(name) from error

    @property
    def crs(self) -> str:
        """Transverse Mercator centred on the map, so north is straight up."""
        c = self.raw["center"]
        return f"+proj=tmerc +lat_0={c['lat']} +lon_0={c['lon']} +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m"

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        """South, west, north, east in degrees, with a small margin."""
        c = self.raw["center"]
        half_km = HALF * self.raw["horizontal_scale"] / 1000 * 1.05
        dlat = half_km / 111.2
        dlon = half_km / (111.32 * math.cos(math.radians(abs(c["lat"]) + dlat)))
        return c["lat"] - dlat, c["lon"] - dlon, c["lat"] + dlat, c["lon"] + dlon

    @property
    def data_dir(self) -> Path:
        return ROOT / "data" / self.raw["id"]

    @property
    def build_dir(self) -> Path:
        return ROOT / "build" / self.raw["id"]

    @property
    def package_dir(self) -> Path:
        return self.build_dir / "package"


def validate(raw: dict) -> list[str]:
    """Return a list of problems; an empty list means the configuration is usable."""
    problems = [f"missing key: {key}" for key in sorted(REQUIRED - raw.keys())]
    if problems:
        return problems
    title = raw["title"]
    if not title.isascii() or len(title) > 24:
        problems.append("title must be ASCII and at most 24 characters")
    if raw["sea_floor"] >= 0:
        problems.append("sea_floor must be below the water level (0)")
    if raw["horizontal_scale"] <= 0 or raw["vertical_scale"] <= 0 or raw["height_scale"] <= 0:
        problems.append("scales must be positive")
    if not raw["rivers"] or any(width < 20 for width in raw["rivers"].values()):
        problems.append("every river needs a channel width of at least 20 game metres")
    for side, top in raw.get("edge_hills", {}).items():
        if side not in ("north", "east", "south", "west") or not 0 < top <= 200:
            problems.append("edge_hills needs a side (north, east, south, west) and a height up to 200 game metres")
    for name, quarry in raw.get("quarries", {}).items():
        if quarry.keys() != {"lat", "lon", "radius_m"} or not 0 < quarry["radius_m"] <= 3000:
            problems.append(f"quarry {name} needs lat, lon and a radius_m up to 3000 real metres")
    return problems


def load(map_id: str) -> MapConfig:
    path = ROOT / "maps" / map_id / "map.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    problems = validate(raw)
    if raw.get("id") != map_id:
        problems.append("id must match the folder name")
    if problems:
        raise SystemExit(f"{path}:\n  " + "\n  ".join(problems))
    return MapConfig(raw)

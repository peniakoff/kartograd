"""Download open elevation, land cover and water data for one map."""

from __future__ import annotations

import math
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import MapConfig

DEM = "https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif"
COVER = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{name}_Map.tif"
OVERPASS = "https://overpass-api.de/api/interpreter"
AGENT = {"User-Agent": "kartograd"}


def _axis(value: int, positive: str, negative: str, width: int) -> str:
    return f"{positive if value >= 0 else negative}{abs(value):0{width}d}"


def dem_tiles(bbox) -> list[str]:
    south, west, north, east = bbox
    return [
        f"Copernicus_DSM_COG_10_{_axis(lat, 'N', 'S', 2)}_00_{_axis(lon, 'E', 'W', 3)}_00_DEM"
        for lat in range(math.floor(south), math.floor(north) + 1)
        for lon in range(math.floor(west), math.floor(east) + 1)
    ]


def cover_tiles(bbox) -> list[str]:
    south, west, north, east = bbox
    return [
        _axis(lat, "N", "S", 2) + _axis(lon, "E", "W", 3)
        for lat in range(math.floor(south / 3) * 3, math.floor(north) + 1, 3)
        for lon in range(math.floor(west / 3) * 3, math.floor(east) + 1, 3)
    ]


def queries(bbox) -> dict[str, str]:
    box = ",".join(f"{value:.3f}" for value in bbox)
    return {
        "rivers.json": f'[out:json][timeout:240];way[waterway~"^(river|canal)$"]({box});out tags geom;',
        "water.json": f"[out:json][timeout:240];(way[natural=water]({box})(if:length()>1200);"
                      f"relation[natural=water]({box}););out geom;",
    }


def _download(url: str, target: Path, body: bytes | None = None) -> str:
    if target.exists():
        return f"  kept        {target.name}"
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, body, AGENT), timeout=300) as source, partial.open("wb") as out:
        while chunk := source.read(1 << 20):
            out.write(chunk)
    partial.replace(target)
    return f"  downloaded  {target.name} ({target.stat().st_size / 1e6:.0f} MB)"


def run(config: MapConfig) -> None:
    data = config.data_dir
    jobs = [(DEM.format(name=name), data / "dem" / f"{name}.tif") for name in dem_tiles(config.bbox)]
    jobs += [(COVER.format(name=name), data / "cover" / f"{name}.tif") for name in cover_tiles(config.bbox)]
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(lambda job: _download(*job), jobs):
            print(line)
    for name, query in queries(config.bbox).items():     # one at a time: the Overpass server is shared
        print(_download(OVERPASS, data / "osm" / name, urllib.parse.urlencode({"data": query}).encode()))

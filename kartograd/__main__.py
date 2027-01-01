"""Command line: python -m kartograd <step> <map>"""

from __future__ import annotations

import argparse
import shutil

from . import __version__, config


def _build(settings: config.MapConfig) -> None:
    from . import landscape, rivers, sources, terrain

    for title, step in (
        ("Reprojecting source data", sources.prepare), ("Rivers", rivers.build),
        ("Terrain", terrain.build), ("Forests and package", landscape.build),
    ):
        print(title)
        step(settings)


def _fetch(settings: config.MapConfig) -> None:
    from . import fetch

    fetch.run(settings)


def _check(settings: config.MapConfig) -> None:
    from . import check

    check.run(settings)


def _pack(settings: config.MapConfig) -> None:
    if not settings.package_dir.exists():
        raise SystemExit(f"Nothing to pack. Run: python -m kartograd build {settings.id}")
    name = settings.build_dir / f"kartograd-{settings.id}-{__version__}"
    print("  " + shutil.make_archive(str(name), "zip", settings.package_dir))


STEPS = {"fetch": _fetch, "build": _build, "check": _check, "pack": _pack}


def main() -> None:
    parser = argparse.ArgumentParser(prog="kartograd", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("step", choices=[*STEPS, "all"], help="what to do; 'all' runs every step in order")
    parser.add_argument("map", help="folder name in maps/")
    options = parser.parse_args()
    settings = config.load(options.map)
    for name in STEPS if options.step == "all" else [options.step]:
        STEPS[name](settings)


if __name__ == "__main__":
    main()

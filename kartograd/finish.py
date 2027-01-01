"""Take over a map after work in the game's editor, for example with customs houses."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from .config import MapConfig

INSTALLER_WRITES = {"script.ini"}
BORDER_BUILDINGS = {
    b"zoll_sahy": "small customs house", b"zoll_siatre": "medium customs house", b"zoll_milhost": "large customs house",
    b"foreign_eletric_player": "foreign power connection", b"eletric_transformator_customin": "foreign power connection",
    b"foreign_pipe_player": "foreign pipeline",
}


def border_buildings(data: bytes) -> list[str]:
    """What really stands on the border, in the order of buildings.bin."""
    return [BORDER_BUILDINGS[match] for match in re.findall(b"|".join(BORDER_BUILDINGS), data)]


def border(script: str) -> list[str]:
    lines = script.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("$BORDER_POLYGON "))
    return lines[start + 1 : start + 1 + int(lines[start].split()[1])]


def run(config: MapConfig, saved: Path) -> None:
    """Replace the package files with the saved map, leaving out files that are the game's own."""
    template = saved.parent.parent / "terrainblank"
    settings = config.package_dir / "map.json"
    for path in (saved / "headerE.bin", template / "headerE.bin", settings):
        if not path.exists():
            raise SystemExit(f"Missing: {path}")
    changed = [
        path for path in sorted(saved.iterdir())
        if path.is_file() and path.name not in INSTALLER_WRITES
        and not ((template / path.name).exists() and (template / path.name).read_bytes() == path.read_bytes())
    ]
    files = config.package_dir / "files"
    shutil.rmtree(files)
    files.mkdir()
    for path in changed:
        shutil.copyfile(path, files / path.name)
    install = json.loads(settings.read_text(encoding="utf-8"))
    install["border"] = border((saved / "script.ini").read_bytes().decode("latin-1"))
    settings.write_text(json.dumps(install, indent=1), encoding="utf-8")
    print(f"  {len(changed)} files taken from {saved}")
    print(f"  on the border: {', '.join(border_buildings((saved / 'buildings.bin').read_bytes())) or 'nothing'}")

# Kartograd

**Real places, rebuilt as maps for Workers & Resources: Soviet Republic.**

[![Validate](https://github.com/peniakoff/kartograd/actions/workflows/validate.yml/badge.svg)](https://github.com/peniakoff/kartograd/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)

Kartograd turns open satellite and map data into playable terrain: mountains, valleys, forests and rivers where they really are. Cities are left out on purpose. Building them is your job, comrade.

It is the sister project of [Kosmograd](https://github.com/peniakoff/kosmograd), the space program for the same republic.

[![Dolny Śląsk: Sudety](maps/sudety/preview.jpg)](maps/sudety/README.md)

## Maps

| Map | Real area | Scale | Status | Steam Workshop |
|---|---|---|---|---|
| [Dolny Śląsk: Sudety](maps/sudety/README.md) (Poland, Czechia) | 110 × 110 km | 1:5.5 | Preview, customs houses placed | [Subscribe](https://steamcommunity.com/sharedfiles/filedetails/?id=3868247794) |
| [Śląsk, okolice Opola](maps/opole/README.md) (Poland, Czechia) | 80 × 80 km | 1:4 | Preview, customs houses placed | [Subscribe](https://steamcommunity.com/sharedfiles/filedetails/?id=3868246868) |

## Install a map

The easiest way is to subscribe to the map in the Steam Workshop, with the links in the table above.

To install a map from this repository instead, you need the game on Windows:

1. Download the map's ZIP from [Releases](https://github.com/peniakoff/kartograd/releases) and extract it.
2. Open PowerShell in the extracted folder and run:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

3. Open the map in the game's map editor. If its page says that customs houses are missing, add them there before you play.

The installer finds the game through Steam. If it cannot, add `-GamePath "D:\...\steamapps\common\SovietRepublic"`. It creates one new folder in `media_soviet\save_terraineditor` and never overwrites anything. To uninstall, delete that folder.

A map package contains no game files. The installer takes the empty map template from your own copy of the game.

## Build a map yourself

You need Python 3.12 or newer and about 300 MB for source data.

```powershell
git clone https://github.com/peniakoff/kartograd
cd kartograd
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m kartograd all sudety
```

`all` runs four steps, which you can also run one by one:

| Step | What it does |
|---|---|
| `fetch` | Downloads elevation, land cover, rivers and lakes |
| `build` | Generates the terrain, rivers, forests and the map package |
| `check` | Compares the finished files with the source data |
| `pack` | Creates the ZIP for a release |

Customs houses are placed by hand in the game's map editor. `python -m kartograd finish <map> <saved folder>` then takes the saved map back into the package, without the files that belong to the game.

A new map is one folder in `maps/`. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add one and [docs/FORMAT.md](docs/FORMAT.md) for the game's terrain file format.

## Roadmap

- [x] Confirm the first map in the game
- [ ] Customs houses on every map
- [ ] Resource deposits based on real geology
- [x] Steam Workshop release
- [ ] More regions. [Suggest one](https://github.com/peniakoff/kartograd/issues/new?template=map-request.yml)

## License

The code is [MIT](LICENSE). Generated maps also carry the terms of their open data: OpenStreetMap (ODbL), ESA WorldCover (CC BY 4.0) and Copernicus DEM. See [NOTICE.md](NOTICE.md).

This is an unofficial fan project, not affiliated with 3Division or Hooded Horse.

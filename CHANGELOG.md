# Changelog

## 0.2.1 (preview)

- Fixed: the packages of 0.2.0 contained an older installer, which left out the map header saved by the game's editor. Use this version instead.

## 0.2.0 (preview)

- New map: **Śląsk, okolice Opola**, 80 × 80 km at 1:4, with rocky ground for gravel quarries at twelve real quarry sites.
- Dolny Śląsk: Sudety: wooded hills along the northern edge hide the sea around the map.
- Both maps have three customs houses and a foreign power connection on the border, named after nearby towns and villages.
- New map options `edge_hills` and `quarries`.
- New step `finish`: takes a map saved in the game's editor back into the package.
- Version 0.1.0 of the map was confirmed to load in the game.

## 0.1.0 (preview)

- First map: **Dolny Śląsk: Sudety**, 110 × 110 km at 1:5.5. Its files are checked against the source data, but it has not been loaded in the game yet.
- Map generator: downloads open data and writes terrain, water, forests, rock textures and the border.
- Installer that uses the empty map template from the player's own copy of the game.

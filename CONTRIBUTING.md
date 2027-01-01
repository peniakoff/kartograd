# Contributing

Bug reports, map requests and new maps are welcome.

## Add a map

1. Copy `maps/sudety/map.json` to `maps/<id>/map.json` and edit it:

   | Key | Meaning |
   |---|---|
   | `id` | Same as the folder name |
   | `title` | Name in the game: ASCII, at most 24 characters |
   | `center` | Latitude and longitude of the map centre |
   | `horizontal_scale` | 5.5 means 1:5.5. The game map is 20 km wide, so this covers 110 km |
   | `vertical_scale` | Smaller than `horizontal_scale` makes mountains steeper |
   | `height_scale`, `sea_floor` | Height range and lowest point in game metres. The build stops if the terrain does not fit |
   | `rivers` | OpenStreetMap river name and channel width in game metres |
   | `lakes` | Smallest lake in km², and words in names of reservoirs that are normally dry |
   | `western_sides` | Map edges that border the West |
   | `edge_hills` | Optional: map edges that get invented hills to hide the sea around the map, and their height in game metres |
   | `quarries` | Optional: real quarries with `lat`, `lon` and `radius_m` in real metres. They become rocky ground without trees, which gravel quarries in the game need |
   | `peaks` | Summits used to check accuracy |

2. Run `python -m kartograd all <id>`. Every check must pass.
3. Copy `build/<id>/preview.jpg` to the map folder and write a `README.md` with the scale, sources and known limits.
4. Install the package, open the map in the game's map editor and place customs houses on the border (bottom toolbar, civil buildings). Save, then run `python -m kartograd finish <id> <saved folder>` and `check` again. Say in the README what you tried in the game and what you did not.
5. Run `python -m unittest discover -s tests`, add a line to `CHANGELOG.md` and open a pull request.

## Rules

- **No game files in the repository.** The installer takes them from the player's own copy.
- **Only open data** whose license allows redistribution. Add every new source to `NOTICE.md`.
- **No generated maps in git.** ZIP files belong in Releases.
- State what was checked and what was not. A file check is not a test in the game.
- Documentation is in English.

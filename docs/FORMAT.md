# Terrain file format

Notes on the terrain files of Workers & Resources: Soviet Republic, game version 1.2.0.9. They come from comparing maps that ship with the game; there is no official specification. The writer was checked by regenerating files of an original map: collision values differ by at most 1 unit out of 60000.

## Coordinates

- The map is 20 × 20 km, from −10000 to +10000 on both axes. **x** points east, **z** north, **y** up.
- Grids are 2048 × 2048. Row 0 is the south edge, column 0 the west edge. Samples are 20000 / 2048 ≈ 9.766 m apart.
- World height = `stored × $HEIGHTSCALE + $WORLDPOSITION.y`. Water is at y = 0 on the whole map.

## Files

| File | Content |
|---|---|
| `heightmap.dds` | 128-byte DDS header, then 2048² 32-bit floats, 0 to 1. The outermost samples are 0 |
| `mask.dds` | 2048² RGBA8 texture weights. The blue channel is rock, all zero is grass. Gravel quarries look for rocky ground |
| `collision.dta` | 2048² unsigned 16-bit values, `floor(height × 60000)`, **transposed** |
| `quadtree.dta` | 120-byte header and 5461 nodes of 61 bytes |
| `trees.bin` | Trees grouped by model |
| `buildings.bin` | Buildings grouped by type |
| `headerE.bin` | Map name in UTF-16 at byte 4 |
| `script.ini` | Height range, location, border and texture settings |

## quadtree.dta

Header: world y at byte 4, height scale at byte 40. Nodes are stored depth first. Children are ordered (0, 0), (+x, 0), (0, +z), (+x, +z). Offsets inside a node:

| Byte | Type | Value |
|---:|---|---|
| 6 | u32 | Node index |
| 10 | u8 | Depth |
| 11 | u16 × 2 | First sample in x and z |
| 15 | u16 | Size in samples |
| 17 | u16 × 2 | Lowest and highest collision value |
| 21 | f32 × 3 | Minimum x, y, z (y is 10 m below the lowest point) |
| 33 | f32 × 3 | Maximum x, y, z (y is 10 m above the highest point) |
| 45 | u32 × 4 | Child indexes, 0 in leaves |

## trees.bin

1. u32 number of models, u32 `20 × trees + 68 × models`
2. For each model: a 64-byte name, u32 count, then 17 bytes per tree: x, y, z as f32, the index of its quadtree leaf as i32, and one zero byte
3. Four zero bytes. The game's editor writes other values here and after the model names, which seem to be leftovers

## buildings.bin

1. u32 number of types, u32 size
2. For each type: a 64-byte name, u32 count, then 70 bytes per building with its x, y, z as f32 at byte 16

## Border

`$BORDER_POLYGON n` in `script.ini` is followed by n lines `x y z side`, clockwise. Side 0 is the West, 1 is the Soviet side.

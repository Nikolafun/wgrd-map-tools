# What was found out about the files

Everything here was read from files of installed games and compared with many vanilla maps. "Vanilla" means Red Dragon's own maps.

## Containers
- **EDAT** `.dat`: EE has version 1 (32-bit offsets, no checksums), AirLand and RD version 2 (64-bit, md5 of each file, md5 of the
  directory at 49, files padded to 8192). `fmt.walk`, `eefs.walk1`, `ee2alb.pack`.
- **CNDF** `.ndfbin`: tables OBJE, CLAS, PROP, STRG, TRAN, IMPR. `fmt.N` reads, `fmt.ndf_edit` writes and keeps the packing.
- **.wmap** (toolkit): SQLite. The map pack is one blob in `pack`, loose files are in `portable_blob`, `portable_manifest` lists
  size and sha256 of everything. `wmap.WMap` keeps all of them right and refuses to save when something does not add up.
- **.wscenario** (toolkit): SQLite, table `record`: each file twice, once for the `_Destruction` mode.

## EE map -> AirLand map (`ee2alb.py`, `convert.py`)
Textures version 1 -> 2 (a checksum before the size table), terrain tiles, `mapinfo.win` INFOIA -> INFOI0, meshes MESHPCPC 5 -> 7,
object files 3 -> 4 (table of heights dropped). The list of object names in `save.boobspc` has 64-byte records and must be sorted
and unique, otherwise the toolkit reports "invalid scenery registration".

## What an imported map still needs (`finish.py`)
- mesh vertex format with `MatIdx`, the light of an RD map, flag 8 of objects cleared, building materials without `CombinedDSTexture`
- **water level**: `WaterHeight` in `mapconstante.ndfbin` is -1 after the import, and the river lies inside the object floor, so units
  drive below the bridges. The object floor (`occlusioninfo_objectsonly.kdt`) must hold bridge decks only.
- **zones.mesh**: water is code 4 in EE and 22 in RD. EE also uses 4 and 54 to close the land outside of the battlefield: such
  triangles lie far above the water and are left alone.

## Bridges
- Codes: 82 gate at each end, 86 deck, 90 body, 94 rail, 38 below a bridge. Triangles need negative winding, others are ignored.
- In a gate a unit takes the higher one of ground and deck. Outside it keeps its level.
- A waypoint of a route takes its level from the flag of its circle (`flags & 3 == 1`: deck). Rule kept by every vanilla map:
  the middle of each link between a deck circle and a ground circle lies inside a gate, and no road point in a gate or on a deck
  belongs to a ground circle. Break it, and vehicles on fast move go below the bridge although normal move works. `ends.py`.

- AirLand Battle: heights are u16 x 564435 / 65535. Its rivers have only code 54, RD wants 22 on the same triangles as well. The river has a gap
  below each bridge that has to be filled, and some bridges have parts without circles (carte_multi_couloir_11): `ends.fill`.

## Routes (`mapinfo.win`, sections PATH)
Circles with links; sets 0 helicopters, 1 swimmers, 2 vehicles, 3 infantry. Circles are sorted by size. EE has no swimming set:
`swim.py` adds circles over the river.

## Scenarios (`scen.py`)
- `leveldesign.scenario`: header, area lists (zones are list 1, building areas list 2), an NDF block with the items, points for
  infantry in buildings (`GDP0`). The md5 at offset 10 is over `"SCENARIO\r\n"` + everything from byte 28.
- The game finds zones and building areas through two lookup trees, `commandzone` and `districtzone/leveldesign.kdt`: a triangle's
  height is its area number x 1000. Drawing and outline use the heights in the scenario file.
- EE alliance 1 and 2 are RD 0 (or absent) and 1. An arrow's position is its tip, it points along `Rotation`, y grows downwards.
- Heights are u16 x 43000 / 65535. `height_error` compares with the items of the EE scenario.
- When the toolkit moves a scenario to another map it also replaces the map name inside names of scenarios. `scen_put.py` repairs them.

## Building areas (`layout.py`, `smooth.py`, `area.py`)
Houses are found by EE's object names, streets by the names of ground textures. Towns are cut along their roads, blocks meet in the
middle of a road, long blocks are halved, single farms become rectangles. Vanilla areas have about 7 corners.

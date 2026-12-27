# wgrd-map-tools

Brings maps of *Wargame: European Escalation* (EE) into *Wargame: Red Dragon* (RD), together with their multiplayer scenarios:
zones, starting points, arrows, and building areas for infantry, which EE does not have.

The tools work with the files of **your own installed games**. This repository contains no game files, and the converted maps
must not be uploaded anywhere: they are made of Eugen Systems' data.

You need
- EE, AirLand Battle and Red Dragon, installed (they are only read),
- the WGRD Mod Toolkit by BlackTeaRemos, which imports AirLand maps and packs the mod,
- Python 3.10 or newer and `pip install -r requirements.txt`,
- about 2 GB of free space for each map.

Copy `config.example.json` to `config.json` and fill in your folders. `import_folder` is a copy of the AirLand Battle folder
inside the toolkit's workspace. Keep only the converted map in its `Maps/wargame/PC`, then the list in the toolkit has one entry.

## One map, start to end

| Step | Who | What |
| --- | --- | --- |
| 1 | `python eemap.py maps` | names of the EE maps and scenarios, with their number of zones and starting points |
| 2 | `python eemap.py convert o1m4_borna` | writes the map as an AirLand map into the import folder |
| 3 | toolkit | Map, Import map, AirLand Battle, choose the import folder and the only map in the list. The list shows the name of the AirLand map whose place it takes. Give it the right name and import |
| 4 | `python eemap.py finish <mod>/assets/maps/<map>.wmap` | light, building models, water, bridges and routes |
| 4b | `python eemap.py ground <mod>/assets/maps/<map>.wmap` | the detailed ground reaches as far as on the maps of RD, without a hard edge close to the camera |
| 5 | `python eemap.py donors 10 4` | RD scenarios with 10 zones and 4 starting points: one of them becomes the base |
| 6 | toolkit | Scenario: clone the base scenario, then change its map to the imported one |
| 7 | `python eemap.py scenario o1m4_borna m13_borna_hammerhead _3x3_chongju_alt <mod>/assets/scenarios/<clone>.wscenario "#3vs3 Borna"` | writes the EE scenario into it |
| 8 | toolkit | validate and repack |

Do steps 4 and 7 while the toolkit is not busy with that file. They can be repeated. `eemap.py plan ...` draws a picture of
the scenario without writing it, `eemap.py check file.wmap` tests a finished map.

## Maps of AirLand Battle

The toolkit imports these itself (Map, Import map, AirLand Battle). Choose by the **file name in the tooltip**: the names in the list
can belong to other maps (toolkit 0.14.11). After the import:

| Step | Who | What |
| --- | --- | --- |
| 1 | `python eemap.py finishalb <map>.wmap` | water level, bridge decks, bridge marks and gates, routes over bridges, swimming routes. Looks and ground stay as they are |
| 2 | toolkit | clone a base scenario of RD |
| 3 | `python eemap.py alb Z_11_Oslo_v11.dat conquete_z11 _2x3_tohoku_alt <clone>.wscenario -` | writes only the zones. Without this the toolkit refuses the next step when the base scenario is bigger than the map |
| 4 | toolkit | change the map of the clone to the imported one |
| 5 | the command of step 3 with a title instead of `-` | the whole scenario of AirLand Battle |

`python tools/camera.py <clone>.wscenario` then puts the camera at the start of a battle behind the starting points of the new map; the clone
still has the places of its base map.

The toolkit clones each scenario only once. `CONTENT@CLONED` instead of the base scenario builds the zones after one scenario and
writes them into a clone of another one.

The game lists added maps in the order of their scenario names, and the toolkit (0.14.11) refuses renamed scenarios: choose base
scenarios whose names sort the way you want.

## State

| Map | Size | Bridges | Converted, imported, toolkit check | Seen in the game |
| --- | --- | --- | --- | --- |
| o4m2_elbe | 3x3 | 14 | yes | yes: models, light, houses, bridges with normal move. New routes for fast move not yet |
| e3_demo (scenario "Fulda Gap") | 4x4 | none | yes | loads. Building areas were at a wrong height, corrected version not tested yet |
| o1m4_borna | 3x3 | 4 | yes | not yet |
| o3m3_anvers (scenario "Blood River") | 3x3 | 17 | yes | not yet |
| o1m2_hanovre (scenario "Highway to Hell") | 3x3 | - | yes | not yet |
| o3m2_ramstein (scenario "Frontline") | 3x3 | none | yes | not yet |

Five AirLand Battle maps went through `finishalb` or the steps above; bridges and routes pass `eemap.py check`, none was seen in the game yet.

Zone points: EE gives every zone an income from 1 to 8. The conquest version of the scenario counts 1 for an income of 1 to 3 and 2 for 4 and more; the destruction and economy version keeps the EE income (`CONQUEST` in `tools/scen.py`).
The outline of a single site (a farm, a small factory) is 5000 units away from its houses (`room` in `tools/smooth.py`), so that the wide white line in the game lies beside them.

Known limits
- Only 3x3 and 4x4 maps (`SLOT` in `tools/convert.py`). Another size needs an AirLand map of that size as its place.
- `o2m3_petrikovice` keeps far-away corn field sheets and other meshes in one file; that is not solved.
- Special effects of EE maps (smoke, fires) are left out.
- The base scenario needs the same number of zones and starting points as the EE scenario.

`docs/FORMATS.md` explains the file formats and the rules found. `AGENTS.md` is the short version for an AI that continues the work.

License of the code: Apache 2.0. Not connected with Eugen Systems or with the author of the toolkit.

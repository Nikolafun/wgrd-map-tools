# For an AI that continues this work

Read README.md for the steps and docs/FORMATS.md for the formats first.

Rules
- The installed games are read-only. Never add a game file, a converted map, a texture, a mesh or an extracted table to this repository.
  A tool that needs a piece of the game reads it at run time from the user's own installation (example: `floor_fix.game_frame`).
- No personal paths in the code. Folders come from `config.json` (ignored by git) through `tools/settings.py`.
- Use the toolkit for everything it can do: importing, cloning and retargeting scenarios, checking, packing. These tools only change
  what it cannot. If a new toolkit version solves a step, remove the step here.
- Find things by name or by class and property (`N(...)`, `resources('...ndfbin')`), not by fixed offsets or numbers of one map.
- Work on a copy, verify, then copy back. `WMap.save` checks all sizes and checksums; do not write into a .wmap in another way.
- Compare with vanilla before inventing: measure a rule on several RD maps, then make the new map follow it (`ends.state` is an example).

Where things are
| File | Job |
| --- | --- |
| `eemap.py` | the only program, all commands |
| `tools/eefs.py`, `fmt.py`, `wmap.py` | reading EE, common formats, toolkit maps |
| `tools/convert.py`, `ee2alb.py` | EE -> AirLand |
| `tools/finish.py` | order of the repairs after the import, looks |
| `tools/floor_fix.py`, `floor.py` | bridge decks, water level |
| `tools/nav_fix.py`, `zones.py`, `gra.py`, `ends.py`, `swim.py`, `sim.py` | terrain codes, routes, bridge ends, swimming, a test drive |
| `tools/world.py`, `layout.py`, `smooth.py`, `area.py` | houses and roads of an EE map -> building areas |
| `tools/scen.py`, `scen_put.py` | EE scenario -> RD scenario, writing it into a .wscenario |
| `tools/alb.py`, `scen_sort.py` | AirLand Battle scenario -> RD scenario; order in the map list |

Checks after a change: `eemap.py finish` on a fresh import and once more on the result (the second run must change nothing important),
`eemap.py check` must show 0 changes beside a gate, 0 ground road points in gates and no damaged files, then the toolkit's validation.

Open: see "State" and "Known limits" in the README. Infantry in buildings and fast move over bridges need a test in the game.

# Wild Origins

A real-time strategy game for desktop browsers. Guide a handful of small creatures through ten ages, from a burrow in the grass to a civilization among the stars.

Play: https://spencer0.github.io/evolve-fable/

## Playing

| Input | Action |
| --- | --- |
| Left click / drag | Select one or many |
| Double click | Select all of a kind on screen |
| Right click | Send, gather, build, attack, board |
| W A S D / arrows / screen edge | Move the camera (Shift is faster) |
| Wheel | Zoom |
| Q E, or Alt + right drag | Turn the camera |
| Space or middle drag | Drag the map |
| M | Map |
| T | Knowledge, once there is a camp |
| B / G | Build / gather with the selection |
| 1..9 | Pick from the bar |
| Tab | Next idle member |
| H | Home |
| F | Jump to the selection |
| Ctrl + 0..9 to store, Alt + 0..9 to recall | Groups |
| R | Rotate a building before placing |
| P | Pause |
| Esc | Back / menu |

Each age ends when its path of knowledge is complete and five waystones are held. Everything else is yours to find.

The game saves on its own once a minute and when you leave.

## Running locally

No build step. Serve the folder with any static server:

```bash
python3 -m http.server 8080
```

Then open http://localhost:8080.

Add `?seed=1234` for a specific world.

## Layout

- `index.html` – two canvases: WebGL for the world, 2D for the hand-drawn interface
- `src/` – game code (ES modules, three.js from `vendor/`)
  - `data.js`, `techs.js` – species, creatures, buildings, resources, knowledge
  - `world.js` – terrain, biomes, fog, pathfinding
  - `game.js`, `units.js`, `mobs.js` – simulation
  - `render.js`, `terrain.js`, `cover.js`, `visuals.js`, `anim.js` – drawing and animation
  - `ui.js`, `input.js`, `audio.js`, `save.js`
- `assets/models/*.glb` – models, built with Blender from the scripts in `tools/blender/`
- `PROMPT.md` – the original brief

## Rebuilding the models

```bash
pip install bpy
cd tools/blender
python3 build_extra.py        # or any other build_*.py
```

Each script writes its pack to `assets/models/`. Pass a folder as the last argument to also render preview sheets there.

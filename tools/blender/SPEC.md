# Wild Origins — asset specification

All 3D assets are modelled procedurally with Blender's Python API using the
helpers in `tools/blender/wo.py`, and exported as `.glb` packs to
`assets/models/`. One script per pack: `tools/blender/build_<pack>.py` writes
`assets/models/<pack>.glb`. `tools/blender/sample.py` is a working example
(a character, a tree, a building) — read it and `wo.py` first.

Run a script: `python3 tools/blender/build_<pack>.py <preview_dir>`
(the `bpy` module is already installed for python3; ignore the Draco /
MeshOptimizer "not available" log lines).

## Look

Bright, chunky, rounded and readable from a high RTS camera — think Super Mario
Sunshine / Animal Crossing: saturated flat colours, big simple shapes, soft
bevels, exaggerated proportions (big heads, big eyes, fat limbs, oversized
roofs). No textures: colour comes only from flat materials (`mat()` and the
`PAL` palette in `wo.py`; add to the palette via hex strings where needed).
Use 2-3 tones per surface family (e.g. `leaf`, `leaf_dark`, `leaf_light`) to get
richness. Use `emit=` materials for anything that should glow (fire, lamps,
windows at night, neon, crystals, visors). Avoid tiny details that vanish at
distance; prefer a few bold, characterful shapes. Every model must look good
from above-front at ~35 degrees.

## Hard rules

* 1 unit = 1 metre-ish game unit. Z up. Front of every model faces **-Y**.
  Base on z = 0, centred on the origin (unless stated).
* Each model = one top-level empty made with `model("<id>", parts)`; the id is
  exactly the id listed below. Child node names matter — the game animates by
  name. Do not add extra nesting levels beyond what is described.
* Meshes only (no armatures, no animation, no textures, no UVs, no modifiers
  left unapplied). Keep object transforms as plain translations: use the
  helpers (`pivot`, `parent`) rather than rotating/scaling objects.
* Join small detail meshes into the named part they belong to with `join()`,
  so each model has few objects.
* Triangle budgets (whole model): characters <= 3500, mobs <= 3000,
  trees <= 900, plants/rocks <= 400, buildings <= 3500 (hubs <= 6000),
  props/tools/icons <= 350, vehicles <= 2500. Use low segment counts
  (8-14) on cylinders/spheres that are small.
* Sizes below are `footprint diameter x height` in units and must be respected
  within ~10% (the game uses them for placement and selection).
* Render previews with `preview()` (6-12 models per sheet), LOOK at the PNGs
  with the Read tool, and iterate until every model is clean, appealing and
  recognisable. Fix floating parts, intersecting faces showing through, wrong
  facing, missing named nodes.
* Finish by calling `export_pack("assets/models/<pack>.glb")` and check the
  printed size table.
* Only create/modify your own `build_<pack>.py` and `<pack>.glb` (previews go
  in the preview dir given on the command line, never in the repo). Do not run
  git commands.

## Node contracts

### Biped (characters, humanoid mobs)
```
<id>                 top-level empty
  body               torso mesh, origin at the hip centre
    head             origin at the neck; includes ears, hair, hat, eyes
    armL  armR       origin at the shoulder; rest pose hangs straight down.
                     armL is on +X (the character's left), armR on -X.
      handR          EMPTY, child of armR, at the right hand's grip point
    tail             optional, origin at the tail base
    carry            EMPTY, child of body: where a carried load sits
                     (just above the head for small species, upper back /
                     shoulder for tall ones)
    hero_*           optional meshes shown only on hero units (crown, cape,
                     headdress, pauldrons, halo...). Origin anywhere.
  legL  legR         children of the top-level empty; origin at the hip joint
```
Arms and legs must be straight in rest pose so they can swing around X.

### Quadruped / creature mobs
```
<id>
  body               origin at the centre of mass
    head             origin at the neck base (includes ears, horns, jaw)
    tail             optional, origin at the tail base
    wingL wingR      flying things, origin at the wing root, wings spread flat
  legFL legFR legBL legBR   children of the top-level empty, origin at the
                     top of each leg. Extra legs: legM1L, legM1R, legM2L...
```
Snake: `body` (chest segment) with `head` and a chain `seg1` (child of body)
-> `seg2` (child of seg1) -> ... each with origin at its front joint, laid out
straight along +Y. Machines may use `spin_*` children (rotors, radar) which
the game rotates about their local Z.

### Buildings
```
<id>
  p00_xxx p01_xxx ...   mesh parts in construction order (foundation first,
                        roof and ornaments last). 4-10 parts. Each part's
                        origin at its own base centre (`pivot_base`). The game
                        raises the parts one at a time as the building goes up.
  door                  EMPTY on the ground just outside the entrance (-Y side)
  smoke                 optional EMPTY at a chimney top
  fire                  optional EMPTY where a flame should burn
  muzzle                defence buildings: EMPTY where shots leave from
  beam                  optional EMPTY at the top of a beacon/antenna
```
Part name flags (anywhere in the part name after the number):
`spin` = game rotates it about its vertical axis (radar, turret head),
`roll` = game rotates it about its front-facing (Y) axis (windmill blades,
water wheel, mine wheel — put the origin on the axle with `pivot`),
`bob` = game floats it gently up and down (hovering crystals, rings).
Buildings face -Y (door at the front). Walls (`*wall`, `palisade`, `barrier`,
`fence`) are straight segments running along X, centred on the origin.

### Nature
Trees: `trunk` + `canopy0..n` (each canopy lump / frond its own object with a
centred origin, 3-7 of them; they scatter when the tree is felled).
Rocks and ore: `rock0..n` (3-5 chunks that together form the boulder; ore
nuggets/crystals joined into the chunks). Harvestable bushes: `bush` +
`berries` (the fruit as one separate object, hidden once picked).
Everything else: a single `main` mesh (plus `glow` objects if useful).

### Tools, resources, icons, vehicles
Tools: a single `main` mesh. Modelled upright: handle along +Z, grip point at
the origin, working end at the top, blade/edge facing -Y.
Resources / icons: a single `main` mesh sitting on z=0, bold silhouettes that
read at 48 px.
Vehicles: `hull` (everything static) plus optional `spin_*`/`roll_*` parts
(wheels are `roll_*` with origin on the axle, axle along X; propellers
`spin_*`), optional EMPTY `smoke`, EMPTY `seat` where passengers appear.
Vehicles face -Y. Ships: waterline at z = 0.

---

## Pack `chars` — the ten species (script: build_chars.py)

The player's people, one per age. Heights are standing heights. All use the
biped contract, with `handR`, `carry` and at least one `hero_*` accessory each.
They must read as one evolutionary line: same friendly face language (big
white eyes with dark pupils), warm palette early, cooler/luminous late.

| id | height | description |
|---|---|---|
| char_s1 | 0.32 | Scurrier: tiny shrew/tarsier-like proto-primate standing on hind legs, huge ears and eyes, pointy pink nose, big bushy striped tail, tan/cream fur |
| char_s2 | 0.62 | Monkey: small brown monkey, pale face and belly, round ears, long curled tail (like the sample, more polished) |
| char_s3 | 1.35 | Great Ape: gorilla — massive shoulders and very long thick arms reaching the knees, short bowed legs, dark grey-black fur, silver back, brow ridge. Width ~1.2 |
| char_s4 | 1.55 | Cavefolk: stocky human, wild dark hair, fur tunic over one shoulder, bare feet, bone necklace |
| char_s5 | 1.65 | Pioneer: wide-brim hat, shirt and suspenders/vest, boots, neckerchief |
| char_s6 | 1.65 | Machinist: flat cap, goggles on forehead, overalls with brass buttons, rolled sleeves, work gloves |
| char_s7 | 1.70 | Modern: hoodie or jacket, jeans, sneakers, short hair, headphones round the neck |
| char_s8 | 1.80 | Starborn: sleek white space suit with coloured panels, glowing cyan visor helmet, backpack unit |
| char_s9 | 1.85 | Synthetic: slender digital alien — dark smooth body with glowing circuit lines, floating screen-like head with a simple glowing face, slim limbs |
| char_s10 | 1.95 | Lyra Kin: luminous robed being — long flowing robe in white/gold (legs as two robe-covered columns so they can still stride), hood, glowing violet eyes, floating halo ring as hero accessory |

Hero accessories (`hero_*`): s1 leaf cape + tiny acorn-cap helmet; s2 feather
crest; s3 bone crown; s4 antler headdress + cape; s5 feathered officer hat +
sash; s6 top hat + epaulettes; s7 beret + medal vest; s8 golden shoulder fins;
s9 orbiting crown ring; s10 halo + shoulder mantle.

## Pack `mobs` — wildlife and enemies (script: build_mobs.py)

Size = body length x standing height unless stated. Faces must have
personality: predators look mean (angled brows, teeth), prey look gentle.

| id | size | description |
|---|---|---|
| mob_beetle | 0.35 x 0.2 | shiny purple stag beetle, 6 legs (legFL..legBR + legM1L/R), pincers |
| mob_crab | 0.5 x 0.3 | red-orange shore crab, big claws (armL/armR), 4 legs named as quadruped, stalk eyes |
| mob_snake | 1.6 long | green snake with yellow belly, snake contract with seg1..seg5, forked tongue |
| mob_hawk | 1.3 wingspan | brown hawk, hooked beak, wingL/wingR, tail fan |
| mob_rabbit | 0.4 x 0.35 | plump rabbit, long ears, cotton tail |
| mob_boar | 1.1 x 0.8 | bristly brown boar, tusks, mohawk bristles |
| mob_deer | 1.5 x 1.5 | tan deer with white spots and antlers |
| mob_wolf | 1.4 x 0.9 | grey wolf, bushy tail, snarl |
| mob_tiger | 2.2 x 1.1 | orange tiger with dark stripes (stripe bands as joined dark meshes), white muzzle |
| mob_bear | 2.2 x 1.5 | huge brown bear, hump, claws |
| mob_croc | 3.2 x 0.6 | green crocodile, long toothy snout, ridged back and tail |
| mob_mammoth | 4.0 x 3.2 | woolly mammoth, curved tusks, trunk (part of head), shaggy |
| mob_spider | 1.6 x 1.0 | giant dark spider with red markings, 8 legs (FL,FR,BL,BR,M1L,M1R,M2L,M2R), many eyes |
| mob_shark | 2.8 long | blue-grey shark, `body` + `tail`, tall dorsal fin; origin so z=0 is the waterline with the back/fin above |
| mob_golem | 2.2 x 2.8 | stone golem biped (biped contract, no handR needed) with mossy boulders for shoulders and glowing cyan eyes/cracks |
| mob_steamtank | 3.0 x 2.4 | riveted iron steam tank: `body`, `head` (turret with cannon), `roll_*` wheels, smokestack with EMPTY `smoke` |
| mob_warbot | 2.2 x 3.2 | modern bipedal war mech (biped contract: body, head sensor pod, armL/armR gun arms, legL/legR), olive and steel with red sensor glow |
| mob_drone | 1.2 x 0.6 | hovering quad drone: `body` + `spin_a..d` rotors, red glow eye; origin at the drone centre (game floats it) |
| mob_alien | 2.0 x 1.6 | alien crawler: purple-teal carapace, four clawed legs, glowing green eye cluster, mandibles |
| mob_wraith | 1.4 x 2.4 | void wraith: floating tattered dark robe tapering to a wisp (no legs), biped arms with long claws, glowing magenta eyes and core |
| mob_titan | 4.0 x 6.5 | colossal ancient guardian biped of stone and gold with glowing violet runes and a crown of spikes |
| amb_butterfly | 0.25 | `body` + `wingL`/`wingR`, bright colours |
| amb_bird | 0.4 | small songbird `body` + `wingL`/`wingR` |
| amb_fish | 0.4 | single `main` mesh, orange fish |

## Pack `nature` — world dressing and resource nodes (script: build_nature.py)

Trees (`trunk` + `canopy*`):
tree_oak 5x6.5 (round lush crown) · tree_pine 3.5x8.5 (stacked cones) ·
tree_palm 4x5.5 (curved trunk, fronds, coconuts) · tree_birch 3x6.5 (white
trunk, light leaves) · tree_jungle 7x11 (buttress roots, broad layered canopy,
hanging vines) · tree_dead 3x4.5 (bare grey branches, `canopy*` = branches) ·
tree_cherry 4.5x5.5 (pink blossom) · tree_giant 12x20 (ancient world-tree,
massive trunk with a hollow at the base) · tree_sapling 1x1.4 ·
tree_cactus 2x3.2 (saguaro, flower on top) · tree_snowpine 3.5x8 (pine with
snow caps) · tree_mushroom 4x4.5 (giant red-capped mushroom with spots) ·
tree_autumn 5x6 (orange/red oak) · tree_willow 6x6 (drooping teal strands)

Bushes / plants:
bush_berry 1.2x0.9 (`bush` + red `berries`) · bush_blue 1.2x0.9 (`bush` + blue
`berries`) · bush_plain 1.3x0.8 (`main`) · bush_fiber 1.2x1.5 (clump of tall
reeds/flax, `main`) · plant_mushrooms 0.6x0.35 · plant_flowers 0.7x0.4
(three flowers, mixed colours) · plant_fern 0.9x0.5 · plant_grass 0.6x0.45
(grass tuft) · plant_lily 0.9x0.1 (lily pads + flower; z=0 is the water
surface) · plant_cattail 0.6x1.4 · plant_twigs 0.6x0.15 (small pile of fallen
twigs) · plant_pebbles 0.6x0.15 (scatter of small pebbles) ·
plant_shells 0.5x0.15 (beach shells and a starfish)

Rocks / minerals (`rock0..n`):
rock_small 0.9x0.6 · rock_medium 1.8x1.3 · rock_large 3.4x2.6 ·
rock_mossy 2.2x1.6 · rock_flint 1.2x0.9 (dark sharp flint) ·
ore_copper 1.8x1.3 (orange nuggets) · ore_iron 1.8x1.4 (rusty bands) ·
ore_coal 1.8x1.3 (black glossy lumps) · ore_gold 1.6x1.2 ·
ore_crystal 2.2x2.6 (cluster of glowing cyan crystals on rock) ·
ore_aether 2x3 (floating violet glowing shards above a dark base; shards are
separate `bob_*` objects in addition to `rock*`) · clay_pit 2.4x0.4 (wet
orange clay mound with scoops) · oil_seep 2.6x0.4 (glossy black tar pool with
bubbles, dark rim)

Landmarks / interactables (single `main` unless noted; add `glow` objects
with emissive materials where it helps):
log_hollow 2.8x1.0 (fallen hollow log with moss and mushrooms) ·
termite_mound 1.4x1.9 (tall clay mound with holes) · anthill 0.7x0.35 ·
beehive 0.8x1.6 (hive hanging from a small branch on a post-like stump,
honey drips) · nest_eggs 0.7x0.35 (twig nest with three speckled eggs) ·
bones_pile 2x0.9 (large ribcage and skull) · cave_mouth 6x4.5 (rocky arch with
a black opening facing -Y, stalactites) · hot_spring 4x0.6 (ring of smooth
stones around pale turquoise water, EMPTY `smoke` in the centre) ·
geyser 2x0.8 (mineral cone, EMPTY `smoke`) · ruins_pillars 5x4.5 (three broken
ancient columns on a cracked dais) · ruins_arch 5x5 (ancient stone arch with
carvings, vines) · stone_circle 7x4 (ring of standing stones, one fallen) ·
statue_head 3x4.5 (giant weathered stone face half-buried) ·
monolith 2x6 (black slab with glowing cyan lines; lines are `glow`) ·
meteor 4x2 (dark crater rim with a glowing orange cracked rock) ·
crashed_probe 4x2.5 (half-buried white/gold space probe with a bent dish and
a blinking light `glow`) · shipwreck 9x4.5 (broken wooden hull on its side,
mast, torn sail) · burning_stump 1.4x1.6 (charred lightning-struck stump,
EMPTY `fire` on top, embers glow) · fish_spot 1.6x0.3 (ring ripple discs at
z=0 with two small fish arcing out) · tar_bones 3x1.2 (tar pit with a
mammoth skull sinking) · giant_skeleton 8x3 (huge ancient ribcage and spine) ·
waterfall_rock 4x5 (rock face with a flat blue water sheet `glow`-free, for
decoration) · coral 1.5x1.0 (pink/orange coral cluster for shallows) ·
driftwood 1.8x0.4 · ice_spire 2x4 (pale blue ice shard cluster) ·
lava_rock 2.4x1.6 (black rock with glowing orange cracks)

## Pack `props` — tools, resources, icons, vehicles (script: build_props.py)

Tools (`main`, upright, grip at origin; length = height):
tool_stick 0.35 · tool_stoneaxe 0.6 · tool_spear 1.6 (stone tip) ·
tool_club 0.7 · tool_hammer 0.6 (wood mallet / iron hammer) · tool_pick 0.8 ·
tool_axe 0.8 (iron axe) · tool_sword 1.0 · tool_bow 1.1 · tool_musket 1.3 ·
tool_wrench 0.6 · tool_rifle 1.0 · tool_blaster 0.7 (sci-fi, cyan glow) ·
tool_saber 1.2 (glowing energy blade, coloured hilt) · tool_staff 1.9 (Lyra
staff, gold with a floating violet glow crystal) · tool_shield 0.8 (round
wooden shield with boss; grip at centre back) · tool_basket 0.45 (woven,
handle on top is the grip) · tool_torch 0.6 (glow flame) · tool_brush 0.4 ·
tool_ladle 0.5 · tool_book 0.35 · tool_tablet 0.3 (glowing screen)

Resources (`main`, ~0.45 wide, on the ground; also carried on backs):
res_food (leaf with red berries and a nut) · res_meat (drumstick) ·
res_wood (three stacked logs) · res_stone (two grey blocks) ·
res_fiber (tied green-gold bundle) · res_hide (rolled brown pelt) ·
res_bone (crossed bones) · res_clay (two orange bricks) · res_ore (rock with
copper nuggets) · res_metal (stacked silver ingots) · res_coal (black lumps) ·
res_oil (dark barrel with a drip) · res_crystal (cyan glowing shard) ·
res_energy (yellow glowing power cell) · res_data (dark chip with neon green
traces) · res_aether (violet glowing orb in a gold cradle) ·
res_knowledge (rolled scroll with a red ribbon) · res_culture (painted mask) ·
res_meal (steaming bowl) · res_gear (small round shield over a short sword)

Icons (`main`, ~0.5, very bold and simple):
icon_gather (open hand-basket with berries) · icon_build (hammer crossed over
a plank) · icon_guard (kite shield with a star) · icon_hunt (crossed spear and
bone club) · icon_study (light bulb) · icon_cook (cooking pot over flames) ·
icon_art (painter's palette with brush) · icon_craft (anvil with hammer) ·
icon_evolve (double helix) · icon_hero (gold crown) · icon_explore (compass) ·
icon_board (anchor) · icon_launch (small rocket) · icon_rally (red pennant
flag on a pole) · icon_pop (simple bust: head and shoulders) ·
icon_skull · icon_star · icon_heart · icon_home (tiny house) ·
icon_upgrade (chunky green up-arrow) · icon_demolish (pickaxe over rubble) ·
icon_swim (wave) · icon_climb (ladder) · icon_fish (fish on a hook) ·
icon_farm (wheat sheaf) · icon_trade (two opposing arrows) ·
icon_port (lighthouse) · icon_time (hourglass) · icon_lock (padlock) ·
icon_question (chunky question mark)

Vehicles (length x height; see vehicle contract):
veh_raft 2.6x1.4 (lashed logs, small hide sail) · veh_sailship 7x7.5
(wooden hull, two masts, cream sails, flag) · veh_steamship 10x6 (iron hull,
funnel with `smoke`, paddle wheel `roll_*`) · veh_cargoship 14x6.5 (modern
hull, stacked colourful containers, bridge) · veh_rocket 3x12 (standing
white/red rocket with fins, window; origin at base; EMPTY `fire` under the
nozzle) · veh_saucer 6x2.5 (Synthetic disc ship, dark with neon rim
`spin_ring`) · veh_lightship 8x4 (Lyra vessel: gold-white crescent with
violet glowing sails) · veh_wagon 3.2x2 (covered wagon, 4 `roll_*` wheels,
drawn by one stout ox joined into `hull`) · veh_train 6.5x3.2 (steam
locomotive, red and black, `roll_*` wheels, `smoke`) · veh_truck 5.5x2.8
(cargo truck, blue cab, canvas back, `roll_*` wheels) · veh_hover 5.5x2
(Starborn hover hauler, white with cyan glow pads, no wheels)

Misc:
site_beacon 4.5x7.5 (ancient port beacon: ring of worn stone slabs around a
tall carved pillar topped by a large crystal; parts: `main` (stone), `crystal`
(pale grey-blue, NOT emissive — the game lights it), EMPTY `beam` at the
crystal tip) · prop_grave 0.9x0.8 (small earth mound with a standing stone and
a flower) · prop_egg 0.5x0.6 (large speckled egg) · prop_crate 0.8x0.8 ·
prop_dummy 0.8x1.8 (straw training dummy on a post) · prop_flag 0.6x2.4
(banner on a pole; `main`) · prop_scaffold 3x3 (simple wooden scaffold frame,
open inside) · proj_arrow 0.7 long (along -Y) · proj_rock 0.25 ·
proj_ball 0.25 (iron cannonball) · proj_bolt 0.6 long (glowing cyan bolt
along -Y) · fx_puff 1.0 (one soft white lumpy cloud puff) · fx_shard 0.3
(rough wood splinter) · fx_chip 0.25 (angular stone chip) · fx_leaf 0.25
(single leaf) · fx_star 0.4 (five-point star, yellow glow)

## Pack `bld_a` — buildings of ages 1-5 (script: build_bld_a.py)

footprint x height. See the building contract. Each age has its own material
language: age 1-3 primal (earth, leaves, twigs, raw stone, bone), age 4 tribal
(hide, logs, thatch, painted stones, skulls, bright feathers), age 5 pioneer
(sawn timber, stone chimneys, shingle roofs in red/blue, lanterns, flags).

Age 1 (built by 0.3-tall creatures — tiny!):
bld_burrow 2.4x1.1 hub: grassy earth mound with a dark round entrance, twigs
and pebbles, a little leaf flag ·
bld_nest 1.3x0.55 shelter: woven grass-and-leaf nest bowl with a leaf roof ·
bld_stash 1.3x0.7 storage: heap of seeds, nuts and berries under a big leaf ·
bld_cairn 1.1x1.5 port marker: stacked balanced stones with a feather and a
leaf pennant on a twig

Age 2:
bld_roost 3.8x3.6 hub: broad low stump with a woven branch platform, leaf
canopy roof, hanging fruit ·
bld_leafhut 2.2x1.6 shelter: dome of big overlapping leaves on bent branches ·
bld_lookout 1.8x4.6 defence: tall lashed poles with a small perch and leaf
shade, vine ladder (`muzzle` at the perch)

Age 3:
bld_den 5.8x3.6 hub: boulders and huge logs leaned into a cave-like den,
moss, bone trophy over the entrance ·
bld_leanto 3.4x2.3 shelter: log frame lean-to roofed with branches and leaves ·
bld_thornwall 3.6 long x1.3 wall: tangled thorny branches with sharpened
stakes ·
bld_knapping 3x1.3 workshop: flat work boulder with hammer-stones, flakes and
half-made hand axes, log seat ·
bld_elderstone 3.4x2.4 research: tall standing stone scratched with symbols,
ring of sitting stones, small offering pile

Age 4:
bld_camp 7.5x5.2 hub: big hide-covered great tent on mammoth tusks/poles,
painted patterns, central fire (`fire`), totem by the door ·
bld_hut 3.6x3 shelter: round wattle hut, shaggy conical thatch roof ·
bld_storehouse 4.2x3 storage: raised log platform with thatch roof, baskets,
hanging dried fish ·
bld_campfire 3x1.7 kitchen: stone-ring fire pit with a spit roast and clay
pots (`fire`, `smoke`) ·
bld_workbench 4.2x2.9 workshop: hide awning on poles over a heavy log bench
with tools, spear rack ·
bld_shaman 4.4x3.9 research: tall narrow hide tipi painted with stars and
animals, skull staff, glowing herb bowl ·
bld_totem 2x5.2 art: carved painted totem pole with wings on top, drum at
the base ·
bld_watchtower 2.8x6.6 defence: log tower with a roofed platform and a horn
(`muzzle`) ·
bld_palisade 4 long x2.5 wall: sharpened log wall ·
bld_ring 5.8x2.5 training: stone-edged sand circle with a straw dummy, weapon
rack, two torches (`fire`) ·
bld_dock 6.5x3 port: plank pier on posts running out toward -Y from a small
thatch shed at the back, mooring posts, fish rack. Deck at z = 0.6

Age 5:
bld_townhall 9x8.5 hub: two-storey timber hall with a bell tower, red shingle
roof, porch, flag ·
bld_cabin 4.4x3.7 shelter: log cabin, stone chimney (`smoke`), blue roof ·
bld_barn 5.8x5.2 storage: big red barn with white trim, hay loft ·
bld_bakery 4.8x4.6 kitchen: plaster cottage with a big brick oven chimney
(`smoke`), bread sign ·
bld_smithy 5.2x4.3 workshop: open-sided forge with glowing hearth (`fire`),
anvil, bellows, stone chimney (`smoke`) ·
bld_school 5.4x5.6 research: little red schoolhouse with a bell cupola ·
bld_bandstand 4.4x4.2 art: octagonal gazebo with a striped roof and bunting ·
bld_stonetower 3.4x8.6 defence: round stone watchtower with battlements and
a flag (`muzzle`) ·
bld_stonewall 4 long x2.9 wall: mortared stone wall with crenellations ·
bld_barracks 6.4x4.6 training: long timber hall with shields on the wall,
practice targets, banner ·
bld_harbor 9x6.2 port: stone-and-timber quay running toward -Y with a wooden
crane, lantern post (glow), crates and barrels, small harbour office. Deck
at z = 0.8 ·
bld_farm 7.2x2.6 farm: fenced plot with rows of golden wheat and green
crops, scarecrow, small tool shed ·
bld_wagondepot 6.8x4.3 transport: open stable/shed with hay, trough and a
signpost

## Pack `bld_b` — buildings of ages 6-7 (script: build_bld_b.py)

Age 6 industrial: red/brown brick, iron, slate roofs, brass, arched windows
(warm glow), smokestacks. Age 7 modern: concrete, glass (pale blue, slight
glow), steel, bright accent colours, antennas, solar panels.

Age 6:
bld_cityhall 10.5x13 hub: brick civic hall with a tall clock tower, columns,
steps, slate roof, flag ·
bld_tenement 5.2x7.6 shelter: three-storey brick rowhouse, lit windows,
chimney pots (`smoke`) ·
bld_warehouse 6.8x5.2 storage: brick warehouse with big arched doors, hoist ·
bld_cannery 5.8x6.2 kitchen: small brick factory with a tall thin stack
(`smoke`) and a fish sign ·
bld_factory 9x8.2 workshop: sawtooth-roof factory, two big smokestacks
(`smoke`), cog emblem (`roll_cog`) ·
bld_university 9x8.4 research: stone hall with columned portico and a green
copper dome ·
bld_gallery 6.8x6.2 art: elegant hall with a glass roof lantern, statues by
the door ·
bld_bastion 4.8x6.6 defence: squat star-shaped brick bastion with a big
rotating cannon (`spin_cannon`, `muzzle`) ·
bld_academy 7.4x6.2 training: military academy with a parade yard, cannon
ornament, flags ·
bld_steamharbor 10.5x8.2 port: brick-and-iron quay toward -Y, steam crane
(`spin_crane`), gas lamps, warehouse shed with stack (`smoke`). Deck z = 1.0 ·
bld_mine 6.8x7.6 extract: timber-and-iron pit head frame with a winding wheel
(`roll_wheel`), ore carts on a short track, spoil heap ·
bld_station 10.5x5.6 transport: railway station with a platform canopy, clock,
a stretch of track along X in front

Age 7:
bld_civic 11.5x20 hub: glass civic tower rising from a plaza podium, antenna
(`beam`), screen wall, trees in planters ·
bld_apartment 6.2x12 shelter: modern apartment block with coloured balconies
and a roof garden ·
bld_depot 7x5 storage: corrugated logistics shed with roller doors, stacked
pallets ·
bld_lab 8.4x7.2 research: white lab with a glass atrium and a rotating
radar/telescope dish (`spin_dish`) ·
bld_plant 9.4x8.2 workshop: modern fabrication plant, robot arm in a bay
(`spin_arm`), cooling units, single clean stack (`smoke`) ·
bld_greenhouse 7.2x4.2 farm: long glass greenhouse with green rows inside ·
bld_foodhall 6.4x5.2 kitchen: diner / food hall with a striped awning and a
big sign ·
bld_studio 7.2x6.4 art: broadcast studio with a tall red-white mast (`beam`),
satellite dish, marquee ·
bld_turret 3.8x5.2 defence: concrete bunker with an automated twin gun
(`spin_gun`, `muzzle`) ·
bld_barrier 4 long x2.3 wall: concrete barrier with wire and a hazard stripe ·
bld_containerport 11.5x10 port: concrete quay toward -Y with a tall gantry
crane, stacked colourful containers, floodlight mast. Deck z = 1.2 ·
bld_derrick 5.2x9.2 extract: oil derrick lattice tower with a nodding pump
jack (`roll_pump`) and a tank ·
bld_truckdepot 8.4x5.2 transport: garage with three bays, fuel pump, parked
forklift ·
bld_bootcamp 7.4x5 training: obstacle-course yard with a climbing wall,
tyres, a hut and a flag

## Pack `bld_c` — buildings of ages 8-10 (script: build_bld_c.py)

Age 8 Starborn: white ceramic hulls, rounded domes, cyan glow strips, orange
accents, landing lights. Age 9 Synthetic: dark slabs and floating geometry,
neon green/cyan/pink data lines, hovering parts (`bob`), impossible balance.
Age 10 Lyra Kin: white-gold flowing spires, crescent arcs, violet light,
floating rings and crystals (`bob`, `spin`), serene and sacred.

Age 8:
bld_nexus 12.5x14 hub: great white dome with a ring of cyan light, comms
spire (`beam`), four landing-light pylons ·
bld_habpod 5.8x5.2 shelter: clustered rounded habitat pods with round
windows (glow) on short legs ·
bld_vault 6.8x5.2 storage: armoured hex silo with a glowing door seam ·
bld_spire 6.2x16 research: slender research spire with stacked rotating
rings (`spin_ring*`) ·
bld_nanoforge 8.4x7.2 workshop: fabrication hall with a glowing assembly
cradle, robotic arms (`spin_arm`) ·
bld_biodome 8.4x6.2 farm/kitchen: glass geodesic dome with lush plants
inside ·
bld_holo 6.8x7.2 art: holo-theatre: curved stage shell projecting a big
translucent-looking glowing figure (`bob_holo`) ·
bld_laser 3.8x6.6 defence: laser turret on a pylon (`spin_head`, `muzzle`) ·
bld_fence 4 long x2.6 wall: two pylons joined by glowing cyan energy bars ·
bld_simchamber 7.4x6.2 training: hex chamber with a glowing grid dome ·
bld_launchpad 10.5x6.4 port: circular concrete-and-steel launch pad with
flame trench, service gantry tower at the back (+Y), floodlights; the centre
is left clear for veh_rocket. EMPTY `pad` at the pad centre ·
bld_reactor 7.8x8.2 extract: fusion reactor torus glowing orange-cyan with
coolant towers ·
bld_maglev 9.4x5.2 transport: sleek station arch over a raised glowing rail

Age 9:
bld_core 12.5x18 hub: colossal dark monolith split by a glowing seam, with
orbiting cubes (`spin_orbit`) and data lines ·
bld_lattice 5.8x8.2 shelter: open lattice of stacked floating cells (`bob`) ·
bld_cache 6.8x5.6 storage: dark cube cluster with green light joints ·
bld_mindcore 7.4x10.2 research: floating glowing brain-like polyhedron
(`bob_core`) in a cradle of dark arcs ·
bld_assembler 8.2x7.2 workshop: dark gantry with a printing beam (glow) and
half-printed object ·
bld_synthesizer 6.4x6.2 kitchen: matter synthesizer: ring of nozzles around a
glowing orb ·
bld_dronehive 4.4x7.2 defence: dark hive tower with glowing cells and a
rotating crown (`spin_crown`, `muzzle`) ·
bld_gridwall 4 long x2.8 wall: floating dark slabs linked by pink light ·
bld_warpgate 10.5x10.2 port: huge upright ring with a shimmering glowing
disc inside and stabiliser fins; EMPTY `pad` at ground centre in front ·
bld_harvester 7.4x7.2 extract: tripod harvester drilling a beam of light into
the ground (`spin_drill`) ·
bld_telepad 6.4x3.2 transport: low hex pad with a ring of light and three
floating prongs (`bob`) ·
bld_arena 7.6x6.2 training: floating hex platforms around a glowing duel
ring

Age 10:
bld_sanctum 14.5x22 hub: soaring white-gold sanctum of three crescent spires
around a great floating violet crystal (`bob_crystal`), ring halo
(`spin_halo`) ·
bld_lightspire 5.2x11.2 shelter: slim dwelling spire with glowing windows and
a floating cap ·
bld_reliquary 6.8x6.4 storage: gold-ribbed dome over glowing stores ·
bld_archive 8.4x12.2 research: open spiral archive tower with floating
luminous tablets (`spin_tablets`) ·
bld_resforge 8.4x8.2 workshop: resonance forge: great tuning-fork arms
around a floating molten light (`bob`) ·
bld_obelisk 3.8x10.2 defence: guardian obelisk with a floating glowing tip
(`bob_tip`, `muzzle`) ·
bld_lightwall 4 long x3 wall: gold posts with a violet light veil ·
bld_bladetemple 8.4x9.2 training: temple with a crescent roof and crossed
light blades emblem ·
bld_starharbor 12.5x12.2 port: raised crescent dock of white-gold with
glowing berth rings; EMPTY `pad` at the berth centre ·
bld_aetherwell 7.4x8.2 extract: circular well with a rising column of violet
light and orbiting shards (`spin_shards`) ·
bld_choir 6.4x8.2 art: resonance harp — tall crescent strung with light,
floating notes (`bob`) ·
bld_garden 7.4x5 farm/kitchen: floating terraces of glowing flora

// Static game data: ages / species, resources, world nodes, mobs, buildings,
// discoveries. The tech tree lives in techs.js.

export const WORLD_SIZE = 4096;

// ------------------------------------------------------------------ ages --
// One species per age. Stats are for an ordinary adult.
export const SPECIES = [
  null,
  { id: 1, name: 'Scurrier', plural: 'Scurriers', model: 'char_s1', h: 0.32, speed: 3.0, hp: 9, atk: 2, def: 0, carry: 3, life: 520, vision: 26, appetite: 1.6, zoomMax: 75, sel: 0.28 },
  { id: 2, name: 'Monkey', plural: 'Monkeys', model: 'char_s2', h: 0.62, speed: 3.6, hp: 24, atk: 5, def: 0, carry: 6, life: 620, vision: 34, appetite: 2.2, zoomMax: 95, sel: 0.4 },
  { id: 3, name: 'Great Ape', plural: 'Great Apes', model: 'char_s3', h: 1.35, speed: 3.9, hp: 75, atk: 15, def: 2, carry: 14, life: 720, vision: 40, appetite: 3.2, zoomMax: 120, sel: 0.8 },
  { id: 4, name: 'Cavefolk', plural: 'Cavefolk', model: 'char_s4', h: 1.55, speed: 4.2, hp: 105, atk: 22, def: 3, carry: 18, life: 820, vision: 46, appetite: 3.4, zoomMax: 150, sel: 0.7 },
  { id: 5, name: 'Pioneer', plural: 'Pioneers', model: 'char_s5', h: 1.65, speed: 4.5, hp: 160, atk: 34, def: 6, carry: 24, life: 920, vision: 52, appetite: 3.6, zoomMax: 180, sel: 0.7 },
  { id: 6, name: 'Machinist', plural: 'Machinists', model: 'char_s6', h: 1.65, speed: 4.8, hp: 230, atk: 52, def: 10, carry: 32, life: 1020, vision: 58, appetite: 3.8, zoomMax: 205, sel: 0.7 },
  { id: 7, name: 'Modern', plural: 'Moderns', model: 'char_s7', h: 1.7, speed: 5.2, hp: 330, atk: 78, def: 16, carry: 42, life: 1140, vision: 64, appetite: 4.0, zoomMax: 230, sel: 0.7 },
  { id: 8, name: 'Starborn', plural: 'Starborn', model: 'char_s8', h: 1.8, speed: 5.8, hp: 480, atk: 115, def: 26, carry: 56, life: 1280, vision: 72, appetite: 4.2, zoomMax: 250, sel: 0.75 },
  { id: 9, name: 'Synthetic', plural: 'Synthetics', model: 'char_s9', h: 1.85, speed: 6.4, hp: 700, atk: 170, def: 40, carry: 72, life: 1450, vision: 80, appetite: 4.4, zoomMax: 265, sel: 0.75 },
  { id: 10, name: 'Lyra Kin', plural: 'Lyra Kin', model: 'char_s10', h: 1.95, speed: 7.0, hp: 1000, atk: 250, def: 60, carry: 90, life: 1700, vision: 90, appetite: 4.6, zoomMax: 280, sel: 0.8 },
];
export const MAX_AGE = 10;

// Tool shown in the right hand per species and activity.
export const TOOLS = {
  fight: [null, null, 'tool_stick', 'tool_club', 'tool_spear', 'tool_sword', 'tool_musket', 'tool_rifle', 'tool_blaster', 'tool_blaster', 'tool_saber'],
  chop: [null, null, null, null, 'tool_stoneaxe', 'tool_axe', 'tool_axe', 'tool_axe', 'tool_blaster', 'tool_tablet', 'tool_staff'],
  mine: [null, null, null, null, 'tool_stoneaxe', 'tool_pick', 'tool_pick', 'tool_pick', 'tool_blaster', 'tool_tablet', 'tool_staff'],
  build: [null, null, null, null, 'tool_hammer', 'tool_hammer', 'tool_wrench', 'tool_wrench', 'tool_tablet', 'tool_tablet', 'tool_staff'],
  forage: [null, null, null, null, 'tool_basket', 'tool_basket', 'tool_basket', 'tool_basket', 'tool_tablet', 'tool_tablet', 'tool_staff'],
  study: [null, null, null, null, 'tool_brush', 'tool_book', 'tool_book', 'tool_tablet', 'tool_tablet', 'tool_tablet', 'tool_staff'],
  cook: [null, null, null, null, 'tool_ladle', 'tool_ladle', 'tool_ladle', 'tool_ladle', 'tool_tablet', 'tool_tablet', 'tool_staff'],
  art: [null, null, null, null, 'tool_brush', 'tool_brush', 'tool_brush', 'tool_brush', 'tool_tablet', 'tool_tablet', 'tool_staff'],
  craft: [null, null, null, 'tool_club', 'tool_hammer', 'tool_hammer', 'tool_wrench', 'tool_wrench', 'tool_tablet', 'tool_tablet', 'tool_staff'],
  guard: [null, null, 'tool_stick', 'tool_club', 'tool_spear', 'tool_sword', 'tool_musket', 'tool_rifle', 'tool_blaster', 'tool_blaster', 'tool_saber'],
};

// ------------------------------------------------------------- resources --
export const RES = {
  food: { n: 'Food', icon: 'res_food' },
  wood: { n: 'Wood', icon: 'res_wood' },
  stone: { n: 'Stone', icon: 'res_stone' },
  fiber: { n: 'Fiber', icon: 'res_fiber' },
  hide: { n: 'Hide', icon: 'res_hide' },
  bone: { n: 'Bone', icon: 'res_bone' },
  clay: { n: 'Clay', icon: 'res_clay' },
  metal: { n: 'Metal', icon: 'res_metal' },
  coal: { n: 'Coal', icon: 'res_coal' },
  oil: { n: 'Oil', icon: 'res_oil' },
  crystal: { n: 'Crystal', icon: 'res_crystal' },
  energy: { n: 'Energy', icon: 'res_energy' },
  data: { n: 'Data', icon: 'res_data' },
  aether: { n: 'Aether', icon: 'res_aether' },
  meal: { n: 'Meals', icon: 'res_meal' },
  gear: { n: 'Gear', icon: 'res_gear' },
  knowledge: { n: 'Knowledge', icon: 'res_knowledge', global: true },
  culture: { n: 'Culture', icon: 'res_culture', global: true },
};
export const RES_ORDER = Object.keys(RES);

// ----------------------------------------------------------------- nodes --
// World objects placed by world generation. `res` nodes can be gathered;
// `look` nodes are landmarks that can be investigated for a discovery.
//  sp: [min,max] species able to work it; need: ability flag required;
//  amt: total yield; t: seconds of work per carried load; regrow: seconds;
//  r: collision / interaction radius; anim: work animation.
const N = (o) => o;
export const NODES = {
  // --- forage
  plant_twigs: N({ model: 'plant_twigs', n: 'Twigs', res: 'wood', amt: 8, t: 2.2, sp: [1, 10], r: 0.3, anim: 'forage', regrow: 260, disc: 'twigs', soft: true }),
  plant_pebbles: N({ model: 'plant_pebbles', n: 'Pebbles', res: 'stone', amt: 8, t: 2.4, sp: [2, 10], r: 0.3, anim: 'forage', regrow: 400, disc: 'pebbles', soft: true }),
  bush_berry: N({ model: 'bush_berry', n: 'Berry Bush', res: 'food', amt: 36, t: 2.4, sp: [1, 10], r: 0.55, anim: 'forage', regrow: 170, berries: true }),
  bush_blue: N({ model: 'bush_blue', n: 'Blueberry Bush', res: 'food', amt: 44, t: 2.4, sp: [1, 10], r: 0.55, anim: 'forage', regrow: 190, berries: true }),
  plant_mushrooms: N({ model: 'plant_mushrooms', n: 'Mushrooms', res: 'food', amt: 10, t: 2.0, sp: [1, 10], r: 0.3, anim: 'forage', regrow: 300, disc: 'mushroom', soft: true }),
  anthill: N({ model: 'anthill', n: 'Anthill', res: 'food', amt: 22, t: 2.6, sp: [1, 2], r: 0.35, anim: 'dig', regrow: 240, disc: 'grubs' }),
  termite_mound: N({ model: 'termite_mound', n: 'Termite Mound', res: 'food', amt: 90, t: 3.0, sp: [2, 3], r: 0.7, anim: 'dig', regrow: 420, disc: 'tooluse' }),
  nest_eggs: N({ model: 'nest_eggs', n: 'Nest', res: 'food', amt: 14, t: 2.5, sp: [1, 10], r: 0.35, anim: 'forage', regrow: 500, disc: 'eggs', soft: true }),
  beehive: N({ model: 'beehive', n: 'Beehive', res: 'food', amt: 60, t: 3.2, sp: [2, 10], r: 0.45, anim: 'forage', regrow: 480, disc: 'honey', sting: 1 }),
  bush_fiber: N({ model: 'bush_fiber', n: 'Reeds', res: 'fiber', amt: 30, t: 2.6, sp: [2, 10], r: 0.5, anim: 'forage', regrow: 220 }),
  plant_cattail: N({ model: 'plant_cattail', n: 'Cattails', res: 'fiber', amt: 14, t: 2.4, sp: [2, 10], r: 0.3, anim: 'forage', regrow: 220, soft: true }),
  fish_spot: N({ model: 'fish_spot', n: 'Fishing Spot', res: 'food', amt: 140, t: 3.4, sp: [4, 10], need: 'fish', r: 0.8, anim: 'fish', regrow: 260, water: true, disc: 'fish' }),
  // --- trees (wood; monkeys may climb any tree, fruit trees feed them)
  tree_oak: N({ model: 'tree_oak', n: 'Oak', res: 'wood', amt: 90, t: 3.6, sp: [3, 10], need: 'fell', r: 0.55, anim: 'chop', tree: true, regrow: 900 }),
  tree_pine: N({ model: 'tree_pine', n: 'Pine', res: 'wood', amt: 110, t: 3.6, sp: [3, 10], need: 'fell', r: 0.5, anim: 'chop', tree: true, regrow: 900 }),
  tree_palm: N({ model: 'tree_palm', n: 'Palm', res: 'wood', amt: 60, t: 3.4, sp: [3, 10], need: 'fell', r: 0.4, anim: 'chop', tree: true, fruit: 30, regrow: 900 }),
  tree_birch: N({ model: 'tree_birch', n: 'Birch', res: 'wood', amt: 70, t: 3.2, sp: [3, 10], need: 'fell', r: 0.4, anim: 'chop', tree: true, regrow: 800 }),
  tree_jungle: N({ model: 'tree_jungle', n: 'Jungle Tree', res: 'wood', amt: 220, t: 3.8, sp: [4, 10], need: 'chop', r: 1.1, anim: 'chop', tree: true, fruit: 50, regrow: 1400 }),
  tree_dead: N({ model: 'tree_dead', n: 'Dead Tree', res: 'wood', amt: 40, t: 3.0, sp: [3, 10], need: 'fell', r: 0.4, anim: 'chop', tree: true, regrow: 0 }),
  tree_cherry: N({ model: 'tree_cherry', n: 'Cherry Tree', res: 'wood', amt: 70, t: 3.4, sp: [3, 10], need: 'fell', r: 0.5, anim: 'chop', tree: true, fruit: 40, regrow: 900 }),
  tree_autumn: N({ model: 'tree_autumn', n: 'Maple', res: 'wood', amt: 90, t: 3.6, sp: [3, 10], need: 'fell', r: 0.55, anim: 'chop', tree: true, regrow: 900 }),
  tree_willow: N({ model: 'tree_willow', n: 'Willow', res: 'wood', amt: 100, t: 3.6, sp: [3, 10], need: 'fell', r: 0.6, anim: 'chop', tree: true, regrow: 900 }),
  tree_snowpine: N({ model: 'tree_snowpine', n: 'Snow Pine', res: 'wood', amt: 110, t: 3.6, sp: [3, 10], need: 'fell', r: 0.5, anim: 'chop', tree: true, regrow: 1000 }),
  tree_cactus: N({ model: 'tree_cactus', n: 'Cactus', res: 'fiber', amt: 50, t: 3.4, sp: [4, 10], need: 'chop', r: 0.45, anim: 'chop', tree: true, regrow: 1000 }),
  tree_mushroom: N({ model: 'tree_mushroom', n: 'Giant Mushroom', res: 'food', amt: 160, t: 3.4, sp: [4, 10], need: 'chop', r: 0.6, anim: 'chop', tree: true, regrow: 1000 }),
  tree_sapling: N({ model: 'tree_sapling', n: 'Sapling', res: 'wood', amt: 12, t: 2.6, sp: [2, 10], r: 0.2, anim: 'forage', tree: true, regrow: 500, soft: true }),
  tree_giant: N({ model: 'tree_giant', n: 'Ancient Tree', look: 'greattree', r: 4.5, sp: [1, 10], tree: true, climbOnly: true }),
  // --- rock / minerals
  rock_small: N({ model: 'rock_small', n: 'Stone', res: 'stone', amt: 30, t: 3.2, sp: [3, 10], need: 'smash', r: 0.45, anim: 'mine', rock: true }),
  rock_medium: N({ model: 'rock_medium', n: 'Boulder', res: 'stone', amt: 110, t: 3.4, sp: [3, 10], need: 'smash', r: 0.9, anim: 'mine', rock: true }),
  rock_large: N({ model: 'rock_large', n: 'Great Boulder', res: 'stone', amt: 320, t: 3.6, sp: [4, 10], need: 'quarry', r: 1.7, anim: 'mine', rock: true }),
  rock_mossy: N({ model: 'rock_mossy', n: 'Mossy Boulder', res: 'stone', amt: 140, t: 3.4, sp: [3, 10], need: 'smash', r: 1.1, anim: 'mine', rock: true }),
  rock_flint: N({ model: 'rock_flint', n: 'Flint', res: 'stone', amt: 50, t: 3.2, sp: [3, 10], r: 0.6, anim: 'mine', rock: true, disc: 'flint' }),
  clay_pit: N({ model: 'clay_pit', n: 'Clay Pit', res: 'clay', amt: 260, t: 3.2, sp: [4, 10], r: 1.2, anim: 'dig', disc: 'clay', flat: true }),
  ore_copper: N({ model: 'ore_copper', n: 'Copper Vein', res: 'metal', amt: 220, t: 4.0, sp: [4, 10], need: 'mine', r: 0.9, anim: 'mine', rock: true, see: 'ore' }),
  ore_iron: N({ model: 'ore_iron', n: 'Iron Vein', res: 'metal', amt: 320, t: 4.0, sp: [5, 10], need: 'mine', r: 0.9, anim: 'mine', rock: true, see: 'ore' }),
  ore_coal: N({ model: 'ore_coal', n: 'Coal Seam', res: 'coal', amt: 400, t: 3.8, sp: [5, 10], need: 'coal', r: 0.9, anim: 'mine', rock: true, see: 'coal' }),
  ore_gold: N({ model: 'ore_gold', n: 'Gold Vein', res: 'metal', amt: 160, t: 4.2, sp: [5, 10], need: 'mine', r: 0.8, anim: 'mine', rock: true, see: 'gold', bonus: 'culture' }),
  ore_crystal: N({ model: 'ore_crystal', n: 'Crystal Cluster', res: 'crystal', amt: 420, t: 4.0, sp: [7, 10], need: 'crystal', r: 1.1, anim: 'mine', rock: true, see: 'crystal' }),
  ore_aether: N({ model: 'ore_aether', n: 'Aether Bloom', res: 'aether', amt: 500, t: 4.0, sp: [9, 10], need: 'aether', r: 1.0, anim: 'mine', rock: true, see: 'aether' }),
  oil_seep: N({ model: 'oil_seep', n: 'Oil Seep', res: 'oil', amt: 900, t: 4.0, sp: [7, 10], need: 'oil', r: 1.3, anim: 'dig', see: 'tar', flat: true }),
  // --- landmarks to investigate
  log_hollow: N({ model: 'log_hollow', n: 'Hollow Log', look: 'hollow', sp: [1, 2], r: 1.3 }),
  cave_mouth: N({ model: 'cave_mouth', n: 'Cave', look: 'cave', sp: [1, 10], r: 3.0 }),
  hot_spring: N({ model: 'hot_spring', n: 'Hot Spring', look: 'hotspring', sp: [1, 10], r: 2.0, flat: true, heal: true }),
  geyser: N({ model: 'geyser', n: 'Geyser', look: 'geyser', sp: [3, 10], r: 1.0, flat: true }),
  ruins_pillars: N({ model: 'ruins_pillars', n: 'Old Pillars', look: 'ruins', sp: [3, 10], r: 2.5 }),
  ruins_arch: N({ model: 'ruins_arch', n: 'Old Arch', look: 'ruins', sp: [3, 10], r: 2.5 }),
  stone_circle: N({ model: 'stone_circle', n: 'Standing Stones', look: 'stars', sp: [3, 10], r: 3.5, night: true }),
  statue_head: N({ model: 'statue_head', n: 'Stone Face', look: 'statue', sp: [4, 10], r: 1.6 }),
  monolith: N({ model: 'monolith', n: 'Monolith', look: 'monolith', sp: [7, 10], r: 1.2 }),
  meteor: N({ model: 'meteor', n: 'Fallen Star', look: 'meteor', sp: [5, 10], r: 2.0 }),
  crashed_probe: N({ model: 'crashed_probe', n: 'Wreckage', look: 'probe', sp: [6, 10], r: 2.0 }),
  shipwreck: N({ model: 'shipwreck', n: 'Shipwreck', look: 'wreck', sp: [3, 10], r: 4.0 }),
  burning_stump: N({ model: 'burning_stump', n: 'Burning Stump', look: 'fire', sp: [3, 10], r: 0.8, fire: true }),
  bones_pile: N({ model: 'bones_pile', n: 'Old Bones', look: 'bones', sp: [2, 10], r: 1.0 }),
  giant_skeleton: N({ model: 'giant_skeleton', n: 'Giant Bones', look: 'fossil', sp: [4, 10], r: 3.5 }),
  tar_bones: N({ model: 'tar_bones', n: 'Tar Pit', look: 'tar', sp: [5, 10], r: 1.5, flat: true }),
  ice_spire: N({ model: 'ice_spire', n: 'Ice Spire', look: 'ice', sp: [3, 10], r: 1.0 }),
  lava_rock: N({ model: 'lava_rock', n: 'Lava Rock', look: 'lava', sp: [4, 10], r: 1.2 }),
  waterfall_rock: N({ model: 'waterfall_rock', n: 'Falls', look: 'falls', sp: [1, 10], r: 2.0 }),
  // --- decoration (never interactive)
  bush_plain: N({ model: 'bush_plain', deco: true, r: 0.5 }),
  plant_flowers: N({ model: 'plant_flowers', deco: true, r: 0, soft: true }),
  plant_fern: N({ model: 'plant_fern', deco: true, r: 0, soft: true }),
  plant_grass: N({ model: 'plant_grass', deco: true, r: 0, soft: true }),
  plant_lily: N({ model: 'plant_lily', deco: true, r: 0, water: true, soft: true }),
  plant_shells: N({ model: 'plant_shells', deco: true, r: 0, soft: true }),
  coral: N({ model: 'coral', deco: true, r: 0, water: true, under: true }),
  driftwood: N({ model: 'driftwood', n: 'Driftwood', res: 'wood', amt: 16, t: 2.4, sp: [2, 10], r: 0.5, anim: 'forage', regrow: 600, soft: true }),
};
export const NODE_IDS = Object.keys(NODES);
NODE_IDS.forEach((id, i) => { NODES[id].id = id; NODES[id].idx = i; });

// ------------------------------------------------------------------ mobs --
// lvl: the age at which one adult is roughly its match. kind: prey flees,
// neutral fights back, hunter attacks on sight. tags feed discoveries.
export const MOBS = {
  beetle: { model: 'mob_beetle', n: 'Stag Beetle', lvl: 1, hp: 11, atk: 2, def: 0, speed: 1.6, kind: 'neutral', tags: ['bug'], drop: { food: 7 }, r: 0.2, aggro: 0 },
  crab: { model: 'mob_crab', n: 'Shore Crab', lvl: 1, hp: 14, atk: 3, def: 1, speed: 2.0, kind: 'hunter', tags: ['shell'], drop: { food: 8 }, r: 0.28, aggro: 4 },
  rabbit: { model: 'mob_rabbit', n: 'Rabbit', lvl: 1, hp: 9, atk: 1, def: 0, speed: 5.2, kind: 'prey', tags: ['furry'], drop: { food: 9, hide: 1 }, r: 0.22, aggro: 7 },
  snake: { model: 'mob_snake', n: 'Viper', lvl: 2, hp: 30, atk: 7, def: 0, speed: 3.0, kind: 'hunter', tags: ['scaly'], drop: { food: 10 }, r: 0.4, aggro: 7 },
  hawk: { model: 'mob_hawk', n: 'Hawk', lvl: 2, hp: 22, atk: 6, def: 0, speed: 8.0, kind: 'hunter', tags: ['feather'], drop: { food: 8 }, r: 0.4, aggro: 30, fly: 9, preyMax: 2 },
  boar: { model: 'mob_boar', n: 'Boar', lvl: 3, hp: 80, atk: 13, def: 2, speed: 4.6, kind: 'neutral', tags: ['furry'], drop: { food: 34, hide: 2, bone: 2 }, r: 0.55, aggro: 5 },
  deer: { model: 'mob_deer', n: 'Deer', lvl: 3, hp: 55, atk: 6, def: 0, speed: 6.2, kind: 'prey', tags: ['furry'], drop: { food: 40, hide: 3, bone: 2 }, r: 0.6, aggro: 12 },
  wolf: { model: 'mob_wolf', n: 'Wolf', lvl: 3, hp: 65, atk: 15, def: 1, speed: 5.4, kind: 'hunter', tags: ['furry'], drop: { food: 18, hide: 2, bone: 1 }, r: 0.55, aggro: 16 },
  tiger: { model: 'mob_tiger', n: 'Tiger', lvl: 4, hp: 170, atk: 30, def: 3, speed: 6.0, kind: 'hunter', tags: ['furry', 'big'], drop: { food: 50, hide: 5, bone: 3 }, r: 0.8, aggro: 18 },
  bear: { model: 'mob_bear', n: 'Bear', lvl: 5, hp: 260, atk: 36, def: 5, speed: 4.6, kind: 'hunter', tags: ['furry', 'big'], drop: { food: 80, hide: 6, bone: 4 }, r: 0.95, aggro: 13 },
  croc: { model: 'mob_croc', n: 'Crocodile', lvl: 4, hp: 190, atk: 32, def: 6, speed: 3.6, kind: 'hunter', tags: ['scaly', 'big'], drop: { food: 60, hide: 4, bone: 3 }, r: 1.0, aggro: 10, swim: true },
  mammoth: { model: 'mob_mammoth', n: 'Mammoth', lvl: 5, hp: 560, atk: 48, def: 8, speed: 3.4, kind: 'neutral', tags: ['furry', 'big', 'giant'], drop: { food: 200, hide: 12, bone: 12 }, r: 1.7, aggro: 6 },
  spider: { model: 'mob_spider', n: 'Great Spider', lvl: 5, hp: 220, atk: 44, def: 4, speed: 5.0, kind: 'hunter', tags: ['bug', 'big'], drop: { food: 30, fiber: 10 }, r: 0.8, aggro: 15 },
  shark: { model: 'mob_shark', n: 'Shark', lvl: 5, hp: 240, atk: 46, def: 4, speed: 6.0, kind: 'hunter', tags: ['scaly'], drop: { food: 70 }, r: 1.0, aggro: 14, aquatic: true },
  golem: { model: 'mob_golem', n: 'Stone Guardian', lvl: 6, hp: 520, atk: 62, def: 14, speed: 2.8, kind: 'hunter', tags: ['stone'], drop: { stone: 60 }, r: 1.0, aggro: 16 },
  steamtank: { model: 'mob_steamtank', n: 'Steam Crawler', lvl: 6, hp: 700, atk: 86, def: 20, speed: 3.2, kind: 'hunter', tags: ['machine'], drop: { metal: 40, coal: 20 }, r: 1.4, aggro: 24, ranged: 16, proj: 'proj_ball' },
  warbot: { model: 'mob_warbot', n: 'War Walker', lvl: 7, hp: 1000, atk: 125, def: 30, speed: 4.2, kind: 'hunter', tags: ['machine'], drop: { metal: 60, oil: 20 }, r: 1.1, aggro: 26, ranged: 18, proj: 'proj_bolt' },
  drone: { model: 'mob_drone', n: 'Hunter Drone', lvl: 7, hp: 320, atk: 92, def: 10, speed: 8.5, kind: 'hunter', tags: ['machine'], drop: { metal: 20 }, r: 0.6, aggro: 30, fly: 4, ranged: 14, proj: 'proj_bolt' },
  alien: { model: 'mob_alien', n: 'Carapace', lvl: 8, hp: 1500, atk: 180, def: 44, speed: 5.6, kind: 'hunter', tags: ['alien', 'big'], drop: { crystal: 30, food: 60 }, r: 1.0, aggro: 22 },
  wraith: { model: 'mob_wraith', n: 'Void Wraith', lvl: 9, hp: 2100, atk: 260, def: 60, speed: 6.4, kind: 'hunter', tags: ['void'], drop: { data: 30 }, r: 0.7, aggro: 24, fly: 0.4 },
  titan: { model: 'mob_titan', n: 'Ancient Titan', lvl: 10, hp: 9000, atk: 420, def: 110, speed: 3.6, kind: 'hunter', tags: ['stone', 'giant'], drop: { aether: 80 }, r: 2.0, aggro: 26 },
  raider: { model: null, n: 'Raider', lvl: 0, hp: 0, atk: 0, def: 0, speed: 0, kind: 'hunter', tags: ['raider'], drop: { food: 10, gear: 1 }, r: 0.4, aggro: 24, biped: true },
};
Object.keys(MOBS).forEach((id) => { MOBS[id].id = id; });

// Wildlife per biome: [mob id, weight]. Level bands pick which are allowed.
export const WILDLIFE = {
  meadow: [['beetle', 5], ['rabbit', 4], ['snake', 1.6], ['boar', 1.5], ['deer', 2], ['wolf', 1.2], ['hawk', 0.8]],
  forest: [['beetle', 3], ['rabbit', 2], ['boar', 3], ['deer', 3], ['wolf', 3], ['bear', 1.5], ['snake', 1.5], ['spider', 1]],
  jungle: [['snake', 4], ['boar', 2], ['tiger', 3], ['spider', 3], ['croc', 2], ['beetle', 2]],
  beach: [['crab', 6], ['croc', 1.2], ['rabbit', 1]],
  desert: [['snake', 4], ['beetle', 3], ['spider', 2], ['golem', 0.6], ['hawk', 1.5]],
  swamp: [['croc', 4], ['snake', 3], ['spider', 2], ['beetle', 2]],
  snow: [['wolf', 4], ['bear', 3], ['mammoth', 2.5], ['deer', 2], ['rabbit', 2]],
  mountain: [['hawk', 3], ['wolf', 2], ['bear', 2], ['golem', 1.5]],
  autumn: [['deer', 4], ['boar', 3], ['wolf', 3], ['bear', 2], ['rabbit', 3]],
  ember: [['golem', 4], ['spider', 3], ['steamtank', 1.2], ['snake', 2]],
  shroom: [['spider', 5], ['beetle', 4], ['alien', 0.6], ['snake', 2]],
  crystal: [['golem', 3], ['drone', 2], ['alien', 2.5], ['warbot', 1]],
  storm: [['drone', 3], ['warbot', 2.5], ['golem', 2], ['wolf', 1]],
};

// Raid parties by age: list of options, each a list of [mob, count].
export const RAIDS = [
  null,
  [[['beetle', 3]], [['crab', 3]], [['snake', 1]], [['hawk', 1], ['beetle', 2]]],
  [[['snake', 2]], [['boar', 1], ['snake', 1]], [['wolf', 1]], [['hawk', 2]]],
  [[['wolf', 3]], [['tiger', 1]], [['boar', 3]], [['wolf', 2], ['snake', 2]]],
  [[['raider', 4]], [['tiger', 2]], [['bear', 1], ['wolf', 2]], [['raider', 3], ['wolf', 2]]],
  [[['raider', 6]], [['bear', 2]], [['spider', 3]], [['raider', 4], ['bear', 1]]],
  [[['raider', 6], ['steamtank', 1]], [['golem', 2]], [['steamtank', 2]], [['raider', 9]]],
  [[['warbot', 2]], [['drone', 4]], [['raider', 8], ['warbot', 1]], [['drone', 3], ['steamtank', 2]]],
  [[['alien', 2], ['drone', 3]], [['alien', 3]], [['warbot', 3], ['drone', 3]]],
  [[['wraith', 2], ['alien', 2]], [['wraith', 3]], [['alien', 4], ['drone', 4]]],
  [[['wraith', 4]], [['titan', 1]], [['wraith', 3], ['alien', 3]]],
];

// Guardians of each age's port sites.
export const GUARDIANS = [
  null,
  [['beetle', 2], ['crab', 1]],
  [['snake', 2], ['boar', 1]],
  [['wolf', 3], ['tiger', 1]],
  [['tiger', 2], ['croc', 2]],
  [['golem', 1], ['spider', 2], ['bear', 1]],
  [['steamtank', 1], ['golem', 2]],
  [['warbot', 2], ['drone', 3]],
];

// ----------------------------------------------------------- discoveries --
// Side activities. Each unlocks tech-tree entries (see techs.js `needs`).
// hint: a vague chat line said now and then while undiscovered and relevant;
// found: said by the discoverer.
export const DISC = {
  twigs: { age: 1, hint: 'So many twigs lying about.', found: 'These bend. These weave.' },
  swim: { age: 1, hint: 'The water looks cool.', found: 'I float!' },
  kill_bug: { age: 1, hint: 'Those beetles look crunchy.', found: 'Crunchy. And we won.' },
  grubs: { age: 1, hint: 'Something wriggles in those little hills.', found: 'Grubs! Sweet grubs.' },
  night: { age: 1, hint: 'What happens when the light goes?', found: 'We lived through the dark.' },
  beacon: { age: 1, hint: 'A pale light stands far off.', found: 'This stone hums.' },
  hollow: { age: 1, hint: 'That old log looks cosy.', found: 'A hole inside a tree!' },
  mushroom: { age: 1, hint: 'Strange caps grow in the shade.', found: 'Tingly. I feel better.' },
  eggs: { age: 1, hint: 'A nest, left alone.', found: 'Round and rich.' },
  death: { age: 1, hint: null, found: 'They will not wake.' },
  raid: { age: 1, hint: null, found: 'We held.' },
  climb: { age: 2, hint: 'The branches call.', found: 'So high! I see everything.' },
  fruit: { age: 2, hint: 'Something ripe hangs up there.', found: 'Sweet!' },
  pebbles: { age: 2, hint: 'Round stones by the shore.', found: 'Hard. Good for cracking.' },
  tooluse: { age: 2, hint: 'Those tall mud towers are full of something.', found: 'A stick gets them out!' },
  honey: { age: 2, hint: 'Buzzing in the trees.', found: 'Ow. Ow. Worth it.' },
  bones: { age: 2, hint: 'Old white shapes in the grass.', found: 'Hard and sharp.' },
  greattree: { age: 2, hint: 'One tree stands above all others.', found: 'It is older than anything.' },
  kill_furry: { age: 3, hint: 'Their fur looks warm.', found: 'Its coat is warm.' },
  kill_scaly: { age: 3, hint: 'Scales turn a bite.', found: 'Tough skin. Useful.' },
  flint: { age: 3, hint: 'Dark stones that break sharp.', found: 'It splits to an edge!' },
  fire: { age: 3, hint: 'Sky-fire strikes the trees in storms.', found: 'It bites, but it warms.' },
  cave: { age: 3, hint: 'A dark mouth in the hill.', found: 'Dry. Safe. Echoes.' },
  hotspring: { age: 3, hint: 'Warm mist rises somewhere.', found: 'Aaah.' },
  kill_big: { age: 3, hint: 'The great beasts feed many.', found: 'A mountain of meat.' },
  ice: { age: 3, hint: 'The far peaks are white.', found: 'Cold keeps.' },
  fish: { age: 4, hint: 'Silver shapes jump in the water.', found: 'Slippery! Tasty.' },
  clay: { age: 4, hint: 'The mud by the water holds a shape.', found: 'It holds its shape.' },
  stars: { age: 4, hint: 'The standing stones wait for night.', found: 'The lights above keep time.' },
  wreck: { age: 4, hint: 'Something broken lies on a far shore.', found: 'Someone crossed the water.' },
  ruins: { age: 4, hint: 'Who stacked those stones?', found: 'Others were here before.' },
  dance: { age: 4, hint: 'The fire makes feet restless.', found: 'We move as one.' },
  overseas: { age: 4, hint: 'Land, across the water.', found: 'A new shore.' },
  statue: { age: 5, hint: 'A face in the earth.', found: 'They carved themselves.' },
  ore: { age: 4, hint: 'Some rocks shine.', found: 'This rock shines.' },
  geyser: { age: 5, hint: 'The ground breathes somewhere.', found: 'Water pushes. Hard.' },
  fossil: { age: 5, hint: 'Bones bigger than huts.', found: 'Giants walked here.' },
  gold: { age: 5, hint: 'Yellow glints in the rock.', found: 'Heavy and bright.' },
  coal: { age: 6, hint: 'Black rock that smells of smoke.', found: 'It burns hot.' },
  storm: { age: 6, hint: 'Storms carry a power.', found: 'The sky holds a current.' },
  lava: { age: 6, hint: 'The mountain glows at night.', found: 'Stone that flows.' },
  tar: { age: 7, hint: 'Black pools that never dry.', found: 'It burns for days.' },
  meteor: { age: 7, hint: 'A star fell past the hills.', found: 'It came from above.' },
  probe: { age: 7, hint: 'Metal that no one here forged.', found: 'It was built. Not by us.' },
  crystal: { age: 8, hint: 'Lights under the far island.', found: 'It sings when struck.' },
  monolith: { age: 8, hint: 'A black stone no tool can mark.', found: 'It answers.' },
  aether: { age: 9, hint: 'Violet blooms where the monolith pointed.', found: 'The song is in everything.' },
};
Object.keys(DISC).forEach((id) => { DISC[id].id = id; });

// ------------------------------------------------------------- buildings --
// role groups the build menu; only the newest unlocked building per role is
// offered. cost is paid from the nearest hub network. bt = worker-seconds.
const B = (id, n, role, age, r, o = {}) => ({ id, n, role, age, r, model: id, ...o });
const sc = [0, 1, 2.2, 5, 10, 20, 40, 80, 150, 280, 500]; // cost scale per age
const C = (age, o) => { const out = {}; for (const k in o) out[k] = Math.round(o[k] * sc[age]); return out; };
export const BUILDINGS_LIST = [
  // age 1
  B('bld_burrow', 'Burrow', 'hub', 1, 1.2, { cost: {}, bt: 26, hp: 60, pop: 6, store: 60, vis: 30, free: true }),
  B('bld_nest', 'Nest', 'shelter', 1, 0.65, { cost: { wood: 8, food: 4 }, bt: 16, hp: 20, pop: 3 }),
  B('bld_stash', 'Stash', 'storage', 1, 0.65, { cost: { wood: 10 }, bt: 16, hp: 20, store: 80 }),
  B('bld_cairn', 'Cairn', 'port', 1, 0.55, { cost: { wood: 6, food: 6 }, bt: 30, hp: 40, onSite: true, portAges: [1, 3] }),
  // age 2
  B('bld_roost', 'Roost', 'hub', 2, 1.9, { cost: C(2, { wood: 12, food: 10 }), bt: 50, hp: 160, pop: 8, store: 140, vis: 40 }),
  B('bld_leafhut', 'Leaf Hut', 'shelter', 2, 1.1, { cost: C(2, { wood: 7, fiber: 3 }), bt: 24, hp: 50, pop: 3 }),
  B('bld_lookout', 'Lookout', 'tower', 2, 0.9, { cost: C(2, { wood: 9, stone: 4 }), bt: 30, hp: 80, vis: 70, def: { dmg: 5, range: 15, cd: 1.6, proj: 'proj_rock' } }),
  // age 3
  B('bld_den', 'Den', 'hub', 3, 2.9, { cost: C(3, { wood: 14, stone: 10 }), bt: 80, hp: 420, pop: 8, store: 320, vis: 46 }),
  B('bld_leanto', 'Lean-to', 'shelter', 3, 1.7, { cost: C(3, { wood: 9, fiber: 3 }), bt: 30, hp: 120, pop: 3 }),
  B('bld_thornwall', 'Thorn Wall', 'wall', 3, 1.8, { cost: C(3, { wood: 4 }), bt: 12, hp: 200, wall: true }),
  B('bld_knapping', 'Knapping Stone', 'workshop', 3, 1.5, { cost: C(3, { stone: 10, wood: 4 }), bt: 34, hp: 150, slots: 2, work: 'craft' }),
  B('bld_elderstone', 'Elder Stone', 'research', 3, 1.7, { cost: C(3, { stone: 14 }), bt: 40, hp: 200, slots: 3, work: 'research', rate: 2 }),
  // age 4
  B('bld_camp', 'Great Camp', 'hub', 4, 3.7, { cost: C(4, { wood: 16, hide: 5, stone: 8 }), bt: 110, hp: 900, pop: 8, store: 700, vis: 52 }),
  B('bld_hut', 'Hut', 'shelter', 4, 1.8, { cost: C(4, { wood: 8, fiber: 4 }), bt: 34, hp: 220, pop: 4 }),
  B('bld_storehouse', 'Storehouse', 'storage', 4, 2.1, { cost: C(4, { wood: 10, clay: 4 }), bt: 40, hp: 260, store: 900 }),
  B('bld_campfire', 'Cookfire', 'kitchen', 4, 1.5, { cost: C(4, { stone: 5, wood: 5 }), bt: 24, hp: 160, slots: 2, work: 'cook', rate: 1, fire: true }),
  B('bld_workbench', 'Workbench', 'workshop', 4, 2.1, { cost: C(4, { wood: 10, hide: 3 }), bt: 40, hp: 240, slots: 2, work: 'craft', rate: 1.4 }),
  B('bld_shaman', 'Seer Tent', 'research', 4, 2.2, { cost: C(4, { wood: 8, hide: 6, bone: 3 }), bt: 46, hp: 240, slots: 3, work: 'research', rate: 4 }),
  B('bld_totem', 'Totem', 'art', 4, 1.0, { cost: C(4, { wood: 9, bone: 2 }), bt: 36, hp: 180, slots: 2, work: 'art', rate: 1 }),
  B('bld_watchtower', 'Watchtower', 'tower', 4, 1.4, { cost: C(4, { wood: 12, fiber: 4 }), bt: 40, hp: 320, vis: 80, def: { dmg: 16, range: 20, cd: 1.5, proj: 'proj_arrow' } }),
  B('bld_palisade', 'Palisade', 'wall', 4, 2.0, { cost: C(4, { wood: 4 }), bt: 14, hp: 520, wall: true }),
  B('bld_ring', 'Sparring Ring', 'training', 4, 2.9, { cost: C(4, { wood: 8, stone: 8 }), bt: 44, hp: 260, work: 'train' }),
  B('bld_dock', 'Dock', 'port', 4, 3.2, { cost: C(4, { wood: 16, fiber: 6 }), bt: 60, hp: 320, coast: true, portAges: [4, 4], vessel: 'veh_raft', deck: 0.6 }),
  // age 5
  B('bld_townhall', 'Town Hall', 'hub', 5, 4.5, { cost: C(5, { wood: 20, stone: 14, metal: 4 }), bt: 150, hp: 2000, pop: 10, store: 1500, vis: 58 }),
  B('bld_cabin', 'Cabin', 'shelter', 5, 2.2, { cost: C(5, { wood: 10, stone: 3 }), bt: 40, hp: 420, pop: 5 }),
  B('bld_barn', 'Barn', 'storage', 5, 2.9, { cost: C(5, { wood: 14 }), bt: 46, hp: 480, store: 2200 }),
  B('bld_bakery', 'Bakery', 'kitchen', 5, 2.4, { cost: C(5, { wood: 8, stone: 6, clay: 4 }), bt: 44, hp: 380, slots: 3, work: 'cook', rate: 2 }),
  B('bld_smithy', 'Smithy', 'workshop', 5, 2.6, { cost: C(5, { wood: 8, stone: 8, metal: 4 }), bt: 50, hp: 460, slots: 3, work: 'craft', rate: 2, fire: true }),
  B('bld_school', 'Schoolhouse', 'research', 5, 2.7, { cost: C(5, { wood: 14, clay: 4 }), bt: 56, hp: 420, slots: 4, work: 'research', rate: 8 }),
  B('bld_bandstand', 'Bandstand', 'art', 5, 2.2, { cost: C(5, { wood: 10, fiber: 4 }), bt: 40, hp: 300, slots: 3, work: 'art', rate: 2 }),
  B('bld_stonetower', 'Stone Tower', 'tower', 5, 1.7, { cost: C(5, { stone: 14, wood: 4 }), bt: 56, hp: 900, vis: 90, def: { dmg: 34, range: 24, cd: 1.4, proj: 'proj_arrow' } }),
  B('bld_stonewall', 'Stone Wall', 'wall', 5, 2.0, { cost: C(5, { stone: 5 }), bt: 16, hp: 1400, wall: true }),
  B('bld_barracks', 'Barracks', 'training', 5, 3.2, { cost: C(5, { wood: 12, stone: 8, metal: 3 }), bt: 60, hp: 600, work: 'train' }),
  B('bld_harbor', 'Harbor', 'port', 5, 4.4, { cost: C(5, { wood: 18, stone: 8, metal: 2 }), bt: 80, hp: 700, coast: true, portAges: [5, 5], vessel: 'veh_sailship', deck: 0.8 }),
  B('bld_farm', 'Farm', 'farm', 5, 3.6, { cost: C(5, { wood: 8, fiber: 4 }), bt: 40, hp: 240, slots: 3, work: 'farm', rate: 1 }),
  B('bld_wagondepot', 'Wagon Depot', 'transport', 5, 3.4, { cost: C(5, { wood: 14, metal: 3 }), bt: 54, hp: 400, link: 700, veh: 'veh_wagon' }),
  // age 6
  B('bld_cityhall', 'City Hall', 'hub', 6, 5.2, { cost: C(6, { stone: 20, metal: 10, wood: 10 }), bt: 200, hp: 4200, pop: 12, store: 3200, vis: 64 }),
  B('bld_tenement', 'Tenement', 'shelter', 6, 2.6, { cost: C(6, { clay: 8, wood: 6, metal: 2 }), bt: 50, hp: 800, pop: 8 }),
  B('bld_warehouse', 'Warehouse', 'storage', 6, 3.4, { cost: C(6, { clay: 8, metal: 4 }), bt: 56, hp: 900, store: 5000 }),
  B('bld_cannery', 'Cannery', 'kitchen', 6, 2.9, { cost: C(6, { clay: 6, metal: 5 }), bt: 56, hp: 700, slots: 4, work: 'cook', rate: 4 }),
  B('bld_factory', 'Factory', 'workshop', 6, 4.5, { cost: C(6, { clay: 10, metal: 8, coal: 4 }), bt: 80, hp: 1200, slots: 4, work: 'craft', rate: 3.5 }),
  B('bld_university', 'University', 'research', 6, 4.5, { cost: C(6, { stone: 14, metal: 5, wood: 6 }), bt: 84, hp: 1000, slots: 5, work: 'research', rate: 16 }),
  B('bld_gallery', 'Gallery', 'art', 6, 3.4, { cost: C(6, { stone: 10, metal: 3 }), bt: 60, hp: 700, slots: 3, work: 'art', rate: 4 }),
  B('bld_bastion', 'Bastion', 'tower', 6, 2.4, { cost: C(6, { clay: 10, metal: 8 }), bt: 70, hp: 2200, vis: 100, def: { dmg: 90, range: 30, cd: 2.2, proj: 'proj_ball' } }),
  B('bld_academy', 'Academy', 'training', 6, 3.7, { cost: C(6, { stone: 10, metal: 6 }), bt: 70, hp: 1100, work: 'train' }),
  B('bld_steamharbor', 'Steam Harbor', 'port', 6, 5.2, { cost: C(6, { clay: 12, metal: 10, coal: 4 }), bt: 110, hp: 1500, coast: true, portAges: [6, 6], vessel: 'veh_steamship', deck: 1.0 }),
  B('bld_mine', 'Mine', 'extract', 6, 3.4, { cost: C(6, { wood: 10, metal: 6 }), bt: 64, hp: 800, slots: 4, work: 'extract', out: ['coal', 'metal', 'stone'], rate: 0.5 }),
  B('bld_station', 'Rail Station', 'transport', 6, 5.2, { cost: C(6, { clay: 8, metal: 10, coal: 4 }), bt: 84, hp: 900, link: 1700, veh: 'veh_train' }),
  // age 7
  B('bld_civic', 'Civic Tower', 'hub', 7, 5.7, { cost: C(7, { stone: 16, metal: 16, oil: 6 }), bt: 260, hp: 8000, pop: 14, store: 7000, vis: 70 }),
  B('bld_apartment', 'Apartments', 'shelter', 7, 3.1, { cost: C(7, { stone: 8, metal: 6 }), bt: 60, hp: 1500, pop: 12 }),
  B('bld_depot', 'Depot', 'storage', 7, 3.5, { cost: C(7, { metal: 8 }), bt: 60, hp: 1500, store: 11000 }),
  B('bld_lab', 'Laboratory', 'research', 7, 4.2, { cost: C(7, { stone: 8, metal: 10, oil: 4 }), bt: 96, hp: 1600, slots: 5, work: 'research', rate: 30 }),
  B('bld_plant', 'Fab Plant', 'workshop', 7, 4.7, { cost: C(7, { metal: 14, oil: 6 }), bt: 96, hp: 2000, slots: 4, work: 'craft', rate: 6 }),
  B('bld_greenhouse', 'Greenhouse', 'farm', 7, 3.6, { cost: C(7, { metal: 6, stone: 4 }), bt: 56, hp: 900, slots: 3, work: 'farm', rate: 3 }),
  B('bld_foodhall', 'Food Hall', 'kitchen', 7, 3.2, { cost: C(7, { stone: 6, metal: 5 }), bt: 60, hp: 1100, slots: 4, work: 'cook', rate: 7 }),
  B('bld_studio', 'Studio', 'art', 7, 3.6, { cost: C(7, { metal: 8, oil: 3 }), bt: 70, hp: 1100, slots: 4, work: 'art', rate: 8 }),
  B('bld_turret', 'Gun Turret', 'tower', 7, 1.9, { cost: C(7, { stone: 8, metal: 10 }), bt: 70, hp: 3600, vis: 110, def: { dmg: 70, range: 34, cd: 0.5, proj: 'proj_bolt' } }),
  B('bld_barrier', 'Barrier', 'wall', 7, 2.0, { cost: C(7, { stone: 3, metal: 1 }), bt: 18, hp: 4200, wall: true }),
  B('bld_containerport', 'Container Port', 'port', 7, 5.7, { cost: C(7, { stone: 12, metal: 14, oil: 6 }), bt: 140, hp: 2800, coast: true, portAges: [7, 7], vessel: 'veh_cargoship', deck: 1.2 }),
  B('bld_derrick', 'Oil Derrick', 'extract', 7, 2.6, { cost: C(7, { metal: 10 }), bt: 70, hp: 1400, slots: 3, work: 'extract', out: ['oil'], rate: 0.7 }),
  B('bld_truckdepot', 'Truck Depot', 'transport', 7, 4.2, { cost: C(7, { metal: 10, oil: 5 }), bt: 84, hp: 1600, link: 3600, veh: 'veh_truck' }),
  B('bld_bootcamp', 'Boot Camp', 'training', 7, 3.7, { cost: C(7, { wood: 8, metal: 8 }), bt: 76, hp: 1600, work: 'train' }),
  // age 8
  B('bld_nexus', 'Nexus Dome', 'hub', 8, 6.2, { cost: C(8, { metal: 20, crystal: 8, energy: 6 }), bt: 320, hp: 15000, pop: 16, store: 14000, vis: 78 }),
  B('bld_habpod', 'Hab Pods', 'shelter', 8, 2.9, { cost: C(8, { metal: 8, crystal: 2 }), bt: 64, hp: 2800, pop: 14 }),
  B('bld_vault', 'Vault', 'storage', 8, 3.4, { cost: C(8, { metal: 10 }), bt: 64, hp: 3400, store: 24000 }),
  B('bld_spire', 'Research Spire', 'research', 8, 3.1, { cost: C(8, { metal: 10, crystal: 6, energy: 4 }), bt: 110, hp: 2800, slots: 5, work: 'research', rate: 55 }),
  B('bld_nanoforge', 'Nanoforge', 'workshop', 8, 4.2, { cost: C(8, { metal: 12, crystal: 4, energy: 4 }), bt: 110, hp: 3200, slots: 4, work: 'craft', rate: 10 }),
  B('bld_biodome', 'Biodome', 'farm', 8, 4.2, { cost: C(8, { metal: 8, crystal: 4 }), bt: 84, hp: 2400, slots: 4, work: 'farm', rate: 8, alsoCook: true }),
  B('bld_holo', 'Holo Theatre', 'art', 8, 3.4, { cost: C(8, { metal: 8, crystal: 5, energy: 3 }), bt: 84, hp: 2000, slots: 4, work: 'art', rate: 16 }),
  B('bld_laser', 'Laser Tower', 'tower', 8, 1.9, { cost: C(8, { metal: 10, crystal: 5, energy: 3 }), bt: 80, hp: 6000, vis: 120, def: { dmg: 220, range: 38, cd: 0.9, proj: 'proj_bolt' } }),
  B('bld_fence', 'Energy Fence', 'wall', 8, 2.0, { cost: C(8, { metal: 2, energy: 1 }), bt: 18, hp: 7000, wall: true }),
  B('bld_simchamber', 'Sim Chamber', 'training', 8, 3.7, { cost: C(8, { metal: 10, crystal: 5 }), bt: 86, hp: 2800, work: 'train' }),
  B('bld_launchpad', 'Launch Pad', 'port', 8, 5.2, { cost: C(8, { metal: 20, oil: 10, energy: 6 }), bt: 180, hp: 5000, star: true, portAges: [8, 8], vessel: 'veh_rocket' }),
  B('bld_reactor', 'Fusion Reactor', 'extract', 8, 3.9, { cost: C(8, { metal: 14, crystal: 6 }), bt: 110, hp: 3600, slots: 3, work: 'extract', out: ['energy'], rate: 0.6 }),
  B('bld_maglev', 'Maglev Station', 'transport', 8, 4.7, { cost: C(8, { metal: 12, energy: 5 }), bt: 96, hp: 3000, link: 99999, veh: 'veh_hover' }),
  // age 9
  B('bld_core', 'The Core', 'hub', 9, 6.2, { cost: C(9, { metal: 20, crystal: 12, data: 6 }), bt: 380, hp: 28000, pop: 18, store: 30000, vis: 86 }),
  B('bld_lattice', 'Lattice', 'shelter', 9, 2.9, { cost: C(9, { metal: 6, crystal: 4 }), bt: 70, hp: 5000, pop: 16 }),
  B('bld_cache', 'Cache', 'storage', 9, 3.4, { cost: C(9, { metal: 8, crystal: 2 }), bt: 70, hp: 6000, store: 50000 }),
  B('bld_mindcore', 'Mind Core', 'research', 9, 3.7, { cost: C(9, { crystal: 10, energy: 8, data: 4 }), bt: 130, hp: 5000, slots: 5, work: 'research', rate: 100 }),
  B('bld_assembler', 'Assembler', 'workshop', 9, 4.1, { cost: C(9, { metal: 10, energy: 6, data: 3 }), bt: 120, hp: 5600, slots: 4, work: 'craft', rate: 16 }),
  B('bld_synthesizer', 'Synthesizer', 'kitchen', 9, 3.2, { cost: C(9, { metal: 6, energy: 6 }), bt: 90, hp: 4200, slots: 3, work: 'farm', rate: 18, alsoCook: true }),
  B('bld_dronehive', 'Drone Hive', 'tower', 9, 2.2, { cost: C(9, { metal: 8, crystal: 5, data: 3 }), bt: 90, hp: 11000, vis: 130, def: { dmg: 330, range: 42, cd: 0.8, proj: 'proj_bolt' } }),
  B('bld_gridwall', 'Grid Wall', 'wall', 9, 2.0, { cost: C(9, { metal: 2, energy: 1 }), bt: 18, hp: 13000, wall: true }),
  B('bld_warpgate', 'Warp Gate', 'port', 9, 5.2, { cost: C(9, { metal: 18, crystal: 12, energy: 10, data: 6 }), bt: 220, hp: 9000, star: true, portAges: [9, 9], vessel: 'veh_saucer' }),
  B('bld_harvester', 'Harvester', 'extract', 9, 3.7, { cost: C(9, { metal: 10, energy: 6 }), bt: 110, hp: 6000, slots: 3, work: 'extract', out: ['data', 'crystal'], rate: 0.6 }),
  B('bld_telepad', 'Telepad', 'transport', 9, 3.2, { cost: C(9, { crystal: 6, energy: 6, data: 2 }), bt: 96, hp: 5000, link: 99999 }),
  B('bld_arena', 'Duel Arena', 'training', 9, 3.8, { cost: C(9, { metal: 8, energy: 5, data: 3 }), bt: 96, hp: 5000, work: 'train' }),
  // age 10
  B('bld_sanctum', 'Sanctum', 'hub', 10, 7.2, { cost: C(10, { crystal: 16, aether: 8, energy: 10 }), bt: 460, hp: 52000, pop: 20, store: 70000, vis: 96 }),
  B('bld_lightspire', 'Light Spire', 'shelter', 10, 2.6, { cost: C(10, { crystal: 6, aether: 2 }), bt: 76, hp: 9000, pop: 18 }),
  B('bld_reliquary', 'Reliquary', 'storage', 10, 3.4, { cost: C(10, { crystal: 8, metal: 6 }), bt: 76, hp: 11000, store: 120000 }),
  B('bld_archive', 'Archive', 'research', 10, 4.2, { cost: C(10, { crystal: 10, aether: 6, data: 6 }), bt: 150, hp: 9000, slots: 5, work: 'research', rate: 180 }),
  B('bld_resforge', 'Resonance Forge', 'workshop', 10, 4.2, { cost: C(10, { crystal: 8, aether: 5, energy: 6 }), bt: 130, hp: 10000, slots: 4, work: 'craft', rate: 26 }),
  B('bld_obelisk', 'Guardian Obelisk', 'tower', 10, 1.9, { cost: C(10, { crystal: 8, aether: 5 }), bt: 100, hp: 20000, vis: 140, def: { dmg: 560, range: 46, cd: 0.8, proj: 'proj_bolt' } }),
  B('bld_lightwall', 'Light Veil', 'wall', 10, 2.0, { cost: C(10, { crystal: 2, aether: 1 }), bt: 18, hp: 24000, wall: true }),
  B('bld_bladetemple', 'Blade Temple', 'training', 10, 4.2, { cost: C(10, { crystal: 8, aether: 5 }), bt: 110, hp: 9000, work: 'train' }),
  B('bld_starharbor', 'Star Harbor', 'port', 10, 6.2, { cost: C(10, { crystal: 16, aether: 12, energy: 12 }), bt: 260, hp: 16000, star: true, portAges: [10, 10], vessel: 'veh_lightship' }),
  B('bld_aetherwell', 'Aether Well', 'extract', 10, 3.7, { cost: C(10, { crystal: 10, energy: 8 }), bt: 130, hp: 10000, slots: 3, work: 'extract', out: ['aether'], rate: 0.5 }),
  B('bld_choir', 'Choir Harp', 'art', 10, 3.2, { cost: C(10, { crystal: 6, aether: 4 }), bt: 110, hp: 8000, slots: 4, work: 'art', rate: 60 }),
  B('bld_garden', 'Sky Garden', 'farm', 10, 3.7, { cost: C(10, { crystal: 6, aether: 3 }), bt: 100, hp: 8000, slots: 4, work: 'farm', rate: 40, alsoCook: true }),
];
export const BUILDINGS = {};
for (const b of BUILDINGS_LIST) BUILDINGS[b.id] = b;
export const HUB_BY_AGE = [null];
for (let a = 1; a <= 10; a++) HUB_BY_AGE[a] = BUILDINGS_LIST.find((b) => b.role === 'hub' && b.age === a).id;

// Vessels built at ports.
export const VESSELS = {
  veh_raft: { n: 'Raft', cap: 4, speed: 3.4, cost: C(4, { wood: 10, fiber: 4 }), bt: 40, hp: 200, len: 2.6 },
  veh_sailship: { n: 'Sailing Ship', cap: 8, speed: 7.0, cost: C(5, { wood: 16, fiber: 6, metal: 2 }), bt: 80, hp: 700, len: 7 },
  veh_steamship: { n: 'Steamship', cap: 12, speed: 10.0, cost: C(6, { metal: 12, wood: 8, coal: 6 }), bt: 110, hp: 1800, len: 10 },
  veh_cargoship: { n: 'Cargo Ship', cap: 20, speed: 13.0, cost: C(7, { metal: 16, oil: 8 }), bt: 140, hp: 4000, len: 14 },
  veh_rocket: { n: 'Rocket', cap: 6, speed: 0, cost: C(8, { metal: 14, oil: 10, energy: 6 }), bt: 150, hp: 2000, star: true },
  veh_saucer: { n: 'Saucer', cap: 8, speed: 0, cost: C(9, { metal: 12, crystal: 8, energy: 8 }), bt: 170, hp: 4000, star: true },
  veh_lightship: { n: 'Lightship', cap: 10, speed: 0, cost: C(10, { crystal: 10, aether: 8, energy: 8 }), bt: 190, hp: 8000, star: true },
};

// Star ports (ages 8-10). threat = combat strength to overcome; t = transit seconds.
export const STAR_PORTS = [
  { id: 's8a', age: 8, n: 'Low Orbit', x: 0.18, y: 0.72, t: 40, threat: 2600 },
  { id: 's8b', age: 8, n: 'The Moon', x: 0.27, y: 0.52, t: 60, threat: 3400 },
  { id: 's8c', age: 8, n: 'Red World', x: 0.40, y: 0.66, t: 80, threat: 4400 },
  { id: 's8d', age: 8, n: 'Ice Belt', x: 0.47, y: 0.40, t: 100, threat: 5600 },
  { id: 's8e', age: 8, n: 'Ringed Giant', x: 0.36, y: 0.24, t: 120, threat: 7000 },
  { id: 's9a', age: 9, n: 'Near Star', x: 0.58, y: 0.70, t: 70, threat: 9000 },
  { id: 's9b', age: 9, n: 'Twin Suns', x: 0.66, y: 0.52, t: 90, threat: 11500 },
  { id: 's9c', age: 9, n: 'Dust Veil', x: 0.56, y: 0.30, t: 110, threat: 14000 },
  { id: 's9d', age: 9, n: 'Iron Star', x: 0.72, y: 0.34, t: 130, threat: 17000 },
  { id: 's9e', age: 9, n: 'The Rift', x: 0.64, y: 0.14, t: 150, threat: 21000 },
  { id: 's10a', age: 10, n: 'Sheliak', x: 0.80, y: 0.62, t: 90, threat: 26000 },
  { id: 's10b', age: 10, n: 'Sulafat', x: 0.88, y: 0.46, t: 110, threat: 32000 },
  { id: 's10c', age: 10, n: 'Ring Nebula', x: 0.82, y: 0.30, t: 130, threat: 39000 },
  { id: 's10d', age: 10, n: 'The Harp', x: 0.92, y: 0.22, t: 150, threat: 47000 },
  { id: 's10e', age: 10, n: 'Vega', x: 0.86, y: 0.08, t: 180, threat: 58000 },
];

// Gear recipes per workshop tier (by age of the species crafting).
export const GEAR_COST = [null, null, null,
  { stone: 3, wood: 2 }, { wood: 3, stone: 2, hide: 1 }, { metal: 2, wood: 2 }, { metal: 3, coal: 1 },
  { metal: 3, oil: 1 }, { metal: 2, crystal: 1, energy: 1 }, { crystal: 2, data: 1 }, { crystal: 2, aether: 1 }];

// Names for heroes (no meaning, just sounds).
export const HERO_NAMES = ['Ari', 'Bo', 'Cass', 'Dru', 'Eko', 'Fen', 'Gal', 'Hale', 'Ivo', 'Juno', 'Kip', 'Lark', 'Miro', 'Nox', 'Orin', 'Pax', 'Quill', 'Rue', 'Sol', 'Tavi', 'Umi', 'Vale', 'Wren', 'Xan', 'Yara', 'Zeb'];

// Ambient chatter. Kept short and vague on purpose.
export const LINES = {
  start: ['So open out here.', 'We need a hole to hide in.'],
  hungry: ['My belly aches.', 'So hungry.', 'Nothing to eat.'],
  crowded: ['No room for little ones.', 'We sleep in a pile.'],
  noStore: ['Nowhere to put this.', 'The pile spills over.'],
  idle: ['What now?', 'Nothing to do.', 'I could help.'],
  old: ['My bones are tired.', 'I have seen many suns.'],
  born: ['A new one!', 'Welcome, small one.'],
  bornNew: ['This one is different.', 'Look at its hands!', 'It stands so tall.'],
  idea: ['I have a thought.', 'What if...', 'Something to learn.'],
  cantSp: ['I am not made for this.', 'My hands cannot.', 'Too much for me.'],
  cantTech: ['We do not know how.', 'If only we knew how.'],
  cantRes: ['We lack the means.', 'Not enough.'],
  raid: ['Something is coming.', 'I smell danger.', 'They are coming!'],
  raidDir: ['Danger, from the {dir}.', 'Movement to the {dir}!'],
  win: ['We held.', 'They ran!'],
  evolve: ['Something in us is changing.', 'I feel it. We are ready.'],
  night: ['The dark is coming.', 'Stay close tonight.'],
  morning: ['The light is back.'],
  port: ['The light answers us.', 'It is ours now.'],
  hurt: ['It hurts.', 'Help!'],
  scared: ['Too strong!', 'Run!'],
  dance: ['La la la.', 'Hey! Hey!'],
  hero: ['I will lead.', 'Follow me.'],
  lonely: ['It is quiet now.'],
  ship: ['She floats!', 'Ready to cast off.'],
  land: ['Land!', 'A new shore.'],
  storm: ['The sky is angry.'],
  meteor: ['A star is falling!'],
  herd: ['A herd passes.'],
  hubDown: ['Our home!'],
  beaconGuard: ['Something guards the stone.'],
  build: ['A good place.', 'This will stand.'],
};

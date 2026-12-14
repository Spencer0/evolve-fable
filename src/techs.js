// The tech tree: 10 ages x 5 skill paths, each age closed by a capstone that
// opens the next species. `needs` lists discoveries (side activities) that
// must be made before the entry even shows as researchable.
//
// fx.unlock: building ids   fx.flag: ability flags   fx.mod: additive bonuses

export const PATHS = ['Survival', 'Craft', 'Lore', 'War', 'Voyage'];
export const PATH_COLORS = ['#5cc04a', '#f0a030', '#6a8cf0', '#e8503a', '#2fb7c8'];
const KB = [0, 6, 16, 40, 85, 170, 330, 620, 1150, 2100, 3800];
const sc = [0, 1, 2.2, 5, 10, 20, 40, 80, 150, 280, 500];

const T = [];
function t(age, path, id, n, o = {}) {
  const cost = {};
  if (o.cost) for (const k in o.cost) cost[k] = Math.round(o.cost[k] * sc[age]);
  T.push({
    id, n, age, path, k: Math.round(KB[age] * (o.k || 1)), cost, time: Math.round((22 + age * 5) * (o.tm || 1)),
    req: o.req || [], needs: o.needs || [], fx: o.fx || {}, cap: !!o.cap,
  });
}
const S = 0, C = 1, L = 2, W = 3, V = 4;

// ---- Age 1: Scurriers
t(1, S, 'scent_trails', 'Scent Trails', { k: 0.6, fx: { mod: { gather_food: 0.25 } } });
t(1, S, 'cheek_pouches', 'Cheek Pouches', { req: ['scent_trails'], fx: { mod: { carry: 0.5 } } });
t(1, S, 'grub_digging', 'Grub Digging', { needs: ['grubs'], fx: { mod: { gather_food: 0.2, life: 0.08 } } });
t(1, C, 'nest_weaving', 'Nest Weaving', { k: 0.6, needs: ['twigs'], fx: { unlock: ['bld_nest'] } });
t(1, C, 'seed_stash', 'Seed Stash', { req: ['nest_weaving'], cost: { wood: 6 }, fx: { unlock: ['bld_stash'] } });
t(1, L, 'curiosity', 'Curiosity', { k: 0.5, fx: { mod: { research: 0.3 } } });
t(1, L, 'mimicry', 'Mimicry', { req: ['curiosity'], needs: ['death'], fx: { mod: { birth: 0.25 } } });
t(1, W, 'sharp_teeth', 'Sharp Teeth', { needs: ['kill_bug'], fx: { mod: { atk: 0.3 } } });
t(1, W, 'alarm_call', 'Alarm Call', { k: 0.8, fx: { mod: { warn: 15, vision: 0.15 } } });
t(1, W, 'pack_leader', 'Pack Leader', { req: ['sharp_teeth'], needs: ['raid'], cost: { food: 12 }, fx: { flag: ['alpha'] } });
t(1, V, 'paddling', 'Paddling', { needs: ['swim'], fx: { flag: ['swim'] } });
t(1, V, 'night_eyes', 'Night Eyes', { needs: ['night'], fx: { flag: ['nightvision'], mod: { vision: 0.1 } } });
t(1, V, 'trail_marking', 'Trail Marking', { k: 0.8, needs: ['beacon'], fx: { unlock: ['bld_cairn'] } });
t(1, C, 'grasping_paws', 'Grasping Paws', { cap: true, k: 2.2, tm: 1.8, req: ['cheek_pouches', 'seed_stash', 'trail_marking'], needs: ['hollow'], cost: { food: 30, wood: 12 } });

// ---- Age 2: Monkeys
t(2, S, 'fruit_picking', 'Fruit Picking', { k: 0.6, needs: ['fruit'], fx: { mod: { gather_food: 0.25 }, flag: ['fruit2'] } });
t(2, S, 'grooming', 'Grooming', { fx: { mod: { regen: 0.004, life: 0.1 } } });
t(2, S, 'termite_fishing', 'Termite Fishing', { needs: ['tooluse'], fx: { mod: { gather_food: 0.2 }, flag: ['tools'] } });
t(2, C, 'leaf_weaving', 'Leaf Weaving', { k: 0.6, fx: { unlock: ['bld_leafhut'] } });
t(2, C, 'nut_cracking', 'Nut Cracking', { needs: ['pebbles'], fx: { mod: { gather_stone: 0.3, gather_food: 0.1 } } });
t(2, C, 'vine_rope', 'Vine Rope', { req: ['leaf_weaving'], cost: { fiber: 8 }, fx: { mod: { build: 0.25, carry: 0.25 } } });
t(2, L, 'play', 'Play', { k: 0.7, fx: { flag: ['play'], mod: { research: 0.15 } } });
t(2, L, 'calls', 'Calls and Gestures', { req: ['play'], fx: { mod: { research: 0.3, warn: 10 } } });
t(2, L, 'old_bones', 'Old Bones', { needs: ['bones'], fx: { mod: { research: 0.15, atk: 0.1 } } });
t(2, W, 'stone_throwing', 'Stone Throwing', { needs: ['pebbles'], cost: { stone: 8 }, fx: { flag: ['throw'], mod: { atk: 0.2 } } });
t(2, W, 'lookouts', 'Lookouts', { cost: { wood: 8 }, fx: { unlock: ['bld_lookout'] } });
t(2, W, 'mobbing', 'Mobbing', { req: ['stone_throwing'], fx: { mod: { atk: 0.2, hp: 0.15 } } });
t(2, V, 'brachiation', 'Brachiation', { needs: ['climb'], fx: { mod: { speed: 0.15 } } });
t(2, V, 'scouting', 'Scouting', { fx: { mod: { vision: 0.3 } } });
t(2, V, 'canopy_sight', 'Canopy Sight', { needs: ['greattree'], fx: { mod: { vision: 0.25 }, reveal: 260 } });
t(2, C, 'knuckle_walk', 'Knuckle Walk', { cap: true, k: 2.2, tm: 1.8, req: ['nut_cracking', 'lookouts', 'calls'], needs: ['climb'], cost: { food: 40, wood: 16, stone: 8 } });

// ---- Age 3: Great Apes
t(3, S, 'big_game', 'Big Game', { needs: ['kill_furry'], fx: { mod: { atk: 0.15, meat: 0.4 } } });
t(3, S, 'honey_raiding', 'Honey Raiding', { k: 0.7, needs: ['honey'], fx: { mod: { gather_food: 0.2, life: 0.06 } } });
t(3, S, 'shelter_building', 'Shelter Building', { k: 0.6, cost: { wood: 6 }, fx: { unlock: ['bld_leanto'] } });
t(3, C, 'tree_felling', 'Tree Felling', { k: 0.6, fx: { flag: ['fell'] } });
t(3, C, 'rock_smashing', 'Rock Smashing', { k: 0.6, fx: { flag: ['smash'] } });
t(3, C, 'knapping', 'Knapping', { req: ['rock_smashing'], needs: ['flint'], cost: { stone: 10 }, fx: { unlock: ['bld_knapping'] } });
t(3, C, 'bone_tools', 'Bone Tools', { needs: ['bones'], cost: { bone: 4 }, fx: { mod: { gather: 0.2, build: 0.15 } } });
t(3, L, 'elder_council', 'Elder Council', { cost: { stone: 8 }, fx: { unlock: ['bld_elderstone'] } });
t(3, L, 'mourning', 'Mourning', { req: ['elder_council'], needs: ['death'], fx: { flag: ['burial'], mod: { art: 0.2 } } });
t(3, L, 'cave_dwelling', 'Cave Dwelling', { needs: ['cave'], fx: { mod: { pop: 2, hp: 0.1 } } });
t(3, W, 'intimidation', 'Chest Beating', { k: 0.8, fx: { flag: ['intimidate'], mod: { def: 2 } } });
t(3, W, 'thorn_walls', 'Thorn Walls', { cost: { wood: 8 }, fx: { unlock: ['bld_thornwall'] } });
t(3, W, 'silverback', 'Silverback', { req: ['intimidation'], needs: ['kill_big'], fx: { mod: { heroPow: 0.4, hp: 0.15 } } });
t(3, V, 'wading', 'Wading', { k: 0.7, fx: { flag: ['swim'], mod: { speed: 0.08 } } });
t(3, V, 'territory', 'Territory', { cost: { food: 20 }, fx: { mod: { hubs: 1 } } });
t(3, V, 'warm_waters', 'Warm Waters', { needs: ['hotspring'], fx: { mod: { regen: 0.006, life: 0.08 } } });
t(3, L, 'ember_keeping', 'Ember Keeping', { cap: true, k: 2.2, tm: 1.8, req: ['knapping', 'elder_council', 'tree_felling'], needs: ['fire'], cost: { food: 60, wood: 30, stone: 20 } });

// ---- Age 4: Cavefolk
t(4, S, 'cooking', 'Cooking', { k: 0.6, cost: { wood: 5 }, fx: { unlock: ['bld_campfire'] } });
t(4, S, 'spear_fishing', 'Spear Fishing', { needs: ['fish'], fx: { flag: ['fish'] } });
t(4, S, 'clothing', 'Clothing', { needs: ['kill_furry'], cost: { hide: 6 }, fx: { mod: { hp: 0.25, def: 2 }, flag: ['clothes'] } });
t(4, S, 'herb_lore', 'Herb Lore', { needs: ['mushroom'], fx: { mod: { life: 0.15, regen: 0.004 } } });
t(4, C, 'hafted_axes', 'Hafted Axes', { k: 0.6, fx: { flag: ['chop', 'quarry', 'fell', 'smash'], mod: { gather_wood: 0.3, gather_stone: 0.3 } } });
t(4, C, 'thatching', 'Thatching', { k: 0.6, fx: { unlock: ['bld_hut'] } });
t(4, C, 'pottery', 'Pottery', { needs: ['clay'], cost: { clay: 6 }, fx: { unlock: ['bld_storehouse'] } });
t(4, C, 'workbenches', 'Workbenches', { req: ['hafted_axes'], cost: { wood: 8 }, fx: { unlock: ['bld_workbench'] } });
t(4, L, 'seers', 'Seers', { cost: { hide: 4 }, fx: { unlock: ['bld_shaman'] } });
t(4, L, 'cave_painting', 'Cave Painting', { needs: ['cave'], fx: { unlock: ['bld_totem'] } });
t(4, L, 'star_lore', 'Star Lore', { req: ['seers'], needs: ['stars'], fx: { mod: { research: 0.3 }, flag: ['nightvision'] } });
t(4, W, 'spears', 'Spears', { k: 0.7, cost: { wood: 6, stone: 4 }, fx: { mod: { atk: 0.3 } } });
t(4, W, 'palisades', 'Palisades', { cost: { wood: 10 }, fx: { unlock: ['bld_palisade', 'bld_watchtower'] } });
t(4, W, 'sparring', 'Sparring', { req: ['spears'], fx: { unlock: ['bld_ring'], flag: ['alpha'] } });
t(4, V, 'rafts', 'Rafts', { needs: ['swim'], cost: { wood: 10, fiber: 6 }, fx: { unlock: ['bld_dock'] } });
t(4, V, 'trailblazing', 'Trailblazing', { k: 0.8, fx: { mod: { speed: 0.12, vision: 0.15 } } });
t(4, V, 'outposts', 'Outposts', { req: ['trailblazing'], fx: { mod: { hubs: 1 } } });
t(4, V, 'old_roads', 'Old Roads', { needs: ['ruins'], fx: { mod: { speed: 0.08, research: 0.15 } } });
t(4, S, 'sowing', 'Sowing', { cap: true, k: 2.2, tm: 1.8, req: ['cooking', 'pottery', 'rafts'], needs: ['overseas'], cost: { food: 80, wood: 40, clay: 16 } });

// ---- Age 5: Pioneers
t(5, S, 'crop_rotation', 'Crop Rotation', { k: 0.6, fx: { unlock: ['bld_farm'] } });
t(5, S, 'baking', 'Baking', { req: ['crop_rotation'], cost: { clay: 5 }, fx: { unlock: ['bld_bakery'] } });
t(5, S, 'folk_medicine', 'Folk Medicine', { fx: { mod: { life: 0.15, regen: 0.004 } } });
t(5, C, 'carpentry', 'Carpentry', { k: 0.6, fx: { unlock: ['bld_cabin', 'bld_barn'], mod: { build: 0.2 } } });
t(5, C, 'mining', 'Mining', { needs: ['ore'], fx: { flag: ['mine'] } });
t(5, C, 'smithing', 'Smithing', { req: ['mining'], cost: { metal: 6 }, fx: { unlock: ['bld_smithy'], mod: { gather: 0.15 } } });
t(5, C, 'masonry', 'Masonry', { cost: { stone: 12 }, fx: { unlock: ['bld_stonewall', 'bld_stonetower'], mod: { bldHp: 0.2 } } });
t(5, L, 'writing', 'Writing', { cost: { wood: 8 }, fx: { unlock: ['bld_school'] } });
t(5, L, 'music', 'Music', { needs: ['dance'], fx: { unlock: ['bld_bandstand'] } });
t(5, L, 'cartography', 'Cartography', { req: ['writing'], fx: { flag: ['map'], reveal: 500 } });
t(5, L, 'antiquities', 'Antiquities', { needs: ['statue'], fx: { mod: { art: 0.3, research: 0.15 } } });
t(5, W, 'swordcraft', 'Swordcraft', { cost: { metal: 5 }, fx: { mod: { atk: 0.25, def: 3 } } });
t(5, W, 'drill', 'Drill', { req: ['swordcraft'], fx: { unlock: ['bld_barracks'], mod: { heroPow: 0.2 } } });
t(5, W, 'bowyers', 'Bowyers', { fx: { mod: { towerDmg: 0.3 }, flag: ['throw'] } });
t(5, V, 'sailing', 'Sailing', { needs: ['wreck'], cost: { wood: 12, fiber: 6 }, fx: { unlock: ['bld_harbor'] } });
t(5, V, 'wagon_trails', 'Wagon Trails', { cost: { wood: 10 }, fx: { unlock: ['bld_wagondepot'] } });
t(5, V, 'compass', 'Compass', { req: ['sailing'], needs: ['stars'], fx: { mod: { shipSpeed: 0.3 } } });
t(5, V, 'homesteads', 'Homesteads', { fx: { mod: { hubs: 1 } } });
t(5, C, 'steam_power', 'Steam Power', { cap: true, k: 2.2, tm: 1.8, req: ['smithing', 'writing', 'sailing'], needs: ['geyser'], cost: { metal: 24, wood: 40, food: 80 } });

// ---- Age 6: Machinists
t(6, S, 'canning', 'Canning', { k: 0.6, cost: { metal: 4 }, fx: { unlock: ['bld_cannery'] } });
t(6, S, 'sanitation', 'Sanitation', { fx: { mod: { life: 0.15, birth: 0.2 } } });
t(6, S, 'row_housing', 'Row Housing', { k: 0.6, fx: { unlock: ['bld_tenement'] } });
t(6, C, 'coal_mining', 'Coal Mining', { needs: ['coal'], fx: { flag: ['coal'], unlock: ['bld_mine'] } });
t(6, C, 'mass_production', 'Mass Production', { req: ['coal_mining'], cost: { metal: 8, coal: 6 }, fx: { unlock: ['bld_factory'] } });
t(6, C, 'steelmaking', 'Steelmaking', { req: ['mass_production'], fx: { mod: { bldHp: 0.3, def: 6, gather: 0.2 } } });
t(6, C, 'warehousing', 'Warehousing', { k: 0.6, fx: { unlock: ['bld_warehouse'] } });
t(6, L, 'universities', 'Universities', { cost: { stone: 10 }, fx: { unlock: ['bld_university'] } });
t(6, L, 'fine_arts', 'Fine Arts', { needs: ['ruins'], fx: { unlock: ['bld_gallery'] } });
t(6, L, 'printing', 'Printing', { req: ['universities'], fx: { mod: { research: 0.3 } } });
t(6, L, 'natural_history', 'Natural History', { needs: ['fossil'], fx: { mod: { research: 0.2, life: 0.05 } } });
t(6, W, 'artillery', 'Artillery', { cost: { metal: 8 }, fx: { unlock: ['bld_bastion'] } });
t(6, W, 'officer_corps', 'Officer Corps', { fx: { unlock: ['bld_academy'], mod: { heroPow: 0.2 } } });
t(6, W, 'rifling', 'Rifling', { req: ['artillery'], fx: { mod: { atk: 0.3, towerDmg: 0.2 }, flag: ['throw'] } });
t(6, V, 'railways', 'Railways', { cost: { metal: 10, coal: 5 }, fx: { unlock: ['bld_station'] } });
t(6, V, 'steamships', 'Steamships', { cost: { metal: 8, coal: 5 }, fx: { unlock: ['bld_steamharbor'] } });
t(6, V, 'telegraph', 'Telegraph', { req: ['railways'], fx: { mod: { warn: 25, vision: 0.2 } } });
t(6, V, 'colonies', 'Colonies', { fx: { mod: { hubs: 2 } } });
t(6, V, 'fire_mountain', 'Fire Mountain', { needs: ['lava'], fx: { mod: { extract: 0.3, craft: 0.2 } } });
t(6, L, 'electricity', 'Electricity', { cap: true, k: 2.2, tm: 1.8, req: ['mass_production', 'universities', 'railways'], needs: ['storm'], cost: { metal: 40, coal: 30, food: 100 } });

// ---- Age 7: Moderns
t(7, S, 'greenhouses', 'Greenhouses', { k: 0.6, fx: { unlock: ['bld_greenhouse'] } });
t(7, S, 'food_halls', 'Food Halls', { fx: { unlock: ['bld_foodhall'] } });
t(7, S, 'modern_medicine', 'Modern Medicine', { fx: { mod: { life: 0.25, regen: 0.006 } } });
t(7, S, 'high_rises', 'High Rises', { k: 0.6, fx: { unlock: ['bld_apartment'] } });
t(7, C, 'oil_drilling', 'Oil Drilling', { needs: ['tar'], fx: { flag: ['oil'], unlock: ['bld_derrick'] } });
t(7, C, 'assembly_lines', 'Assembly Lines', { req: ['oil_drilling'], cost: { metal: 10, oil: 5 }, fx: { unlock: ['bld_plant'] } });
t(7, C, 'logistics', 'Logistics', { k: 0.6, fx: { unlock: ['bld_depot'], mod: { carry: 0.3 } } });
t(7, L, 'laboratories', 'Laboratories', { cost: { metal: 8 }, fx: { unlock: ['bld_lab'] } });
t(7, L, 'broadcasting', 'Broadcasting', { fx: { unlock: ['bld_studio'] } });
t(7, L, 'computing', 'Computing', { req: ['laboratories'], fx: { mod: { research: 0.35 } } });
t(7, W, 'automation', 'Automated Defence', { cost: { metal: 10 }, fx: { unlock: ['bld_turret', 'bld_barrier'] } });
t(7, W, 'boot_camps', 'Boot Camps', { fx: { unlock: ['bld_bootcamp'], mod: { heroPow: 0.2 } } });
t(7, W, 'body_armour', 'Body Armour', { req: ['automation'], fx: { mod: { def: 12, hp: 0.2 } } });
t(7, V, 'trucking', 'Trucking', { cost: { metal: 8, oil: 5 }, fx: { unlock: ['bld_truckdepot'], mod: { speed: 0.1 } } });
t(7, V, 'container_shipping', 'Container Shipping', { cost: { metal: 12, oil: 6 }, fx: { unlock: ['bld_containerport'] } });
t(7, V, 'satellites', 'Satellites', { req: ['computing'], fx: { reveal: 1500, flag: ['map'] } });
t(7, V, 'metropolis', 'Metropolis', { fx: { mod: { hubs: 2, pop: 4 } } });
t(7, L, 'sky_metal', 'Sky Metal', { needs: ['meteor'], fx: { mod: { def: 8, bldHp: 0.2, research: 0.15 } } });
t(7, V, 'rocketry', 'Rocketry', { cap: true, k: 2.2, tm: 1.8, req: ['assembly_lines', 'laboratories', 'container_shipping'], needs: ['probe'], cost: { metal: 60, oil: 40, food: 120 } });

// ---- Age 8: Starborn
t(8, S, 'biodomes', 'Biodomes', { k: 0.6, fx: { unlock: ['bld_biodome'] } });
t(8, S, 'gene_therapy', 'Gene Therapy', { fx: { mod: { life: 0.25, regen: 0.006 } } });
t(8, S, 'hab_pods', 'Habitat Pods', { k: 0.6, fx: { unlock: ['bld_habpod'] } });
t(8, C, 'fusion', 'Fusion', { cost: { metal: 10 }, fx: { unlock: ['bld_reactor'] } });
t(8, C, 'crystal_cutting', 'Crystal Cutting', { needs: ['crystal'], fx: { flag: ['crystal'] } });
t(8, C, 'nanofabrication', 'Nanofabrication', { req: ['fusion', 'crystal_cutting'], cost: { crystal: 6, energy: 4 }, fx: { unlock: ['bld_nanoforge'], mod: { build: 0.3 } } });
t(8, C, 'vaults', 'Vaults', { k: 0.6, fx: { unlock: ['bld_vault'] } });
t(8, L, 'research_spires', 'Research Spires', { cost: { crystal: 5 }, fx: { unlock: ['bld_spire'] } });
t(8, L, 'holo_art', 'Holo Art', { fx: { unlock: ['bld_holo'] } });
t(8, L, 'xenology', 'Xenology', { needs: ['probe'], fx: { mod: { research: 0.3, atk: 0.15 } } });
t(8, W, 'laser_defence', 'Laser Defence', { cost: { crystal: 5, energy: 4 }, fx: { unlock: ['bld_laser', 'bld_fence'] } });
t(8, W, 'sim_training', 'Sim Training', { fx: { unlock: ['bld_simchamber'], mod: { heroPow: 0.25 } } });
t(8, W, 'powered_armour', 'Powered Armour', { req: ['laser_defence'], fx: { mod: { def: 20, hp: 0.25, atk: 0.2 } } });
t(8, V, 'launch_systems', 'Launch Systems', { cost: { metal: 14, energy: 6 }, fx: { unlock: ['bld_launchpad'] } });
t(8, V, 'maglev', 'Maglev', { fx: { unlock: ['bld_maglev'], mod: { speed: 0.12 } } });
t(8, V, 'orbital_survey', 'Orbital Survey', { req: ['launch_systems'], fx: { reveal: 5000, mod: { starSpeed: 0.3 } } });
t(8, L, 'mind_upload', 'Mind Upload', { cap: true, k: 2.2, tm: 1.8, req: ['nanofabrication', 'research_spires', 'launch_systems'], needs: ['monolith'], cost: { crystal: 40, energy: 40, food: 150 } });

// ---- Age 9: Synthetics
t(9, S, 'matter_synthesis', 'Matter Synthesis', { k: 0.6, fx: { unlock: ['bld_synthesizer'] } });
t(9, S, 'lattice_housing', 'Lattice Housing', { k: 0.6, fx: { unlock: ['bld_lattice'] } });
t(9, S, 'self_repair', 'Self Repair', { fx: { mod: { regen: 0.012, life: 0.3 } } });
t(9, C, 'harvesters', 'Harvesters', { cost: { energy: 6 }, fx: { unlock: ['bld_harvester'] } });
t(9, C, 'assemblers', 'Assemblers', { req: ['harvesters'], cost: { data: 4 }, fx: { unlock: ['bld_assembler'], mod: { build: 0.3 } } });
t(9, C, 'caches', 'Caches', { k: 0.6, fx: { unlock: ['bld_cache'] } });
t(9, L, 'mind_cores', 'Mind Cores', { cost: { crystal: 6, data: 3 }, fx: { unlock: ['bld_mindcore'] } });
t(9, L, 'pattern_reading', 'Pattern Reading', { needs: ['monolith'], fx: { mod: { research: 0.35 } } });
t(9, L, 'dream_engines', 'Dream Engines', { req: ['mind_cores'], fx: { mod: { art: 0.5, research: 0.15 } } });
t(9, W, 'drone_swarms', 'Drone Swarms', { cost: { data: 4 }, fx: { unlock: ['bld_dronehive', 'bld_gridwall'] } });
t(9, W, 'duel_arenas', 'Duel Arenas', { fx: { unlock: ['bld_arena'], mod: { heroPow: 0.25 } } });
t(9, W, 'phase_shields', 'Phase Shields', { req: ['drone_swarms'], fx: { mod: { def: 30, hp: 0.25 } } });
t(9, V, 'warp_gates', 'Warp Gates', { cost: { crystal: 10, energy: 8, data: 4 }, fx: { unlock: ['bld_warpgate'] } });
t(9, V, 'telepads', 'Telepads', { fx: { unlock: ['bld_telepad'], mod: { speed: 0.15 } } });
t(9, V, 'deep_scan', 'Deep Scan', { req: ['warp_gates'], fx: { mod: { starSpeed: 0.3, vision: 0.3 } } });
t(9, C, 'aether_sense', 'Aether Sense', { needs: ['aether'], fx: { flag: ['aether'] } });
t(9, L, 'resonance', 'Resonance', { cap: true, k: 2.2, tm: 1.8, req: ['mind_cores', 'warp_gates', 'aether_sense'], cost: { crystal: 60, data: 40, aether: 10 } });

// ---- Age 10: Lyra Kin
t(10, S, 'sky_gardens', 'Sky Gardens', { k: 0.6, fx: { unlock: ['bld_garden'] } });
t(10, S, 'light_spires', 'Light Spires', { k: 0.6, fx: { unlock: ['bld_lightspire'] } });
t(10, S, 'agelessness', 'Agelessness', { fx: { mod: { life: 0.6, regen: 0.012 } } });
t(10, C, 'aether_wells', 'Aether Wells', { cost: { crystal: 8 }, fx: { unlock: ['bld_aetherwell'] } });
t(10, C, 'resonance_forging', 'Resonance Forging', { req: ['aether_wells'], cost: { aether: 5 }, fx: { unlock: ['bld_resforge'] } });
t(10, C, 'reliquaries', 'Reliquaries', { k: 0.6, fx: { unlock: ['bld_reliquary'] } });
t(10, L, 'archives', 'Archives', { cost: { crystal: 8, aether: 4 }, fx: { unlock: ['bld_archive'] } });
t(10, L, 'choirs', 'Choirs', { fx: { unlock: ['bld_choir'] } });
t(10, L, 'star_memory', 'Star Memory', { req: ['archives'], fx: { mod: { research: 0.5 } } });
t(10, W, 'obelisks', 'Guardian Obelisks', { cost: { aether: 5 }, fx: { unlock: ['bld_obelisk', 'bld_lightwall'] } });
t(10, W, 'blade_temples', 'Blade Temples', { fx: { unlock: ['bld_bladetemple'], mod: { heroPow: 0.3 } } });
t(10, W, 'light_blades', 'Light Blades', { req: ['blade_temples'], fx: { mod: { atk: 0.4, def: 30 } } });
t(10, V, 'star_harbors', 'Star Harbors', { cost: { crystal: 12, aether: 8 }, fx: { unlock: ['bld_starharbor'] } });
t(10, V, 'far_sight', 'Far Sight', { fx: { mod: { vision: 0.5, starSpeed: 0.3 } } });
t(10, V, 'starlanes', 'Starlanes', { req: ['star_harbors'], fx: { mod: { starSpeed: 0.5, hubs: 3 } } });
t(10, L, 'great_song', 'The Great Song', { cap: true, k: 3, tm: 2.4, req: ['archives', 'star_harbors', 'resonance_forging'], cost: { aether: 60, crystal: 60, energy: 60 } });

export const TECH_LIST = T;
export const TECHS = {};
for (const x of T) TECHS[x.id] = x;
export const CAPSTONE = [null];
for (let a = 1; a <= 10; a++) CAPSTONE[a] = T.find((x) => x.age === a && x.cap).id;

// Layout for the tree view: columns of ages, rows of paths.
export const TREE = { colW: 520, rowH: 118, nodeW: 150, nodeH: 46 };
{
  const count = {};
  for (const x of T) {
    if (x.cap) continue;
    const key = x.age + ':' + x.path;
    const i = count[key] = (count[key] || 0) + 1;
    x.tx = (x.age - 1) * TREE.colW + 20 + ((i - 1) % 2) * 165 + (i > 2 ? 82 : 0);
    x.ty = x.path * TREE.rowH + (i > 2 ? 58 : 0) + ((i - 1) % 2) * 0;
    if (i > 2) x.ty = x.path * TREE.rowH + 54; else x.ty = x.path * TREE.rowH;
  }
  for (const x of T) {
    if (!x.cap) continue;
    x.tx = (x.age - 1) * TREE.colW + 356;
    x.ty = 2 * TREE.rowH + 27;
  }
}

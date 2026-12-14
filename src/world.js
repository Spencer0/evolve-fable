// World generation and spatial queries: heightmap, biomes, resource nodes,
// port sites, navigation grid, fog of war. Everything is derived from a seed
// so a save only needs the seed plus what the player changed.
import { WORLD_SIZE, NODES, NODE_IDS } from './data.js';
import { clamp, clamp01, lerp, smoothstep, fbm, noise2, ridged, hash2, mulberry32, MinHeap, TAU } from './util.js';

export const HN = 1024;            // height cells per side
export const HC = WORLD_SIZE / HN; // 4 units
export const BN = 512;             // biome / nav / fog cells per side
export const BC = WORLD_SIZE / BN; // 8 units
export const WADE = -0.25, SHALLOW = -0.9, DEEP = -2.5;

export const BIOMES = ['ocean', 'beach', 'meadow', 'forest', 'jungle', 'desert', 'swamp', 'snow', 'mountain', 'autumn', 'ember', 'shroom', 'crystal', 'storm', 'pine'];
const BI = {};
BIOMES.forEach((b, i) => { BI[b] = i; });
export const BIOME_INDEX = BI;

export const LANDS = [
  { x: 2048, z: 2048, r: 660, theme: 'home', lvl: 1, n: 'Homeland' },
  { x: 2960, z: 2830, r: 330, theme: 'jungle', lvl: 4, n: 'Jungle Isle' },
  { x: 950, z: 1930, r: 330, theme: 'autumn', lvl: 4, n: 'Amber Isle' },
  { x: 3330, z: 1880, r: 310, theme: 'desert', lvl: 5, n: 'Dune Isle' },
  { x: 2080, z: 800, r: 360, theme: 'snow', lvl: 5, n: 'Frost Isle' },
  { x: 1080, z: 3150, r: 310, theme: 'ember', lvl: 6, n: 'Ember Isle' },
  { x: 820, z: 800, r: 290, theme: 'shroom', lvl: 6, n: 'Spore Isle' },
  { x: 3350, z: 760, r: 300, theme: 'crystal', lvl: 7, n: 'Crystal Isle' },
  { x: 2120, z: 3520, r: 270, theme: 'storm', lvl: 7, n: 'Storm Isle' },
];
// Which islands hold each age's port sites: [land index, count]
const PORT_PLAN = { 4: [[2, 3], [1, 2]], 5: [[3, 3], [4, 2]], 6: [[5, 3], [6, 2]], 7: [[7, 3], [8, 2]] };

// node tables: density per 8u cell, [type, weight]...
const TABLE = {
  meadow: { d: 0.2, t: [['bush_berry', 3], ['bush_plain', 3], ['tree_oak', 2.2], ['tree_birch', 1.4], ['plant_twigs', 3], ['rock_small', 1], ['rock_medium', 0.6], ['anthill', 1.2], ['plant_mushrooms', 0.8], ['nest_eggs', 0.4], ['tree_sapling', 1], ['bush_fiber', 0.8], ['plant_pebbles', 0.8], ['termite_mound', 0.25], ['beehive', 0.2], ['rock_flint', 0.15], ['bones_pile', 0.06]], deco: 0.3, dt: [['plant_grass', 6], ['plant_flowers', 3], ['plant_fern', 0.6]] },
  forest: { d: 0.62, t: [['tree_oak', 6], ['tree_birch', 3], ['tree_pine', 2], ['bush_berry', 1.2], ['bush_blue', 0.8], ['bush_plain', 1.5], ['plant_twigs', 2], ['plant_mushrooms', 1.5], ['rock_mossy', 0.5], ['tree_sapling', 1], ['beehive', 0.3], ['nest_eggs', 0.3], ['anthill', 0.5], ['tree_dead', 0.3]], deco: 0.3, dt: [['plant_fern', 4], ['plant_grass', 3], ['plant_flowers', 1]] },
  pine: { d: 0.55, t: [['tree_pine', 8], ['tree_snowpine', 1], ['bush_blue', 1], ['rock_medium', 1], ['rock_mossy', 0.6], ['plant_twigs', 1.5], ['plant_mushrooms', 1], ['rock_flint', 0.3], ['ore_copper', 0.12]], deco: 0.2, dt: [['plant_fern', 3], ['plant_grass', 2]] },
  jungle: { d: 0.68, t: [['tree_jungle', 3], ['tree_palm', 4], ['bush_plain', 2], ['bush_berry', 1], ['bush_fiber', 1.5], ['termite_mound', 0.5], ['plant_mushrooms', 0.6], ['rock_mossy', 0.4], ['beehive', 0.3], ['clay_pit', 0.1]], deco: 0.36, dt: [['plant_fern', 6], ['plant_flowers', 2], ['plant_grass', 2]] },
  beach: { d: 0.1, t: [['tree_palm', 3], ['plant_pebbles', 2.5], ['driftwood', 1.2], ['rock_small', 0.8], ['bush_fiber', 0.6], ['nest_eggs', 0.2]], deco: 0.06, dt: [['plant_shells', 2], ['plant_grass', 1]] },
  desert: { d: 0.12, t: [['tree_cactus', 4], ['rock_medium', 2], ['rock_small', 2], ['tree_dead', 1], ['bones_pile', 0.4], ['ore_copper', 0.3], ['ore_gold', 0.12], ['rock_flint', 0.4], ['oil_seep', 0.06], ['plant_pebbles', 1]], deco: 0.04, dt: [['plant_grass', 1]] },
  swamp: { d: 0.4, t: [['tree_willow', 5], ['bush_fiber', 3], ['plant_cattail', 3], ['plant_mushrooms', 1.5], ['tree_dead', 1], ['clay_pit', 0.35], ['rock_mossy', 0.5], ['termite_mound', 0.2]], deco: 0.3, dt: [['plant_fern', 3], ['plant_grass', 3]] },
  snow: { d: 0.3, t: [['tree_snowpine', 6], ['rock_medium', 1.5], ['rock_large', 0.4], ['ice_spire', 0.15], ['ore_iron', 0.25], ['ore_coal', 0.2], ['tree_dead', 0.5]], deco: 0, dt: [] },
  mountain: { d: 0.25, t: [['rock_large', 2], ['rock_medium', 3], ['rock_small', 2], ['ore_copper', 0.5], ['ore_iron', 0.6], ['ore_coal', 0.4], ['ore_gold', 0.15], ['tree_pine', 1], ['rock_flint', 0.5]], deco: 0, dt: [] },
  autumn: { d: 0.5, t: [['tree_autumn', 6], ['tree_cherry', 2.5], ['tree_birch', 1.5], ['bush_berry', 1.2], ['bush_blue', 1], ['plant_mushrooms', 1.2], ['rock_medium', 0.6], ['ore_iron', 0.15], ['plant_twigs', 1]], deco: 0.34, dt: [['plant_flowers', 4], ['plant_grass', 3], ['plant_fern', 1]] },
  ember: { d: 0.22, t: [['lava_rock', 1.2], ['rock_large', 1.5], ['rock_medium', 2], ['tree_dead', 2.5], ['ore_coal', 1.2], ['ore_iron', 0.8], ['ore_gold', 0.2], ['oil_seep', 0.2], ['rock_flint', 0.5]], deco: 0, dt: [] },
  shroom: { d: 0.5, t: [['tree_mushroom', 6], ['plant_mushrooms', 4], ['bush_plain', 1], ['rock_mossy', 1], ['ore_coal', 0.3], ['oil_seep', 0.15], ['tree_willow', 1]], deco: 0.3, dt: [['plant_fern', 4], ['plant_flowers', 2]] },
  crystal: { d: 0.3, t: [['ore_crystal', 2.2], ['rock_large', 1], ['rock_medium', 1.5], ['ice_spire', 1], ['tree_snowpine', 1.5], ['ore_aether', 0.25], ['ore_iron', 0.4]], deco: 0, dt: [] },
  storm: { d: 0.3, t: [['rock_large', 1.5], ['tree_dead', 2], ['tree_pine', 2], ['ore_crystal', 0.6], ['oil_seep', 0.3], ['ore_coal', 0.5], ['rock_medium', 1.5], ['ore_aether', 0.15]], deco: 0.1, dt: [['plant_grass', 2]] },
};
for (const k in TABLE) {
  const tb = TABLE[k];
  tb.sum = tb.t.reduce((a, b) => a + b[1], 0);
  tb.dsum = tb.dt.reduce((a, b) => a + b[1], 0);
}
const LANDMARKS = {
  home: [['log_hollow', 7], ['cave_mouth', 3], ['hot_spring', 2], ['stone_circle', 1], ['ruins_pillars', 1], ['ruins_arch', 1], ['bones_pile', 4], ['tree_giant', 1], ['shipwreck', 1], ['geyser', 1], ['waterfall_rock', 2], ['giant_skeleton', 1], ['clay_pit', 3], ['rock_flint', 5], ['termite_mound', 6], ['ore_copper', 4]],
  jungle: [['ruins_arch', 2], ['statue_head', 2], ['cave_mouth', 1], ['hot_spring', 1], ['shipwreck', 1], ['tree_giant', 1], ['giant_skeleton', 1], ['ore_copper', 3]],
  autumn: [['stone_circle', 1], ['ruins_pillars', 2], ['cave_mouth', 1], ['shipwreck', 1], ['hot_spring', 1], ['statue_head', 1], ['ore_copper', 3], ['clay_pit', 2]],
  desert: [['statue_head', 2], ['giant_skeleton', 2], ['tar_bones', 2], ['ruins_pillars', 2], ['geyser', 1], ['meteor', 1]],
  snow: [['ice_spire', 4], ['cave_mouth', 2], ['geyser', 2], ['giant_skeleton', 1], ['crashed_probe', 1], ['hot_spring', 1]],
  ember: [['lava_rock', 5], ['tar_bones', 2], ['meteor', 2], ['cave_mouth', 1], ['geyser', 2]],
  shroom: [['monolith', 1], ['tar_bones', 2], ['ruins_arch', 1], ['meteor', 1], ['crashed_probe', 1]],
  crystal: [['monolith', 2], ['crashed_probe', 2], ['meteor', 1], ['ice_spire', 3]],
  storm: [['monolith', 1], ['crashed_probe', 2], ['tar_bones', 1], ['ruins_pillars', 1], ['meteor', 1]],
};

export class World {
  constructor(seed) {
    this.seed = seed >>> 0;
    this.size = WORLD_SIZE;
    this.h = new Float32Array((HN + 1) * (HN + 1));
    this.biome = new Uint8Array(BN * BN);
    this.level = new Uint8Array(BN * BN);    // danger level * 10
    this.landId = new Uint8Array(BN * BN);   // 255 = sea
    this.nav = new Uint8Array(BN * BN);      // 0 land 1 wade 2 shallow 3 deep
    this.fog = new Uint8Array(BN * BN);
    this.fogDirty = true;
    this.start = { x: 2048, z: 2048 };
    this.sites = [];
    this.nodeVersion = 0;
  }

  // ---------------------------------------------------------- generation --
  generate(progress) {
    const seed = this.seed;
    const h = this.h;
    const W = HN + 1;
    const sx = this.start.x, sz = this.start.z;
    const pond = { x: sx + 26, z: sz + 14, r: 15 };
    this.pond = pond;
    for (let j = 0; j <= HN; j++) {
      const z = j * HC;
      for (let i = 0; i <= HN; i++) {
        const x = i * HC;
        // warp
        const wx = x + fbm(x * 0.0021, z * 0.0021, seed + 11, 3) * 150;
        const wz = z + fbm(x * 0.0021, z * 0.0021, seed + 23, 3) * 150;
        let e = -1, id = 255;
        for (let k = 0; k < LANDS.length; k++) {
          const L = LANDS[k];
          const dx = wx - L.x, dz = wz - L.z;
          const ad = Math.abs(dx) + Math.abs(dz);
          if (ad > L.r * 1.6) continue;
          const ek = 1 - Math.sqrt(dx * dx + dz * dz) / L.r;
          if (ek > e) { e = ek; id = k; }
        }
        // ragged coasts: bays and capes
        if (e > -0.3 && e < 0.45) e += fbm(x * 0.0075, z * 0.0075, seed + 131, 4) * 0.2 * smoothstep(0.45, 0.1, e) * smoothstep(-0.3, -0.05, e);
        // islets
        const isl = fbm(x * 0.0032, z * 0.0032, seed + 71, 3);
        if (isl > 0.42 && e < 0.02) {
          const ei = (isl - 0.42) * 1.6;
          if (ei > e) { e = ei; id = 9; }
        }
        let y;
        if (e <= 0) {
          y = Math.max(-38, (e > -0.06 ? e * 42 : -2.52 + (e + 0.06) * 110) - 0.4 + noise2(x * 0.01, z * 0.01, seed + 5) * 1.5 * Math.min(1, -e * 6));
        } else {
          const ds = Math.hypot(x - sx, z - sz);
          const calm = id === 0 ? smoothstep(50, 300, ds) : 1;
          const coast = smoothstep(0, 0.14, e);
          let hill = fbm(x * 0.0055, z * 0.0055, seed + 3, 5) * 13 + 4;
          hill = hill * (0.25 + 0.75 * calm);
          const mm = smoothstep(0.0, 0.32, fbm(x * 0.0016, z * 0.0016, seed + 91, 3) + (id === 0 ? smoothstep(260, 520, ds) * 0.25 - 0.1 : 0.05));
          const mount = mm > 0 ? ridged(x * 0.0042, z * 0.0042, seed + 37, 4) * 62 * mm * calm * smoothstep(0.1, 0.35, e) : 0;
          y = coast * (2.2 + Math.max(-1.2, hill)) + mount + e * 6;
          // inland lakes
          const lk = fbm(x * 0.009, z * 0.009, seed + 53, 3);
          if (lk < -0.4 && e > 0.16 && mm < 0.4) y -= (-0.4 - lk) * 46 * smoothstep(0.16, 0.26, e);
          y = Math.max(y, -6);
          if (y > -0.3 && y < 0.25) y = y < 0 ? -0.35 : 0.3; // avoid z-fighting flats at the waterline
        }
        // the first pond
        const pd = Math.hypot(x - pond.x, z - pond.z);
        if (pd < pond.r + 8) y = lerp(y, -1.1, smoothstep(pond.r + 8, pond.r - 5, pd));
        h[j * W + i] = y;
        if (!(i & 1) && !(j & 1) && i < HN && j < HN) this.landId[(j >> 1) * BN + (i >> 1)] = e > 0 ? id : 255;
      }
      if (progress && (j & 63) === 0) progress(j / HN * 0.6);
    }
    // flatten the very start
    for (let j = -6; j <= 6; j++) for (let i = -6; i <= 6; i++) {
      const idx = (Math.round(sz / HC) + j) * W + Math.round(sx / HC) + i;
      const d = Math.hypot(i, j) / 6;
      h[idx] = lerp(Math.max(h[idx], 1.6), h[idx], smoothstep(0.4, 1, d));
    }
    this._biomes();
    if (progress) progress(0.7);
    this._nav();
    this._nodes();
    if (progress) progress(0.9);
    this._sites();
    if (progress) progress(1);
  }

  _biomes() {
    const seed = this.seed;
    for (let j = 0; j < BN; j++) {
      for (let i = 0; i < BN; i++) {
        const x = (i + 0.5) * BC, z = (j + 0.5) * BC;
        const y = this.heightAt(x, z);
        const idx = j * BN + i;
        const id = this.landId[idx];
        let b = BI.ocean, lvl = 10;
        if (y > WADE) {
          const L = id < 9 ? LANDS[id] : null;
          const theme = L ? L.theme : 'islet';
          const jit = noise2(x * 0.012, z * 0.012, seed + 7);
          if (y < 1.15 + jit * 0.3) b = BI.beach;
          else if (y > 44 + jit * 4) b = BI.snow;
          else if (y > 30 + jit * 5) b = BI.mountain;
          else if (theme === 'home') {
            const dx = x - L.x, dz = z - L.z;
            const d = Math.hypot(dx, dz) + jit * 50;
            const moist = fbm(x * 0.004, z * 0.004, seed + 19, 3);
            if (d < 250) b = moist > 0.12 ? BI.forest : BI.meadow;
            else {
              const nx = dx / (d + 1), nz = dz / (d + 1);
              const scores = [-nz + jit * 0.3, nz - jit * 0.2, nx + moist * 0.4, -nx - moist * 0.4];
              let best = 0;
              for (let k = 1; k < 4; k++) if (scores[k] > scores[best]) best = k;
              if (best === 0) b = d > 520 ? BI.snow : BI.pine;
              else if (best === 1) b = BI.jungle;
              else if (best === 2) b = d > 420 ? BI.desert : (moist > 0.1 ? BI.forest : BI.meadow);
              else b = BI.swamp;
              if (d < 320 && moist < -0.1) b = BI.meadow;
            }
          } else if (theme === 'islet') b = y < 2.5 ? BI.beach : (jit > 0 ? BI.jungle : BI.meadow);
          else if (theme === 'autumn') b = BI.autumn;
          else b = BI[theme];
          if (L) {
            const d = Math.hypot(x - L.x, z - L.z);
            lvl = id === 0 ? 10 + clamp((d - 150) / 150, 0, 3.2) * 10 : L.lvl * 10 + clamp(1 - d / L.r, 0, 1) * 8;
          } else lvl = 35;
        }
        this.biome[idx] = b;
        this.level[idx] = Math.round(lvl);
      }
    }
  }

  _nav() {
    for (let j = 0; j < BN; j++) for (let i = 0; i < BN; i++) {
      const y = this.heightAt((i + 0.5) * BC, (j + 0.5) * BC);
      this.nav[j * BN + i] = y > WADE ? 0 : y > SHALLOW ? 1 : y > DEEP ? 2 : 3;
    }
    // open sea: navigable water joined to the map edge (ponds and lakes are not)
    const sea = this.sea = new Uint8Array(BN * BN), q = new Int32Array(BN * BN);
    let qh = 0, qt = 0;
    sea[0] = 1; q[qt++] = 0;
    while (qh < qt) {
      const c = q[qh++], ci = c % BN, cj = (c / BN) | 0;
      for (let k = 0; k < 4; k++) {
        const ni = ci + (k === 0 ? 1 : k === 1 ? -1 : 0), nj = cj + (k === 2 ? 1 : k === 3 ? -1 : 0);
        if (ni < 0 || nj < 0 || ni >= BN || nj >= BN) continue;
        const nc = nj * BN + ni;
        if (sea[nc] || this.nav[nc] < 2) continue;
        sea[nc] = 1; q[qt++] = nc;
      }
    }
  }

  _nodes() {
    const seed = this.seed;
    const cap = 150000;
    const n = this.nodes = {
      count: 0, cap,
      type: new Uint8Array(cap), x: new Float32Array(cap), z: new Float32Array(cap),
      rot: new Float32Array(cap), scale: new Float32Array(cap), amt: new Float32Array(cap),
      state: new Uint8Array(cap), // 0 ok, 1 depleted, 2 hidden (animated elsewhere), 3 gone
      regrow: new Float32Array(cap), user: new Int32Array(cap),
    };
    const add = (type, x, z, rot, scale) => {
      if (n.count >= cap) return -1;
      const i = n.count++;
      const def = NODES[type];
      n.type[i] = def.idx; n.x[i] = x; n.z[i] = z; n.rot[i] = rot; n.scale[i] = scale;
      n.amt[i] = def.amt || 0; n.state[i] = 0; n.regrow[i] = 0; n.user[i] = 0;
      return i;
    };
    this._addNode = add;
    const sx = this.start.x, sz = this.start.z;
    // main pass
    for (let j = 2; j < BN - 2; j++) for (let i = 2; i < BN - 2; i++) {
      const idx = j * BN + i;
      const b = this.biome[idx];
      const r0 = hash2(i, j, seed + 101);
      const x = (i + 0.15 + hash2(i, j, seed + 102) * 0.7) * BC;
      const z = (j + 0.15 + hash2(i, j, seed + 103) * 0.7) * BC;
      if (b === BI.ocean) {
        const nv = this.nav[idx];
        if (nv === 1 && r0 < 0.05) add('plant_lily', x, z, r0 * 60, 0.8 + r0 * 4);
        else if (nv === 2 && r0 < 0.035) add(r0 < 0.014 ? 'fish_spot' : 'coral', x, z, r0 * 90, 1);
        continue;
      }
      const tb = TABLE[BIOMES[b]];
      if (!tb) continue;
      const ds = Math.hypot(x - sx, z - sz);
      let dens = tb.d;
      if (b === BI.meadow) dens *= 0.35 + 1.5 * smoothstep(-0.15, 0.35, fbm(x * 0.013, z * 0.013, seed + 61, 2));
      if (ds < 9) dens = 0;
      const y = this.heightAt(x, z);
      if (y < 0.3) continue;
      if (r0 < dens) {
        let r = hash2(i, j, seed + 104) * tb.sum, type = tb.t[0][0];
        for (let k = 0; k < tb.t.length; k++) { r -= tb.t[k][1]; if (r <= 0) { type = tb.t[k][0]; break; } }
        const def = NODES[type];
        if (ds < 70 && (def.tree && !def.soft) && r0 > dens * 0.35) continue; // keep the cradle open
        const sc = (def.tree ? 0.8 : 0.85) + hash2(i, j, seed + 105) * 0.45;
        add(type, x, z, hash2(i, j, seed + 106) * TAU, sc);
      }
      // decoration pass (two tries per cell)
      for (let k = 0; k < 2; k++) {
        if (tb.dsum > 0 && hash2(i * 2 + k, j, seed + 110) < tb.deco) {
          let r = hash2(i * 2 + k, j, seed + 111) * tb.dsum, type = tb.dt[0][0];
          for (let q = 0; q < tb.dt.length; q++) { r -= tb.dt[q][1]; if (r <= 0) { type = tb.dt[q][0]; break; } }
          add(type, (i + hash2(i * 2 + k, j, seed + 112)) * BC, (j + hash2(i * 2 + k, j, seed + 113)) * BC, hash2(i, j * 2 + k, seed + 114) * TAU, 0.8 + hash2(i, j * 2 + k, seed + 115) * 0.6);
        }
      }
    }
    // guaranteed cradle: food, twigs and things to find near the start
    const rng = mulberry32(seed + 999);
    const ring = (type, count, r0, r1, sc = 1) => {
      for (let k = 0; k < count; k++) {
        for (let tries = 0; tries < 30; tries++) {
          const a = rng() * TAU, r = r0 + rng() * (r1 - r0);
          const x = sx + Math.cos(a) * r, z = sz + Math.sin(a) * r;
          if (this.heightAt(x, z) > 0.5 && !this.nodeNear(x, z, 2.2)) { add(type, x, z, rng() * TAU, sc * (0.9 + rng() * 0.3)); break; }
        }
      }
    };
    this._buildGrid();
    ring('bush_berry', 7, 9, 34); ring('plant_twigs', 12, 6, 40); ring('anthill', 5, 12, 46);
    ring('plant_mushrooms', 4, 14, 50); ring('nest_eggs', 2, 30, 70); ring('log_hollow', 1, 60, 95);
    ring('plant_pebbles', 6, 20, 60); ring('tree_oak', 5, 22, 60); ring('tree_birch', 3, 26, 64);
    ring('bones_pile', 1, 80, 130); ring('termite_mound', 2, 70, 140); ring('beehive', 2, 60, 130);
    ring('tree_palm', 3, 40, 90); ring('rock_flint', 2, 90, 170); ring('bush_fiber', 5, 30, 80);
    // landmarks per landmass
    for (let k = 0; k < LANDS.length; k++) {
      const L = LANDS[k];
      const list = LANDMARKS[L.theme] || [];
      for (const [type, count] of list) {
        const def = NODES[type];
        for (let c = 0; c < count; c++) {
          for (let tries = 0; tries < 60; tries++) {
            const a = rng() * TAU, r = (0.12 + rng() * 0.78) * L.r;
            const x = L.x + Math.cos(a) * r, z = L.z + Math.sin(a) * r;
            const y = this.heightAt(x, z);
            if (k === 0 && Math.hypot(x - sx, z - sz) < 70) continue;
            if (type === 'shipwreck') { if (y > 1.2 || y < 0.1) continue; }
            else if (y < 1.4 || y > 40) continue;
            if (type === 'cave_mouth' && this.slopeAt(x, z) < 0.12 && tries < 40) continue;
            if (this.slopeAt(x, z) > 0.5 && (def.r || 0) > 1.5) continue;
            this._clearAround(x, z, (def.r || 1) + 1.5);
            add(type, x, z, rng() * TAU, 1);
            break;
          }
        }
      }
    }
    this._buildGrid();
  }

  _clearAround(x, z, r) {
    const n = this.nodes;
    for (let i = 0; i < n.count; i++) {
      const dx = n.x[i] - x, dz = n.z[i] - z;
      if (dx * dx + dz * dz < r * r) n.state[i] = 3;
    }
  }

  _buildGrid() {
    const n = this.nodes;
    const GC = 32, GN = WORLD_SIZE / GC;
    this.GC = GC; this.GN = GN;
    const counts = new Int32Array(GN * GN + 1);
    for (let i = 0; i < n.count; i++) counts[this._cell(n.x[i], n.z[i]) + 1]++;
    for (let i = 0; i < GN * GN; i++) counts[i + 1] += counts[i];
    const items = new Int32Array(n.count);
    const fill = counts.slice(0, GN * GN);
    for (let i = 0; i < n.count; i++) items[fill[this._cell(n.x[i], n.z[i])]++] = i;
    this.gridStart = counts; this.gridItems = items; this.gridBuilt = n.count;
    this.extra = new Map();
  }
  _cell(x, z) {
    const GN = this.GN || 128, GC = this.GC || 32;
    return clamp(Math.floor(z / GC), 0, GN - 1) * GN + clamp(Math.floor(x / GC), 0, GN - 1);
  }

  // Add a node at runtime (events, graves, wreckage).
  addNode(type, x, z, rot = 0, scale = 1) {
    const i = this._addNode(type, x, z, rot, scale);
    if (i < 0) return -1;
    const c = this._cell(x, z);
    let arr = this.extra.get(c);
    if (!arr) this.extra.set(c, arr = []);
    arr.push(i);
    this.nodeVersion++;
    return i;
  }

  forNodes(x, z, r, cb) {
    const GC = this.GC, GN = this.GN;
    const i0 = clamp(Math.floor((x - r) / GC), 0, GN - 1), i1 = clamp(Math.floor((x + r) / GC), 0, GN - 1);
    const j0 = clamp(Math.floor((z - r) / GC), 0, GN - 1), j1 = clamp(Math.floor((z + r) / GC), 0, GN - 1);
    const n = this.nodes, r2 = r * r;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const c = j * GN + i;
      for (let k = this.gridStart[c]; k < this.gridStart[c + 1]; k++) {
        const id = this.gridItems[k];
        const dx = n.x[id] - x, dz = n.z[id] - z;
        if (dx * dx + dz * dz <= r2 && n.state[id] !== 3) if (cb(id, dx * dx + dz * dz) === false) return;
      }
      const ex = this.extra.get(c);
      if (ex) for (let k = 0; k < ex.length; k++) {
        const id = ex[k];
        const dx = n.x[id] - x, dz = n.z[id] - z;
        if (dx * dx + dz * dz <= r2 && n.state[id] !== 3) if (cb(id, dx * dx + dz * dz) === false) return;
      }
    }
  }
  nodeNear(x, z, r) {
    let found = false;
    if (!this.gridStart) return false;
    this.forNodes(x, z, r, () => { found = true; return false; });
    return found;
  }
  nodeDef(i) { return NODES[NODE_IDS[this.nodes.type[i]]]; }

  _sites() {
    const rng = mulberry32(this.seed + 4242);
    const sx = this.start.x, sz = this.start.z;
    const sites = this.sites = [];
    const landSpot = (x, z) => {
      for (let r = 0; r < 120; r += 6) for (let a = 0; a < 8; a++) {
        const px = x + Math.cos(a * 0.785) * r, pz = z + Math.sin(a * 0.785) * r;
        const y = this.heightAt(px, pz);
        if (y > 1.0 && y < 30 && this.slopeAt(px, pz) < 0.35) return [px, pz];
      }
      return [x, z];
    };
    const radii = { 1: [95, 125, 150, 180, 215], 2: [270, 300, 330, 360, 390], 3: [440, 480, 520, 560, 600] };
    for (let age = 1; age <= 3; age++) {
      const a0 = rng() * TAU;
      for (let k = 0; k < 5; k++) {
        const a = a0 + k * TAU / 5 + (rng() - 0.5) * 0.7;
        let r = radii[age][k];
        let x = sx + Math.cos(a) * r, z = sz + Math.sin(a) * r;
        // pull inwards until on land
        while (r > 40 && this.heightAt(x, z) < 1.2) { r -= 12; x = sx + Math.cos(a) * r; z = sz + Math.sin(a) * r; }
        [x, z] = landSpot(x, z);
        sites.push({ id: sites.length, age, x, z, dir: rng() * TAU, secured: false, land: 0 });
      }
    }
    for (let age = 4; age <= 7; age++) {
      for (const [li, count] of PORT_PLAN[age]) {
        const L = LANDS[li];
        const a0 = rng() * TAU;
        for (let k = 0; k < count; k++) {
          const a = a0 + k * TAU / count + (rng() - 0.5) * 0.6;
          // walk out from the island centre until the shore
          let r = L.r * 0.3, x = L.x, z = L.z, last = [L.x, L.z];
          for (; r < L.r * 1.7; r += 3) {
            x = L.x + Math.cos(a) * r; z = L.z + Math.sin(a) * r;
            const y = this.heightAt(x, z);
            if (y > 1.0) last = [x, z];
            if (y < -1.2) break;
          }
          sites.push({ id: sites.length, age, x: last[0], z: last[1], dir: a, secured: false, land: li, coast: true });
        }
      }
    }
    for (const s of sites) {
      this._clearAround(s.x, s.z, 7);
      this._flatten(s.x, s.z, 7);
    }
    this._nav();
  }

  _flatten(x, z, r) {
    const W = HN + 1;
    const y0 = Math.max(1.2, this.heightAt(x, z));
    const c = Math.ceil(r / HC) + 2;
    const ci = Math.round(x / HC), cj = Math.round(z / HC);
    for (let j = -c; j <= c; j++) for (let i = -c; i <= c; i++) {
      const ii = ci + i, jj = cj + j;
      if (ii < 0 || jj < 0 || ii > HN || jj > HN) continue;
      const d = Math.hypot(ii * HC - x, jj * HC - z);
      const t = smoothstep(r + 6, r - 1, d);
      const idx = jj * W + ii;
      if (this.h[idx] > WADE - 0.3 || t > 0.9) this.h[idx] = lerp(this.h[idx], y0, t);
    }
  }
  // Level ground under a building (kept in saves via the building list).
  flattenFor(x, z, r) { this._flatten(x, z, r); this.terrainDirty = this.terrainDirty || []; this.terrainDirty.push([x, z, r + 8]); }
  // Cut the bank down to a level quay for a shore building; water and beach stay as they are.
  terraceFor(x, z, r, y) {
    const W = HN + 1, c = Math.ceil((r + 7) / HC) + 1;
    const ci = Math.round(x / HC), cj = Math.round(z / HC);
    for (let j = -c; j <= c; j++) for (let i = -c; i <= c; i++) {
      const ii = ci + i, jj = cj + j;
      if (ii < 0 || jj < 0 || ii > HN || jj > HN) continue;
      const idx = jj * W + ii;
      if (this.h[idx] <= y) continue;
      const t = smoothstep(r + 7, r, Math.hypot(ii * HC - x, jj * HC - z));
      this.h[idx] = lerp(this.h[idx], y, t);
    }
    this.terrainDirty = this.terrainDirty || []; this.terrainDirty.push([x, z, r + 9]);
  }

  // ------------------------------------------------------------- queries --
  heightAt(x, z) {
    const fx = clamp(x / HC, 0, HN - 0.001), fz = clamp(z / HC, 0, HN - 0.001);
    const i = Math.floor(fx), j = Math.floor(fz);
    const u = fx - i, v = fz - j;
    const W = HN + 1, h = this.h;
    const a = h[j * W + i], b = h[j * W + i + 1], c = h[(j + 1) * W + i], d = h[(j + 1) * W + i + 1];
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }
  groundY(x, z) { return Math.max(this.heightAt(x, z), -0.05); }
  slopeAt(x, z) {
    const e = 2;
    const dx = this.heightAt(x + e, z) - this.heightAt(x - e, z);
    const dz = this.heightAt(x, z + e) - this.heightAt(x, z - e);
    return Math.hypot(dx, dz) / (2 * e);
  }
  bcell(x, z) { return clamp(Math.floor(z / BC), 0, BN - 1) * BN + clamp(Math.floor(x / BC), 0, BN - 1); }
  biomeAt(x, z) { return this.biome[this.bcell(x, z)]; }
  biomeName(x, z) { return BIOMES[this.biome[this.bcell(x, z)]]; }
  levelAt(x, z) { return this.level[this.bcell(x, z)] / 10; }
  landAt(x, z) { return this.landId[this.bcell(x, z)]; }
  navAt(x, z) { return this.nav[this.bcell(x, z)]; }
  inBounds(x, z) { return x > 16 && z > 16 && x < this.size - 16 && z < this.size - 16; }
  isCoast(x, z, r = 14) {
    // land here, with deep-enough water close by; returns direction to water or null
    if (this.heightAt(x, z) < 0.4) return null;
    let bx = 0, bz = 0, found = false;
    for (let a = 0; a < 16; a++) {
      const ang = a * TAU / 16;
      const y = this.heightAt(x + Math.cos(ang) * r, z + Math.sin(ang) * r);
      if (y < SHALLOW && this.sea[this.bcell(x + Math.cos(ang) * r, z + Math.sin(ang) * r)]) { bx += Math.cos(ang); bz += Math.sin(ang); found = true; }
    }
    return found ? Math.atan2(bz, bx) : null;
  }

  // ------------------------------------------------------------------ fog --
  reveal(x, z, r) {
    const ci = x / BC, cj = z / BC, cr = r / BC;
    const i0 = Math.max(0, Math.floor(ci - cr - 1)), i1 = Math.min(BN - 1, Math.ceil(ci + cr + 1));
    const j0 = Math.max(0, Math.floor(cj - cr - 1)), j1 = Math.min(BN - 1, Math.ceil(cj + cr + 1));
    const fog = this.fog;
    let changed = false;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const d = Math.hypot(i + 0.5 - ci, j + 0.5 - cj);
      const v = d < cr - 1 ? 255 : d < cr + 1 ? Math.round((cr + 1 - d) * 127) : 0;
      const idx = j * BN + i;
      if (v > fog[idx]) { fog[idx] = v; changed = true; }
    }
    if (changed) this.fogDirty = true;
    return changed;
  }
  seen(x, z) { return this.fog[this.bcell(x, z)] > 90; }

  // ---------------------------------------------------------- pathfinding --
  // mode: 0 land walker (land + wade), 1 swimmer (+shallow), 2 ship (shallow + deep), 3 flyer
  passable(c, mode) {
    const v = this.nav[c];
    if (mode === 0) return v <= 1;
    if (mode === 1) return v <= 2;
    if (mode === 2) return v >= 2;
    return true;
  }
  lineClear(x0, z0, x1, z1, mode) {
    if (mode === 3) return true;
    const d = Math.hypot(x1 - x0, z1 - z0);
    const steps = Math.ceil(d / (BC * 0.5));
    for (let s = 0; s <= steps; s++) {
      const t = steps ? s / steps : 0;
      if (!this.passable(this.bcell(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t), mode)) return false;
    }
    return true;
  }
  nearestPassable(x, z, mode, maxR = 40) {
    const ci = clamp(Math.floor(x / BC), 0, BN - 1), cj = clamp(Math.floor(z / BC), 0, BN - 1);
    if (this.passable(cj * BN + ci, mode)) return [x, z];
    for (let r = 1; r <= maxR; r++) {
      let best = null, bd = 1e9;
      for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
        const ii = ci + i, jj = cj + j;
        if (ii < 0 || jj < 0 || ii >= BN || jj >= BN) continue;
        if (this.passable(jj * BN + ii, mode)) {
          const d = i * i + j * j;
          if (d < bd) { bd = d; best = [(ii + 0.5) * BC, (jj + 0.5) * BC]; }
        }
      }
      if (best) return best;
    }
    return null;
  }
  findPath(x0, z0, x1, z1, mode) {
    if (mode === 3 || this.lineClear(x0, z0, x1, z1, mode)) return [[x1, z1]];
    const goal = this.nearestPassable(x1, z1, mode);
    const startP = this.nearestPassable(x0, z0, mode, 6);
    if (!goal || !startP) return null;
    const si = Math.floor(startP[0] / BC), sj = Math.floor(startP[1] / BC);
    const gi = Math.floor(goal[0] / BC), gj = Math.floor(goal[1] / BC);
    const start = sj * BN + si, target = gj * BN + gi;
    if (!this._g) {
      this._g = new Float32Array(BN * BN); this._from = new Int32Array(BN * BN);
      this._stamp = new Uint32Array(BN * BN); this._closed = new Uint32Array(BN * BN);
      this._heap = new MinHeap(4096); this._tick = 0;
    }
    const g = this._g, from = this._from, stamp = this._stamp, closed = this._closed, heap = this._heap;
    const tick = ++this._tick;
    heap.clear();
    g[start] = 0; from[start] = -1; stamp[start] = tick;
    heap.push(start, 0);
    let found = false, expansions = 0, best = start, bestH = 1e9;
    const DI = [1, -1, 0, 0, 1, 1, -1, -1], DJ = [0, 0, 1, -1, 1, -1, 1, -1];
    while (heap.n > 0 && expansions < 90000) {
      const c = heap.pop();
      if (closed[c] === tick) continue;
      closed[c] = tick;
      expansions++;
      if (c === target) { found = true; break; }
      const ci = c % BN, cj = (c / BN) | 0;
      const hh = Math.abs(ci - gi) + Math.abs(cj - gj);
      if (hh < bestH) { bestH = hh; best = c; }
      for (let k = 0; k < 8; k++) {
        const ni = ci + DI[k], nj = cj + DJ[k];
        if (ni < 0 || nj < 0 || ni >= BN || nj >= BN) continue;
        const nc = nj * BN + ni;
        if (closed[nc] === tick || !this.passable(nc, mode)) continue;
        if (k >= 4 && (!this.passable(cj * BN + ni, mode) || !this.passable(nj * BN + ci, mode))) continue;
        let cost = k < 4 ? 1 : 1.4142;
        if (mode <= 1 && this.nav[nc] > 0) cost *= 2.2; // prefer dry land
        const ng = g[c] + cost;
        if (stamp[nc] !== tick || ng < g[nc]) {
          g[nc] = ng; from[nc] = c; stamp[nc] = tick;
          const dx = Math.abs(ni - gi), dz = Math.abs(nj - gj);
          heap.push(nc, ng + (dx + dz) + (1.4142 - 2) * Math.min(dx, dz));
        }
      }
    }
    let c = found ? target : best;
    const cells = [];
    while (c !== -1 && cells.length < 4000) { cells.push(c); c = from[c]; }
    cells.reverse();
    const pts = cells.map((q) => [((q % BN) + 0.5) * BC, (((q / BN) | 0) + 0.5) * BC]);
    if (found && this.passable(this.bcell(x1, z1), mode)) pts.push([x1, z1]);
    // string pulling
    const out = [];
    let ax = x0, az = z0, i = 0;
    while (i < pts.length) {
      let far = i;
      for (let k = Math.min(pts.length - 1, i + 40); k > i; k--) {
        if (this.lineClear(ax, az, pts[k][0], pts[k][1], mode)) { far = k; break; }
      }
      out.push(pts[far]);
      ax = pts[far][0]; az = pts[far][1];
      i = far + 1;
    }
    return out;
  }
}

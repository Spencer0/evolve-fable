// Saving to localStorage: the world is rebuilt from its seed, then changed
// things (people, buildings, touched nodes, explored map) are laid back on.
import { BUILDINGS, NODE_IDS } from './data.js';
import { BN } from './world.js';

const KEY = 'wild-origins-save-v1';
const UNIT_SKIP = new Set(['net', 'selected', 'prevJob', 'path', 'hidden', 'fireB', 'wander']);

function b64(bytes) { let s = ''; for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)); return btoa(s); }
function unb64(str) { const s = atob(str), out = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i); return out; }

export function hasSave() { try { return !!localStorage.getItem(KEY); } catch (e) { return false; } }
export function peekSave() { try { const d = JSON.parse(localStorage.getItem(KEY)); return d ? { seed: d.seed, age: d.g.age, time: d.g.time } : null; } catch (e) { return null; } }
export function clearSave() { try { localStorage.removeItem(KEY); } catch (e) { /* private mode */ } }

export function saveGame(game, cam) {
  if (game.over || game.cine) return false;
  const w = game.world, n = w.nodes;
  const plain = (o, skip) => { const out = {}; for (const k in o) { if (skip && skip.has(k)) continue; const v = o[k]; if (typeof v === 'function') continue; out[k] = v; } return out; };
  const units = game.units.filter((u) => !u.deadT).map((u) => {
    const o = plain(u, UNIT_SKIP);
    const j = u.job;
    o.job = j.type === 'attack' || j.type === 'hide' ? { type: 'idle' } : { ...j, held: false, post: undefined };
    return o;
  });
  const fog = new Uint8Array(BN * BN / 8);
  for (let i = 0; i < BN * BN; i++) if (w.fog[i] > 90) fog[i >> 3] |= 1 << (i & 7);
  const touched = [];
  for (const i of game.touched) touched.push([i, n.state[i], Math.round(n.amt[i])]);
  const data = {
    v: 1, seed: w.seed, at: Date.now(),
    g: {
      time: game.time, clock: game.clock, age: game.age, know: game.know, culture: game.culture, nextId: game.nextId,
      techs: [...game.techs], disc: [...game.disc], research: game.research, resSeen: [...game.resSeen],
      said: game.said, heroes: game.heroes, firstBorn: game.firstBorn, stats: game.stats,
      raid: { next: game.raid.next, count: game.raid.count }, wxNext: game.weather.next, eventT: game.eventT,
      starSecured: [...game.starSecured], expeditions: game.expeditions, regrow: game.regrow, fires: game.fires, pending: game.pending,
      fruit: [...game.fruit],
    },
    units,
    blds: game.buildings.map((b) => plain(b, new Set(['net', 'netRef', 'selected']))),
    nets: game.nets.map((net) => ({ hubs: net.hubs.map((h) => h.id), stock: net.stock, birthT: net.birthT })),
    ships: game.ships.filter((s) => !s.caravan).map((s) => ({ ...plain(s, new Set(['crew', 'selected', 'path'])), crew: s.crew.map((u) => u.id) })),
    sites: w.sites.map((s) => [s.secured ? 1 : 0, s.built ? 1 : 0, s.building || 0]),
    dyn: game.dyn.map((i) => [NODE_IDS[n.type[i]], n.x[i], n.z[i], n.rot[i], n.scale[i]]),
    touched, fog: b64(fog),
    cam: cam ? { x: cam.x, z: cam.z, dist: cam.dist, yaw: cam.yaw } : null,
  };
  try { localStorage.setItem(KEY, JSON.stringify(data)); return true; } catch (e) { return false; }
}

export function readSave() { try { return JSON.parse(localStorage.getItem(KEY)); } catch (e) { return null; } }

// `game` must be a fresh Game on a world generated from data.seed.
export function applySave(game, data) {
  const w = game.world, n = w.nodes, g = data.g;
  Object.assign(game, { time: g.time, clock: g.clock, age: g.age, know: g.know, culture: g.culture, nextId: g.nextId, research: g.research, said: g.said || {}, heroes: g.heroes || 0, firstBorn: g.firstBorn || {}, stats: g.stats, eventT: g.eventT, expeditions: g.expeditions || [], regrow: g.regrow || [], fires: g.fires || [], pending: g.pending || [] });
  game.techs = new Set(g.techs); game.disc = new Set(g.disc); game.resSeen = new Set(g.resSeen); game.starSecured = new Set(g.starSecured);
  game.fruit = new Map(g.fruit || []);
  game.raid.next = Math.max(g.raid.next, g.time + 60); game.raid.count = g.raid.count;
  game.weather.next = Math.max(g.wxNext || 0, g.time + 60);
  // world
  for (const d of data.dyn) { const i = w.addNode(d[0], d[1], d[2], d[3], d[4]); if (i >= 0) game.dyn.push(i); }
  for (const [i, st, amt] of data.touched) { if (i < n.count) { n.state[i] = st; n.amt[i] = amt; game.touched.add(i); } }
  data.sites.forEach((s, i) => { const o = w.sites[i]; if (o) { o.secured = !!s[0]; o.built = !!s[1]; o.building = s[2] || null; } });
  const fog = unb64(data.fog);
  for (let i = 0; i < BN * BN; i++) if (fog[i >> 3] & (1 << (i & 7))) w.fog[i] = 255;
  w.fogDirty = true; w.fogVersion = (w.fogVersion || 0) + 1; w.nodeVersion++;
  // buildings and their supply networks
  for (const o of data.blds) {
    const b = { ...o };
    game.buildings.push(b); game.byId.set(b.id, b);
    if (!BUILDINGS[b.type].coast) w.flattenFor(b.x, b.z, BUILDINGS[b.type].r + 0.6);
    else w.terraceFor(b.x, b.z, BUILDINGS[b.type].r + 1, (BUILDINGS[b.type].deck || 0.6) - 0.12);
  }
  for (const s of data.nets) {
    const net = game.newNet();
    Object.assign(net.stock, s.stock); net.birthT = s.birthT;
    net.hubs = s.hubs.map((id) => game.byId.get(id)).filter(Boolean);
    for (const h of net.hubs) h.net = net;
  }
  game.recalcMods();
  game.rebuildNets();
  // people
  for (const o of data.units) {
    const u = { ...o, selected: false };
    u.job = u.job || { type: 'idle' }; u.st = 'start'; u.path = null;
    if (u.aboard && !data.ships.some((s) => s.id === u.aboard)) u.aboard = 0;
    game.units.push(u); game.byId.set(u.id, u);
    u.net = game.netAt(u.x, u.z);
  }
  for (const o of data.ships) {
    const s = { ...o, crew: o.crew.map((id) => game.byId.get(id)).filter(Boolean), path: null };
    game.ships.push(s); game.byId.set(s.id, s);
  }
  game.linksDirty = true;
  game.hintT = 40;
}

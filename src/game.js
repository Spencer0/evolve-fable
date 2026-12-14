// The simulation: state, economy, research, population, commands.
import { SPECIES, RES, NODES, NODE_IDS, MOBS, BUILDINGS, BUILDINGS_LIST, HUB_BY_AGE, VESSELS, STAR_PORTS, GEAR_COST, DISC, LINES, HERO_NAMES, MAX_AGE, TOOLS } from './data.js';
import { TECHS, TECH_LIST, CAPSTONE } from './techs.js';
import { clamp, clamp01, lerp, dist, dist2, mulberry32, pick, TAU } from './util.js';
import { makeUnit, updateUnit, refreshUnit, setJob, separate } from './units.js';
import { updateMobs, updateZones, updateEvents, updateProjectiles, spawnRaid } from './mobs.js';
import { SHALLOW } from './world.js';

export const DAY = 420; // seconds per day
const PHYS = Object.keys(RES).filter((k) => !RES[k].global);
const AGE_SC = [0, 1, 2.2, 5, 10, 20, 40, 80, 150, 280, 500];

export class Game {
  constructor(world) {
    this.world = world;
    this.rng = mulberry32(world.seed + 7);
    this.time = 0;
    this.clock = DAY * 0.08;
    this.age = 1;
    this.units = []; this.mobs = []; this.buildings = []; this.ships = []; this.projectiles = [];
    this.byId = new Map();
    this.nextId = 1;
    this.nets = [];
    this.know = 0; this.culture = 0;
    this.techs = new Set(); this.disc = new Set(); this.research = null;
    this.mods = {}; this.flags = new Set(); this.unlocked = new Set(['bld_burrow']);
    this.resSeen = new Set();
    this.listeners = {};
    this.weather = { rain: 0, t: 0, next: 500 + this.rng() * 300, strike: 0 };
    this.raid = { next: 330, count: 0, warn: 0 };
    this.eventT = { meteor: 900, herd: 400 };
    this.selection = []; this.hover = null; this.hoverNode = -1; this.placing = null;
    this.zones = new Map(); this.zoneT = 0;
    this.touched = new Set(); this.fruit = new Map();
    this.expeditions = []; this.starSecured = new Set();
    this.cine = null;
    this.stats = { born: 0, died: 0, kills: 0, start: Date.now() };
    this.said = {}; this.hintT = 50; this.bubbles = [];
    this.floaters = [];
    this.over = false; this.won = false;
    this.speed = 1;
    this.heroes = 0; this.firstBorn = {};
    this.alerts = [];
    this.dyn = []; this.fires = []; this.pending = []; this.regrow = [];
    this.recalcMods();
  }

  // -------------------------------------------------------------- events --
  on(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  emit(type, data) { const l = this.listeners[type]; if (l) for (const fn of l) fn(data); }
  id() { return this.nextId++; }
  tod() { return (this.clock % DAY) / DAY; }
  isNight() { const t = this.tod(); return t > 0.64 && t < 0.95; }
  buildingById(id) { const e = this.byId.get(id); return e && e.kind === 'bld' ? e : null; }

  // ---------------------------------------------------------- new / start --
  start() {
    const w = this.world, sx = w.start.x, sz = w.start.z;
    for (let i = 0; i < 5; i++) {
      const a = i / 5 * TAU;
      const u = makeUnit(this, 1, sx + Math.cos(a) * 1.2, sz + Math.sin(a) * 1.2);
      u.age = u.life * (0.02 + i * 0.05);
      u.growth = 1;
    }
    w.reveal(sx, sz, 56);
    this.bubbleSoon('start', 3);
  }

  // ------------------------------------------------------------- economy --
  recalcMods() {
    const m = { gather: 0, gather_food: 0, gather_wood: 0, gather_stone: 0, carry: 0, speed: 0, atk: 0, def: 0, hp: 0, vision: 0, life: 0, research: 0, build: 0, cook: 0, art: 0, craft: 0, birth: 0, pop: 0, store: 0, towerDmg: 0, bldHp: 0, shipSpeed: 0, starSpeed: 0, heroPow: 0, regen: 0, farm: 0, extract: 0, warn: 0, hubs: 0, meat: 0 };
    const flags = new Set();
    const unlocked = new Set(['bld_burrow']);
    for (const id of this.techs) {
      const t = TECHS[id];
      if (!t) continue;
      const fx = t.fx;
      if (fx.mod) for (const k in fx.mod) m[k] = (m[k] || 0) + fx.mod[k];
      if (fx.flag) for (const f of fx.flag) flags.add(f);
      if (fx.unlock) for (const b of fx.unlock) unlocked.add(b);
    }
    for (let a = 1; a <= this.age; a++) unlocked.add(HUB_BY_AGE[a]);
    this.mods = m; this.flags = flags; this.unlocked = unlocked;
    for (const u of this.units) refreshUnit(this, u);
  }
  hubs() { return this.buildings.filter((b) => b.role === 'hub' && b.done); }
  netAt(x, z) {
    let best = null, bd = 1e18;
    for (const b of this.buildings) {
      if (b.role !== 'hub' || !b.net) continue;
      const d = dist2(x, z, b.x, b.z);
      if (d < bd) { bd = d; best = b; }
    }
    return best ? best.net : null;
  }
  hubAt(x, z, doneOnly = true) {
    let best = null, bd = 1e18;
    for (const b of this.buildings) {
      if (b.role !== 'hub' || (doneOnly && !b.done)) continue;
      const d = dist2(x, z, b.x, b.z);
      if (d < bd) { bd = d; best = b; }
    }
    return best;
  }
  newNet() {
    const net = { id: this.id(), stock: {}, cap: 60, pop: 0, popCap: 0, hubs: [] };
    for (const k of PHYS) net.stock[k] = 0;
    this.nets.push(net);
    return net;
  }
  // Rebuild supply networks: hubs joined by transport depots share one stock.
  rebuildNets() {
    const hubs = this.buildings.filter((b) => b.role === 'hub' && (b.done || b.net));
    if (!hubs.length) { this.nets = []; return; }
    // per-hub share of the old stock
    const share = new Map();
    for (const h of hubs) {
      const s = {};
      if (h.net) { const n = Math.max(1, h.net.hubs.length); for (const k of PHYS) s[k] = (h.net.stock[k] || 0) / n; }
      else for (const k of PHYS) s[k] = 0;
      share.set(h, s);
    }
    for (const h of hubs) h.link = 0;
    for (const b of this.buildings) {
      if (b.role !== 'transport' || !b.done) continue;
      const h = this.hubAt(b.x, b.z);
      if (h && dist(h.x, h.z, b.x, b.z) < 90) h.link = Math.max(h.link, BUILDINGS[b.type].link);
    }
    const parent = new Map();
    const find = (a) => { while (parent.get(a) !== a) a = parent.get(a); return a; };
    for (const h of hubs) parent.set(h, h);
    for (let i = 0; i < hubs.length; i++) for (let j = i + 1; j < hubs.length; j++) {
      const a = hubs[i], b = hubs[j];
      if (a.link > 0 && b.link > 0 && dist(a.x, a.z, b.x, b.z) <= Math.min(a.link, b.link)) parent.set(find(a), find(b));
    }
    const groups = new Map();
    for (const h of hubs) { const r = find(h); if (!groups.has(r)) groups.set(r, []); groups.get(r).push(h); }
    this.nets = [];
    for (const members of groups.values()) {
      const net = this.newNet();
      net.hubs = members;
      for (const h of members) { const s = share.get(h); for (const k of PHYS) net.stock[k] += s[k]; h.net = net; }
    }
    this.recalcCaps();
    this.linksDirty = true;
    for (const u of this.units) if (!u.deadT) u.net = this.netAt(u.x, u.z) || this.nets[0] || null;
  }
  recalcCaps() {
    for (const net of this.nets) { net.cap = 0; net.popCap = 0; }
    for (const b of this.buildings) {
      if (!b.done) continue;
      const def = BUILDINGS[b.type];
      const net = b.role === 'hub' ? b.net : this.netAt(b.x, b.z);
      if (!net) continue;
      b.netRef = net;
      if (def.store) net.cap += def.store * (1 + this.mods.store);
      if (def.pop) net.popCap += def.pop + (b.role === 'hub' ? this.mods.pop : 0);
    }
  }
  gain(net, res, amt, x, z) {
    if (amt <= 0) return 0;
    this.resSeen.add(res);
    if (res === 'knowledge') { this.know += amt; return amt; }
    if (res === 'culture') { this.culture += amt; return amt; }
    if (!net) return 0;
    const room = Math.max(0, net.cap - (net.stock[res] || 0));
    const add = Math.min(room, amt);
    net.stock[res] = (net.stock[res] || 0) + add;
    if (add < amt) net.full = this.time;
    if (x !== undefined && add > 0) this.floaters.push({ x, z, res, amt: add, t: 0 });
    return add;
  }
  has(net, cost, kMul = 1) {
    for (const k in cost) {
      const need = cost[k] * kMul;
      if (k === 'knowledge') { if (this.know < need) return false; }
      else if (k === 'culture') { if (this.culture < need) return false; }
      else if (!net || (net.stock[k] || 0) < need) return false;
    }
    return true;
  }
  pay(net, cost) {
    if (!this.has(net, cost)) return false;
    for (const k in cost) {
      if (k === 'knowledge') this.know -= cost[k];
      else if (k === 'culture') this.culture -= cost[k];
      else net.stock[k] -= cost[k];
    }
    return true;
  }
  popOf(net) { let n = 0; for (const u of this.units) if (!u.deadT && u.net === net) n++; return n; }

  // ----------------------------------------------------------- discovery --
  discover(id, unit) {
    if (this.disc.has(id) || !DISC[id]) return false;
    this.disc.add(id);
    const d = DISC[id];
    this.know += Math.round(4 * AGE_SC[Math.min(this.age, d.age + 1)] ** 0.9 + 3);
    this.resSeen.add('knowledge');
    if (unit && d.found) this.say(unit, d.found, 4.5);
    this.emit('discover', { id, unit });
    // any tech newly visible?
    for (const t of TECH_LIST) if (t.age <= this.age && t.needs.includes(id) && this.techVisible(t)) { this.ideaT = 6; break; }
    return true;
  }
  techVisible(t) {
    if (t.age > this.age) return false;
    for (const r of t.req) if (!this.techs.has(r)) return false;
    return true;
  }
  techState(t) {
    // 'done' | 'active' | 'ready' | 'mystery' (needs a discovery) | 'locked' (prereqs) | 'hidden'
    if (this.techs.has(t.id)) return 'done';
    if (t.age > this.age) return 'hidden';
    if (this.research && this.research.id === t.id) return 'active';
    for (const n of t.needs) if (!this.disc.has(n)) return 'mystery';
    for (const r of t.req) if (!this.techs.has(r)) return 'locked';
    return 'ready';
  }
  mainNet() { const h = this.hubAt(this.world.start.x, this.world.start.z); return h ? h.net : this.nets[0] || null; }
  canResearch(t, net) {
    if (this.techState(t) !== 'ready' || this.research) return false;
    return this.know >= t.k && this.has(net || this.mainNet(), t.cost);
  }
  startResearch(id, net) {
    const t = TECHS[id];
    net = net || this.mainNet();
    if (!t || !this.canResearch(t, net)) return false;
    this.know -= t.k;
    this.pay(net, t.cost);
    this.research = { id, t: 0, time: t.time };
    this.emit('sound', { name: 'research' });
    return true;
  }
  finishResearch() {
    const id = this.research.id;
    this.research = null;
    this.techs.add(id);
    this.recalcMods();
    const t = TECHS[id];
    if (t.fx.reveal) for (const h of this.hubs()) this.world.reveal(h.x, h.z, t.fx.reveal);
    this.emit('tech', { id });
    this.emit('sound', { name: 'tech' });
    const u = this.anyUnit();
    if (u) { u.cheerT = 2.5; if (t.cap) this.say(u, pick(this.rng, LINES.evolve), 5); }
  }
  portsSecured(age) {
    if (age >= 8) { let n = 0; for (const p of STAR_PORTS) if (p.age === age && this.starSecured.has(p.id)) n++; return n; }
    let n = 0;
    for (const s of this.world.sites) if (s.age === age && s.secured) n++;
    return n;
  }
  canEvolve() { return this.age < MAX_AGE && this.techs.has(CAPSTONE[this.age]) && this.portsSecured(this.age) >= 5 && !this.cine; }
  canAscend() { return this.age === MAX_AGE && this.techs.has(CAPSTONE[MAX_AGE]) && this.portsSecured(MAX_AGE) >= 5 && !this.won && !this.cine; }
  evolve() {
    if (!this.canEvolve()) return false;
    // the first of the new kind: a hero if there is one, else a healthy adult near home
    let best = null, bs = -1e9;
    const hub = this.hubs()[0];
    for (const u of this.units) {
      if (u.deadT || u.aboard || u.sp !== this.age) continue;
      const s = (u.hero ? 1000 : 0) - u.age / u.life * 100 - (hub ? dist(u.x, u.z, hub.x, hub.z) * 0.2 : 0);
      if (s > bs) { bs = s; best = u; }
    }
    if (!best) best = this.units.find((u) => !u.deadT && !u.aboard);
    if (!best) return false;
    setJob(this, best, { type: 'idle' });
    best.path = null;
    best.evo = { t: 0, from: best.sp, to: this.age + 1 };
    this.cine = { type: 'evolve', unit: best, t: 0, dur: 9, from: best.sp, to: this.age + 1 };
    this.emit('cine', this.cine);
    this.emit('sound', { name: 'evolve' });
    return true;
  }
  finishEvolve() {
    const c = this.cine, u = c.unit;
    this.age = c.to;
    u.sp = c.to; u.evo = null; u.age = 0; u.life = SPECIES[c.to].life * (1 + this.mods.life) * (u.hero ? 1.8 : 1);
    refreshUnit(this, u); u.hp = u.maxHp;
    this.firstBorn[c.to] = true;
    this.recalcMods();
    this.raid.next = Math.max(this.raid.next, this.time + 150);
    this.hintT = 30;
    this.emit('age', { age: this.age });
  }
  ascend() {
    if (!this.canAscend()) return false;
    this.cine = { type: 'ascend', t: 0, dur: 14 };
    this.emit('cine', this.cine);
    this.emit('sound', { name: 'evolve' });
    return true;
  }

  // ------------------------------------------------------------ buildings --
  canPlace(type, x, z, rot) {
    const def = BUILDINGS[type], w = this.world;
    if (!w.inBounds(x, z) || !w.seen(x, z)) return { ok: false };
    let site = null;
    for (const s of w.sites) if (!s.secured && !s.building && dist(x, z, s.x, s.z) < 14) { site = s; break; }
    if (def.onSite) {
      if (!site) return { ok: false };
      return { ok: true, x: site.x, z: site.z, rot: site.dir + Math.PI, site };
    }
    if (def.star) site = null;
    if (def.coast) {
      if (site && site.coast) {
        const dir = w.isCoast(site.x, site.z, 16);
        return { ok: true, x: site.x, z: site.z, rot: dir !== null ? this.coastRot(dir) : site.dir, site };
      }
      const dir = w.isCoast(x, z, def.r + 1.5);
      if (dir === null || w.heightAt(x, z) < 0.5) return { ok: false };
      rot = this.coastRot(dir);
    } else {
      if (w.heightAt(x, z) < 0.6) return { ok: false };
      if (w.slopeAt(x, z) > 0.7) return { ok: false };
      // corners on dry land
      for (let a = 0; a < 6; a++) if (w.heightAt(x + Math.cos(a) * def.r, z + Math.sin(a) * def.r) < 0.2) return { ok: false };
    }
    for (const b of this.buildings) {
      const bd = BUILDINGS[b.type];
      if (dist(x, z, b.x, b.z) < (def.r + bd.r) * (def.wall && bd.wall ? 0.45 : 0.92)) return { ok: false };
    }
    for (const s of w.sites) if (s !== site && dist(x, z, s.x, s.z) < def.r + 4.5) return { ok: false };
    if (def.role === 'hub') {
      const hubs = this.buildings.filter((b) => b.role === 'hub');
      if (hubs.length >= 1 + this.mods.hubs) return { ok: false, why: 'hubs' };
      for (const h of hubs) if (dist(x, z, h.x, h.z) < 150) return { ok: false, why: 'near' };
    } else if (!def.onSite && !def.coast) {
      const h = this.hubAt(x, z, false);
      if (!h || dist(x, z, h.x, h.z) > 110 + this.age * 12) return { ok: false, why: 'far' };
    }
    return { ok: true, x, z, rot, site: def.coast ? site : null };
  }
  // building models face -Z in game space; rotate so the front points at the water
  coastRot(dir) { return Math.atan2(Math.cos(dir), Math.sin(dir)); }
  placeBuilding(type, x, z, rot, builders) {
    const def = BUILDINGS[type];
    const res = this.canPlace(type, x, z, rot);
    if (!res.ok) return null;
    const net = this.netAt(res.x, res.z) || this.mainNet();
    const first = def.role === 'hub' && !this.buildings.some((b) => b.role === 'hub');
    if (!first && !this.pay(net, def.cost)) { this.complain(builders, 'cantRes'); return null; }
    const w = this.world;
    if (!def.coast) w.flattenFor(res.x, res.z, def.r + 0.6);
    else w.terraceFor(res.x, res.z, def.r + 1, (def.deck || 0.6) - 0.12);
    w._clearNodes = null;
    const n = w.nodes;
    w.forNodes(res.x, res.z, def.r + 0.8, (i) => { n.state[i] = 3; this.touched.add(i); });
    w.nodeVersion++;
    const b = {
      id: this.id(), kind: 'bld', type, role: def.role, x: res.x, z: res.z, y: def.coast ? 0 : Math.max(0.1, w.heightAt(res.x, res.z)), rot: res.rot || 0,
      progress: 0, done: false, hp: def.hp * 0.2, maxHp: def.hp * (1 + this.mods.bldHp), r: def.r, workers: 0, building: 0, hitT: 0, cd: 0, t: 0,
    };
    if (res.site) { b.site = res.site.id; res.site.building = b.id; }
    if (def.role === 'hub') b.net = first ? this.newNet() : null;
    this.buildings.push(b); this.byId.set(b.id, b);
    if (first) { b.net.hubs = [b]; b.net.cap = def.store; }
    if (builders) for (const u of builders) setJob(this, u, { type: 'build', bid: b.id });
    this.emit('sound', { name: 'place', x: b.x, z: b.z });
    return b;
  }
  completeBuilding(b) {
    const def = BUILDINGS[b.type];
    b.done = true; b.progress = 1; b.hp = b.maxHp = def.hp * (1 + this.mods.bldHp);
    b.upgrading = false;
    if (b.role === 'hub') { if (!b.net) b.net = this.newNet(); this.rebuildNets(); } else if (b.role === 'transport') this.rebuildNets();
    else this.recalcCaps();
    this.world.reveal(b.x, b.z, def.vis || 26);
    if (b.site !== undefined) {
      const s = this.world.sites[b.site];
      if (s && !s.secured && def.portAges && s.age >= def.portAges[0] - 9) {
        s.secured = true; s.built = true;
        this.world.reveal(s.x, s.z, 90);
        this.know += 6 * AGE_SC[s.age];
        const u = this.nearestUnit(b.x, b.z, 40);
        if (u) this.say(u, pick(this.rng, LINES.port), 4);
        this.emit('port', { site: s });
        this.emit('sound', { name: 'port' });
      }
    }
    this.emit('built', { b });
    this.emit('sound', { name: 'built', x: b.x, z: b.z });
  }
  upgradeHub(b) {
    const next = HUB_BY_AGE[this.age];
    if (b.role !== 'hub' || !b.done || b.type === next) return false;
    const def = BUILDINGS[next];
    if (!this.pay(b.net, def.cost)) { this.complain(null, 'cantRes', b); return false; }
    b.prevType = b.type; b.type = next; b.done = false; b.progress = 0.02; b.upgrading = true; b.r = def.r;
    this.world.flattenFor(b.x, b.z, def.r + 0.6);
    const n = this.world.nodes;
    this.world.forNodes(b.x, b.z, def.r + 0.8, (i) => { n.state[i] = 3; this.touched.add(i); });
    this.world.nodeVersion++;
    for (const u of this.unitsNear(b.x, b.z, 40)) if (u.job.type === 'idle' || (u.job.type === 'work' && u.job.bid === b.id)) setJob(this, u, { type: 'build', bid: b.id });
    return true;
  }
  demolish(b) {
    if (b.role === 'hub' && this.buildings.filter((x) => x.role === 'hub').length <= 1) return false;
    this.removeBuilding(b);
    return true;
  }
  removeBuilding(b) {
    const i = this.buildings.indexOf(b);
    if (i < 0) return;
    this.buildings.splice(i, 1); this.byId.delete(b.id);
    if (b.site !== undefined) { const s = this.world.sites[b.site]; if (s) { s.building = null; if (!s.secured) s.built = false; } }
    for (const u of this.units) if ((u.job.bid === b.id)) setJob(this, u, { type: 'idle' });
    if (b.role === 'hub' || b.role === 'transport') this.rebuildNets(); else this.recalcCaps();
    if (this.selection.includes(b)) this.select([]);
    this.emit('sound', { name: 'crash', x: b.x, z: b.z });
  }
  damageBuilding(b, dmg) {
    b.hp -= dmg; b.hitT = 1;
    if (b.hp <= 0) {
      const u = this.nearestUnit(b.x, b.z, 60);
      if (u && b.role === 'hub') this.say(u, pick(this.rng, LINES.hubDown), 4);
      this.removeBuilding(b);
    }
  }

  updateBuildings(dt) {
    const m = this.mods;
    for (const b of this.buildings) {
      b.t += dt;
      if (b.hitT > 0) b.hitT = Math.max(0, b.hitT - dt * 3);
      const def = BUILDINGS[b.type];
      if (!b.done) { if (b.progress >= 1) this.completeBuilding(b); continue; }
      if (b.hp < b.maxHp) b.hp = Math.min(b.maxHp, b.hp + b.maxHp * 0.002 * dt);
      const net = b.role === 'hub' ? b.net : (b.netRef || this.netAt(b.x, b.z));
      const wk = b.workers;
      // hubs let people think when there is no better place for it
      const work = def.work || (b.role === 'hub' ? 'research' : null);
      if (wk > 0 && work) {
        const ageK = AGE_SC[def.age];
        if (work === 'research') {
          this.know += wk * 0.1 * (def.rate || 1) * (1 + m.research) * dt;
          this.resSeen.add('knowledge');
        } else if (work === 'cook') {
          const rate = wk * 0.22 * (def.rate || 1) * (1 + m.cook) * dt;
          const use = Math.min(rate, net ? net.stock.food : 0);
          if (use > 0) { net.stock.food -= use; this.gain(net, 'meal', use); }
        } else if (work === 'art') {
          this.culture += wk * 0.05 * (def.rate || 1) * (1 + m.art) * dt;
          this.resSeen.add('culture');
        } else if (work === 'farm') {
          this.gain(net, def.alsoCook ? 'meal' : 'food', wk * 0.33 * (def.rate || 1) * (1 + m.farm) * dt);
        } else if (work === 'extract') {
          const per = wk * (def.rate || 0.5) * ageK / 12 * (1 + m.extract) * dt;
          for (const r of def.out) this.gain(net, r, per / def.out.length * (r === def.out[0] ? 1.4 : 0.8));
        } else if (work === 'craft') {
          const cost = GEAR_COST[Math.max(3, Math.min(10, this.age))];
          b.acc = (b.acc || 0) + wk * 0.05 * (def.rate || 1) * (1 + m.craft) * dt;
          while (b.acc >= 1) {
            if (net && this.pay(net, cost)) { this.gain(net, 'gear', 1, b.x, b.z); b.acc -= 1; }
            else { b.acc = 1; break; }
          }
        }
      }
      // vessels under construction at ports
      if (b.vessel) {
        const s = this.byId.get(b.vessel);
        if (!s) b.vessel = null;
        else if (!s.done) {
          s.progress += dt / VESSELS[s.type].bt * (0.3 + 0.7 * Math.min(3, wk) / 1.5) * (1 + m.build);
          if (s.progress >= 1) { s.done = true; s.progress = 1; const u = this.nearestUnit(b.x, b.z, 50); if (u) this.say(u, pick(this.rng, LINES.ship), 4); this.emit('sound', { name: 'built', x: b.x, z: b.z }); }
        }
      }
      // towers shoot
      if (def.def) {
        b.cd -= dt;
        if (b.cd <= 0) {
          let best = null, bd = def.def.range * def.def.range;
          for (const mob of this.mobs) {
            if (mob.deadT || !mob.hostile) continue;
            const d = dist2(b.x, b.z, mob.x, mob.z);
            if (d < bd) { bd = d; best = mob; }
          }
          if (best) {
            b.cd = def.def.cd;
            const h = b.r * 2.2 + 2;
            this.shoot(b, best, def.def.dmg * (1 + m.towerDmg), def.def.proj, b.x, b.y + h, b.z);
          } else b.cd = 0.4;
        }
      }
    }
  }
  shoot(from, target, dmg, model, x, y, z) {
    const d = Math.max(0.1, dist(x, z, target.x, target.z));
    const sp = model === 'proj_bolt' ? 60 : 30;
    const t = d / sp;
    this.projectiles.push({
      id: this.id(), model: model || 'proj_rock', x, y, z, vx: (target.x - x) / t, vz: (target.z - z) / t,
      vy: ((target.y || 0) + 0.5 - y) / t + (model === 'proj_bolt' ? 0 : 0.5 * 18 * t), g: model === 'proj_bolt' ? 0 : 18,
      t, target, dmg, from, scale: model === 'proj_rock' ? clamp(dmg / 12, 0.5, 2) : 1,
    });
    this.emit('sound', { name: model === 'proj_bolt' ? 'zap' : 'throw', x, z });
  }

  // ----------------------------------------------------------- population --
  updatePopulation(dt) {
    for (const net of this.nets) {
      net.birthT = (net.birthT || 30) - dt * (1 + this.mods.birth);
      if (net.birthT > 0) continue;
      net.birthT = 26 + this.rng() * 12;
      const pop = this.popOf(net);
      if (pop >= net.popCap) { if (pop > 0 && this.rng() < 0.3) this.bubbleSoon('crowded', 0, net); continue; }
      const cost = Math.round(6 + this.age * 4);
      const food = net.stock.food + net.stock.meal * 2.5;
      if (food < cost + pop * 1.5) continue;
      this.eat(net, cost);
      const homes = this.buildings.filter((b) => b.done && BUILDINGS[b.type].pop && (b.role === 'hub' ? b.net : b.netRef) === net);
      if (!homes.length) continue;
      const home = pick(this.rng, homes);
      const a = this.rng() * TAU;
      const u = makeUnit(this, this.age, home.x + Math.cos(a) * (home.r + 0.6), home.z + Math.sin(a) * (home.r + 0.6));
      u.growth = 0; u.bornT = 0; u.anim = 'born';
      this.stats.born++;
      this.emit('birth', { u });
      this.emit('sound', { name: 'born', x: u.x, z: u.z });
      const near = this.nearestUnit(u.x, u.z, 30, u);
      if (near) {
        if (!this.firstBorn['b' + this.age] && this.age > 1) { this.firstBorn['b' + this.age] = true; this.say(near, pick(this.rng, LINES.bornNew), 4.5); }
        else if (this.rng() < 0.35) this.say(near, pick(this.rng, LINES.born), 3);
      }
    }
  }
  eat(net, amt) {
    // meals first (they go further), then raw food
    const mealVal = 2.5;
    let need = amt;
    const fromMeal = Math.min(net.stock.meal, need / mealVal);
    net.stock.meal -= fromMeal; need -= fromMeal * mealVal;
    const fromFood = Math.min(net.stock.food, need);
    net.stock.food -= fromFood; need -= fromFood;
    return need <= 0.001;
  }

  // -------------------------------------------------------------- queries --
  anyUnit() { for (const u of this.units) if (!u.deadT && !u.aboard) return u; return null; }
  nearestUnit(x, z, maxD = 1e9, except) {
    let best = null, bd = maxD * maxD;
    for (const u of this.units) {
      if (u.deadT || u.aboard || u === except) continue;
      const d = dist2(x, z, u.x, u.z);
      if (d < bd) { bd = d; best = u; }
    }
    return best;
  }
  unitsNear(x, z, r) { const out = []; const r2 = r * r; for (const u of this.units) if (!u.deadT && !u.aboard && dist2(x, z, u.x, u.z) < r2) out.push(u); return out; }
  buildingAt(x, z, pad = 0) {
    for (const b of this.buildings) if (dist(x, z, b.x, b.z) < b.r + pad) return b;
    return null;
  }

  // ----------------------------------------------------------------- chat --
  say(e, text, dur = 3.5) {
    if (!e || e.deadT) return;
    this.bubbles = this.bubbles.filter((b) => b.e !== e);
    this.bubbles.push({ e, text, t: 0, dur });
    this.emit('sound', { name: 'chat', x: e.x, z: e.z });
  }
  bubbleSoon(key, delay = 0, net) {
    const now = this.time;
    if (this.said[key] && now - this.said[key] < 45) return;
    this.said[key] = now + delay;
    this.pendingSay = this.pendingSay || [];
    this.pendingSay.push({ key, at: now + delay, net });
  }
  complain(units, key, at) {
    let u = units && units.length ? units[0] : null;
    if (!u && at) u = this.nearestUnit(at.x, at.z, 80);
    if (!u) u = this.anyUnit();
    if (u && (u.sayT || 0) <= 0) { this.say(u, pick(this.rng, LINES[key]), 2.6); u.sayT = 3; }
  }
  updateChat(dt) {
    for (const b of this.bubbles) b.t += dt;
    this.bubbles = this.bubbles.filter((b) => b.t < b.dur && !b.e.deadT);
    for (const f of this.floaters) f.t += dt;
    this.floaters = this.floaters.filter((f) => f.t < 1.4);
    if (this.pendingSay && this.pendingSay.length) {
      const keep = [];
      for (const p of this.pendingSay) {
        if (this.time < p.at) { keep.push(p); continue; }
        let u = null;
        if (p.net) u = this.units.find((x) => !x.deadT && !x.aboard && x.net === p.net);
        if (!u) u = this.speaker();
        if (u) this.say(u, typeof p.key === 'string' && LINES[p.key] ? pick(this.rng, LINES[p.key]) : p.key, 4);
      }
      this.pendingSay = keep;
    }
    if (this.ideaT > 0) { this.ideaT -= dt; if (this.ideaT <= 0) this.bubbleSoon('idea'); }
    // vague hints about undiscovered things relevant to this age
    this.hintT -= dt;
    if (this.hintT <= 0) {
      this.hintT = 55 + this.rng() * 40;
      const want = [];
      for (const t of TECH_LIST) {
        if (t.age !== this.age || this.techs.has(t.id)) continue;
        for (const n of t.needs) if (!this.disc.has(n) && DISC[n] && DISC[n].hint) want.push([n, t.cap ? 4 : 1]);
      }
      const r = this.rng();
      if (!this.buildings.length) this.bubbleSoon('start');
      else if (this.canEvolve() && r < 0.7) this.bubbleSoon('evolve');
      else if (want.length && r < 0.75) {
        let total = 0; for (const x of want) total += x[1];
        let q = this.rng() * total, id = want[0][0];
        for (const x of want) { q -= x[1]; if (q <= 0) { id = x[0]; break; } }
        const u = this.speaker();
        if (u) this.say(u, DISC[id].hint, 5);
      } else if (this.techs.has(CAPSTONE[this.age]) && this.portsSecured(this.age) < 5 && this.age < 8) {
        const u = this.speaker();
        if (u) this.say(u, DISC.beacon.hint, 5);
      }
    }
  }
  speaker() {
    const idle = this.units.filter((u) => !u.deadT && !u.aboard && this.world.seen(u.x, u.z));
    return idle.length ? pick(this.rng, idle) : null;
  }

  // ------------------------------------------------------------- commands --
  select(list) {
    for (const e of this.selection) e.selected = false;
    this.selection = list.filter((e) => e && !e.deadT);
    for (const e of this.selection) e.selected = true;
    this.emit('select', this.selection);
  }
  selUnits() { return this.selection.filter((e) => e.kind === 'unit' && !e.deadT && !e.aboard); }
  cmdMove(units, x, z) {
    if (!units.length) return;
    const n = units.length;
    let cx = 0, cz = 0;
    for (const u of units) { cx += u.x; cz += u.z; }
    cx /= n; cz /= n;
    const sp = Math.max(...units.map((u) => SPECIES[u.sp].sel)) * 2.6;
    const cols = Math.ceil(Math.sqrt(n));
    units.forEach((u, i) => {
      const ox = ((i % cols) - (cols - 1) / 2) * sp, oz = (Math.floor(i / cols) - (Math.ceil(n / cols) - 1) / 2) * sp;
      setJob(this, u, { type: 'move', x: x + ox, z: z + oz });
    });
    this.emit('ping', { x, z });
  }
  cmdGather(units, res, x, z, nodeType) {
    let any = false;
    for (const u of units) {
      setJob(this, u, { type: 'gather', res, ax: x !== undefined ? x : u.x, az: z !== undefined ? z : u.z, nodeType: nodeType || null, node: -1, wide: x === undefined });
      any = true;
    }
    return any;
  }
  cmdGatherNode(units, i) {
    const def = this.world.nodeDef(i), n = this.world.nodes;
    const ok = units.filter((u) => this.canWork(u, def));
    if (!ok.length) { this.complain(units, this.speciesFits(units, def) ? 'cantTech' : 'cantSp'); return false; }
    for (const u of ok) setJob(this, u, { type: 'gather', res: def.res, ax: n.x[i], az: n.z[i], nodeType: def.id, node: i, first: i });
    this.emit('ping', { x: n.x[i], z: n.z[i], color: 0xffe07a });
    return true;
  }
  speciesFits(units, def) { return units.some((u) => u.sp >= def.sp[0] && u.sp <= def.sp[1]); }
  canWork(u, def) {
    if (u.sp < def.sp[0] || u.sp > def.sp[1]) return false;
    if (def.need && !this.flags.has(def.need)) return false;
    return true;
  }
  cmdBuild(units, b) { for (const u of units) setJob(this, u, { type: 'build', bid: b.id }); this.emit('ping', { x: b.x, z: b.z, color: 0xffe07a }); }
  cmdAttack(units, target) { for (const u of units) setJob(this, u, { type: 'attack', tid: target.id, auto: false }); target.targeted = 1.5; }
  cmdHunt(units) { for (const u of units) setJob(this, u, { type: 'attack', tid: 0, auto: true, ax: u.x, az: u.z }); }
  cmdGuard(units, x, z) {
    units.forEach((u, i) => {
      const a = i / Math.max(1, units.length) * TAU, r = units.length > 1 ? 1.2 + SPECIES[u.sp].sel * 2 : 0;
      setJob(this, u, { type: 'guard', x: (x !== undefined ? x : u.x) + Math.cos(a) * r, z: (z !== undefined ? z : u.z) + Math.sin(a) * r });
    });
  }
  slotsOf(b) { const def = BUILDINGS[b.type]; if (b.role === 'hub') return 3 + Math.floor(def.age / 3); if (b.role === 'port') return 3; return def.slots || 0; }
  cmdWork(units, b) {
    const slots = this.slotsOf(b);
    let n = this.units.filter((u) => !u.deadT && u.job.type === 'work' && u.job.bid === b.id).length;
    let sent = 0;
    for (const u of units) {
      if (u.job.type === 'work' && u.job.bid === b.id) continue;
      if (n >= slots) break;
      setJob(this, u, { type: 'work', bid: b.id }); n++; sent++;
    }
    if (!sent && units.length) this.cmdMove(units, b.x, b.z + b.r + 1.5);
    else this.emit('ping', { x: b.x, z: b.z, color: 0x7ac8ff });
    return sent;
  }
  assignWorker(b, delta) {
    if (delta > 0) {
      let best = null, bs = 1e18;
      for (const u of this.units) {
        if (u.deadT || u.aboard || u.fight || u.evo) continue;
        if (u.job.type === 'work' && u.job.bid === b.id) continue;
        const pr = u.job.type === 'idle' ? 0 : u.job.type === 'move' ? 1 : u.job.type === 'gather' ? 2 : 9;
        if (pr >= 9) continue;
        const s = pr * 1e6 + dist2(u.x, u.z, b.x, b.z);
        if (s < bs && dist(u.x, u.z, b.x, b.z) < 400) { bs = s; best = u; }
      }
      if (best) return this.cmdWork([best], b) > 0;
      return false;
    }
    const u = this.units.find((x) => !x.deadT && x.job.type === 'work' && x.job.bid === b.id);
    if (u) { setJob(this, u, { type: 'idle' }); return true; }
    return false;
  }
  cmdLook(units, i) {
    const def = this.world.nodeDef(i), n = this.world.nodes;
    const ok = units.filter((u) => u.sp >= def.sp[0] && u.sp <= def.sp[1]);
    if (!ok.length) { this.complain(units, 'cantSp'); return false; }
    setJob(this, ok[0], { type: 'look', node: i });
    for (let k = 1; k < ok.length; k++) setJob(this, ok[k], { type: 'move', x: n.x[i] + (this.rng() - 0.5) * 4, z: n.z[i] + (this.rng() - 0.5) * 4 + def.r + 1 });
    this.emit('ping', { x: n.x[i], z: n.z[i], color: 0xc8a0ff });
    return true;
  }
  cmdClimb(units, i) {
    const ok = units.filter((u) => u.sp === 2);
    if (!ok.length) return false;
    const n = this.world.nodes;
    for (const u of ok) setJob(this, u, { type: 'climb', node: i, ax: n.x[i], az: n.z[i] });
    this.emit('ping', { x: n.x[i], z: n.z[i], color: 0xffe07a });
    return true;
  }
  cmdBoard(units, ship) {
    if (!ship.done) return false;
    for (const u of units) setJob(this, u, { type: 'board', sid: ship.id });
    this.emit('ping', { x: ship.x, z: ship.z, color: 0x7ac8ff });
    return true;
  }
  cmdShip(ship, x, z) {
    if (!ship.done || ship.star || ship.caravan) return;
    const w = this.world;
    const land = w.heightAt(x, z) > SHALLOW;
    const goal = w.nearestPassable(x, z, 2, 30);
    if (!goal) return;
    ship.path = w.findPath(ship.x, ship.z, goal[0], goal[1], 2);
    ship.pi = 0; ship.unloadAt = land ? [x, z] : null;
    this.emit('ping', { x: goal[0], z: goal[1], color: 0x7ac8ff });
  }
  unload(ship, at) {
    const w = this.world;
    const tx = at ? at[0] : ship.x, tz = at ? at[1] : ship.z;
    const spot = w.nearestPassable(tx, tz, 0, 8);
    if (!spot || dist(spot[0], spot[1], ship.x, ship.z) > 34) return false;
    const first = ship.crew.length > 0;
    for (const u of ship.crew) {
      u.aboard = 0; u.x = spot[0] + (this.rng() - 0.5) * 3; u.z = spot[1] + (this.rng() - 0.5) * 3;
      setJob(this, u, { type: 'idle' });
      u.bornT = 0.3;
    }
    if (first) {
      const u = ship.crew[0];
      const land = w.landAt(u.x, u.z);
      if (land !== 255 && land !== 0 && land < 9) this.discover('overseas', u);
      else this.say(u, pick(this.rng, LINES.land), 3);
    }
    ship.crew = [];
    return true;
  }
  buildVessel(b) {
    const def = BUILDINGS[b.type];
    if (!def.vessel || b.vessel || !b.done) return false;
    const v = VESSELS[def.vessel];
    const net = b.netRef || this.netAt(b.x, b.z);
    if (!this.pay(net, v.cost)) { this.complain(null, 'cantRes', b); return false; }
    let x = b.x, z = b.z;
    if (!v.star) {
      // float it at the end of the pier
      const fx = -Math.sin(b.rot), fz = -Math.cos(b.rot);
      const w = this.world;
      let spot = null;
      for (let d = b.r + v.len * 0.6 + 2; d < b.r + 60 && !spot; d += 4) { const px = b.x + fx * d, pz = b.z + fz * d; if (w.navAt(px, pz) >= 2 && w.sea[w.bcell(px, pz)]) spot = [px, pz]; }
      if (!spot) spot = w.nearestPassable(b.x + fx * (b.r + 6), b.z + fz * (b.r + 6), 2, 12);
      if (spot) { x = spot[0]; z = spot[1]; } else { x += fx * (b.r + 4); z += fz * (b.r + 4); }
    }
    const s = { id: this.id(), kind: 'ship', type: def.vessel, x, z, y: v.star ? b.y + 0.6 : 0, face: b.rot + Math.PI, progress: 0.02, done: false, crew: [], cap: v.cap, hp: v.hp, maxHp: v.hp, star: !!v.star, len: v.len || 4, port: b.id, r: (v.len || 4) * 0.5 };
    this.ships.push(s); this.byId.set(s.id, s);
    b.vessel = s.id;
    return s;
  }
  launch(ship, portId) {
    const p = STAR_PORTS.find((x) => x.id === portId);
    if (!p || !ship.star || !ship.done || ship.away || ship.launching || !ship.crew.length || this.starSecured.has(portId)) return false;
    if (p.age > this.age) return false;
    ship.launching = 0.001; ship.dest = portId;
    this.emit('sound', { name: 'launch', x: ship.x, z: ship.z });
    return true;
  }
  trainHero(b) {
    const net = b.netRef || b.net || this.netAt(b.x, b.z);
    const maxH = (this.age < 4 ? 1 : 1 + this.buildings.filter((x) => x.done && x.role === 'training').length);
    const heroes = this.units.filter((u) => !u.deadT && (u.hero || u.job.type === 'train')).length;
    if (heroes >= Math.min(8, maxH)) { this.complain(null, 'cantRes', b); return false; }
    const cost = { food: Math.round(12 * AGE_SC[this.age]) };
    if (this.age >= 4) { cost.culture = Math.round(3 * AGE_SC[this.age]); cost.gear = 2; }
    if (!this.has(net, cost)) { this.complain(null, 'cantRes', b); return false; }
    let best = null, bs = -1e9;
    for (const u of this.units) {
      if (u.deadT || u.aboard || u.hero || u.evo || u.job.type === 'train' || u.growth < 1) continue;
      const d = dist(u.x, u.z, b.x, b.z);
      if (d > 200) continue;
      const s = u.sp * 1000 - u.age / u.life * 300 - d + (u.selected ? 5000 : 0);
      if (s > bs) { bs = s; best = u; }
    }
    if (!best) return false;
    this.pay(net, cost);
    setJob(this, best, { type: 'train', bid: b.id, t: 0 });
    return true;
  }
  makeHero(u) {
    u.hero = true;
    u.name = HERO_NAMES[(this.heroes++) % HERO_NAMES.length];
    u.life *= 1.8;
    refreshUnit(this, u); u.hp = u.maxHp;
    u.cheerT = 3;
    this.say(u, pick(this.rng, LINES.hero), 4);
    this.emit('hero', { u });
    this.emit('sound', { name: 'hero', x: u.x, z: u.z });
  }

  // Visual impact callback (from the renderer, only for things on screen).
  onImpact(u) {
    const j = u.job;
    if (u.st === 'work' && j.type === 'gather' && j.node >= 0) {
      const def = this.world.nodeDef(j.node);
      this.emit('nodeHit', { node: j.node, def, u });
    } else if (u.st === 'work' && j.type === 'build') {
      const b = this.byId.get(j.bid);
      if (b) this.emit('buildHit', { b, u });
    } else if (u.st === 'work' && j.type === 'climb') this.emit('nodeHit', { node: j.node, def: this.world.nodeDef(j.node), u });
  }

  // ----------------------------------------------------------------- tick --
  tick(dt) {
    if (this.over) return;
    if (this.cine) {
      const c = this.cine;
      c.t += dt;
      if (c.type === 'evolve') {
        // timeline: 0-2 zoom in, 2-7 change, 7-9 reveal
        c.unit.evo.t = clamp01((c.t - 2) / 5);
        c.unit.animT += dt;
        if (c.t >= c.dur) { this.finishEvolve(); this.cine = null; }
      } else if (c.type === 'ascend') {
        if (c.t >= c.dur) { this.cine = null; this.won = true; this.emit('won', {}); }
      }
      this.updateChat(dt);
      return;
    }
    this.time += dt; this.clock += dt;
    const wasNight = this.night;
    this.night = this.isNight();
    if (this.night && !wasNight) { this.bubbleSoon('night', 2); this.nightStart = this.time; }
    if (!this.night && wasNight && this.units.length) { this.discover('night', this.speaker()); }
    if (this.research) { this.research.t += dt; if (this.research.t >= this.research.time) this.finishResearch(); }
    this.updateBuildings(dt);
    // count workers present at each building for the next tick
    for (const b of this.buildings) { b.workers = 0; b.building = 0; }
    this.pathBudget = 5;
    for (let i = this.units.length - 1; i >= 0; i--) updateUnit(this, this.units[i], dt);
    separate(this);
    this.updatePopulation(dt);
    updateZones(this, dt);
    updateMobs(this, dt);
    updateProjectiles(this, dt);
    updateEvents(this, dt);
    this.updateShips(dt);
    this.updateChat(dt);
    this.fogT = (this.fogT || 0) - dt;
    if (this.fogT <= 0) {
      this.fogT = 0.3;
      let ch = false;
      for (const u of this.units) if (!u.deadT && !u.aboard) ch = this.world.reveal(u.x, u.z, u.vision * (u.lookout ? 3 : 1) * (this.night && !this.flags.has('nightvision') ? 0.7 : 1)) || ch;
      for (const s of this.ships) if (s.done && !s.away && !s.caravan) ch = this.world.reveal(s.x, s.z, 60) || ch;
      if (ch) this.world.fogVersion = (this.world.fogVersion || 0) + 1;
    }
    if (!this.units.some((u) => !u.deadT) && this.stats.born + 5 > 0 && this.time > 5) { this.over = true; this.emit('over', {}); }
  }

  updateShips(dt) {
    const w = this.world;
    for (let i = this.ships.length - 1; i >= 0; i--) {
      const s = this.ships[i];
      if (s.caravan) {
        const a = this.byId.get(s.a), b = this.byId.get(s.b);
        if (!a || !b) { this.ships.splice(i, 1); this.byId.delete(s.id); continue; }
        const tgt = s.dir > 0 ? b : a;
        const d = dist(s.x, s.z, tgt.x, tgt.z);
        if (d < 8) { s.dir *= -1; continue; }
        const sp = s.speed * dt;
        s.face = Math.atan2(tgt.x - s.x, tgt.z - s.z);
        s.x += (tgt.x - s.x) / d * sp; s.z += (tgt.z - s.z) / d * sp;
        s.y = Math.max(0.1, w.heightAt(s.x, s.z)); s.moving = true;
        continue;
      }
      if (!s.done) continue;
      if (s.star) {
        if (s.launching) {
          s.launching += dt;
          s.y += dt * (2 + s.launching * s.launching * 6);
          if (s.launching > 5.5) {
            s.launching = 0; s.away = true;
            const p = STAR_PORTS.find((x) => x.id === s.dest);
            this.expeditions.push({ ship: s.id, port: p.id, t: 0, phase: 'out', dur: p.t / (1 + this.mods.starSpeed), threat: p.threat, hitT: 0 });
          }
        } else if (s.landing) {
          s.landing -= dt;
          const port = this.byId.get(s.port);
          const base = port ? port.y + 0.6 : 0;
          s.y = base + Math.max(0, s.landing) ** 2 * 6;
          if (s.landing <= 0) { s.landing = 0; s.y = base; }
        }
        continue;
      }
      s.moving = false;
      if (s.path && s.pi < s.path.length) {
        const [tx, tz] = s.path[s.pi];
        const d = dist(s.x, s.z, tx, tz);
        const sp = VESSELS[s.type].speed * (1 + this.mods.shipSpeed) * dt;
        if (d <= sp) { s.x = tx; s.z = tz; s.pi++; }
        else { s.face = Math.atan2(tx - s.x, tz - s.z); s.x += (tx - s.x) / d * sp; s.z += (tz - s.z) / d * sp; }
        s.moving = true;
        if (s.pi >= s.path.length) { s.path = null; if (s.unloadAt) { this.unload(s, s.unloadAt); s.unloadAt = null; } }
      }
    }
    // star expeditions: travel out, contest the port turn by turn, travel home
    for (let i = this.expeditions.length - 1; i >= 0; i--) {
      const e = this.expeditions[i];
      const s = this.byId.get(e.ship);
      if (!s) { this.expeditions.splice(i, 1); continue; }
      e.t += dt;
      if (e.hitT > 0) e.hitT -= dt;
      if (e.phase === 'out' && e.t >= e.dur) { e.phase = 'fight'; e.t = 0; e.turn = 0; e.max = e.threat; }
      else if (e.phase === 'fight' && e.t >= 1.6) {
        e.t = 0; e.turn++;
        const crew = s.crew.filter((u) => !u.deadT);
        if (e.turn % 2 === 1) {
          let pow = 0; for (const u of crew) pow += u.atk * 2.4;
          e.threat -= pow; e.hitT = 0.5; e.side = 1;
        } else if (crew.length) {
          const v = pick(this.rng, crew);
          v.hp -= Math.max(1, e.max / 70 - v.def);
          e.hitT = 0.5; e.side = 0;
          if (v.hp <= 0) { v.deadT = 2.1; v.aboard = 0; v.hidden = true; s.crew.splice(s.crew.indexOf(v), 1); }
        }
        if (e.threat <= 0) {
          this.starSecured.add(e.port); e.phase = 'back'; e.t = 0;
          const p = STAR_PORTS.find((x) => x.id === e.port);
          this.know += 6 * AGE_SC[p.age];
          this.emit('port', { star: p }); this.emit('sound', { name: 'port' });
        } else if (!s.crew.length) {
          this.expeditions.splice(i, 1);
          const port = this.byId.get(s.port); if (port) port.vessel = null;
          this.ships.splice(this.ships.indexOf(s), 1); this.byId.delete(s.id);
          this.emit('lost', {});
        }
      } else if (e.phase === 'back' && e.t >= e.dur * 0.6) {
        s.away = false; s.landing = 3; s.dest = null;
        this.expeditions.splice(i, 1);
        this.emit('sound', { name: 'launch', x: s.x, z: s.z });
      }
    }
    // caravans between linked hubs (cosmetic proof that supplies flow)
    if (this.linksDirty) {
      this.linksDirty = false;
      for (let i = this.ships.length - 1; i >= 0; i--) if (this.ships[i].caravan) { this.byId.delete(this.ships[i].id); this.ships.splice(i, 1); }
      for (const net of this.nets) {
        for (let k = 1; k < net.hubs.length; k++) {
          const a = net.hubs[0], b = net.hubs[k];
          const dep = this.buildings.find((x) => x.role === 'transport' && x.done && dist(x.x, x.z, a.x, a.z) < 90);
          const veh = dep && BUILDINGS[dep.type].veh;
          if (!veh) continue;
          const s = { id: this.id(), kind: 'ship', caravan: true, type: veh, x: a.x, z: a.z + a.r + 3, y: a.y, face: 0, done: true, progress: 1, crew: [], a: a.id, b: b.id, dir: 1, speed: veh === 'veh_wagon' ? 5 : veh === 'veh_train' ? 12 : 16, len: 4, r: 2 };
          this.ships.push(s); this.byId.set(s.id, s);
        }
      }
    }
  }
}

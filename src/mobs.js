// Wildlife, raids, combat and world events.
import { SPECIES, MOBS, WILDLIFE, RAIDS, GUARDIANS, NODES, TOOLS, LINES, BUILDINGS } from './data.js';
import { clamp, clamp01, dist, dist2, pick, hash2, TAU } from './util.js';
import { WADE, BIOMES } from './world.js';
import { killUnit, alarm, loot } from './units.js';

const ZS = 96;
const GRAZERS = { rabbit: 1, deer: 1, boar: 1, mammoth: 1 };
const KILL_DISC = { bug: 'kill_bug', shell: 'kill_bug', furry: 'kill_furry', scaly: 'kill_scaly', big: 'kill_big' };

// ---------------------------------------------------------------- combat --
// Fighters trade blows in turns: a lunge, a hit, the answer.
export function meleeStep(game, e, t, dt) {
  const dx = t.x - e.x, dz = t.z - e.z, d = Math.hypot(dx, dz) || 0.01;
  e.face = Math.atan2(dx, dz);
  if (e.atkT > 0) {
    const prev = e.atkT;
    e.atkT += dt / 0.5;
    const far = e.ranged && d > e.r + (t.r || 1) + 1.6;
    if (!far) { const l = Math.sin(Math.min(1, e.atkT) * Math.PI) * Math.min(0.7, d * 0.4); e.ox = dx / d * l; e.oz = dz / d * l; }
    if (prev < 0.5 && e.atkT >= 0.5) {
      const raw = e.atk * (0.85 + game.rng() * 0.3);
      if (far) {
        const model = e.kind === 'mob' ? MOBS[e.type].proj : e.sp <= 3 ? 'proj_rock' : e.sp <= 7 ? 'proj_ball' : 'proj_bolt';
        const h = e.kind === 'unit' ? SPECIES[e.sp].h * 0.75 : (e.r || 1) * 1.2;
        game.shoot(e, t, raw * (e.kind === 'unit' && e.sp <= 3 ? 0.6 : 1), model, e.x, e.y + h, e.z);
      } else {
        hurt(game, t, raw, e);
        if (e.kind === 'mob' && e.fly > 2 && !e.raid) { e.target = null; e.st = 'home'; e.rest = game.time + 14; }
      }
    }
    if (e.atkT >= 1) { e.atkT = 0; e.ox = 0; e.oz = 0; e.turnT = 1.0; }
    return;
  }
  e.turnT -= dt;
  if (e.turnT <= 0) e.atkT = 0.001;
}

export function hurt(game, t, raw, from) {
  if (!t || t.deadT || t.gone) return;
  if (t.kind === 'bld') {
    if (!game.byId.get(t.id)) return;
    game.emit('hit', { x: t.x, y: t.y + 1, z: t.z, kind: 'bld', dmg: raw });
    game.damageBuilding(t, raw * 0.6);
    return;
  }
  const dmg = Math.max(1, raw - (t.def || 0));
  t.hp -= dmg; t.hitT = 1;
  const dead = t.hp <= 0;
  game.emit('hit', { x: t.x, y: t.y + (t.oy || 0) + (t.r || 0.4), z: t.z, kind: t.kind, dmg, dead, big: dmg > t.maxHp * 0.25 });
  // the one who was hit answers next
  if (!dead && from && !(t.atkT > 0)) t.turnT = Math.min(t.turnT || 0, 0.4);
  if (t.kind === 'unit') {
    t.lastHit = game.time;
    if (dead) killUnit(game, t, 'slain');
    else if (from && from.kind === 'mob') alarm(game, t, from);
  } else if (t.kind === 'mob') {
    if (dead) { killMob(game, t, from); return; }
    const def = MOBS[t.type];
    if (from && from.kind === 'unit') {
      if (def.kind === 'prey') { t.st = 'flee'; t.fleeFrom = from; t.fleeT = 5; }
      else { if (!t.target || t.target.kind === 'bld' || game.rng() < 0.3) t.target = from; t.hostile = true; t.calm = 0; }
    }
  }
}

function killMob(game, m, by) {
  m.deadT = 0.001; m.hp = 0; m.target = null; m.ox = 0; m.oz = 0;
  game.stats.kills++;
  const def = MOBS[m.type];
  const unit = by && by.kind === 'unit' && !by.deadT ? by : game.nearestUnit(m.x, m.z, 14);
  if (unit) for (const tag of def.tags) if (KILL_DISC[tag]) game.discover(KILL_DISC[tag], unit);
  const drop = {};
  for (const k in def.drop) drop[k] = def.drop[k] * (m.type === 'raider' ? Math.max(1, game.age - 2) : 1);
  if (by && by.kind === 'unit' && !by.deadT) loot(game, by, drop);
  else {
    const net = game.netAt(m.x, m.z);
    const hub = game.hubAt(m.x, m.z);
    if (net && hub && dist(hub.x, hub.z, m.x, m.z) < 80) for (const k in drop) game.gain(net, k, drop[k] * 0.5, m.x, m.z);
  }
  game.emit('die', { e: m });
  game.emit('sound', { name: 'mobdie', x: m.x, z: m.z });
}

export function findHostile(game, x, z, range) {
  let best = null, bd = range * range;
  for (const m of game.mobs) {
    if (m.deadT || !m.hostile) continue;
    const d = dist2(x, z, m.x, m.z);
    if (d < bd) { bd = d; best = m; }
  }
  return best;
}

export function depleteNode(game, i, fromX, fromZ) {
  const w = game.world, n = w.nodes, def = w.nodeDef(i);
  n.state[i] = 1; n.user[i] = 0;
  game.touched.add(i);
  w.nodeVersion++;
  if (def.regrow > 0) (game.regrow = game.regrow || []).push({ i, at: game.time + def.regrow });
  game.emit('nodeDown', { node: i, def, x: fromX, z: fromZ });
}

// ------------------------------------------------------------------ mobs --
export function makeMob(game, type, x, z, o = {}) {
  const def = MOBS[type], rng = game.rng, k = o.k || 1;
  const m = {
    id: game.id(), kind: 'mob', type, x, z, y: 0, face: rng() * TAU,
    hp: def.hp * k, maxHp: def.hp * k, atk: def.atk * Math.pow(k, 0.85), def: def.def * k, speed: def.speed,
    r: def.r, scale: o.scale || (1 + Math.min(0.45, (k - 1) * 0.14)), hostile: def.kind === 'hunter', elite: k > 1.3,
    home: { x: o.hx !== undefined ? o.hx : x, z: o.hz !== undefined ? o.hz : z }, st: 'roam', target: null,
    anim: 'idle', animT: 0, phase: 0, seed: rng(), atkT: 0, hitT: 0, deadT: 0, turnT: 0.3, wait: rng() * 4, thinkT: rng() * 0.4,
    fly: def.fly || 0, ranged: def.ranged || 0, zone: o.zone || null, bornT: 0, speedNow: 0,
  };
  if (type === 'raider') {
    const a = clamp(game.age, 3, 10), S = SPECIES[a];
    m.model = S.model; m.tool = TOOLS.fight[a] || null;
    m.hp = m.maxHp = S.hp * 0.8 * k; m.atk = S.atk * 0.8 * Math.pow(k, 0.85); m.def = S.def * 0.7; m.speed = S.speed * 0.9; m.r = S.sel; m.scale = 1;
    if (a >= 6 && a <= 9) m.ranged = 12;
  }
  place(game, m);
  game.mobs.push(m); game.byId.set(m.id, m);
  return m;
}
function place(game, m) {
  const def = MOBS[m.type], h = game.world.heightAt(m.x, m.z);
  if (def.aquatic) m.y = 0;
  else if (m.fly) m.y = Math.max(h, 0) + m.fly * (m.dive !== undefined ? m.dive : 1);
  else m.y = def.swim ? Math.max(h, -0.25) : Math.max(h, -0.1);
}
function canStand(game, m, x, z) {
  if (m.fly) return true;
  const def = MOBS[m.type], v = game.world.navAt(x, z);
  if (def.aquatic) return v >= 2;
  return def.swim ? v <= 2 : v <= 1;
}
function mobMove(game, m, tx, tz, dt, run) {
  let dx = tx - m.x, dz = tz - m.z;
  const d = Math.hypot(dx, dz);
  if (d < 0.05) return true;
  const sp = m.speed * (run ? 1 : 0.45), step = Math.min(d, sp * dt);
  dx /= d; dz /= d;
  let nx = m.x + dx * step, nz = m.z + dz * step;
  if (!canStand(game, m, nx + dx * 1.5, nz + dz * 1.5)) {
    // slide around the obstacle
    let ok = false;
    for (const a of [0.8, -0.8, 1.5, -1.5]) {
      const c = Math.cos(a), s = Math.sin(a), ex = dx * c - dz * s, ez = dx * s + dz * c;
      if (canStand(game, m, m.x + ex * 2.5, m.z + ez * 2.5)) { dx = ex; dz = ez; nx = m.x + dx * step; nz = m.z + dz * step; ok = true; break; }
    }
    if (!ok) { m.speedNow = 0; return true; }
  }
  m.x = nx; m.z = nz;
  m.face = Math.atan2(dx, dz);
  m.speedNow = sp;
  m.phase += Math.min(20 * dt, step / (m.r * (m.scale || 1) * 1.6 + 0.15) * Math.PI);
  m.moving = true;
  return d - step < 0.1;
}
function removeMob(game, m) {
  const i = game.mobs.indexOf(m);
  if (i >= 0) game.mobs.splice(i, 1);
  game.byId.delete(m.id);
  m.gone = true;
  if (game.hover === m) game.hover = null;
}

function pickTarget(game, m, def) {
  const raid = m.raid;
  let range = raid ? Math.max(14, def.aggro * 1.2) : def.aggro * (game.night ? 1.3 : 1);
  if (!raid && game.flags.has('intimidate') && def.lvl < game.age - 1) range = 0;
  if (m.type === 'raider') range = 16;
  let best = null, bd = range * range;
  for (const u of game.units) {
    if (u.deadT || u.aboard || u.evo || u.hidden) continue;
    if (def.preyMax && u.sp > def.preyMax) continue;
    if (u.oy > 1 && !m.fly) continue;
    const d = dist2(m.x, m.z, u.x, u.z);
    if (d >= bd) continue;
    if (def.aquatic && game.world.heightAt(u.x, u.z) > WADE) continue;
    if (!def.aquatic && !def.swim && !m.fly && game.world.heightAt(u.x, u.z) < -1.2) continue;
    bd = d; best = u;
  }
  if (!best && raid) {
    let bb = null, b2 = 14 * 14;
    for (const b of game.buildings) { const d = dist2(m.x, m.z, b.x, b.z); if (d < b2) { b2 = d; bb = b; } }
    best = bb;
  }
  return best;
}

export function updateMobs(game, dt) {
  const w = game.world, rng = game.rng;
  for (let i = game.mobs.length - 1; i >= 0; i--) {
    const m = game.mobs[i];
    if (m.deadT) { m.deadT += dt; if (m.deadT > 2) { if (m.zone) m.zone.count = Math.max(0, m.zone.count - 1); removeMob(game, m); } continue; }
    const def = MOBS[m.type];
    m.animT += dt;
    if (m.bornT < 2) m.bornT += dt;
    if (m.hitT > 0) m.hitT = Math.max(0, m.hitT - dt * 2.5);
    if (m.targeted > 0) m.targeted -= dt;
    m.moving = false;
    // think
    m.thinkT -= dt;
    if (m.thinkT <= 0) {
      m.thinkT = 0.4;
      let t = m.target;
      if (t && (t.deadT || t.aboard || t.gone || t.hidden || (t.kind === 'bld' && !game.byId.get(t.id)))) t = m.target = null;
      if (t && !m.raid && dist(m.x, m.z, m.home.x, m.home.z) > 60) { t = m.target = null; m.st = 'home'; }
      if (t && t.kind === 'unit' && !m.fly && t.oy > 1) t = m.target = null;
      if (m.st !== 'home' && m.st !== 'pass' && (!t || t.kind === 'bld')) {
        if (m.rest > game.time) { /* circling */ } else if (def.kind === 'hunter' || (m.hostile && def.kind === 'neutral' && (m.raid || (m.calm || 0) < 12))) {
          const c = pickTarget(game, m, def);
          if (c && (c.kind === 'unit' || !t)) m.target = c;
        } else if (def.kind === 'prey' && m.st !== 'flee') {
          const u = game.nearestUnit(m.x, m.z, def.aggro);
          if (u && u.speedNow > 0) { m.st = 'flee'; m.fleeFrom = u; m.fleeT = 3; }
        }
      }
      if (def.kind === 'neutral' && m.hostile && !m.target && !m.raid) { m.calm = (m.calm || 0) + 0.4; if (m.calm > 12) m.hostile = false; }
    }
    const t = m.target;
    if (t) {
      const tr = t.kind === 'bld' ? t.r * 0.8 : (t.r || 0.4);
      const reach = m.ranged ? m.ranged : m.r * m.scale + tr + 0.25;
      const d = dist(m.x, m.z, t.x, t.z);
      if (m.fly) m.dive = m.ranged ? 1 : clamp01((d - reach) / 7);
      if (d > reach && !(m.atkT > 0)) { mobMove(game, m, t.x, t.z, dt, true); m.anim = 'run'; }
      else { m.anim = 'idle'; meleeStep(game, m, t, dt); }
    } else if (m.st === 'flee') {
      m.fleeT -= dt;
      const f = m.fleeFrom;
      if (m.fleeT <= 0 || !f || f.deadT) m.st = m.passTo ? 'pass' : 'roam';
      else { const a = Math.atan2(m.x - f.x, m.z - f.z) + Math.sin(m.animT * 2 + m.seed * 9) * 0.5; mobMove(game, m, m.x + Math.sin(a) * 8, m.z + Math.cos(a) * 8, dt, true); m.anim = 'run'; }
    } else if (m.st === 'home') {
      m.hp = Math.min(m.maxHp, m.hp + m.maxHp * 0.1 * dt);
      if (mobMove(game, m, m.home.x, m.home.z, dt, true) || dist(m.x, m.z, m.home.x, m.home.z) < 8) m.st = 'roam';
      m.anim = 'run';
    } else if (m.st === 'raid') {
      const p = m.path && m.path[m.pi || 0];
      if (!p) { const hub = game.hubAt(m.x, m.z); if (hub) { if (dist(m.x, m.z, hub.x, hub.z) < hub.r + 6) m.target = hub; else mobMove(game, m, hub.x, hub.z, dt, true); } else { m.raid = false; m.st = 'roam'; m.home = { x: m.x, z: m.z }; } }
      else if (mobMove(game, m, p[0] + m.offX, p[1] + m.offZ, dt, true) || dist(m.x, m.z, p[0], p[1]) < 5) m.pi = (m.pi || 0) + 1;
      m.anim = 'run';
    } else if (m.st === 'pass') {
      if (mobMove(game, m, m.passTo.x, m.passTo.z, dt, false)) { removeMob(game, m); continue; }
      m.anim = 'walk';
    } else {
      // roam
      if (m.dive !== undefined) m.dive = 1;
      if (m.goal) {
        if (mobMove(game, m, m.goal[0], m.goal[1], dt, false)) { m.goal = null; m.wait = 2 + rng() * 6; }
        m.anim = 'walk';
      } else {
        m.wait -= dt;
        m.anim = GRAZERS[m.type] && m.seed > 0.3 ? 'graze' : 'idle';
        if (m.fly > 2) { m.gliding = true; const a = m.animT * 0.35 + m.seed * 6; mobMove(game, m, m.home.x + Math.cos(a) * 14, m.home.z + Math.sin(a) * 14, dt, false); m.anim = 'walk'; }
        else if (m.wait <= 0) {
          const a = rng() * TAU, r = 3 + rng() * 12;
          const gx = m.home.x + Math.cos(a) * r, gz = m.home.z + Math.sin(a) * r;
          if (canStand(game, m, gx, gz) && !game.buildingAt(gx, gz, 1)) m.goal = [gx, gz]; else m.wait = 1;
        }
      }
    }
    if (!m.moving) m.speedNow = 0;
    if (m.fly > 2 && m.target) m.gliding = false;
    place(game, m);
  }
}

// ----------------------------------------------------------------- zones --
function spawnZone(game, zone) {
  const w = game.world, rng = game.rng;
  for (let n = zone.count - zone.live; n > 0; n--) {
    let x = 0, z = 0, ok = false, biome = 0;
    for (let tries = 0; tries < 8 && !ok; tries++) {
      x = (zone.cx + rng()) * ZS; z = (zone.cz + rng()) * ZS;
      if (!w.inBounds(x, z)) continue;
      biome = w.biomeAt(x, z);
      const hub = game.hubAt(x, z, false);
      if (hub && dist(hub.x, hub.z, x, z) < 34) continue;
      if (dist(x, z, w.start.x, w.start.z) < 30) continue;
      if (game.nearestUnit(x, z, 16)) continue;
      ok = true;
    }
    if (!ok) continue;
    const lvl = w.levelAt(x, z);
    const nav = w.navAt(x, z);
    let type = null;
    if (nav >= 2) { if (lvl >= 3.5 && rng() < 0.3) type = 'shark'; else continue; }
    else {
      const name = BIOMES[biome];
      const table = WILDLIFE[name] || WILDLIFE[name === 'pine' ? 'forest' : 'meadow'];
      const fit = table.filter(([id]) => { const d = MOBS[id]; return !d.aquatic && d.lvl <= lvl + 0.6 && d.lvl >= lvl - 3.5; });
      let total = 0; const list = fit.length ? fit : [table.reduce((a, b) => (MOBS[a[0]].lvl <= MOBS[b[0]].lvl ? a : b))];
      for (const e of list) total += e[1];
      let q = rng() * total; type = list[0][0];
      for (const e of list) { q -= e[1]; if (q <= 0) { type = e[0]; break; } }
      if (nav === 1 && !MOBS[type].swim) continue;
    }
    const d = MOBS[type];
    const k = lvl > d.lvl + 0.5 ? Math.min(8, Math.pow(1.4, lvl - d.lvl)) : 1;
    const m = makeMob(game, type, x, z, { k, zone });
    zone.live++;
    // some come in pairs
    if ((type === 'wolf' || type === 'deer' || type === 'rabbit' || type === 'beetle') && rng() < 0.5 && n > 1) {
      const m2 = makeMob(game, type, x + 2, z + 1.5, { k, zone, hx: x, hz: z });
      if (!canStand(game, m2, m2.x, m2.z)) { m2.x = x; m2.z = z; }
      zone.live++; n--;
    }
    void m;
  }
}

export function updateZones(game, dt) {
  game.zoneT -= dt;
  if (game.zoneT > 0) return;
  game.zoneT = 1;
  const w = game.world, now = game.time;
  const active = new Set();
  for (const u of game.units) {
    if (u.deadT || u.aboard) continue;
    const cx = Math.floor(u.x / ZS), cz = Math.floor(u.z / ZS);
    for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
      const x = (cx + i + 0.5) * ZS, z = (cz + j + 0.5) * ZS;
      if (Math.abs(x - u.x) < ZS * 0.5 + 110 && Math.abs(z - u.z) < ZS * 0.5 + 110) active.add((cz + j) * 1000 + cx + i);
    }
  }
  for (const key of active) {
    let zone = game.zones.get(key);
    if (!zone) {
      const cx = key % 1000, cz = Math.floor(key / 1000);
      const max = 1 + Math.floor(hash2(cx, cz, w.seed + 31) * 3.4);
      zone = { key, cx, cz, max, count: max, live: 0, dormant: true, since: now };
      game.zones.set(key, zone);
    }
    zone.seenT = now;
    if (zone.dormant) {
      zone.count = Math.min(zone.max, zone.count + Math.floor((now - zone.since) / 220));
      zone.dormant = false; zone.live = 0;
      spawnZone(game, zone);
      zone.count = zone.live;
    }
  }
  for (const zone of game.zones.values()) {
    if (zone.dormant || active.has(zone.key) || now - zone.seenT < 25) continue;
    let left = 0;
    for (let i = game.mobs.length - 1; i >= 0; i--) {
      const m = game.mobs[i];
      if (m.zone !== zone || m.deadT) continue;
      if (m.target) { left = -1; break; }
    }
    if (left < 0) continue;
    for (let i = game.mobs.length - 1; i >= 0; i--) { const m = game.mobs[i]; if (m.zone === zone && !m.deadT) { left++; removeMob(game, m); } }
    zone.count = left; zone.live = 0; zone.dormant = true; zone.since = now;
  }
  // port guardians wake when someone comes near
  for (const s of w.sites) {
    if (s.secured || s.guardUp || s.age > 7 || s.age > game.age + 1) continue;
    if (!game.nearestUnit(s.x, s.z, 130)) continue;
    s.guardUp = true;
    for (const [type, n] of GUARDIANS[s.age]) for (let i = 0; i < n; i++) {
      const a = game.rng() * TAU, r = 5 + game.rng() * 6;
      const x = s.x + Math.cos(a) * r, z = s.z + Math.sin(a) * r;
      const m = makeMob(game, type, x, z, { k: 1.1, hx: s.x, hz: s.z });
      if (!canStand(game, m, x, z)) { m.x = s.x; m.z = s.z; }
      m.guard = s.id;
    }
  }
}

// ----------------------------------------------------------- projectiles --
export function updateProjectiles(game, dt) {
  for (let i = game.projectiles.length - 1; i >= 0; i--) {
    const p = game.projectiles[i];
    p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt;
    p.vy -= p.g * dt;
    p.t -= dt;
    if (p.t > 0) continue;
    game.projectiles.splice(i, 1);
    const t = p.target;
    if (t && !t.deadT && !t.gone && dist(p.x, p.z, t.x, t.z) < 3.5 + (t.r || 0)) hurt(game, t, p.dmg, p.from && p.from.kind !== 'bld' ? p.from : null);
    else game.emit('hit', { x: p.x, y: Math.max(0, game.world.heightAt(p.x, p.z)), z: p.z, kind: 'miss', dmg: 0 });
  }
}

// ---------------------------------------------------------------- events --
function compass(dx, dz) {
  const a = Math.atan2(dx, -dz), i = Math.round(((a + TAU) % TAU) / (TAU / 8)) % 8;
  return ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'][i];
}
function landSpot(game, x, z) {
  const w = game.world;
  if (!w.inBounds(x, z)) return null;
  return w.navAt(x, z) === 0 ? [x, z] : null;
}

export function spawnRaid(game, at) {
  const rd = game.raid;
  const hubs = game.hubs();
  if (!hubs.length) return null;
  const hub = rd.hub && game.byId.get(rd.hub) || hubs[0];
  const pos = at || rd.pos;
  if (!pos) return null;
  const opts = RAIDS[game.age];
  const party = pick(game.rng, opts);
  const mult = 1 + rd.count * 0.1, k = 1 + rd.count * 0.04;
  const path = game.world.findPath(pos[0], pos[1], hub.x, hub.z, 0);
  const ids = [];
  for (const [type, n] of party) {
    const count = Math.max(1, Math.round(n * mult));
    for (let i = 0; i < count; i++) {
      const a = game.rng() * TAU, r = game.rng() * 5;
      const m = makeMob(game, type, pos[0] + Math.cos(a) * r, pos[1] + Math.sin(a) * r, { k });
      if (!canStand(game, m, m.x, m.z)) { m.x = pos[0]; m.z = pos[1]; }
      m.raid = true; m.hostile = true; m.st = 'raid'; m.path = path; m.pi = 0;
      m.offX = (game.rng() - 0.5) * 6; m.offZ = (game.rng() - 0.5) * 6;
      ids.push(m.id);
    }
  }
  rd.active = ids; rd.started = game.time; rd.warned = false;
  game.emit('raid', { x: pos[0], z: pos[1], hub });
  game.emit('sound', { name: 'horn' });
  return ids;
}

export function updateEvents(game, dt) {
  const w = game.world, rng = game.rng, now = game.time, n = w.nodes;
  const hubs = game.hubs();

  // --- things growing back
  if (game.regrow && game.regrow.length) {
    for (let i = game.regrow.length - 1; i >= 0; i--) {
      const r = game.regrow[i];
      if (now < r.at) continue;
      game.regrow.splice(i, 1);
      if (n.state[r.i] !== 1) continue;
      if (game.buildingAt(n.x[r.i], n.z[r.i], 1)) continue;
      n.state[r.i] = 0; n.amt[r.i] = w.nodeDef(r.i).amt || 0;
      w.nodeVersion++;
    }
  }
  if (game.fires && game.fires.length) {
    for (let i = game.fires.length - 1; i >= 0; i--) {
      const f = game.fires[i];
      if (now < f.until) continue;
      game.fires.splice(i, 1);
      if (n.state[f.node] !== 3) { n.state[f.node] = 3; w.nodeVersion++; }
    }
  }
  if (game.pending && game.pending.length) {
    for (let i = game.pending.length - 1; i >= 0; i--) {
      const p = game.pending[i];
      if (now < p.at) continue;
      game.pending.splice(i, 1);
      if (p.type === 'meteor') { const id = w.addNode('meteor', p.x, p.z, rng() * TAU, 1); if (id >= 0) game.dyn.push(id); game.emit('impact', { x: p.x, z: p.z }); w.reveal(p.x, p.z, 30); }
    }
  }

  // --- raids
  const rd = game.raid;
  if (rd.active) {
    rd.active = rd.active.filter((id) => { const m = game.byId.get(id); return m && !m.deadT; });
    if (now - rd.started > 260) { for (const id of rd.active) { const m = game.byId.get(id); m.raid = false; m.st = 'roam'; m.home = { x: m.x, z: m.z }; } rd.active = []; }
    if (!rd.active.length) {
      rd.active = null; rd.count++;
      rd.next = now + Math.max(230, 400 - game.age * 12) + rng() * 140;
      const u = game.speaker();
      if (u) { game.discover('raid', u); game.say(u, pick(rng, LINES.win), 3.5); for (const o of game.unitsNear(u.x, u.z, 30)) o.cheerT = 2.5; }
      game.emit('raidEnd', {});
    }
  } else if (!hubs.length) rd.next = Math.max(rd.next, now + 120);
  else if (!rd.warned && now >= rd.next - (26 + (game.mods.warn || 0))) {
    const hub = pick(rng, hubs);
    let pos = null;
    for (let tries = 0; tries < 30 && !pos; tries++) {
      const a = rng() * TAU, r = 105 - tries * 1.5;
      const p = landSpot(game, hub.x + Math.cos(a) * r, hub.z + Math.sin(a) * r);
      if (p && !game.buildingAt(p[0], p[1], 6) && w.landAt(p[0], p[1]) === w.landAt(hub.x, hub.z)) pos = p;
    }
    if (!pos) rd.next = now + 90;
    else {
      rd.pos = pos; rd.hub = hub.id; rd.warned = true;
      const u = game.nearestUnit(hub.x, hub.z, 200) || game.speaker();
      const knows = game.mods.warn > 0;
      if (u) game.say(u, knows ? pick(rng, LINES.raidDir).replace('{dir}', compass(pos[0] - hub.x, pos[1] - hub.z)) : pick(rng, LINES.raid), 5);
      game.emit('raidWarn', { x: pos[0], z: pos[1], knows });
    }
  } else if (rd.warned && now >= rd.next) spawnRaid(game);

  // --- weather
  const wx = game.weather;
  if (wx.t > 0) {
    wx.t -= dt;
    wx.rain = Math.min(1, wx.rain + dt * 0.12);
    wx.strike -= dt;
    if (wx.strike <= 0 && wx.rain > 0.6) {
      wx.strike = 5 + rng() * 9;
      const u = game.speaker();
      const c = u || hubs[0];
      if (c) {
        const a = rng() * TAU, r = 14 + rng() * 60;
        let x = c.x + Math.cos(a) * r, z = c.z + Math.sin(a) * r;
        // lightning likes tall trees
        let tree = -1, bd = 1e18;
        w.forNodes(x, z, 22, (i, d2) => { const d = w.nodeDef(i); if (d.tree && !d.soft && !d.climbOnly && n.state[i] === 0 && d2 < bd && !game.buildingAt(n.x[i], n.z[i], 4)) { bd = d2; tree = i; } });
        if (tree >= 0) {
          x = n.x[tree]; z = n.z[tree];
          n.amt[tree] = 0;
          depleteNode(game, tree, x + Math.cos(a), z + Math.sin(a));
          n.state[tree] = 3;
          const id = w.addNode('burning_stump', x, z, rng() * TAU, 1);
          if (id >= 0) { (game.fires = game.fires || []).push({ node: id, until: now + 320 }); game.dyn.push(id); }
        }
        game.emit('lightning', { x, z });
        game.emit('sound', { name: 'thunder' });
        for (const o of game.unitsNear(x, z, 60)) {
          if (dist(o.x, o.z, x, z) < 2.6) hurt(game, o, o.maxHp * 0.35 + o.def, null);
          else if (game.age >= 6) game.discover('storm', o);
        }
      }
    }
    if (wx.t <= 0) wx.next = now + 420 + rng() * 520 - (game.age === 3 && !game.disc.has('fire') ? 300 : 0);
  } else {
    wx.rain = Math.max(0, wx.rain - dt * 0.08);
    if (now >= wx.next) {
      wx.t = 55 + rng() * 60; wx.strike = 8;
      wx.next = 1e18;
      const u = game.speaker();
      if (u && rng() < 0.7) game.say(u, pick(rng, LINES.storm), 3.5);
    }
  }

  // --- visitors
  const ev = game.eventT;
  ev.herd -= dt;
  if (ev.herd <= 0 && hubs.length) {
    ev.herd = 360 + rng() * 260;
    const hub = pick(rng, hubs);
    const a = rng() * TAU, side = a + Math.PI / 2;
    const off = 26 + rng() * 14;
    const sx = hub.x + Math.cos(a) * 95 + Math.cos(side) * off, sz = hub.z + Math.sin(a) * 95 + Math.sin(side) * off;
    const ex = hub.x - Math.cos(a) * 110 + Math.cos(side) * off, ez = hub.z - Math.sin(a) * 110 + Math.sin(side) * off;
    if (landSpot(game, sx, sz)) {
      const biome = w.biomeName(sx, sz);
      const type = game.age < 3 ? 'rabbit' : biome === 'snow' ? 'mammoth' : rng() < 0.3 ? 'boar' : 'deer';
      const count = type === 'mammoth' ? 3 : 4 + Math.floor(rng() * 4);
      for (let i = 0; i < count; i++) {
        const m = makeMob(game, type, sx + (rng() - 0.5) * 12, sz + (rng() - 0.5) * 12, { k: 1 });
        if (!canStand(game, m, m.x, m.z)) { m.x = sx; m.z = sz; }
        m.st = 'pass'; m.passTo = { x: ex + (rng() - 0.5) * 14, z: ez + (rng() - 0.5) * 14 };
      }
      game.emit('herd', { x: sx, z: sz });
    }
  }
  ev.meteor -= dt;
  if (ev.meteor <= 0) {
    ev.meteor = 900 + rng() * 700;
    if (game.age >= 6 && hubs.length && !game.disc.has('meteor')) {
      const hub = pick(rng, hubs);
      const a = rng() * TAU, r = 55 + rng() * 80;
      const p = landSpot(game, hub.x + Math.cos(a) * r, hub.z + Math.sin(a) * r);
      if (p && !game.buildingAt(p[0], p[1], 8)) {
        (game.pending = game.pending || []).push({ at: now + 2.4, type: 'meteor', x: p[0], z: p[1] });
        game.emit('meteor', { x: p[0], z: p[1] });
        const u = game.speaker();
        if (u) game.say(u, pick(rng, LINES.meteor), 3.5);
      }
    }
  }
}

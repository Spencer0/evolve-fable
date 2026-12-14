// Tribe members: stats, jobs and the state machines that carry them out.
import { SPECIES, BUILDINGS, TOOLS, LINES, MOBS } from './data.js';
import { clamp, clamp01, dist, dist2, pick, TAU } from './util.js';
import { WADE, SHALLOW } from './world.js';
import { meleeStep, findHostile, depleteNode } from './mobs.js';

const WORK_ANIM = { research: 'study', cook: 'cook', art: 'art', craft: 'craft', farm: 'dig', extract: 'mine', train: 'guard' };
const WORK_TOOL = { research: 'study', cook: 'cook', art: 'art', craft: 'craft', farm: 'forage', extract: 'mine' };
const ANIM_TOOL = { chop: 'chop', mine: 'mine', forage: 'forage', dig: 'forage', fish: 'forage' };

export function makeUnit(game, sp, x, z) {
  const S = SPECIES[sp], rng = game.rng;
  const u = {
    id: game.id(), kind: 'unit', sp, x, z, y: game.world.groundY(x, z), face: rng() * TAU,
    hp: 1, maxHp: 1, atk: 0, def: 0, speed: 1, carryCap: 1, vision: 10,
    age: 0, life: S.life * (0.85 + rng() * 0.3) * (1 + (game.mods.life || 0)), growth: 1,
    job: { type: 'idle' }, st: 'idle', anim: 'idle', animT: 0, phase: 0, seed: rng(), speedNow: 0,
    haul: null, carry: 0, carryModel: null, tool: null,
    atkT: 0, hitT: 0, deadT: 0, turnT: 0, eatT: 8 + rng() * 12, scanT: rng(), starve: 0, idleT: 0, lastHit: -99,
    r: S.sel,
  };
  refreshUnit(game, u);
  u.hp = u.maxHp;
  u.net = game.netAt(x, z);
  game.units.push(u); game.byId.set(u.id, u);
  return u;
}

export function refreshUnit(game, u) {
  const S = SPECIES[u.sp], m = game.mods;
  const h = u.hero ? 1.7 * (1 + (m.heroPow || 0)) : 1, g = u.gear ? 1.25 : 1;
  const old = u.maxHp;
  u.maxHp = S.hp * (1 + m.hp) * h * (u.gear ? 1.15 : 1);
  if (old > 1 && u.hp > 0) u.hp = Math.min(u.maxHp, u.hp * u.maxHp / old);
  u.atk = S.atk * (1 + m.atk) * h * g;
  u.def = S.def * (1 + m.def) * h + (u.gear ? 1 + S.def * 0.3 : 0);
  u.speed = S.speed * (1 + m.speed);
  u.carryCap = S.carry * (1 + m.carry);
  u.vision = S.vision * (1 + m.vision);
  u.r = S.sel * (u.hero ? 1.2 : 1);
  u.ranged = u.sp >= 6 && u.sp <= 9 ? 11 + u.sp : game.flags.has('throw') && u.sp >= 2 && u.sp <= 3 ? 6.5 : 0;
}

export function setJob(game, u, job) {
  if (u.deadT) return;
  if (u.job.type === 'climb' || u.oy) { u.oy = 0; u.lookout = false; }
  u.job = job; u.st = 'start'; u.path = null; u.workT = 0; u.wait = 0; u.idleT = 0;
  u.fleeT = 0;
  if (job.type !== 'attack') u.prevJob = null;
  u.hidden = false;
}

function mode(game, u) { return game.flags.has('swim') ? 1 : 0; }

// Walk towards a point. Returns 0 while moving, 1 on arrival, 2 if it cannot be reached.
function walk(game, u, dt, tx, tz, stop = 0.25, run = false) {
  const w = game.world;
  const d = dist(u.x, u.z, tx, tz);
  if (d <= stop) { u.speedNow = 0; return 1; }
  if (!u.path || dist2(u.ptx, u.ptz, tx, tz) > 6.25) {
    if (game.pathBudget <= 0) { u.speedNow = 0; return 0; }
    game.pathBudget--;
    u.path = w.findPath(u.x, u.z, tx, tz, mode(game, u)); u.pi = 0; u.ptx = tx; u.ptz = tz;
    if (!u.path) { u.path = null; u.speedNow = 0; return 2; }
  }
  if (u.pi >= u.path.length) { u.speedNow = 0; return d <= stop + 5 ? 1 : 2; }
  const wp = u.path[u.pi];
  const last = u.pi === u.path.length - 1;
  let dx = wp[0] - u.x, dz = wp[1] - u.z;
  const wd = Math.hypot(dx, dz);
  const h = w.heightAt(u.x, u.z);
  let sp = u.speed * (run ? 1.3 : 1) * (u.growth < 1 ? 0.8 : 1) * (u.elder ? 0.8 : 1) * (u.haul ? 0.88 : 1);
  if (h < WADE) sp *= h < SHALLOW ? 0.5 : 0.7;
  const stepLen = sp * dt;
  const reach = last ? Math.max(0.05, stop * 0.9) : 0.4;
  if (wd <= Math.max(reach, stepLen)) {
    if (last && d <= stop + stepLen) { u.speedNow = 0; return 1; }
    u.pi++;
    if (wd > 1e-4 && wd <= stepLen) { u.x = wp[0]; u.z = wp[1]; }
    return u.pi >= u.path.length ? (dist(u.x, u.z, tx, tz) <= stop + 5 ? 1 : 2) : 0;
  }
  dx /= wd; dz /= wd;
  u.x += dx * stepLen; u.z += dz * stepLen;
  u.face = Math.atan2(dx, dz);
  u.speedNow = sp;
  u.phase += Math.min(22 * dt, stepLen / (SPECIES[u.sp].h * 0.9 + 0.1) * Math.PI);
  u.moved = true; u.running = run;
  return 0;
}

function dropSpot(game, u) {
  let best = null, bd = 1e18;
  for (const b of game.buildings) {
    if (!b.done || (b.role !== 'hub' && b.role !== 'storage')) continue;
    const d = dist2(u.x, u.z, b.x, b.z);
    if (d < bd) { bd = d; best = b; }
  }
  return best;
}

// Carry what is held to the nearest hub or store. Returns true once empty-handed.
function haulHome(game, u, dt) {
  if (!u.haul) return true;
  const b = dropSpot(game, u);
  if (!b || dist(u.x, u.z, b.x, b.z) > 900) {
    // nowhere to put it: eat what can be eaten on the spot
    if (u.haul.food) { u.starve = 0; u.eatT = 40; u.hp = Math.min(u.maxHp, u.hp + u.maxHp * 0.1); }
    u.haul = null; u.carryModel = null; u.carry = 0;
    if (!b && game.rng() < 0.25) game.bubbleSoon('start');
    return true;
  }
  const r = walk(game, u, dt, b.x, b.z, b.r + u.r + 0.35);
  if (r === 0) return false;
  if (r === 1) {
    const net = b.role === 'hub' ? b.net : (b.netRef || game.netAt(b.x, b.z));
    let lost = false;
    for (const k in u.haul) { const got = game.gain(net, k, u.haul[k], u.x, u.z); if (got < u.haul[k] - 0.01) lost = true; }
    if (lost) game.bubbleSoon('noStore', 0, net);
    game.emit('sound', { name: 'drop', x: u.x, z: u.z });
  }
  u.haul = null; u.carryModel = null; u.carry = 0;
  return true;
}
function give(u, res, amt) {
  if (amt <= 0) return;
  u.haul = u.haul || {};
  u.haul[res] = (u.haul[res] || 0) + amt;
  u.carry = 1;
  u.carryModel = res === 'food' && u.meat ? 'res_meat' : 'res_' + res;
}
export function loot(game, u, drop) {
  if (!drop || u.deadT) return;
  u.meat = true;
  for (const k in drop) give(u, k, k === 'food' ? drop[k] * (1 + (game.mods.meat || 0)) : drop[k]);
  u.meat = false;
}

function findNode(game, u, j) {
  const w = game.world, n = w.nodes;
  let best = -1, bs = 1e18;
  const R = j.wide ? 70 : 46;
  w.forNodes(j.ax, j.az, R, (i) => {
    if (n.state[i] !== 0 || n.amt[i] <= 0) return;
    const def = w.nodeDef(i);
    if (def.res !== j.res || def.climbOnly) return;
    if (!game.canWork(u, def)) return;
    if (!w.seen(n.x[i], n.z[i])) return;
    const s = dist2(u.x, u.z, n.x[i], n.z[i]) + n.user[i] * 60 + (def.id === j.nodeType ? 0 : 200);
    if (s < bs) { bs = s; best = i; }
  });
  return best;
}

function toolFor(u, key) { const t = TOOLS[key]; return t ? t[u.sp] : null; }

// ------------------------------------------------------------------ jobs --
const JOBS = {
  idle(game, u, dt) {
    u.anim = 'idle';
    if (u.haul) { haulHome(game, u, dt); return; }
    u.idleT += dt;
    if (u.wander) {
      if (walk(game, u, dt, u.wander[0], u.wander[1], 0.3) !== 0) u.wander = null;
      return;
    }
    if (u.cheerT > 0) { u.anim = 'cheer'; return; }
    const fire = u.fireB && game.byId.get(u.fireB);
    if (fire && game.night && dist(u.x, u.z, fire.x, fire.z) < fire.r + 5) {
      u.anim = 'dance';
      u.face = Math.atan2(fire.x - u.x, fire.z - u.z);
      u.danceT = (u.danceT || 0) + dt;
      if (u.danceT > 6 && game.age >= 4) { if (game.discover('dance', u)) u.danceT = 0; }
      if (game.rng() < dt * 0.02) game.say(u, pick(game.rng, LINES.dance), 2.2);
      return;
    }
    if (u.idleT > 4 + u.seed * 6) {
      u.idleT = 0;
      const r = game.rng();
      // drift to a fire at night, else mill about
      if (game.night) {
        const f = game.buildings.find((b) => b.done && (BUILDINGS[b.type].fire || (b.role === 'hub' && BUILDINGS[b.type].age >= 3)) && dist(b.x, b.z, u.x, u.z) < 50);
        if (f) { u.fireB = f.id; const a = game.rng() * TAU; u.wander = [f.x + Math.cos(a) * (f.r + 2), f.z + Math.sin(a) * (f.r + 2)]; return; }
      }
      if (r < 0.5) {
        const a = game.rng() * TAU, d = 1 + game.rng() * 3 * SPECIES[u.sp].sel * 3;
        const x = u.x + Math.cos(a) * d, z = u.z + Math.sin(a) * d;
        if (game.world.passable(game.world.bcell(x, z), 0) && !game.buildingAt(x, z, 0.5)) u.wander = [x, z];
      } else if (r < 0.53 && game.buildings.length && game.time > 60) game.complain([u], 'idle');
    }
  },

  move(game, u, dt) {
    if (walk(game, u, dt, u.job.x, u.job.z, 0.3) !== 0) setJob(game, u, { type: 'idle' });
  },

  // run for the hub and stay inside until the danger has passed
  hide(game, u, dt) {
    const j = u.job, b = game.byId.get(j.bid);
    if (!b) { u.hidden = false; endFight(game, u); return; }
    if (!u.hidden) {
      const r = walk(game, u, dt, b.x, b.z, b.r * 0.6 + u.r, true);
      if (r === 0) return;
      if (dist(u.x, u.z, b.x, b.z) > b.r + 3) { endFight(game, u); return; }
      u.hidden = true; j.t = 5;
      if (u.selected) { u.selected = false; game.selection = game.selection.filter((e) => e !== u); game.emit('select', game.selection); }
      return;
    }
    j.t -= dt;
    // cornered: when the walls shake, everyone comes out fighting
    if (b.hitT > 0.5) {
      const m = findHostile(game, b.x, b.z, b.r + 8);
      u.hidden = false; u.bornT = 0.35;
      const a = game.rng() * TAU;
      u.x = b.x + Math.cos(a) * (b.r + u.r); u.z = b.z + Math.sin(a) * (b.r + u.r);
      if (m) { u.job = { type: 'attack', tid: m.id, auto: false }; u.st = 'start'; u.path = null; u.fleeT = 0; } else endFight(game, u);
      return;
    }
    if (j.t <= 0) {
      if (findHostile(game, b.x, b.z, 16)) { j.t = 2; return; }
      u.hidden = false; u.bornT = 0.35;
      const a = game.rng() * TAU;
      u.x = b.x + Math.cos(a) * (b.r + u.r); u.z = b.z + Math.sin(a) * (b.r + u.r);
      endFight(game, u);
    }
  },

  gather(game, u, dt) {
    const j = u.job, w = game.world, n = w.nodes;
    if (u.st === 'start') u.st = u.haul ? 'return' : 'seek';
    if (u.st === 'seek') {
      u.anim = 'idle';
      u.wait -= dt;
      if (u.wait > 0) return;
      let i = j.node;
      if (i < 0 || n.state[i] !== 0 || n.amt[i] <= 0) i = findNode(game, u, j);
      if (i < 0) {
        u.wait = 2.5; j.miss = (j.miss || 0) + 1;
        if (j.miss > 2) { setJob(game, u, { type: 'idle' }); }
        return;
      }
      j.miss = 0;
      if (j.node !== i && j.node >= 0) n.user[j.node] = Math.max(0, n.user[j.node] - 1);
      if (j.node !== i || !j.held) { n.user[i]++; j.held = true; }
      j.node = i; u.st = 'go'; u.path = null;
    }
    if (u.st === 'go') {
      const i = j.node;
      if (n.state[i] !== 0 || n.amt[i] <= 0) { release(game, u); u.st = 'seek'; return; }
      const def = w.nodeDef(i);
      const r = walk(game, u, dt, n.x[i], n.z[i], def.r * n.scale[i] * (def.tree ? 0.55 : 0.8) + u.r + 0.25);
      if (r === 2) { release(game, u); j.node = -1; u.st = 'seek'; u.wait = 1; j.miss = (j.miss || 0) + 1; if (j.miss > 3) setJob(game, u, { type: 'idle' }); return; }
      if (r === 1) { u.st = 'work'; u.workT = 0; u.face = Math.atan2(n.x[i] - u.x, n.z[i] - u.z); }
      return;
    }
    if (u.st === 'work') {
      const i = j.node;
      if (n.state[i] !== 0 || n.amt[i] <= 0) { release(game, u); u.st = u.haul ? 'return' : 'seek'; return; }
      const def = w.nodeDef(i);
      u.anim = def.anim || 'forage';
      u.tool = toolFor(u, ANIM_TOOL[u.anim]) || null;
      const m = game.mods;
      const rate = (1 + m.gather + (m['gather_' + def.res] || 0)) * (u.growth < 1 ? 0.7 : 1) * (0.8 + u.sp * 0.07);
      u.workT += dt * rate;
      if (u.workT >= def.t) {
        u.workT = 0;
        const take = Math.min(u.carryCap, n.amt[i]);
        n.amt[i] -= take;
        game.touched.add(i);
        give(u, def.res, take);
        if (def.bonus) game.gain(null, def.bonus, take * 0.05);
        if (def.disc) game.discover(def.disc, u);
        if (def.sting && game.rng() < 0.5) { u.hp -= Math.min(u.hp - 1, u.maxHp * 0.08); u.hitT = 1; }
        if (n.amt[i] <= 0) depleteNode(game, i, u.x, u.z);
        release(game, u);
        u.st = 'return';
      }
      return;
    }
    if (u.st === 'return') {
      u.anim = 'idle'; u.tool = null;
      if (haulHome(game, u, dt)) { u.st = 'seek'; u.wait = 0; }
    }
  },

  build(game, u, dt) {
    const b = game.byId.get(u.job.bid);
    if (!b || b.done) {
      // carry on with the next unfinished thing nearby
      let next = null, bd = 60 * 60;
      for (const o of game.buildings) { if (o.done) continue; const d = dist2(o.x, o.z, u.x, u.z); if (d < bd) { bd = d; next = o; } }
      setJob(game, u, next ? { type: 'build', bid: next.id } : { type: 'idle' });
      return;
    }
    if (u.st !== 'work') {
      const a = (u.id * 2.4) % TAU;
      const r = walk(game, u, dt, b.x + Math.cos(a) * (b.r + u.r), b.z + Math.sin(a) * (b.r + u.r), 0.5);
      if (r === 0 && dist(u.x, u.z, b.x, b.z) > b.r + u.r + 0.8) return;
      u.st = 'work'; u.face = Math.atan2(b.x - u.x, b.z - u.z);
    }
    u.anim = 'build'; u.tool = toolFor(u, 'build');
    const def = BUILDINGS[b.type];
    const k = dt / def.bt * (1 + game.mods.build) * (u.growth < 1 ? 0.7 : 1) * (0.85 + u.sp * 0.05);
    b.progress = Math.min(1, b.progress + k);
    b.hp = Math.min(b.maxHp, b.hp + b.maxHp * k * 0.8);
    b.building++;
  },

  work(game, u, dt) {
    const b = game.byId.get(u.job.bid);
    if (!b) { setJob(game, u, { type: 'idle' }); return; }
    if (!b.done) { u.job = { type: 'build', bid: b.id }; u.st = 'start'; return; }
    if (u.st !== 'work') {
      const a = (u.id * 1.9) % TAU;
      const r = walk(game, u, dt, b.x + Math.cos(a) * (b.r + u.r * 0.6), b.z + Math.sin(a) * (b.r + u.r * 0.6), 0.5);
      if (r === 0 && dist(u.x, u.z, b.x, b.z) > b.r + u.r + 0.7) return;
      u.st = 'work'; u.face = Math.atan2(b.x - u.x, b.z - u.z);
    }
    const def = BUILDINGS[b.type];
    const work = def.work || (b.role === 'hub' ? 'research' : b.role === 'port' ? 'port' : null);
    if (work === 'port') {
      const s = b.vessel && game.byId.get(b.vessel);
      u.anim = s && !s.done ? 'build' : 'sit'; u.tool = s && !s.done ? toolFor(u, 'build') : null;
    } else {
      u.anim = WORK_ANIM[work] || 'sit';
      if (work === 'research' && u.sp < 4) u.anim = 'sit';
      u.tool = toolFor(u, WORK_TOOL[work]) || null;
    }
    b.workers++;
  },

  guard(game, u, dt) {
    const j = u.job;
    if (walk(game, u, dt, j.x, j.z, 0.4) === 0) return;
    u.anim = 'guard'; u.tool = toolFor(u, 'guard');
  },

  attack(game, u, dt) {
    const j = u.job;
    if (u.haul && !j.tid) { u.tool = null; if (!haulHome(game, u, dt)) return; }
    let t = j.tid ? game.byId.get(j.tid) : null;
    if (t && (t.deadT || t.gone)) t = null;
    if (!t) {
      j.tid = 0;
      if (!j.auto) { endFight(game, u); return; }
      if (u.haul) { u.tool = null; haulHome(game, u, dt); return; }
      u.wait -= dt;
      u.anim = 'look'; u.tool = toolFor(u, 'fight');
      if (u.wait > 0) return;
      u.wait = 1.2;
      // hunters look for something they can take
      let best = null, bs = 1e18;
      for (const m of game.mobs) {
        if (m.deadT || m.fly > 2 || MOBS[m.type].aquatic) continue;
        const d = dist2(j.ax, j.az, m.x, m.z);
        if (d > 70 * 70 || !game.world.seen(m.x, m.z)) continue;
        const s = d * (m.maxHp * m.atk > u.maxHp * u.atk * 2.2 ? 9 : 1);
        if (s < bs) { bs = s; best = m; }
      }
      if (best) { j.tid = best.id; u.st = 'start'; }
      else if (dist(u.x, u.z, j.ax, j.az) > 4) walk(game, u, dt, j.ax, j.az, 2);
      return;
    }
    u.tool = toolFor(u, 'fight');
    if (j.post && dist(u.x, u.z, j.post[0], j.post[1]) > 34) { endFight(game, u); return; }
    const reach = u.ranged ? u.ranged : u.r + t.r * (t.scale || 1) + 0.25;
    const d = dist(u.x, u.z, t.x, t.z);
    if (d > reach && !(u.atkT > 0)) {
      const r = walk(game, u, dt, t.x, t.z, reach * 0.9, true);
      if (r === 2) { u.wait = (u.wait || 0) + dt; if (u.wait > 2.5) { j.tid = 0; if (!j.auto) endFight(game, u); } }
      return;
    }
    u.anim = 'guard';
    meleeStep(game, u, t, dt);
  },

  look(game, u, dt) {
    const w = game.world, n = w.nodes, i = u.job.node;
    if (n.state[i] === 3) { setJob(game, u, { type: 'idle' }); return; }
    const def = w.nodeDef(i);
    if (u.st !== 'work') {
      const r = walk(game, u, dt, n.x[i], n.z[i], def.r * 0.8 + u.r + 0.4);
      if (r === 0) return;
      if (r === 2 && dist(u.x, u.z, n.x[i], n.z[i]) > def.r + 6) { game.complain([u], 'cantSp'); setJob(game, u, { type: 'idle' }); return; }
      u.st = 'work'; u.workT = 0; u.face = Math.atan2(n.x[i] - u.x, n.z[i] - u.z);
    }
    u.anim = def.heal ? 'sit' : 'look';
    u.workT += dt;
    if (def.heal) u.hp = Math.min(u.maxHp, u.hp + u.maxHp * 0.08 * dt);
    if (u.workT > 4.5) {
      if (def.night && !game.night) game.say(u, 'Nothing yet. Perhaps after dark.', 4);
      else if (!game.discover(def.look, u)) u.cheerT = 1;
      setJob(game, u, { type: 'idle' });
    }
  },

  climb(game, u, dt) {
    const w = game.world, n = w.nodes, j = u.job, i = j.node;
    if (u.haul) { u.oy = 0; u.lookout = false; if (!haulHome(game, u, dt)) return; u.st = 'start'; }
    if (n.state[i] !== 0) { setJob(game, u, { type: 'idle' }); return; }
    const def = w.nodeDef(i);
    if (u.st !== 'work' && u.st !== 'down') {
      const r = walk(game, u, dt, n.x[i], n.z[i], def.r * n.scale[i] * 0.5 + u.r + 0.15);
      if (r === 0) return;
      u.st = 'work'; u.workT = 0; u.face = Math.atan2(n.x[i] - u.x, n.z[i] - u.z);
    }
    const top = (def.climbOnly ? 9 : 2.6) * n.scale[i];
    if (u.st === 'work') {
      u.anim = 'climb';
      u.workT += dt;
      u.oy = Math.min(top, u.workT * 1.6);
      if (u.oy >= top) {
        u.lookout = true;
        if (u.workT > top / 1.6 + 2.2) {
          game.discover('climb', u);
          if (def.climbOnly) game.discover(def.look, u);
          const ready = (game.fruit.get(i) || 0) <= game.time;
          if (def.fruit && ready) {
            game.discover('fruit', u);
            give(u, 'food', Math.min(u.carryCap * (game.flags.has('fruit2') ? 2 : 1.4), def.fruit));
            game.fruit.set(i, game.time + 150);
          }
          u.st = 'down';
        }
      }
      return;
    }
    u.anim = 'climb';
    u.oy = Math.max(0, u.oy - dt * 2.4);
    if (u.oy <= 0) {
      u.lookout = false;
      if (!u.haul) { setJob(game, u, { type: 'idle' }); return; }
      // fruit pickers move on to the next laden tree once they have dropped this load
      let next = -1, bd = 1e18;
      w.forNodes(j.ax, j.az, 50, (k) => {
        const d = w.nodeDef(k);
        if (!d.fruit || n.state[k] !== 0 || (game.fruit.get(k) || 0) > game.time) return;
        const s = dist2(u.x, u.z, n.x[k], n.z[k]);
        if (s < bd) { bd = s; next = k; }
      });
      if (next >= 0) j.node = next;
      u.st = 'start';
    }
  },

  board(game, u, dt) {
    const s = game.byId.get(u.job.sid);
    if (!s || !s.done || s.away || s.launching || s.crew.length >= s.cap) { setJob(game, u, { type: 'idle' }); return; }
    const port = game.byId.get(s.port);
    const near = dist(u.x, u.z, s.x, s.z);
    if (near > Math.max(9, s.len * 0.5 + 7)) {
      let tx = s.x, tz = s.z;
      if (port && dist(port.x, port.z, s.x, s.z) < 30) { tx = port.x; tz = port.z; }
      else { const p = game.world.nearestPassable(s.x, s.z, mode(game, u), 5); if (p) { tx = p[0]; tz = p[1]; } }
      const r = walk(game, u, dt, tx, tz, 3);
      if (r === 0) return;
      if (dist(u.x, u.z, s.x, s.z) > Math.max(16, s.len + 10)) { setJob(game, u, { type: 'idle' }); return; }
    }
    u.aboard = s.id; s.crew.push(u);
    u.job = { type: 'idle' }; u.st = 'idle'; u.path = null; u.selected = false;
    game.selection = game.selection.filter((e) => e !== u);
    game.emit('select', game.selection);
    game.emit('sound', { name: 'drop', x: s.x, z: s.z });
  },

  train(game, u, dt) {
    const j = u.job, b = game.byId.get(j.bid);
    if (!b) { setJob(game, u, { type: 'idle' }); return; }
    if (u.st !== 'work') {
      const r = walk(game, u, dt, b.x + b.r * 0.4 + u.r, b.z + b.r + u.r + 0.4, 0.5);
      if (r === 0) return;
      u.st = 'work'; j.t = 0;
    }
    u.anim = 'guard'; u.tool = toolFor(u, 'fight');
    j.t += dt;
    u.face += dt * 0.6;
    if (!(u.atkT > 0) && (j.t % 1.3) < dt) u.atkT = 0.001;
    if (u.atkT > 0) { u.atkT += dt * 2; if (u.atkT >= 1) u.atkT = 0; }
    if (j.t > 18) { setJob(game, u, { type: 'idle' }); game.makeHero(u); }
  },
};

function release(game, u) {
  const j = u.job, n = game.world.nodes;
  if (j.held && j.node >= 0) { n.user[j.node] = Math.max(0, n.user[j.node] - 1); j.held = false; }
}
function endFight(game, u) {
  const p = u.prevJob;
  u.tool = null;
  if (p) { u.prevJob = null; u.job = p; u.st = 'start'; u.path = null; u.wait = 0; if (p.held) p.held = false; }
  else setJob(game, u, { type: 'idle' });
}

// React to a threat: fight if it is a fair match, otherwise run for home.
export function alarm(game, u, mob) {
  if (u.deadT || u.aboard || u.evo) return;
  const jt = u.job.type;
  if (jt === 'attack' && u.job.tid && game.byId.get(u.job.tid)) return;
  if (u.fleeT > 0 || jt === 'board' || jt === 'train' || jt === 'hide') return;
  const brave = u.hero || jt === 'guard' || jt === 'attack' || u.maxHp * Math.max(1, u.atk - mob.def) * (1 + friendsNear(game, u) * 0.6) > mob.hp * Math.max(1, mob.atk - u.def) * 0.55;
  if (brave && !(mob.fly > 2 && !u.ranged && !mob.target)) {
    const prev = jt === 'attack' ? u.prevJob : (jt === 'idle' || jt === 'move' ? null : u.job);
    if (u.job.held) release(game, u);
    const post = jt === 'guard' ? [u.job.x, u.job.z] : null;
    u.job = { type: 'attack', tid: mob.id, auto: jt === 'attack' && u.job.auto, ax: u.job.ax, az: u.job.az, post };
    u.prevJob = prev; u.st = 'start'; u.path = null; u.wait = 0; u.oy = 0; u.lookout = false;
  } else {
    const hub = game.hubAt(u.x, u.z);
    if (u.job.held) release(game, u);
    u.prevJob = jt === 'idle' || jt === 'move' || jt === 'attack' ? null : u.job;
    if (u.prevJob && u.prevJob.held) u.prevJob.held = false;
    if (hub && dist(hub.x, hub.z, u.x, u.z) < 160) u.job = { type: 'hide', bid: hub.id };
    else { const a = Math.atan2(u.x - mob.x, u.z - mob.z); u.job = { type: 'move', x: u.x + Math.sin(a) * 16, z: u.z + Math.cos(a) * 16 }; }
    u.st = 'start'; u.path = null; u.fleeT = 5; u.oy = 0; u.lookout = false;
    if (game.rng() < 0.25 && (u.sayT || 0) <= 0) { game.say(u, pick(game.rng, LINES.scared), 2); u.sayT = 4; }
  }
}
function friendsNear(game, u) {
  let n = 0;
  for (const o of game.units) if (o !== u && !o.deadT && !o.aboard && dist2(o.x, o.z, u.x, u.z) < 100) n++;
  return Math.min(n, 5);
}

export function killUnit(game, u, cause) {
  if (u.deadT) return;
  u.deadT = 0.001; u.hp = 0;
  if (u.job.held) release(game, u);
  u.job = { type: 'idle' }; u.st = 'dead'; u.haul = null; u.carryModel = null; u.carry = 0; u.tool = null; u.oy = 0;
  if (u.selected) { u.selected = false; game.selection = game.selection.filter((e) => e !== u); game.emit('select', game.selection); }
  game.stats.died++;
  game.emit('die', { e: u, cause });
  game.emit('sound', { name: 'die', x: u.x, z: u.z });
  const near = game.nearestUnit(u.x, u.z, 30, u);
  if (near) game.discover('death', near);
  if (game.units.filter((o) => !o.deadT).length === 1) game.bubbleSoon('lonely', 3);
}

// ------------------------------------------------------------------ tick --
export function updateUnit(game, u, dt) {
  const w = game.world;
  if (u.deadT) {
    u.deadT += dt;
    if (u.deadT > 2) { const i = game.units.indexOf(u); if (i >= 0) game.units.splice(i, 1); game.byId.delete(u.id); }
    return;
  }
  if (u.aboard) {
    const s = game.byId.get(u.aboard);
    if (s) { u.x = s.x; u.z = s.z; }
    u.age += dt * 0.5;
    return;
  }
  u.animT += dt;
  if (u.bornT !== undefined && u.bornT < 2) { u.bornT += dt; if (u.bornT < 0.9) { u.anim = 'born'; return; } }
  if (u.growth < 1) u.growth = Math.min(1, u.growth + dt / 50);
  if (u.hitT > 0) u.hitT = Math.max(0, u.hitT - dt * 2.5);
  if (u.atkT > 0 && u.job.type !== 'attack' && u.job.type !== 'train') { u.atkT += dt * 2; if (u.atkT >= 1) { u.atkT = 0; u.ox = 0; u.oz = 0; } }
  if (u.cheerT > 0) u.cheerT -= dt;
  if (u.sayT > 0) u.sayT -= dt;
  if (u.fleeT > 0) u.fleeT -= dt;
  if (u.evo) { u.anim = 'idle'; u.speedNow = 0; return; }

  // age
  u.age += dt;
  if (!u.elder && u.age > u.life * 0.85) { u.elder = true; if (game.rng() < 0.4) game.say(u, pick(game.rng, LINES.old), 3.5); }
  if (u.age >= u.life) { killUnit(game, u, 'age'); return; }

  // food
  u.eatT -= dt;
  if (u.eatT <= 0) {
    u.eatT = 20;
    u.net = game.netAt(u.x, u.z);
    if (u.net && game.buildings.some((b) => b.role === 'hub' && b.done)) {
      if (game.eat(u.net, SPECIES[u.sp].appetite / 3)) { u.starve = 0; u.hp = Math.min(u.maxHp, u.hp + u.maxHp * 0.05); }
      else {
        u.starve++;
        if (u.starve > 2) { u.hp -= u.maxHp * 0.07; u.hitT = 0.6; game.bubbleSoon('hungry', 0, u.net); if (u.hp <= 0) { killUnit(game, u, 'hunger'); return; } }
      }
    }
  }
  if (game.time - u.lastHit > 8 && u.hp < u.maxHp) u.hp = Math.min(u.maxHp, u.hp + u.maxHp * (0.004 + 0.01 * (game.mods.regen || 0)) * dt);

  // look around now and then
  u.scanT -= dt;
  if (u.scanT <= 0) {
    u.scanT = 0.5 + u.seed * 0.2;
    const jt = u.job.type;
    if (!(jt === 'attack' && u.job.tid) && !(u.fleeT > 0) && jt !== 'hide') {
      const range = jt === 'guard' || jt === 'attack' ? 17 : jt === 'idle' ? 8 : 4.5;
      const m = findHostile(game, u.x, u.z, range);
      if (m) alarm(game, u, m);
    }
    if (!u.gear && (u.hero || jt === 'guard' || jt === 'attack') && u.net && u.net.stock.gear >= 1 && u.sp >= 3) {
      const hub = game.hubAt(u.x, u.z);
      if (hub && dist(hub.x, hub.z, u.x, u.z) < 80) { u.net.stock.gear -= 1; u.gear = true; refreshUnit(game, u); }
    }
    u.scanN = (u.scanN || 0) + 1;
    if (u.scanN % 3 === 0) {
      for (const s of w.sites) if (!s.secured && s.age <= game.age + 0 && dist2(s.x, s.z, u.x, u.z) < 18 * 18) { game.discover('beacon', u); break; }
      const n = w.nodes;
      w.forNodes(u.x, u.z, 11, (i) => { const d = w.nodeDef(i); if (d.see && n.state[i] === 0 && u.sp >= d.sp[0]) game.discover(d.see, u); });
    }
  }

  // act
  u.moved = false; u.running = false;
  if (u.hidden) { JOBS.hide(game, u, dt); return; }
  const before = u.job;
  const fn = JOBS[u.job.type] || JOBS.idle;
  if (u.job.type !== 'idle' && u.job.type !== 'attack' && u.job.type !== 'guard' && u.st === 'start') u.tool = null;
  fn(game, u, dt);
  if (u.job.type === 'idle' && before.type !== 'idle') u.tool = null;

  // ground, water, animation
  const h = w.heightAt(u.x, u.z);
  const S = SPECIES[u.sp];
  const deep = h < -S.h * 0.55;
  u.y = deep ? -S.h * 0.55 : Math.max(h, -S.h * 0.5);
  if (h < WADE) { if (!u.wet) { u.wet = true; game.emit('splash', { x: u.x, z: u.z }); } game.discover('swim', u); } else u.wet = false;
  if (u.moved) u.anim = deep ? 'swim' : u.running ? 'run' : u.haul ? 'carry' : 'walk';
  else { u.speedNow = 0; if (deep && u.anim === 'idle') u.anim = 'swim'; }
  if (u.fleeT > 0 && u.moved) u.anim = 'flee';
}

// Keep people from standing inside each other.
export function separate(game) {
  const us = game.units, n = us.length;
  for (let i = 0; i < n; i++) {
    const a = us[i];
    if (a.deadT || a.aboard || a.oy > 0) continue;
    for (let k = i + 1; k < n; k++) {
      const b = us[k];
      if (b.deadT || b.aboard || b.oy > 0) continue;
      const dx = b.x - a.x, dz = b.z - a.z, rr = (a.r + b.r) * 0.85;
      if (Math.abs(dx) > rr || Math.abs(dz) > rr) continue;
      const d2 = dx * dx + dz * dz;
      if (d2 >= rr * rr) continue;
      const d = Math.sqrt(d2) || 0.01, push = (rr - d) * 0.5 * 0.35;
      const px = d2 > 1e-6 ? dx / d : Math.cos(i), pz = d2 > 1e-6 ? dz / d : Math.sin(i);
      const am = a.st === 'work' ? 0.15 : 1, bm = b.st === 'work' ? 0.15 : 1;
      a.x -= px * push * am; a.z -= pz * push * am;
      b.x += px * push * bm; b.z += pz * push * bm;
    }
  }
  // and from walking through walls
  for (const b of game.buildings) {
    if (b.progress < 0.3) continue;
    const rr = b.r * 0.78;
    for (let i = 0; i < n; i++) {
      const a = us[i];
      if (a.deadT || a.aboard) continue;
      const dx = a.x - b.x, dz = a.z - b.z;
      if (Math.abs(dx) > rr || Math.abs(dz) > rr) continue;
      const d = Math.hypot(dx, dz);
      if (d >= rr) continue;
      const k = d > 0.01 ? (rr - d) / d * 0.5 : 0;
      a.x += dx * k + (d <= 0.01 ? rr : 0); a.z += dz * k;
    }
  }
}

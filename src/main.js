// Boot, main loop, and the glue between simulation, picture and sound.
import { World } from './world.js';
import { Game } from './game.js';
import { Renderer } from './render.js';
import { Input } from './input.js';
import { UI } from './ui.js';
import { Audio } from './audio.js';
import { loadAssets, getModel } from './assets.js';
import { SPECIES, BUILDINGS } from './data.js';
import { saveGame, readSave, applySave, clearSave } from './save.js';
import { clamp } from './util.js';

const glCv = document.getElementById('gl'), uiCv = document.getElementById('ui');
const audio = new Audio();
const renderer = new Renderer(glCv);
const ui = new UI(uiCv, renderer, audio);
const input = new Input(uiCv, renderer, ui);
let world = null, game = null, last = performance.now(), saveT = 0, titleYaw = 0.6;

window.addEventListener('resize', () => { renderer.resize(); ui.resize(); });
window.addEventListener('beforeunload', () => { if (game && !game.over) saveGame(game, renderer.cam); });
document.addEventListener('visibilitychange', () => { if (document.hidden && game && !game.over) saveGame(game, renderer.cam); last = performance.now(); });

async function loadFonts() {
  if (!window.FontFace) return;
  const jobs = [400, 500, 600, 700].map(async (w) => {
    try { const f = new FontFace('Fredoka', `url(fonts/fredoka-latin-${w}-normal.woff2)`, { weight: String(w) }); await f.load(); document.fonts.add(f); } catch (e) { /* fall back to system face */ }
  });
  await Promise.all(jobs);
}

const NODE_FX = {
  chop: { type: 'chip', color: [0xb98a52, 0x8a5a2c, 0xd8b078], sound: 'chop', leaf: true },
  mine: { type: 'shard', color: [0x9a9ca6, 0xc4c6ce, 0x7a7c86], sound: 'mine' },
  forage: { type: 'leaf', color: [0x6cc24a, 0x8fd65a, 0x4c9a3a], sound: 'forage' },
  dig: { type: 'chip', color: [0x9a7450, 0x7a5a3a], sound: 'forage' },
  fish: { type: 'drop', color: [0xcfeeff, 0xffffff], sound: 'splash' },
  climb: { type: 'leaf', color: [0x6cc24a, 0x8fd65a], sound: 'forage' },
};

function wire(g) {
  const fx = renderer.fx, vis = renderer.visuals, w = world, n = w.nodes;
  g.on('sound', (e) => audio.play(e.name, e.x, e.z));
  g.on('ping', (e) => vis.ping(e.x, e.z, e.color));
  g.on('nodeHit', (e) => {
    const i = e.node, def = e.def, x = n.x[i], z = n.z[i], y = w.groundY(x, z);
    const f = NODE_FX[e.u.anim] || NODE_FX.forage;
    renderer.nodes.shake(i);
    const h = def.tree ? Math.min(1.2, SPECIES[e.u.sp].h * 0.8) : def.r * 0.6 + 0.2;
    const mx = (x + e.u.x) / 2, mz = (z + e.u.z) / 2, s = clamp(SPECIES[e.u.sp].h * 0.22, 0.08, 0.3);
    fx.burst(f.type, def.tree ? mx : x, y + h, def.tree ? mz : z, 4, { speed: 2.2, up: 2.6, size: s, life: 0.7, color: f.color, spin: 6 });
    if (f.leaf && def.tree && !def.soft) fx.burst('leaf', x, y + getModel(def.model).height * n.scale[i] * 0.7, z, 3, { speed: 1.5, up: 0.5, size: 0.3, life: 2.2, color: [0x6cc24a, 0x8fd65a, 0x4c9a3a], spread: 1.5 });
    audio.play(f.sound, x, z);
  });
  g.on('nodeDown', (e) => {
    const i = e.node, def = e.def, x = n.x[i], z = n.z[i], y = w.groundY(x, z);
    renderer.breakNode(i, e.x, e.z);
    if (def.tree && !def.soft) audio.play('crash', x, z);
    else if (def.rock) { audio.play('crash', x, z); fx.burst('puff', x, y + 0.3, z, 6, { speed: 1.5, up: 1, size: 0.5, size2: 1.4, life: 0.9, color: 0xd8d4cc }); }
    else fx.burst('leaf', x, y + 0.3, z, 6, { speed: 1.6, up: 2, size: 0.22, life: 1, color: [0x6cc24a, 0x8fd65a] });
  });
  g.on('buildHit', (e) => {
    const b = e.b, u = e.u;
    const x = (b.x + u.x * 2) / 3, z = (b.z + u.z * 2) / 3;
    fx.burst('puff', x, b.y + 0.3, z, 2, { speed: 0.8, up: 0.8, size: 0.25, size2: 0.7, life: 0.6, color: 0xe8dcc8 });
    fx.burst('chip', x, b.y + SPECIES[u.sp].h * 0.6, z, 2, { speed: 1.6, up: 2, size: 0.12, life: 0.6, color: [0xb98a52, 0xd8b078], spin: 6 });
    audio.play('hammer', b.x, b.z);
  });
  g.on('hit', (e) => {
    if (e.kind === 'miss') { fx.burst('puff', e.x, e.y + 0.2, e.z, 3, { speed: 1, up: 1, size: 0.3, size2: 0.8, life: 0.5, color: 0xd8d4cc }); return; }
    fx.burst('star', e.x, e.y, e.z, e.big ? 7 : 4, { speed: 3.2, up: 2.5, size: e.big ? 0.4 : 0.26, life: 0.45, spin: 8 });
    fx.burst('spark', e.x, e.y, e.z, 4, { speed: 4, up: 2, size: 0.12, life: 0.35, color: [0xffffff, 0xffe9a0] });
    if (e.kind === 'bld') fx.burst('chip', e.x, e.y, e.z, 5, { speed: 3, up: 3, size: 0.2, life: 0.8, color: [0xb98a52, 0x8a5a2c], spin: 6 });
    if (e.big || e.dead) renderer.cam.shake = Math.max(renderer.cam.shake, clamp(renderer.cam.dist * 0.012, 0.05, 0.6));
    audio.play('hit', e.x, e.z);
  });
  g.on('die', (e) => {
    const o = e.e;
    fx.burst('puff', o.x, o.y + 0.3, o.z, 8, { speed: 1.6, up: 1.4, size: (o.r || 0.4) * 1.2, size2: (o.r || 0.4) * 3, life: 1.2, color: 0xf2efe8, delay: 1.1 });
  });
  g.on('birth', (e) => fx.burst('heart', e.u.x, e.u.y + SPECIES[e.u.sp].h + 0.3, e.u.z, 3, { speed: 0.5, up: 1.4, size: clamp(SPECIES[e.u.sp].h * 0.5, 0.2, 0.6), life: 1.4 }));
  g.on('splash', (e) => { fx.burst('drop', e.x, 0.05, e.z, 6, { speed: 1.6, up: 3, size: 0.1, life: 0.6, color: [0xcfeeff, 0xffffff] }); audio.play('splash', e.x, e.z); });
  g.on('built', (e) => { const b = e.b, r = BUILDINGS[b.type].r; fx.burst('star', b.x, b.y + r * 1.5, b.z, 12, { speed: r * 1.6 + 2, up: 4, size: 0.35 + r * 0.08, life: 1.1, spin: 6, spread: r }); fx.burst('puff', b.x, b.y + 0.2, b.z, 10, { speed: r * 0.8 + 0.6, up: 0.5, size: 0.12 + r * 0.1, size2: 0.3 + r * 0.32, life: 1, color: 0xe8dcc8, spread: r * 0.8 }); });
  g.on('port', (e) => { const s = e.site; if (s) { vis.ping(s.x, s.z, 0xffe07a, 4); fx.burst('star', s.x, w.groundY(s.x, s.z) + 3, s.z, 30, { speed: 6, up: 9, size: 0.5, life: 1.8, spin: 5 }); } });
  g.on('lightning', (e) => { vis.lightning(e.x, e.z); renderer.cam.shake = Math.max(renderer.cam.shake, 0.4); });
  g.on('meteor', (e) => { for (let i = 0; i < 40; i++) fx.emit('spark', { x: e.x + 60 - i * 1.5, y: 90 - i * 2.2, z: e.z - 30 + i * 0.75, vx: -8, vy: -12, vz: 4, life: 2.4 - i * 0.03, size: 1.4, size2: 0, color: i % 2 ? 0xffb040 : 0xffffff, grav: 0, delay: i * 0.05 }); });
  g.on('impact', (e) => { const y = w.groundY(e.x, e.z); fx.burst('puff', e.x, y + 1, e.z, 24, { speed: 7, up: 5, size: 1.6, size2: 5, life: 2.4, color: [0x555560, 0x8a8078, 0xffb040] }); fx.burst('shard', e.x, y + 1, e.z, 20, { speed: 9, up: 10, size: 0.5, life: 1.6, color: [0x555560, 0x3a3a44], spin: 8 }); renderer.cam.shake = 1.2; audio.play('crash', e.x, e.z); audio.play('thunder'); });
  g.on('tech', () => { const h = g.hubs()[0]; if (h) fx.burst('star', h.x, h.y + h.r * 2 + 1, h.z, 14, { speed: 3, up: 5, size: 0.4, life: 1.3, spin: 5 }); });
  g.on('hero', (e) => fx.burst('star', e.u.x, e.u.y + 1, e.u.z, 18, { speed: 3, up: 5, size: 0.35, life: 1.2, spin: 6 }));
  g.on('age', () => { saveT = 0; });
  renderer.onSound = (name, x, z) => audio.play(name, x, z);
}

function begin(resume) {
  const data = resume ? readSave() : null;
  if (!data) clearSave();
  game = new Game(world);
  if (data) applySave(game, data); else { world.fog.fill(0); world.fogDirty = true; game.start(); }
  wire(game);
  ui.attach(game, input);
  input.game = game;
  const c = renderer.cam;
  if (data && data.cam) Object.assign(c, { x: data.cam.x, z: data.cam.z, dist: data.cam.dist, yaw: data.cam.yaw });
  else { c.x = world.start.x; c.z = world.start.z; c.dist = 9; c.yaw = 0.6; }
  c.ty = 0; c.lift = 0;
  ui.screen = 'play';
  saveT = 45;
  window.__wo = { game, world, renderer, ui, input, audio };
}

ui.on.begin = () => {
  // a new world needs a new seed: start clean
  clearSave();
  if (game || world.seed !== freshSeed) { try { sessionStorage.setItem('wo-begin', '1'); } catch (e) { /* ignore */ } game = null; location.reload(); return; }
  begin(false);
};
ui.on.resume = () => begin(true);
ui.on.save = () => { if (game) saveGame(game, renderer.cam); };
ui.on.quit = () => { if (game && !game.over) saveGame(game, renderer.cam); game = null; location.reload(); };

let freshSeed = 0;

function frame(now) {
  requestAnimationFrame(frame);
  let dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  if (dt <= 0) dt = 0.001;
  if (game) {
    const paused = ui.screen === 'menu' || ui.screen === 'tech' || ui.screen === 'stars' || ui.screen === 'over' || ui.screen === 'won' || ui.screen === 'map';
    const steps = paused ? 0 : (game.cine ? 1 : game.speed);
    for (let i = 0; i < steps; i++) game.tick(dt);
    input.update(dt);
    audio.listener.x = renderer.cam.x; audio.listener.z = renderer.cam.z; audio.listener.dist = renderer.cam.dist;
    audio.update(dt, { age: game.age, night: renderer.sky ? renderer.sky.night : 0, tension: game.raid.active ? 1 : 0, rain: game.weather.rain, zoom: renderer.cam.dist });
    if (!paused && !game.over && !game.cine) { saveT -= dt; if (saveT <= 0) { saveT = 60; saveGame(game, renderer.cam); } }
  } else if (renderer.world && ui.screen === "title") {
    titleYaw += dt * 0.05;
    const c = renderer.cam;
    c.x = world.start.x; c.z = world.start.z; c.dist = 34; c.yaw = titleYaw;
  }
  if (renderer.world) renderer.frame(game, dt);
  ui.draw(dt);
}

async function boot() {
  requestAnimationFrame(frame);
  await loadFonts();
  await loadAssets((p) => { ui.progress = p * 0.7; });
  const save = readSave();
  let auto = false;
  try { auto = sessionStorage.getItem('wo-begin') === '1'; sessionStorage.removeItem('wo-begin'); } catch (e) { /* ignore */ }
  const q = new URLSearchParams(location.search);
  freshSeed = q.has('seed') ? (+q.get('seed') | 0) : (Math.random() * 2 ** 31) | 0;
  const seed = save && !auto ? save.seed : freshSeed;
  world = new World(seed);
  await new Promise((r) => setTimeout(r, 30));
  world.generate();
  ui.progress = 0.9;
  await new Promise((r) => setTimeout(r, 30));
  renderer.init(world);
  renderer.cam.x = world.start.x; renderer.cam.z = world.start.z;
  ui.progress = 1;
  window.__wo = { world, renderer, ui, input, audio };
  if (auto || q.has('play')) begin(false);
  else { world.reveal(world.start.x, world.start.z, 150); ui.screen = 'title'; }
}
boot();

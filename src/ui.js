// The whole interface, drawn by hand on a 2D canvas over the world.
// Nothing is shown until it matters: pick someone and their actions appear.
import { SPECIES, RES, RES_ORDER, BUILDINGS, BUILDINGS_LIST, HUB_BY_AGE, VESSELS, STAR_PORTS, DISC, MOBS, MAX_AGE } from './data.js';
import { TECH_LIST, TECHS, PATHS, PATH_COLORS, TREE } from './techs.js';
import { icon } from './assets.js';
import { clamp, clamp01, lerp, ease, fmt, dist, mulberry32 } from './util.js';
import { BN, BC } from './world.js';
import { peekSave } from './save.js';

const INK = '#27364a', CREAM = '#fffaf0', GOLD = '#ffc93c', RED = '#ef5a4a', GREEN = '#58c24a', BLUE = '#3fa9f5', DIM = '#8792a2';
const FONT = 'Fredoka, "Trebuchet MS", "Segoe UI", sans-serif';
const GATHERABLE = ['food', 'wood', 'stone', 'fiber', 'clay', 'metal', 'coal', 'oil', 'crystal', 'aether'];
const WORK_ICON = { research: 'icon_study', cook: 'icon_cook', art: 'icon_art', craft: 'icon_craft', farm: 'icon_farm', extract: 'icon_gather', port: 'icon_build', train: 'icon_hero' };
const WORK_NAME = { research: 'Study', cook: 'Cook', art: 'Art', craft: 'Craft', farm: 'Farm', extract: 'Extract', port: 'Shipwrights' };
const MOD_TEXT = { gather: 'Gathering', gather_food: 'Food gathering', gather_wood: 'Wood gathering', gather_stone: 'Stone gathering', carry: 'Carrying', speed: 'Speed', atk: 'Attack', hp: 'Health', vision: 'Sight', life: 'Lifespan', research: 'Study', build: 'Building', cook: 'Cooking', art: 'Art', craft: 'Crafting', birth: 'Births', store: 'Storage', towerDmg: 'Tower damage', bldHp: 'Building strength', shipSpeed: 'Sailing', starSpeed: 'Star travel', heroPow: 'Heroes', regen: 'Healing', farm: 'Farming', extract: 'Extraction', meat: 'Meat' };
const MOD_ABS = { def: 'Defence', pop: 'Room at camp', warn: 'Raid warning', hubs: 'Camps' };
const FLAG_TEXT = { swim: 'Can swim', nightvision: 'Sees in the dark', alpha: 'A leader may rise', fell: 'Can fell trees', chop: 'Can chop great trees', smash: 'Can break stones', quarry: 'Can quarry boulders', mine: 'Can mine ore', coal: 'Can dig coal', oil: 'Can draw oil', crystal: 'Can cut crystal', aether: 'Can gather aether', fish: 'Can fish', throw: 'Can throw', tools: 'Uses tools', clothes: 'Wears hides', intimidate: 'Lesser beasts keep away', map: 'Sees farther from above', play: 'Plays', burial: 'Honours the dead', fruit2: 'Picks more fruit' };
const MAP_COL = [[38, 108, 168], [240, 224, 170], [140, 200, 96], [78, 160, 84], [48, 140, 86], [226, 196, 128], [104, 134, 96], [236, 242, 248], [150, 146, 150], [216, 140, 70], [120, 74, 70], [150, 110, 190], [150, 220, 230], [110, 116, 150], [70, 130, 100]];

export class UI {
  constructor(cv, renderer, audio) {
    this.cv = cv; this.ctx = cv.getContext('2d'); this.r = renderer; this.audio = audio;
    this.game = null; this.input = null;
    this.screen = 'loading'; this.progress = 0;
    this.hot = []; this.mx = -1; this.my = -1; this.t = 0;
    this.mode = null; this.tip = null; this.card = null; this.confirm = null;
    this.treeX = 0; this.treeDrag = null; this.treeHover = null;
    this.raid = null; this.mapCv = null; this.mapT = 0; this.mapBox = null;
    this.on = {};       // callbacks: begin, resume, save, quit
    this.stars = null;
    this.resize();
  }
  attach(game, input) {
    this.game = game; this.input = input; this.mode = null; this.raid = null; this.card = null;
    game.on('select', () => { this.mode = null; this.confirm = null; });
    game.on('raidWarn', (e) => { this.raid = { x: e.x, z: e.z, knows: e.knows, t: 0 }; });
    game.on('raid', (e) => { this.raid = { x: e.x, z: e.z, knows: true, live: true, t: 0 }; });
    game.on('raidEnd', () => { this.raid = null; });
    game.on('age', (e) => { this.card = { text: SPECIES[e.age].plural, t: 0 }; });
    game.on('port', () => { this.portT = 2.5; });
    game.on('over', () => { this.screen = 'over'; });
    game.on('won', () => { this.screen = 'won'; });
  }
  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.W = window.innerWidth; this.H = window.innerHeight; this.dpr = dpr;
    this.cv.width = Math.round(this.W * dpr); this.cv.height = Math.round(this.H * dpr);
    this.cv.style.width = this.W + 'px'; this.cv.style.height = this.H + 'px';
  }
  modal() { return this.screen === 'play' ? null : this.screen; }
  setCursor(c) { if (this.cur !== c) { this.cur = c; this.cv.style.cursor = c; } }
  inspect() {}
  openMenu() { if (this.screen === 'play') { this.screen = 'menu'; this.confirm = null; } }

  // ----------------------------------------------------------- pointer ---
  region(x, y, w, h, fn, o) { const reg = { x, y, w, h, fn, ...o }; this.hot.push(reg); return this.mx >= x && this.mx <= x + w && this.my >= y && this.my <= y + h; }
  find(x, y) { for (let i = this.hot.length - 1; i >= 0; i--) { const r = this.hot[i]; if (x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h) return r; } return null; }
  over(x, y) { return !!this.find(x, y) || !!this.modal(); }
  pointer(x, y) {
    this.mx = x; this.my = y;
    if (this.treeDrag) { this.treeX = this.treeDrag.x0 - (x - this.treeDrag.mx); this.treeDrag.moved = this.treeDrag.moved || Math.abs(x - this.treeDrag.mx) > 5; }
  }
  press(x, y, button) {
    this.audio.unlock();
    const r = this.find(x, y);
    if (r) {
      if (button === 0 && r.fn) { r.fn(x, y); if (!r.quiet) this.audio.play('ui'); }
      return true;
    }
    if (this.screen === 'tech' && button === 0) { this.treeDrag = { mx: x, x0: this.treeX }; return true; }
    if (this.modal()) return true;
    return false;
  }
  release() {
    if (this.treeDrag) { this.treeDrag = null; return true; }
    return !!this.modal();
  }
  wheel(x, y, dy) {
    if (this.screen === 'tech') { this.treeX += dy * 0.9; return true; }
    return !!this.modal() || !!this.find(x, y);
  }
  key(e) {
    const g = this.game, s = this.screen;
    if (s === 'title') { if (e.code === 'Enter') { this.audio.unlock(); (peekSave() ? this.on.resume : this.on.begin)(); return true; } return true; }
    if (s === 'loading') return true;
    if (s === 'over' || s === 'won') { if (e.code === 'Enter') this.on.begin(); return true; }
    if (s === 'menu') { if (e.code === 'Escape') this.screen = 'play'; return true; }
    if (s === 'tech' || s === 'map' || s === 'stars') {
      if (e.code === 'Escape' || (s === 'tech' && e.code === 'KeyT') || (s === 'map' && e.code === 'KeyM')) this.screen = 'play';
      if (s === 'tech') { if (e.code === 'ArrowRight' || e.code === 'KeyD') this.treeX += 120; if (e.code === 'ArrowLeft' || e.code === 'KeyA') this.treeX -= 120; }
      return true;
    }
    if (!g || g.cine) return false;
    if (e.code === 'KeyM') { this.openMap(); return true; }
    if (e.code === 'KeyT' && g.hubs().length) { this.openTree(); return true; }
    if (e.code === 'Escape' && this.mode) { this.mode = null; return true; }
    if (e.code === 'KeyB' && g.selUnits().length) { this.mode = 'build'; return true; }
    if (e.code === 'KeyG' && g.selUnits().length && !e.ctrlKey) { this.mode = 'gather'; return true; }
    if (/^Digit[1-9]$/.test(e.code) && !e.ctrlKey && !e.altKey && !e.metaKey && this.items) {
      const it = this.items[+e.code.slice(5) - 1];
      if (it && it.fn && !it.disabled) { it.fn(); this.audio.play('ui'); }
      return true;
    }
    if (e.code === 'KeyP') { g.speed = g.speed ? 0 : 1; return true; }
    return false;
  }
  openTree() {
    this.screen = 'tech';
    const view = this.W - 80 - 150;
    this.treeX = clamp((this.game.age - 1) * TREE.colW - (view - TREE.colW) / 2, 0, Math.max(0, this.game.age * TREE.colW - view));
  }
  openMap() { this.screen = 'map'; this.mapT = 0; }

  // ------------------------------------------------------------ helpers ---
  rr(x, y, w, h, r) { const c = this.ctx; r = Math.min(r, w / 2, h / 2); c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
  panel(x, y, w, h, r = 18, fill = 'rgba(255,250,240,0.95)', shadow = 0.22) {
    const c = this.ctx;
    c.save(); c.shadowColor = `rgba(20,30,50,${shadow})`; c.shadowBlur = 16; c.shadowOffsetY = 5;
    this.rr(x, y, w, h, r); c.fillStyle = fill; c.fill(); c.restore();
  }
  font(size, weight = 600) { this.ctx.font = `${weight} ${size}px ${FONT}`; }
  text(str, x, y, size = 15, color = INK, align = 'left', weight = 600) {
    const c = this.ctx; this.font(size, weight); c.textAlign = align; c.textBaseline = 'middle'; c.fillStyle = color; c.fillText(str, x, y);
  }
  // text that stays readable over the world
  wtext(str, x, y, size = 14, color = '#fff', align = 'center', weight = 600) {
    const c = this.ctx; this.font(size, weight); c.textAlign = align; c.textBaseline = 'middle';
    c.lineJoin = 'round'; c.lineWidth = Math.max(3, size * 0.26); c.strokeStyle = 'rgba(28,40,58,0.85)'; c.strokeText(str, x, y);
    c.fillStyle = color; c.fillText(str, x, y);
  }
  tw(str, size = 15, weight = 600) { this.font(size, weight); return this.ctx.measureText(str).width; }
  img(name, x, y, s) { const cv = icon(name, 96); this.ctx.drawImage(cv, x - s / 2, y - s / 2, s, s); }
  bar(x, y, w, h, f, color, back = 'rgba(28,40,58,0.55)') {
    const c = this.ctx; this.rr(x, y, w, h, h / 2); c.fillStyle = back; c.fill();
    if (f > 0.01) { this.rr(x + 1, y + 1, Math.max(h - 2, (w - 2) * clamp01(f)), h - 2, h / 2); c.fillStyle = color; c.fill(); }
  }
  // round pebble button with a rendered icon
  pebble(cx, cy, rad, o) {
    const c = this.ctx;
    const hov = this.region(cx - rad, cy - rad, rad * 2, rad * 2 + (o.label ? 18 : 0), o.disabled ? () => this.audio.play('deny') : o.fn, { tip: o.tip, quiet: o.disabled });
    const k = o.key || (o.icon || '') + (o.label || '');
    this.anim = this.anim || {};
    const a = this.anim[k] = lerp(this.anim[k] || 0, hov ? 1 : 0, 0.3);
    const s = rad * (1 + a * 0.09);
    c.save();
    c.shadowColor = 'rgba(20,30,50,0.3)'; c.shadowBlur = 10; c.shadowOffsetY = 4;
    c.beginPath(); c.arc(cx, cy, s, 0, 7); c.fillStyle = o.fill || CREAM; c.fill();
    c.restore();
    if (o.glow) { c.beginPath(); c.arc(cx, cy, s + 3 + Math.sin(this.t * 5) * 1.5, 0, 7); c.strokeStyle = o.glow; c.lineWidth = 4; c.stroke(); }
    else if (o.ring) { c.beginPath(); c.arc(cx, cy, s - 1.5, 0, 7); c.strokeStyle = o.ring; c.lineWidth = 3; c.stroke(); }
    c.globalAlpha = o.disabled ? 0.38 : 1;
    if (o.icon) this.img(o.icon, cx, cy, s * (o.iconK || 1.5));
    if (o.glyph) o.glyph(cx, cy, s);
    c.globalAlpha = 1;
    if (o.badge !== undefined) { c.beginPath(); c.arc(cx + s * 0.7, cy - s * 0.7, 10, 0, 7); c.fillStyle = o.badgeColor || INK; c.fill(); this.text(String(o.badge), cx + s * 0.7, cy - s * 0.7 + 0.5, 12, '#fff', 'center', 700); }
    if (o.label) this.wtext(o.label, cx, cy + rad + 13, 13.5, o.disabled ? '#d6dbe2' : '#fff');
    if (o.hotkey) this.wtext(o.hotkey, cx - s * 0.78, cy - s * 0.78, 11, '#fff');
    if (hov && o.tip) this.tip = { ...o.tip, x: cx, y: cy - rad - 12 };
    return hov;
  }
  pill(x, y, label, o = {}) {
    const size = o.size || 17, padX = o.padX || 20, h = o.h || 42;
    const w = o.w || this.tw(label, size, 600) + padX * 2;
    const X = o.center ? x - w / 2 : x;
    const hov = this.region(X, y, w, h, o.fn, { quiet: o.quiet });
    this.panel(X, y - (hov ? 1 : 0), w, h, h / 2, o.fill || (hov ? '#ffffff' : CREAM));
    if (o.outline) { this.rr(X + 1.5, y + 1.5, w - 3, h - 3, h / 2); this.ctx.strokeStyle = o.outline; this.ctx.lineWidth = 3; this.ctx.stroke(); }
    this.text(label, X + w / 2, y + h / 2 + 1 - (hov ? 1 : 0), size, o.color || INK, 'center', 600);
    return w;
  }
  costRow(cost, x, y, net, align = 'left', size = 14) {
    const g = this.game, keys = Object.keys(cost).filter((k) => cost[k] > 0);
    let w = 0;
    for (const k of keys) w += 22 + this.tw(fmt(cost[k]), size) + 10;
    let cx = align === 'center' ? x - w / 2 : x;
    for (const k of keys) {
      const have = k === 'knowledge' ? g.know : k === 'culture' ? g.culture : net ? net.stock[k] || 0 : 0;
      this.img(RES[k].icon, cx + 10, y, 22);
      this.text(fmt(cost[k]), cx + 23, y + 1, size, have >= cost[k] ? INK : RED);
      cx += 22 + this.tw(fmt(cost[k]), size) + 10;
    }
    return w;
  }

  // -------------------------------------------------------------- frame ---
  draw(dt) {
    const c = this.ctx;
    c.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    c.clearRect(0, 0, this.W, this.H);
    this.hot.length = 0; this.tip = null; this.items = null;
    this.t += dt;
    const s = this.screen, g = this.game;
    if (s === 'loading') { this.drawLoading(); return; }
    if (s === 'title') { this.drawTitle(); return; }
    if (!g) return;
    if (!g.cine && s !== 'over' && s !== 'won') {
      this.drawWorld(dt);
      if (s === 'play' || s === 'menu') { this.drawHud(dt); if (s === 'play') this.drawBar(); }
    }
    if (g.cine) this.drawCine();
    if (this.card) this.drawCard(dt);
    if (s === 'tech') this.drawTree();
    else if (s === 'map') this.drawMap(dt);
    else if (s === 'stars') this.drawStars();
    else if (s === 'menu') this.drawMenu();
    else if (s === 'over' || s === 'won') this.drawEnd();
    if (this.tip) this.drawTip();
  }

  drawLoading() {
    const c = this.ctx, W = this.W, H = this.H;
    const gr = c.createLinearGradient(0, 0, 0, H); gr.addColorStop(0, '#7fd0ff'); gr.addColorStop(1, '#d8f4ff');
    c.fillStyle = gr; c.fillRect(0, 0, W, H);
    this.logo(W / 2, H * 0.42, Math.min(1, W / 900));
    this.bar(W / 2 - 130, H * 0.42 + 120, 260, 14, this.progress, GOLD, 'rgba(255,255,255,0.6)');
  }
  logo(cx, cy, k) {
    const c = this.ctx;
    const line = (str, y, size, col) => {
      this.font(size, 700);
      const widths = [...str].map((ch) => c.measureText(ch).width + size * 0.04);
      let x = cx - widths.reduce((a, b) => a + b, 0) / 2;
      [...str].forEach((ch, i) => {
        const bob = Math.sin(this.t * 2 + i * 0.6) * size * 0.035;
        c.save(); c.translate(x + widths[i] / 2, y + bob); c.rotate(Math.sin(this.t * 1.4 + i) * 0.03);
        c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
        c.lineWidth = size * 0.3; c.strokeStyle = INK; c.strokeText(ch, 0, size * 0.07);
        c.lineWidth = size * 0.17; c.strokeStyle = '#fff'; c.strokeText(ch, 0, 0);
        c.fillStyle = col; c.fillText(ch, 0, 0);
        c.restore();
        x += widths[i];
      });
    };
    line('WILD', cy - 50 * k, 92 * k, '#ff9d2e');
    line('ORIGINS', cy + 44 * k, 104 * k, '#4cc35a');
  }
  drawTitle() {
    const W = this.W, H = this.H, c = this.ctx;
    const gr = c.createLinearGradient(0, 0, 0, H); gr.addColorStop(0, 'rgba(120,200,255,0.35)'); gr.addColorStop(0.6, 'rgba(255,255,255,0)');
    c.fillStyle = gr; c.fillRect(0, 0, W, H);
    this.logo(W / 2, H * 0.3, Math.min(1, W / 900));
    const save = peekSave();
    let y = H * 0.3 + 150;
    if (save) { this.pill(W / 2, y, 'Continue', { center: true, size: 22, h: 54, padX: 44, fn: () => this.on.resume(), outline: GREEN }); y += 68; }
    this.pill(W / 2, y, save ? 'New World' : 'Begin', { center: true, size: save ? 18 : 22, h: save ? 44 : 54, padX: 40, outline: save ? null : GREEN, fn: () => { if (save && this.confirm !== 'new') { this.confirm = 'new'; return; } this.on.begin(); } });
    if (this.confirm === 'new') this.wtext('This replaces the saved world. Press again to begin anew.', W / 2, y + 62, 14);
    this.wtext('Left click: choose   Right click: send   WASD: move   Wheel: zoom   Q E: turn   M: map', W / 2, H - 28, 13.5, 'rgba(255,255,255,0.92)');
  }

  // ----------------------------------------------------- over the world ---
  drawWorld(dt) {
    const g = this.game, r = this.r, c = this.ctx, w = g.world, p = {};
    const cam = r.cam, R = cam.dist * 3 + 60;
    const onScreen = (q) => !q.behind && q.x > -60 && q.x < this.W + 60 && q.y > -60 && q.y < this.H + 60;
    // building progress and damage
    for (const b of g.buildings) {
      if (dist(b.x, b.z, cam.x, cam.z) > R + 40) continue;
      const hurt = b.done && b.hp < b.maxHp * 0.995;
      if (b.done && !hurt) continue;
      r.project(b.x, b.y + BUILDINGS[b.type].r * 1.4 + 1.2, b.z, p);
      if (!onScreen(p)) continue;
      if (!b.done) this.bar(p.x - 26, p.y - 4, 52, 9, b.progress, GOLD);
      else this.bar(p.x - 24, p.y - 3, 48, 7, b.hp / b.maxHp, b.hp < b.maxHp * 0.4 ? RED : GREEN);
    }
    // health
    const hb = (e, h, col) => {
      r.project(e.x, e.y + (e.oy || 0) + h, e.z, p);
      if (onScreen(p)) this.bar(p.x - 17, p.y - 9, 34, 6, e.hp / e.maxHp, col);
    };
    for (const u of g.units) {
      if (u.deadT || u.aboard || u.hidden || dist(u.x, u.z, cam.x, cam.z) > R) continue;
      const h = SPECIES[u.sp].h * (u.hero ? 1.2 : 1) + 0.12;
      if (u.hp < u.maxHp * 0.98 && (u.selected || g.hover === u || g.time - u.lastHit < 6)) hb(u, h, u.hp < u.maxHp * 0.35 ? RED : GREEN);
      if (u.hero && u.name && cam.dist < 60) { r.project(u.x, u.y + (u.oy || 0) + h + 0.2, u.z, p); if (onScreen(p)) this.wtext(u.name, p.x, p.y - 18, 12.5, GOLD); }
    }
    for (const m of g.mobs) {
      if (m.deadT || dist(m.x, m.z, cam.x, cam.z) > R || !w.seen(m.x, m.z)) continue;
      if (m.hp < m.maxHp * 0.98 || g.hover === m) hb(m, m.r * (m.scale || 1) * 1.7 + 0.3, '#ff7b5c');
    }
    // gains
    for (const f of g.floaters) {
      r.project(f.x, w.groundY(f.x, f.z) + 1 + f.t * 1.3, f.z, p);
      if (!onScreen(p)) continue;
      c.globalAlpha = clamp01((1.4 - f.t) / 0.4);
      const s = '+' + Math.max(1, Math.round(f.amt));
      this.img(RES[f.res].icon, p.x - 12, p.y, 20);
      this.wtext(s, p.x + 2, p.y + 1, 14, '#fff', 'left');
      c.globalAlpha = 1;
    }
    // speech
    for (const b of g.bubbles) {
      const e = b.e;
      if (e.aboard || e.hidden) continue;
      const h = e.kind === 'unit' ? SPECIES[e.sp].h * (e.hero ? 1.2 : 1) : 1.2;
      r.project(e.x, e.y + (e.oy || 0) + h + 0.1, e.z, p);
      if (p.behind) continue;
      const k = ease.outBack(clamp01(b.t / 0.22)) * clamp01((b.dur - b.t) / 0.25);
      if (k <= 0.01) continue;
      const tw = this.tw(b.text, 15, 500), bw = tw + 24, bh = 32;
      const x = clamp(p.x, bw / 2 + 8, this.W - bw / 2 - 8), y = clamp(p.y - 22, bh + 8, this.H - 20);
      c.save(); c.translate(x, y); c.scale(k, k);
      c.shadowColor = 'rgba(20,30,50,0.25)'; c.shadowBlur = 8; c.shadowOffsetY = 3;
      this.rr(-bw / 2, -bh, bw, bh, 15); c.fillStyle = '#fff'; c.fill();
      c.shadowColor = 'transparent';
      c.beginPath(); c.moveTo(-7, -1); c.lineTo(clamp(p.x - x, -bw / 2 + 12, bw / 2 - 12) * 0.4, 11); c.lineTo(7, -1); c.closePath(); c.fill();
      this.text(b.text, 0, -bh / 2 + 1, 15, INK, 'center', 500);
      c.restore();
    }
    // raid marker
    const rd = this.raid;
    if (rd && (rd.knows || rd.live)) {
      rd.t += dt;
      let x = rd.x, z = rd.z;
      if (g.raid.active && g.raid.active.length) { let n = 0; x = 0; z = 0; for (const id of g.raid.active) { const m = g.byId.get(id); if (m) { x += m.x; z += m.z; n++; } } if (n) { x /= n; z /= n; } else { x = rd.x; z = rd.z; } }
      r.project(x, w.groundY(x, z) + 1, z, p);
      const pulse = 0.5 + 0.5 * Math.sin(this.t * 7);
      if (onScreen(p) && p.x > 30 && p.x < this.W - 30 && p.y > 30 && p.y < this.H - 30) {
        if (!rd.live) { c.beginPath(); c.arc(p.x, p.y, 16 + pulse * 6, 0, 7); c.strokeStyle = `rgba(239,90,74,${0.9 - pulse * 0.4})`; c.lineWidth = 4; c.stroke(); }
      } else {
        const cx = this.W / 2, cy = this.H / 2;
        let dx = p.x - cx, dy = p.y - cy;
        if (p.behind) { dx = -dx; dy = -dy; }
        const a = Math.atan2(dy, dx), m = 46;
        const k = Math.min((cx - m) / Math.abs(Math.cos(a) || 1e-6), (cy - m) / Math.abs(Math.sin(a) || 1e-6));
        const ax = cx + Math.cos(a) * k, ay = cy + Math.sin(a) * k;
        c.save(); c.translate(ax, ay); c.rotate(a);
        c.beginPath(); c.moveTo(18 + pulse * 5, 0); c.lineTo(-10, -14); c.lineTo(-4, 0); c.lineTo(-10, 14); c.closePath();
        c.fillStyle = RED; c.strokeStyle = '#fff'; c.lineWidth = 3; c.lineJoin = 'round'; c.stroke(); c.fill();
        c.restore();
      }
    }
    // drag box
    const box = this.input && this.input.box;
    if (box) {
      const x = Math.min(box.x0, box.x1), y = Math.min(box.y0, box.y1), bw = Math.abs(box.x1 - box.x0), bh = Math.abs(box.y1 - box.y0);
      this.rr(x, y, bw, bh, 6); c.fillStyle = 'rgba(125,255,138,0.12)'; c.fill(); c.strokeStyle = 'rgba(255,255,255,0.9)'; c.lineWidth = 2; c.stroke();
    }
    if (this.screen !== 'play') return;
    // what the pointer is on
    const pl = g.placing;
    if (pl) {
      const def = BUILDINGS[pl.type];
      const why = pl.why === 'near' ? 'Too close to another camp' : pl.why === 'hubs' ? 'No more camps yet' : pl.why === 'far' ? 'Too far from camp' : null;
      if (why) this.wtext(why, this.mx, this.my + 34, 14, '#ffd0c8');
      else if (def.onSite && !pl.valid) this.wtext('Needs a humming stone', this.mx, this.my + 34, 14, '#ffd0c8');
      else if (def.coast && !pl.valid && pl.why !== 'cost') this.wtext('Needs a shore', this.mx, this.my + 34, 14, '#ffd0c8');
    } else if (!this.find(this.mx, this.my)) {
      let name = null, col = '#fff';
      const h = g.hover;
      if (h) {
        if (h.kind === 'mob') { name = MOBS[h.type].n; const u = g.selUnits()[0] || g.anyUnit(); if (u && h.maxHp * h.atk > u.maxHp * Math.max(1, u.atk) * 2.5) col = '#ffb0a0'; }
        else if (h.kind === 'bld') name = BUILDINGS[h.type].n;
        else if (h.kind === 'ship') name = (VESSELS[h.type] || {}).n;
        else if (h.kind === 'unit') name = h.name || null;
        else if (h.dir !== undefined) name = h.secured ? null : 'Humming Stone';
      } else if (g.hoverNode >= 0) name = w.nodeDef(g.hoverNode).n;
      if (name) this.wtext(name, this.mx + 16, this.my + 22, 14, col, 'left');
    }
  }

  // ---------------------------------------------------------------- hud ---
  drawHud(dt) {
    const g = this.game, c = this.ctx, cam = this.r.cam;
    const net = g.netAt(cam.x, cam.z) || g.mainNet();
    let x = 14, y = 14;
    const chip = (ic, str, color = INK) => {
      const w = 34 + this.tw(str, 15) + 12;
      if (x + w > this.W - 150) { x = 14; y += 40; }
      this.panel(x, y, w, 32, 16, 'rgba(255,250,240,0.92)', 0.16);
      this.img(ic, x + 18, y + 16, 26);
      this.text(str, x + 34, y + 17, 15, color);
      this.region(x, y, w, 32, null);
      x += w + 8;
    };
    if (net && g.hubs().length) {
      const pop = g.popOf(net);
      chip('icon_pop', pop + ' / ' + net.popCap, pop >= net.popCap ? '#d9822b' : INK);
      for (const k of RES_ORDER) {
        if (!g.resSeen.has(k)) continue;
        if (RES[k].global) chip(RES[k].icon, fmt(k === 'knowledge' ? g.know : g.culture));
        else chip(RES[k].icon, fmt(net.stock[k] || 0), (net.stock[k] || 0) >= net.cap - 0.5 ? '#d9822b' : INK);
      }
    }
    // research in progress
    if (g.research) {
      const t = TECHS[g.research.id], w = this.tw(t.n, 14) + 54;
      const px = this.W / 2 - w / 2;
      this.panel(px, 12, w, 32, 16, 'rgba(255,250,240,0.92)', 0.16);
      c.beginPath(); c.arc(px + 17, 28, 9, 0, 7); c.strokeStyle = 'rgba(39,54,74,0.18)'; c.lineWidth = 4; c.stroke();
      c.beginPath(); c.arc(px + 17, 28, 9, -Math.PI / 2, -Math.PI / 2 + clamp01(g.research.t / g.research.time) * Math.PI * 2); c.strokeStyle = PATH_COLORS[t.path]; c.stroke();
      this.text(t.n, px + 34, 29, 14);
    }
    // sun dial, map, menu
    const dx = this.W - 34, dy = 34, tod = g.tod();
    this.panel(dx - 20, dy - 20, 40, 40, 20, 'rgba(255,250,240,0.92)', 0.16);
    const night = tod > 0.64 && tod < 0.95;
    const a = Math.PI + (night ? (tod - 0.64) / 0.31 : ((tod + 0.05) % 1) / 0.69) * Math.PI;
    c.save(); c.beginPath(); c.arc(dx, dy, 18, 0, 7); c.clip();
    c.fillStyle = night ? '#2b3a66' : '#9fdcff'; c.fillRect(dx - 20, dy - 20, 40, 26);
    c.fillStyle = night ? '#3c5a4a' : '#7ecb62'; c.fillRect(dx - 20, dy + 6, 40, 14);
    c.beginPath(); c.arc(dx + Math.cos(a) * 12, dy + 6 + Math.sin(a) * 15, 5.5, 0, 7); c.fillStyle = night ? '#f4f1dc' : GOLD; c.fill();
    c.restore();
    this.region(dx - 20, dy - 20, 40, 40, null);
    const glyphMenu = (cx, cy) => { c.strokeStyle = INK; c.lineWidth = 3; c.lineCap = 'round'; for (let i = -1; i <= 1; i++) { c.beginPath(); c.moveTo(cx - 8, cy + i * 6); c.lineTo(cx + 8, cy + i * 6); c.stroke(); } };
    const glyphMap = (cx, cy) => { c.strokeStyle = INK; c.lineWidth = 2.5; c.lineJoin = 'round'; c.beginPath(); c.moveTo(cx - 10, cy - 6); c.lineTo(cx - 3, cy - 9); c.lineTo(cx + 3, cy - 6); c.lineTo(cx + 10, cy - 9); c.lineTo(cx + 10, cy + 6); c.lineTo(cx + 3, cy + 9); c.lineTo(cx - 3, cy + 6); c.lineTo(cx - 10, cy + 9); c.closePath(); c.stroke(); c.beginPath(); c.moveTo(cx - 3, cy - 9); c.lineTo(cx - 3, cy + 6); c.moveTo(cx + 3, cy - 6); c.lineTo(cx + 3, cy + 9); c.stroke(); };
    this.pebble(dx - 48, dy, 18, { key: 'menu', glyph: glyphMenu, fn: () => this.openMenu() });
    if (g.buildings.length) this.pebble(dx - 92, dy, 18, { key: 'map', glyph: glyphMap, fn: () => this.openMap() });
    // journeys among the stars
    let ey = 66;
    for (const e of g.expeditions) {
      const p = STAR_PORTS.find((s) => s.id === e.port);
      const w = 150;
      this.panel(this.W - w - 14, ey, w, 38, 14, 'rgba(255,250,240,0.92)', 0.16);
      this.text(p.n, this.W - w, ey + 12, 13);
      const f = e.phase === 'fight' ? 1 - e.threat / e.max : e.phase === 'out' ? e.t / e.dur : e.t / (e.dur * 0.6);
      this.bar(this.W - w, ey + 23, w - 28, 8, f, e.phase === 'fight' ? (e.hitT > 0 && e.side === 0 ? RED : GOLD) : BLUE, 'rgba(39,54,74,0.2)');
      this.region(this.W - w - 14, ey, w, 38, () => { this.screen = 'stars'; });
      ey += 44;
    }
    if (g.speed === 0 && this.screen === 'play') this.wtext('Paused', this.W / 2, 70, 20);
    void dt;
  }

  // --------------------------------------------------------- action bar ---
  drawBar() {
    const g = this.game, sel = g.selection;
    if (!sel.length || g.placing) {
      if (g.placing) {
        const def = BUILDINGS[g.placing.type], net = g.netAt(g.placing.x || 0, g.placing.z || 0) || g.mainNet();
        const w = Math.max(this.tw(def.n, 16) + 40, 150);
        this.panel(this.W / 2 - w / 2, this.H - 86, w, 62, 20);
        this.text(def.n, this.W / 2, this.H - 68, 16, INK, 'center');
        if (Object.keys(def.cost).length && !(def.role === 'hub' && !g.buildings.some((b) => b.role === 'hub'))) this.costRow(def.cost, this.W / 2, this.H - 44, net, 'center');
        this.region(this.W / 2 - w / 2, this.H - 86, w, 62, null);
      }
      return;
    }
    const items = [];
    let title = '', sub = null;
    const first = sel[0];
    const back = { icon: null, label: 'Back', glyph: (cx, cy) => { const c = this.ctx; c.strokeStyle = INK; c.lineWidth = 4; c.lineCap = 'round'; c.lineJoin = 'round'; c.beginPath(); c.moveTo(cx + 3, cy - 9); c.lineTo(cx - 6, cy); c.lineTo(cx + 3, cy + 9); c.stroke(); }, fn: () => { this.mode = null; } };
    if (first.kind === 'unit') {
      const units = g.selUnits();
      if (!units.length) return;
      const sp = units[0].sp, same = units.every((u) => u.sp === sp);
      title = units.length === 1 ? (units[0].name || SPECIES[sp].name) : units.length + ' ' + (same ? SPECIES[sp].plural : 'together');
      const net = g.netAt(units[0].x, units[0].z) || g.mainNet();
      if (this.mode === 'gather') {
        items.push(back);
        for (const k of GATHERABLE) if (k === 'food' || k === 'wood' || g.resSeen.has(k) || (k === 'stone' && g.disc.has('pebbles'))) items.push({ icon: RES[k].icon, label: RES[k].n, fn: () => { g.cmdGather(units, k); this.mode = null; } });
      } else if (this.mode === 'build') {
        items.push(back);
        const roles = new Map();
        const hubs = g.buildings.filter((b) => b.role === 'hub').length;
        for (const def of BUILDINGS_LIST) {
          if (!g.unlocked.has(def.id) || def.age > g.age) continue;
          if (def.role === 'hub' && (def.id !== HUB_BY_AGE[g.age] || (hubs >= 1 + g.mods.hubs && hubs > 0))) continue;
          const key = def.role + (def.star ? '*' : '') + (def.onSite ? '@' : '') + (def.coast ? '~' : '');
          const cur = roles.get(key);
          if (!cur || def.age >= cur.age) roles.set(key, def);
        }
        for (const def of roles.values()) {
          const free = def.role === 'hub' && hubs === 0;
          const ok = free || g.has(net, def.cost);
          items.push({ icon: def.model, iconK: 1.7, label: def.n, key: def.id, ring: ok ? null : 'rgba(239,90,74,0.5)', tip: { name: def.n, cost: free ? null : def.cost, net, note: this.bldNote(def) }, fn: () => { g.placing = { type: def.id, rot: 0, x: 0, y: -99, z: 0, valid: false }; this.mode = null; } });
        }
      } else {
        items.push({ icon: 'icon_gather', label: 'Gather', hotkey: 'G', fn: () => { this.mode = 'gather'; } });
        items.push({ icon: 'icon_build', label: 'Build', hotkey: 'B', fn: () => { this.mode = 'build'; } });
        if (g.age >= 2 || g.disc.has('kill_bug')) items.push({ icon: 'icon_hunt', label: 'Hunt', fn: () => g.cmdHunt(units) });
        if (g.raid.count > 0 || g.disc.has('raid') || g.raid.warned || g.raid.active) items.push({ icon: 'icon_guard', label: 'Guard', fn: () => g.cmdGuard(units) });
        if (units.some((u) => u.job.type !== 'idle')) items.push({ icon: 'icon_rally', label: 'Rest', fn: () => { for (const u of units) if (!u.deadT) g.cmdMove([u], u.x, u.z); } });
      }
    } else if (first.kind === 'bld') {
      const b = first, def = BUILDINGS[b.type];
      title = def.n;
      const net = b.role === 'hub' ? b.net : (b.netRef || g.netAt(b.x, b.z));
      if (!b.done) sub = { f: b.progress };
      else {
        const slots = g.slotsOf(b);
        const work = def.work || (b.role === 'hub' ? 'research' : b.role === 'port' ? 'port' : null);
        if (slots > 0 && work) items.push({ workers: true, b, slots, work });
        if (b.role === 'hub' || b.role === 'research') {
          const idea = !g.research && TECH_LIST.some((t) => g.canResearch(t, net));
          items.push({ icon: 'icon_study', label: 'Learn', hotkey: 'T', glow: idea ? GOLD : null, fn: () => this.openTree() });
        }
        if (b.role === 'hub') {
          if (g.flags.has('alpha') || g.age >= 4) items.push({ icon: 'icon_hero', label: 'Leader', tip: { name: 'Raise a leader', cost: this.heroCost(), net }, fn: () => { if (!g.trainHero(b)) this.audio.play('deny'); } });
          if (b.type !== HUB_BY_AGE[g.age]) { const nd = BUILDINGS[HUB_BY_AGE[g.age]]; items.push({ icon: 'icon_upgrade', label: 'Raise', tip: { name: nd.n, cost: nd.cost, net }, fn: () => { if (!g.upgradeHub(b)) this.audio.play('deny'); } }); }
          if (g.canEvolve()) items.push({ icon: 'icon_evolve', label: 'Change', glow: GOLD, fn: () => { g.select([]); g.evolve(); } });
          if (g.canAscend()) items.push({ icon: 'icon_star', label: 'Ascend', glow: GOLD, fn: () => { g.select([]); g.ascend(); } });
        }
        if (b.role === 'training') items.push({ icon: 'icon_hero', label: 'Leader', tip: { name: 'Raise a leader', cost: this.heroCost(), net }, fn: () => { if (!g.trainHero(b)) this.audio.play('deny'); } });
        if (def.vessel) {
          const v = VESSELS[def.vessel], s = b.vessel && g.byId.get(b.vessel);
          if (!s) items.push({ icon: def.vessel, iconK: 1.7, label: v.n, tip: { name: v.n, cost: v.cost, net, note: 'Carries ' + v.cap }, fn: () => { if (!g.buildVessel(b)) this.audio.play('deny'); } });
          else if (!s.done) sub = { f: s.progress };
          else items.push({ icon: def.vessel, iconK: 1.7, label: v.n, fn: () => g.select([s]) });
        }
        if (!(b.role === 'hub' && g.buildings.filter((x) => x.role === 'hub').length <= 1)) {
          const sure = this.confirm === b.id;
          items.push({ icon: 'icon_demolish', label: sure ? 'Sure?' : 'Clear', fill: sure ? '#ffd9d2' : null, fn: () => { if (sure) { g.demolish(b); this.confirm = null; } else this.confirm = b.id; } });
        }
      }
    } else if (first.kind === 'ship') {
      const s = first, v = VESSELS[s.type] || { n: '' };
      title = v.n;
      if (!s.done) sub = { f: s.progress };
      else {
        items.push({ crew: true, s });
        if (!s.star && s.crew.length) items.push({ icon: 'icon_board', label: 'Land', fn: () => { if (!g.unload(s)) this.audio.play('deny'); } });
        if (s.star && !s.away && !s.launching) items.push({ icon: 'icon_launch', label: 'Launch', disabled: !s.crew.length, glow: s.crew.length ? GOLD : null, fn: () => { this.screen = 'stars'; this.starShip = s.id; } });
      }
    }
    this.items = items.filter((i) => i.fn);
    // layout
    const R = 30, gap = 78;
    let total = 0;
    for (const it of items) total += it.workers || it.crew ? 190 : gap;
    let x = this.W / 2 - total / 2;
    const y = this.H - 62;
    const tw = this.tw(title, 15) + 28;
    this.panel(this.W / 2 - tw / 2, y - 76, tw, 28, 14, 'rgba(39,54,74,0.82)', 0.1);
    this.text(title, this.W / 2, y - 61, 15, '#fff', 'center');
    if (sub) this.bar(this.W / 2 - 70, y - 40, 140, 10, sub.f, GOLD);
    let n = 0;
    for (const it of items) {
      if (it.workers) { this.workerWidget(x + 95, y, it); x += 190; continue; }
      if (it.crew) { this.crewWidget(x + 95, y, it.s); x += 190; continue; }
      n++;
      this.pebble(x + gap / 2, y, R, { ...it, hotkey: it.hotkey || (n <= 9 ? String(n) : null) });
      x += gap;
    }
  }
  heroCost() { const g = this.game, sc = [0, 1, 2.2, 5, 10, 20, 40, 80, 150, 280, 500][g.age]; const c = { food: Math.round(12 * sc) }; if (g.age >= 4) { c.culture = Math.round(3 * sc); c.gear = 2; } return c; }
  bldNote(def) {
    if (def.role === 'hub') return 'Camp: homes ' + def.pop + ', stores ' + def.store;
    if (def.pop) return 'Homes ' + def.pop;
    if (def.store) return 'Stores ' + def.store;
    if (def.work === 'extract') return 'Extracts ' + def.out.map((r) => RES[r].n.toLowerCase()).join(', ');
    if (def.work) return { research: 'A place to study', cook: 'Turns food into meals', art: 'Makes culture', craft: 'Makes gear', farm: 'Grows food', train: 'Raises leaders' }[def.work];
    if (def.def) return 'Defends';
    if (def.wall) return 'Blocks the way';
    if (def.onSite) return 'Claims a humming stone';
    if (def.star) return 'A port to the stars';
    if (def.coast) return 'Builds vessels';
    if (def.link) return 'Shares supplies between camps';
    return null;
  }
  workerWidget(cx, cy, it) {
    const g = this.game, c = this.ctx, b = it.b;
    const n = g.units.filter((u) => !u.deadT && u.job.type === 'work' && u.job.bid === b.id).length;
    this.panel(cx - 88, cy - 30, 176, 60, 30);
    this.region(cx - 88, cy - 30, 176, 60, null);
    this.img(WORK_ICON[it.work] || 'icon_pop', cx - 62, cy, 40);
    const pw = Math.min(14, 84 / it.slots);
    for (let i = 0; i < it.slots; i++) {
      c.beginPath(); c.arc(cx - 34 + i * pw + pw / 2, cy - 8, Math.min(5, pw / 2 - 1), 0, 7);
      c.fillStyle = i < n ? GREEN : 'rgba(39,54,74,0.16)'; c.fill();
    }
    this.text(WORK_NAME[it.work] || '', cx - 34, cy + 12, 12.5, DIM);
    const small = (x, sign) => {
      const hov = this.region(x - 13, cy - 13, 26, 26, () => { if (!g.assignWorker(b, sign)) this.audio.play('deny'); });
      c.beginPath(); c.arc(x, cy, 13, 0, 7); c.fillStyle = hov ? '#fff' : '#f0e8d8'; c.fill(); c.strokeStyle = INK; c.lineWidth = 2; c.stroke();
      c.lineWidth = 3; c.lineCap = 'round'; c.beginPath(); c.moveTo(x - 5, cy); c.lineTo(x + 5, cy); if (sign > 0) { c.moveTo(x, cy - 5); c.lineTo(x, cy + 5); } c.stroke();
    };
    small(cx + 66, 1); small(cx + 36, -1);
  }
  crewWidget(cx, cy, s) {
    const c = this.ctx;
    this.panel(cx - 88, cy - 30, 176, 60, 30);
    this.region(cx - 88, cy - 30, 176, 60, null);
    this.img('icon_pop', cx - 62, cy, 38);
    const pw = Math.min(14, 120 / s.cap);
    for (let i = 0; i < s.cap; i++) { c.beginPath(); c.arc(cx - 36 + i * pw + pw / 2, cy, Math.min(5, pw / 2 - 1), 0, 7); c.fillStyle = i < s.crew.length ? GREEN : 'rgba(39,54,74,0.16)'; c.fill(); }
  }
  drawTip() {
    const t = this.tip, g = this.game;
    const lines = [];
    let w = this.tw(t.name, 15) + 28;
    if (t.cost && Object.keys(t.cost).length) { let cw = 0; for (const k in t.cost) cw += 32 + this.tw(fmt(t.cost[k]), 14); w = Math.max(w, cw + 24); lines.push('cost'); }
    if (t.note) { w = Math.max(w, this.tw(t.note, 13, 500) + 28); lines.push('note'); }
    const h = 34 + lines.length * 24;
    const x = clamp(t.x - w / 2, 8, this.W - w - 8), y = t.y - h;
    this.panel(x, y, w, h, 14);
    this.text(t.name, x + w / 2, y + 18, 15, INK, 'center');
    let ly = y + 42;
    for (const l of lines) {
      if (l === 'cost') this.costRow(t.cost, x + w / 2, ly, t.net || (g && g.mainNet()), 'center');
      else this.text(t.note, x + w / 2, ly, 13, DIM, 'center', 500);
      ly += 24;
    }
  }

  // ---------------------------------------------------------- tech tree ---
  fxLines(t) {
    const out = [], fx = t.fx;
    if (fx.unlock) out.push('New: ' + fx.unlock.map((id) => BUILDINGS[id] ? BUILDINGS[id].n : id).join(', '));
    if (fx.flag) for (const f of fx.flag) if (FLAG_TEXT[f]) out.push(FLAG_TEXT[f]);
    if (fx.mod) for (const k in fx.mod) {
      if (MOD_TEXT[k]) out.push(MOD_TEXT[k] + ' +' + Math.round(fx.mod[k] * 100) + '%');
      else if (MOD_ABS[k]) out.push(MOD_ABS[k] + ' +' + fx.mod[k]);
    }
    if (fx.reveal) out.push('Shows the land around camp');
    if (t.cap) out.push(t.age < MAX_AGE ? 'Readies the next form' : 'The last step');
    return out;
  }
  drawTree() {
    const g = this.game, c = this.ctx, W = this.W, H = this.H;
    c.fillStyle = 'rgba(24,32,48,0.6)'; c.fillRect(0, 0, W, H);
    const px = 30, py = 30, pw = W - 60, ph = H - 60;
    this.region(0, 0, W, H, () => { this.screen = 'play'; }, { quiet: true });
    this.panel(px, py, pw, ph, 26, 'rgba(255,250,240,0.97)');
    const left = px + 140, top = py + 86;
    const rowH = Math.min(TREE.rowH, (ph - 86 - 130) / 5), sy = rowH / TREE.rowH;
    const view = pw - 150;
    this.treeX = clamp(this.treeX, 0, Math.max(0, g.age * TREE.colW - view + 20));
    const ox = left - this.treeX;
    this.region(px, py, pw, ph, null, { quiet: true });
    // path names
    PATHS.forEach((p, i) => {
      const y = top + i * rowH + 44 * sy;
      c.fillStyle = PATH_COLORS[i]; c.beginPath(); c.arc(px + 30, y, 7, 0, 7); c.fill();
      this.text(p, px + 46, y + 1, 16);
    });
    c.save();
    this.rr(left - 8, py + 10, view + 8, ph - 20, 14); c.clip();
    // ages across the top, with their five waystones
    for (let a = 1; a <= g.age; a++) {
      const x = ox + (a - 1) * TREE.colW;
      if (a > 1) { c.strokeStyle = 'rgba(39,54,74,0.1)'; c.lineWidth = 2; c.setLineDash([4, 8]); c.beginPath(); c.moveTo(x - 6, top - 30); c.lineTo(x - 6, top + rowH * 5); c.stroke(); c.setLineDash([]); }
      this.text(SPECIES[a].plural, x + 20, py + 44, 20, a === g.age ? INK : DIM);
      const n = g.portsSecured(a), tx = x + 30 + this.tw(SPECIES[a].plural, 20);
      for (let i = 0; i < 5; i++) { c.save(); c.translate(tx + i * 16, py + 44); c.rotate(Math.PI / 4); c.fillStyle = i < n ? GOLD : 'rgba(39,54,74,0.14)'; c.fillRect(-5, -5, 10, 10); c.restore(); }
    }
    const nw = TREE.nodeW, nh = Math.min(TREE.nodeH, rowH * 0.42);
    const pos = (t) => [ox + t.tx, top + t.ty * sy, t.cap ? nw + 10 : nw, t.cap ? nh + 8 : nh];
    const net = g.mainNet();
    // links
    for (const t of TECH_LIST) {
      if (t.age > g.age) continue;
      const [x, y, , h] = pos(t);
      for (const rid of t.req) {
        const q = TECHS[rid]; if (!q || q.age > g.age) continue;
        const [qx, qy, qw, qh] = pos(q);
        c.beginPath(); c.moveTo(qx + qw, qy + qh / 2);
        const mx = (qx + qw + x) / 2;
        c.bezierCurveTo(mx, qy + qh / 2, mx, y + h / 2, x, y + h / 2);
        c.strokeStyle = g.techs.has(rid) ? PATH_COLORS[q.path] : 'rgba(39,54,74,0.18)'; c.lineWidth = 3; c.stroke();
      }
    }
    let hover = null;
    for (const t of TECH_LIST) {
      if (t.age > g.age) continue;
      const [x, y, w, h] = pos(t);
      if (x > px + pw || x + w < left - 20) continue;
      const st = g.techState(t), col = PATH_COLORS[t.path];
      const can = st === 'ready' && g.canResearch(t, net);
      const hov = !this.treeDrag && this.mx >= x && this.mx <= x + w && this.my >= y && this.my <= y + h && this.mx > left - 8;
      if (hov) hover = t;
      this.hot.push({ x, y, w, h, quiet: true, fn: () => { if (st === 'ready') { if (g.startResearch(t.id, net)) this.audio.play('research'); else this.audio.play('deny'); } else this.audio.play('deny'); } });
      c.save();
      if (can) { c.shadowColor = col; c.shadowBlur = 10 + Math.sin(this.t * 4) * 5; }
      this.rr(x, y - (hov ? 1 : 0), w, h, h / 2);
      c.fillStyle = st === 'done' ? col : st === 'ready' || st === 'active' ? '#fff' : st === 'mystery' ? 'rgba(39,54,74,0.05)' : 'rgba(39,54,74,0.09)';
      c.fill(); c.restore();
      if (st === 'active') { c.save(); this.rr(x, y, w, h, h / 2); c.clip(); c.fillStyle = col; c.globalAlpha = 0.4; c.fillRect(x, y, w * clamp01(g.research.t / g.research.time), h); c.restore(); }
      this.rr(x + 1.5, y + 1.5 - (hov ? 1 : 0), w - 3, h - 3, h / 2);
      c.lineWidth = t.cap ? 4 : 3;
      if (st === 'mystery') c.setLineDash([5, 6]);
      c.strokeStyle = st === 'done' ? 'rgba(255,255,255,0.5)' : st === 'ready' || st === 'active' ? (t.cap ? GOLD : col) : 'rgba(39,54,74,0.2)';
      c.stroke(); c.setLineDash([]);
      const label = st === 'mystery' ? '?' : t.n;
      let size = 14; while (size > 10 && this.tw(label, size) > w - 18) size--;
      this.text(label, x + w / 2, y + h / 2 + 1, st === 'mystery' ? 18 : size, st === 'done' ? '#fff' : st === 'ready' || st === 'active' ? INK : DIM, 'center');
    }
    c.restore();
    // what the pointer is on
    const kw = this.tw(fmt(g.know), 16) + 50;
    this.panel(px + pw - kw - 62, py + 26, kw, 36, 18, '#fff', 0.12);
    this.img('res_knowledge', px + pw - kw - 42, py + 44, 28); this.text(fmt(g.know), px + pw - kw - 24, py + 45, 16);
    const cx = px + pw - 34, cy = py + 44;
    const hovX = this.region(cx - 16, cy - 16, 32, 32, () => { this.screen = 'play'; });
    c.strokeStyle = hovX ? RED : INK; c.lineWidth = 4; c.lineCap = 'round'; c.beginPath(); c.moveTo(cx - 8, cy - 8); c.lineTo(cx + 8, cy + 8); c.moveTo(cx + 8, cy - 8); c.lineTo(cx - 8, cy + 8); c.stroke();
    if (hover) {
      const st = g.techState(hover);
      const by = py + ph - 112;
      c.fillStyle = 'rgba(39,54,74,0.06)'; this.rr(px + 20, by, pw - 40, 92, 18); c.fill();
      if (st === 'mystery') {
        const need = hover.needs.find((n) => !g.disc.has(n));
        this.text('?', px + 44, by + 30, 22);
        this.text((DISC[need] && DISC[need].hint) || 'Something out there has yet to be found.', px + 44, by + 62, 15, DIM, 'left', 500);
      } else {
        this.text(hover.n, px + 44, by + 28, 20);
        let x = px + 44 + this.tw(hover.n, 20) + 26;
        if (st !== 'done') {
          const cost = { knowledge: hover.k, ...hover.cost };
          x += this.costRow(cost, x, by + 28, net, 'left', 15) + 14;
          this.text(hover.time + 's', x, by + 29, 14, DIM);
        }
        this.text(this.fxLines(hover).join('   ·   '), px + 44, by + 62, 15, st === 'locked' ? DIM : INK, 'left', 500);
      }
    }
  }

  // ---------------------------------------------------------------- map ---
  buildMap() {
    const w = this.game.world;
    if (!this.mapCv) { this.mapCv = document.createElement('canvas'); this.mapCv.width = this.mapCv.height = BN; }
    const ctx = this.mapCv.getContext('2d'), im = ctx.createImageData(BN, BN), d = im.data;
    let x0 = BN, x1 = 0, y0 = BN, y1 = 0;
    for (let j = 0; j < BN; j++) for (let i = 0; i < BN; i++) {
      const k = j * BN + i, o = k * 4;
      if (w.fog[k] > 90) {
        const nav = w.nav[k];
        let col = MAP_COL[w.biome[k]] || MAP_COL[2];
        if (nav >= 2) col = nav === 3 ? [34, 96, 158] : [58, 138, 190];
        else if (nav === 1) col = [110, 190, 210];
        const sh = nav < 2 ? 0.9 + ((i * 7 + j * 13) % 5) * 0.025 : 1;
        d[o] = col[0] * sh; d[o + 1] = col[1] * sh; d[o + 2] = col[2] * sh; d[o + 3] = 255;
        if (i < x0) x0 = i; if (i > x1) x1 = i; if (j < y0) y0 = j; if (j > y1) y1 = j;
      } else { d[o] = 30; d[o + 1] = 40; d[o + 2] = 58; d[o + 3] = 255; }
    }
    ctx.putImageData(im, 0, 0);
    // frame the explored part
    if (x1 < x0) { x0 = 240; x1 = 272; y0 = 240; y1 = 272; }
    let cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, span = Math.max(x1 - x0, y1 - y0, 70) * 1.25;
    span = Math.min(span, BN);
    cx = clamp(cx, span / 2, BN - span / 2); cy = clamp(cy, span / 2, BN - span / 2);
    this.mapBox = { x: cx - span / 2, y: cy - span / 2, s: span };
  }
  drawMap(dt) {
    const g = this.game, c = this.ctx, W = this.W, H = this.H;
    this.mapT -= dt;
    if (this.mapT <= 0) { this.mapT = 2; this.buildMap(); }
    c.fillStyle = 'rgba(24,32,48,0.6)'; c.fillRect(0, 0, W, H);
    this.region(0, 0, W, H, () => { this.screen = 'play'; }, { quiet: true });
    const S = Math.min(W, H) - 90, x = (W - S) / 2, y = (H - S) / 2, mb = this.mapBox;
    this.panel(x - 14, y - 14, S + 28, S + 28, 26, CREAM);
    c.save(); this.rr(x, y, S, S, 16); c.clip();
    c.imageSmoothingEnabled = true;
    c.drawImage(this.mapCv, mb.x, mb.y, mb.s, mb.s, x, y, S, S);
    const to = (wx, wz) => [x + (wx / BC - mb.x) / mb.s * S, y + (wz / BC - mb.y) / mb.s * S];
    const dot = (wx, wz, rad, fill, stroke) => { const [px, py] = to(wx, wz); c.beginPath(); c.arc(px, py, rad, 0, 7); c.fillStyle = fill; c.fill(); if (stroke) { c.strokeStyle = stroke; c.lineWidth = 2; c.stroke(); } };
    for (const s of g.world.sites) {
      if (s.age > 7) continue;
      const seen = g.world.seen(s.x, s.z);
      if (!s.secured && !(seen || s.age === g.age)) continue;
      const [px, py] = to(s.x, s.z);
      c.save(); c.translate(px, py); c.rotate(Math.PI / 4); c.fillStyle = s.secured ? GOLD : s.age === g.age ? '#fff' : 'rgba(255,255,255,0.45)'; c.strokeStyle = INK; c.lineWidth = 2; c.fillRect(-5, -5, 10, 10); c.strokeRect(-5, -5, 10, 10); c.restore();
    }
    for (const b of g.buildings) if (b.role === 'hub') dot(b.x, b.z, 7, CREAM, INK);
    for (const s of g.ships) if (!s.away && !s.caravan && !s.star) dot(s.x, s.z, 4, BLUE, '#fff');
    for (const u of g.units) if (!u.deadT && !u.aboard) dot(u.x, u.z, u.hero ? 4 : 2.6, u.hero ? GOLD : '#7dff8a', u.hero ? INK : null);
    for (const m of g.mobs) if (m.raid && !m.deadT) dot(m.x, m.z, 3, RED);
    // the view
    const cam = this.r.cam, [vx, vy] = to(cam.x, cam.z), vr = Math.max(6, cam.dist * 0.7 / BC / mb.s * S);
    c.strokeStyle = '#fff'; c.lineWidth = 2; c.beginPath(); c.arc(vx, vy, vr, 0, 7); c.stroke();
    c.restore();
    this.region(x, y, S, S, (mx, my) => {
      const wx = (mb.x + (mx - x) / S * mb.s) * BC, wz = (mb.y + (my - y) / S * mb.s) * BC;
      this.input.jump(wx, wz); this.r.cam.x = wx; this.r.cam.z = wz; this.screen = 'play';
    });
  }

  // -------------------------------------------------------------- stars ---
  drawStars() {
    const g = this.game, c = this.ctx, W = this.W, H = this.H;
    c.fillStyle = 'rgba(8,10,24,0.72)'; c.fillRect(0, 0, W, H);
    this.region(0, 0, W, H, () => { this.screen = 'play'; }, { quiet: true });
    const px = 50, py = 50, pw = W - 100, ph = H - 100;
    c.save(); this.rr(px, py, pw, ph, 26); c.clip();
    const gr = c.createLinearGradient(px, py + ph, px + pw, py); gr.addColorStop(0, '#16224a'); gr.addColorStop(0.6, '#241a4e'); gr.addColorStop(1, '#3a1c58');
    c.fillStyle = gr; c.fillRect(px, py, pw, ph);
    if (!this.stars) { const rng = mulberry32(77); this.stars = []; for (let i = 0; i < 220; i++) this.stars.push([rng(), rng(), rng()]); }
    for (const s of this.stars) { c.globalAlpha = 0.3 + s[2] * 0.6 * (0.7 + 0.3 * Math.sin(this.t * 2 + s[0] * 40)); c.fillStyle = '#fff'; c.fillRect(px + s[0] * pw, py + s[1] * ph, 1 + s[2] * 1.6, 1 + s[2] * 1.6); }
    c.globalAlpha = 1;
    this.region(px, py, pw, ph, null, { quiet: true });
    const at = (p) => [px + 60 + p.x * (pw - 120), py + 50 + p.y * (ph - 110)];
    const home = { x: 0.04, y: 0.92 };
    const [hx, hy] = at(home);
    const ship = this.starShip && g.byId.get(this.starShip);
    const ready = ship && ship.done && !ship.away && !ship.launching && ship.crew.length;
    let prev = [hx, hy];
    const vis = STAR_PORTS.filter((p) => p.age <= g.age);
    for (const p of vis) {
      const [x, y] = at(p);
      c.strokeStyle = g.starSecured.has(p.id) ? 'rgba(255,201,60,0.7)' : 'rgba(255,255,255,0.16)'; c.lineWidth = 2; c.setLineDash(g.starSecured.has(p.id) ? [] : [3, 7]);
      c.beginPath(); c.moveTo(prev[0], prev[1]); c.lineTo(x, y); c.stroke(); c.setLineDash([]);
      prev = [x, y];
    }
    c.beginPath(); c.arc(hx, hy, 20, 0, 7); c.fillStyle = '#4fb6ff'; c.fill(); c.beginPath(); c.arc(hx - 4, hy - 3, 9, 0, 7); c.fillStyle = '#6bd36a'; c.fill();
    for (const p of vis) {
      const [x, y] = at(p), got = g.starSecured.has(p.id);
      const ex = g.expeditions.find((e) => e.port === p.id);
      const can = ready && !got && !ex;
      const hov = this.region(x - 22, y - 22, 44, 44, () => { if (can && g.launch(ship, p.id)) { this.screen = 'play'; g.select([]); } else this.audio.play('deny'); }, { quiet: true });
      const rad = 10 + (p.threat > 20000 ? 4 : p.threat > 8000 ? 2 : 0) + (hov ? 2 : 0);
      if (can) { c.beginPath(); c.arc(x, y, rad + 6 + Math.sin(this.t * 4) * 2, 0, 7); c.strokeStyle = 'rgba(255,255,255,0.6)'; c.lineWidth = 2; c.stroke(); }
      c.beginPath(); c.arc(x, y, rad, 0, 7); c.fillStyle = got ? GOLD : '#e8ecff'; c.shadowColor = got ? GOLD : '#9ab4ff'; c.shadowBlur = 16; c.fill(); c.shadowBlur = 0;
      this.text(p.n, x, y + rad + 16, 14, got ? GOLD : '#fff', 'center');
      if (ex) {
        const f = ex.phase === 'out' ? ex.t / ex.dur : ex.phase === 'back' ? 1 - ex.t / (ex.dur * 0.6) : 1;
        const sx = lerp(hx, x, clamp01(f)), sy = lerp(hy, y, clamp01(f)) - 14 + (ex.phase === 'fight' && ex.hitT > 0 ? Math.sin(this.t * 60) * 3 : 0);
        c.fillStyle = '#fff'; c.beginPath(); c.moveTo(sx, sy - 9); c.lineTo(sx + 6, sy + 6); c.lineTo(sx - 6, sy + 6); c.closePath(); c.fill();
        if (ex.phase === 'fight') this.bar(x - 30, y - rad - 16, 60, 7, ex.threat / ex.max, RED, 'rgba(255,255,255,0.25)');
      }
    }
    c.restore();
    if (ship && !ready) this.wtext('The vessel needs a crew.', W / 2, py + ph - 26, 15);
  }

  // --------------------------------------------------------- cinematics ---
  drawCine() {
    const g = this.game, c = this.ctx, ci = g.cine, W = this.W, H = this.H;
    const k = ease.outCubic(clamp01(ci.t / 1.2)) * (ci.type === 'evolve' ? clamp01((ci.dur - ci.t) / 0.8) : 1);
    c.fillStyle = '#10131c'; c.fillRect(0, 0, W, H * 0.11 * k); c.fillRect(0, H - H * 0.11 * k, W, H * 0.11 * k);
    if (ci.type === 'evolve') {
      const f = Math.max(0, 1 - Math.abs(ci.t - 7) / 0.6);
      if (f > 0) { c.fillStyle = `rgba(255,255,255,${f * 0.85})`; c.fillRect(0, 0, W, H); }
      if (ci.t > 7.2) {
        const a = ease.outBack(clamp01((ci.t - 7.2) / 0.5)) * clamp01((ci.dur - ci.t) / 0.4);
        c.save(); c.translate(W / 2, H * 0.24); c.scale(a, a);
        this.wtext(SPECIES[ci.to].name.toUpperCase(), 0, 0, 64, '#fff', 'center', 700);
        c.restore();
      }
    } else {
      const f = clamp01((ci.t - 8) / 6);
      c.fillStyle = `rgba(255,255,255,${f})`; c.fillRect(0, 0, W, H);
    }
  }
  drawCard(dt) {
    const cd = this.card; cd.t += dt;
    if (cd.t > 4) { this.card = null; return; }
    const a = clamp01(cd.t / 0.5) * clamp01((4 - cd.t) / 0.8);
    this.ctx.globalAlpha = a;
    this.wtext('The age of ' + cd.text, this.W / 2, this.H * 0.2, 34, '#fff', 'center', 700);
    this.ctx.globalAlpha = 1;
  }

  // ----------------------------------------------------------- menu/end ---
  drawMenu() {
    const g = this.game, c = this.ctx, W = this.W, H = this.H;
    c.fillStyle = 'rgba(24,32,48,0.55)'; c.fillRect(0, 0, W, H);
    this.region(0, 0, W, H, () => { this.screen = 'play'; }, { quiet: true });
    const pw = 340, ph = 400, px = W / 2 - pw / 2, py = H / 2 - ph / 2;
    this.panel(px, py, pw, ph, 28);
    this.region(px, py, pw, ph, null, { quiet: true });
    let y = py + 28;
    const row = (label, fn, o = {}) => { this.pill(W / 2, y, label, { center: true, w: 250, h: 44, fn, ...o }); y += 54; };
    row('Resume', () => { this.screen = 'play'; }, { outline: GREEN });
    row('Sound: ' + (this.audio.on ? 'on' : 'off'), () => this.audio.setOn(!this.audio.on));
    row('Music: ' + (this.audio.musicOn ? 'on' : 'off'), () => { this.audio.musicOn = !this.audio.musicOn; });
    row('Pace: ' + ['paused', 'steady', 'brisk', 'swift'][g.speed] , () => { g.speed = g.speed >= 3 ? 1 : g.speed + 1; });
    row(this.savedT > this.t - 2 ? 'Saved' : 'Save', () => { this.on.save(); this.savedT = this.t; });
    row(this.confirm === 'quit' ? 'Leave this world?' : 'Leave', () => { if (this.confirm === 'quit') { this.confirm = null; this.on.quit(); } else this.confirm = 'quit'; }, { fill: this.confirm === 'quit' ? '#ffd9d2' : null });
    this.text('Shift: faster camera    Ctrl + right click: guard    R: turn building', W / 2, py + ph - 26, 11.5, DIM, 'center', 500);
  }
  drawEnd() {
    const g = this.game, c = this.ctx, W = this.W, H = this.H, won = this.screen === 'won';
    c.fillStyle = won ? 'rgba(255,255,255,0.86)' : 'rgba(16,19,28,0.78)'; c.fillRect(0, 0, W, H);
    this.region(0, 0, W, H, null, { quiet: true });
    const col = won ? INK : '#fff';
    this.text(won ? 'Among the stars' : 'The line has ended', W / 2, H * 0.32, 52, col, 'center', 700);
    const mins = Math.floor(g.time / 60);
    const days = Math.floor(g.clock / 420) + 1;
    this.text(`${SPECIES[g.age].plural}   ·   day ${days}   ·   ${g.stats.born + 5} lives   ·   ${mins} minutes`, W / 2, H * 0.32 + 62, 18, won ? DIM : 'rgba(255,255,255,0.75)', 'center', 500);
    let y = H * 0.32 + 120;
    if (won) { this.pill(W / 2, y, 'Stay a while', { center: true, size: 20, h: 50, padX: 36, fn: () => { this.screen = 'play'; } }); y += 64; }
    this.pill(W / 2, y, 'Begin again', { center: true, size: 20, h: 50, padX: 36, outline: GREEN, fn: () => this.on.begin() });
  }
}

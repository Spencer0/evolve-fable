// Mouse and keyboard: camera, selection, smart commands, placement.
import { SPECIES, BUILDINGS, MOBS } from './data.js';
import { clamp, dist, lerp } from './util.js';
import { getModel } from './assets.js';

export class Input {
  constructor(canvas, renderer, ui) {
    this.cv = canvas; this.r = renderer; this.ui = ui; this.game = null;
    this.keys = new Set();
    this.mx = 0; this.my = 0; this.inside = false;
    this.down = null;       // { x, y, button, t }
    this.box = null;        // selection rectangle
    this.panDrag = null;
    this.zoomTo = null;
    this.lastClick = { t: 0, id: 0 };
    this.groups = {};
    const on = (el, ev, fn, opt) => el.addEventListener(ev, fn, opt);
    on(canvas, 'mousemove', (e) => this.move(e));
    on(canvas, 'mousedown', (e) => this.press(e));
    on(window, 'mouseup', (e) => this.release(e));
    on(canvas, 'wheel', (e) => this.wheel(e), { passive: false });
    on(canvas, 'contextmenu', (e) => e.preventDefault());
    on(canvas, 'mouseleave', () => { this.inside = false; });
    on(window, 'keydown', (e) => this.keydown(e));
    on(window, 'keyup', (e) => this.keys.delete(e.code));
    on(window, 'blur', () => { this.keys.clear(); this.down = null; this.box = null; this.panDrag = null; });
  }

  get blocked() { return !this.game || this.ui.modal() || this.game.cine || this.game.over; }

  move(e) {
    this.mx = e.clientX; this.my = e.clientY; this.inside = true;
    this.ui.pointer(this.mx, this.my);
    if (this.panDrag) {
      const c = this.r.cam, k = c.dist * 0.0021 * (this.keys.has('ShiftLeft') ? 2 : 1);
      const dx = e.clientX - this.panDrag.x, dy = e.clientY - this.panDrag.y;
      this.panDrag.x = e.clientX; this.panDrag.y = e.clientY;
      if (this.panDrag.rotate) c.yaw -= dx * 0.006;
      else {
        const s = Math.sin(c.yaw), co = Math.cos(c.yaw);
        c.x -= (dx * co + dy * s / Math.sin(this.r.pitch())) * k;
        c.z -= (-dx * s + dy * co / Math.sin(this.r.pitch())) * k;
      }
      return;
    }
    if (this.down && this.down.button === 0 && !this.blocked && !this.game.placing) {
      if (Math.hypot(e.clientX - this.down.x, e.clientY - this.down.y) > 7) this.box = { x0: this.down.x, y0: this.down.y, x1: e.clientX, y1: e.clientY };
    }
  }

  press(e) {
    this.cv.focus();
    this.mx = e.clientX; this.my = e.clientY;
    if (this.ui.press(this.mx, this.my, e.button)) { this.down = null; return; }
    if (this.blocked) return;
    if (e.button === 1 || (e.button === 0 && this.keys.has('Space'))) { this.panDrag = { x: e.clientX, y: e.clientY }; e.preventDefault(); return; }
    if (e.button === 2 && e.altKey) { this.panDrag = { x: e.clientX, y: e.clientY, rotate: true }; return; }
    this.down = { x: e.clientX, y: e.clientY, button: e.button, t: performance.now() };
  }

  release(e) {
    if (this.ui.release(e.clientX, e.clientY, e.button)) { this.down = null; this.box = null; return; }
    if (this.panDrag) { this.panDrag = null; return; }
    const d = this.down;
    this.down = null;
    if (!d || this.blocked) { this.box = null; return; }
    const g = this.game;
    if (this.box) {
      const b = this.box; this.box = null;
      const x0 = Math.min(b.x0, b.x1), x1 = Math.max(b.x0, b.x1), y0 = Math.min(b.y0, b.y1), y1 = Math.max(b.y0, b.y1);
      const p = {};
      const picked = g.units.filter((u) => {
        if (u.deadT || u.aboard || u.hidden) return false;
        this.r.project(u.x, u.y + SPECIES[u.sp].h * 0.5, u.z, p);
        return !p.behind && p.x >= x0 && p.x <= x1 && p.y >= y0 && p.y <= y1;
      });
      if (picked.length || !e.shiftKey) g.select(e.shiftKey ? [...new Set([...g.selection.filter((s) => s.kind === 'unit'), ...picked])] : picked);
      if (picked.length) g.emit('sound', { name: 'select' });
      return;
    }
    if (d.button === 0) this.click(e);
    else if (d.button === 2) this.command(e);
  }

  // What is under the pointer?
  pickAt(sx, sy) {
    const g = this.game, r = this.r, p = {};
    const out = { unit: null, mob: null, ship: null, bld: null, site: null, node: -1, ground: r.pick(sx, sy) };
    let bd = 1e9;
    const test = (e, x, y, z, rad, key) => {
      r.project(x, y, z, p);
      if (p.behind) return;
      const px = Math.max(13, rad * r.pxScale(x, y, z));
      const dd = Math.hypot(p.x - sx, p.y - sy);
      if (dd < px && dd / px < bd) { bd = dd / px; out.unit = out.mob = out.ship = null; out[key] = e; }
    };
    for (const u of g.units) if (!u.deadT && !u.aboard && !u.hidden) test(u, u.x, u.y + (u.oy || 0) + SPECIES[u.sp].h * 0.5, u.z, SPECIES[u.sp].h * 0.6, 'unit');
    for (const m of g.mobs) if (!m.deadT && g.world.seen(m.x, m.z)) test(m, m.x, m.y + m.r * 0.6, m.z, m.r * (m.scale || 1) * 1.1, 'mob');
    for (const s of g.ships) if (!s.away && !s.caravan) test(s, s.x, (s.y || 0) + 0.8, s.z, (s.len || 3) * 0.5, 'ship');
    if (out.unit || out.mob || out.ship) return out;
    const gp = out.ground;
    if (!gp) return out;
    // buildings: by footprint, or by the body standing above it
    bd = 1e9;
    for (const b of g.buildings) {
      const m = getModel(b.type);
      r.project(b.x, b.y + m.height * 0.45, b.z, p);
      const px = Math.max(16, Math.max(b.r, m.height * 0.5) * r.pxScale(b.x, b.y, b.z) * 0.85);
      const dd = Math.hypot(p.x - sx, p.y - sy) / px;
      if (dd < 1 && dd < bd) { bd = dd; out.bld = b; }
      else if (dist(gp.x, gp.z, b.x, b.z) < b.r && bd > 0.99) { bd = 0.99; out.bld = b; }
    }
    if (out.bld) return out;
    const w = g.world, n = w.nodes;
    for (const s of w.sites) if (!s.building && w.seen(s.x, s.z) && dist(gp.x, gp.z, s.x, s.z) < 3.2) { out.site = s; return out; }
    bd = 1e9;
    w.forNodes(gp.x, gp.z, 9, (i) => {
      if (n.state[i] !== 0) return;
      const def = w.nodeDef(i);
      if (def.deco || (!def.res && !def.look)) return;
      const m = getModel(def.model), sc = n.scale[i];
      const y = w.groundY(n.x[i], n.z[i]);
      r.project(n.x[i], y + Math.min(m.height * sc * 0.45, 3), n.z[i], p);
      const px = Math.max(14, Math.max(def.r * sc, Math.min(m.height * sc * 0.45, 2.5)) * r.pxScale(n.x[i], y, n.z[i]));
      let dd = Math.hypot(p.x - sx, p.y - sy) / px;
      const gd = dist(gp.x, gp.z, n.x[i], n.z[i]) / (def.r * sc + 0.45);
      dd = Math.min(dd, gd);
      if (dd < 1 && dd < bd) { bd = dd; out.node = i; }
    });
    return out;
  }

  click(e) {
    const g = this.game;
    if (g.placing) { this.place(e.shiftKey); return; }
    const hit = this.pickAt(e.clientX, e.clientY);
    const now = performance.now();
    if (hit.unit) {
      const u = hit.unit;
      if (now - this.lastClick.t < 330 && this.lastClick.id === u.id) {
        // double click: everyone of this kind on screen
        const p = {};
        g.select(g.units.filter((o) => { if (o.deadT || o.aboard || o.hidden || o.sp !== u.sp) return false; this.r.project(o.x, o.y, o.z, p); return !p.behind && p.x > 0 && p.y > 0 && p.x < this.r.w && p.y < this.r.h; }));
      } else if (e.shiftKey) {
        const cur = g.selection.filter((s) => s.kind === 'unit');
        g.select(cur.includes(u) ? cur.filter((s) => s !== u) : [...cur, u]);
      } else g.select([u]);
      this.lastClick = { t: now, id: u.id };
      g.emit('sound', { name: 'select' });
      return;
    }
    this.lastClick = { t: now, id: 0 };
    if (hit.ship) { g.select([hit.ship]); g.emit('sound', { name: 'select' }); return; }
    if (hit.bld) { g.select([hit.bld]); g.emit('sound', { name: 'select' }); return; }
    g.select([]);
    this.ui.inspect(hit);
  }

  command(e) {
    const g = this.game;
    if (g.placing) { g.placing = null; return; }
    const sel = g.selection;
    if (!sel.length) return;
    const hit = this.pickAt(e.clientX, e.clientY);
    if (sel[0].kind === 'ship') {
      if (hit.ground) g.cmdShip(sel[0], hit.ground.x, hit.ground.z);
      return;
    }
    const units = g.selUnits();
    if (!units.length) return;
    let ok = true;
    if (hit.mob) g.cmdAttack(units, hit.mob);
    else if (hit.ship) ok = g.cmdBoard(units, hit.ship);
    else if (hit.bld) {
      const b = hit.bld;
      if (!b.done) g.cmdBuild(units, b);
      else if (g.slotsOf(b) > 0) g.cmdWork(units, b);
      else g.cmdMove(units, b.x, b.z + b.r + 1);
    } else if (hit.node >= 0) {
      const def = g.world.nodeDef(hit.node);
      const monkeys = units.some((u) => u.sp === 2);
      if (def.look && !def.tree) ok = g.cmdLook(units, hit.node);
      else if (def.tree && !def.soft && monkeys && (def.climbOnly || !g.flags.has(def.need) || def.fruit || e.ctrlKey)) ok = g.cmdClimb(units, hit.node);
      else if (def.climbOnly) ok = g.cmdLook(units, hit.node);
      else ok = g.cmdGatherNode(units, hit.node);
    } else if (hit.ground) {
      if (e.ctrlKey) g.cmdGuard(units, hit.ground.x, hit.ground.z);
      else g.cmdMove(units, hit.ground.x, hit.ground.z);
    }
    g.emit('sound', { name: ok ? 'command' : 'deny' });
  }

  place(keep) {
    const g = this.game, pl = g.placing;
    if (!pl || !pl.valid) { g.emit('sound', { name: 'deny' }); return; }
    const b = g.placeBuilding(pl.type, pl.x, pl.z, pl.rot, g.selUnits());
    if (!b) { g.emit('sound', { name: 'deny' }); return; }
    if (!(keep && BUILDINGS[pl.type].wall)) g.placing = null;
  }

  wheel(e) {
    e.preventDefault();
    if (this.ui.wheel(this.mx, this.my, e.deltaY)) return;
    if (this.blocked) return;
    const c = this.r.cam, g = this.game;
    const min = this.minZoom(), max = this.maxZoom();
    const k = Math.exp(clamp(e.deltaY, -240, 240) * 0.0016);
    const before = this.r.pick(this.mx, this.my);
    const nd = clamp((this.zoomTo || c.dist) * k, min, max);
    this.zoomTo = nd;
    this.zoomAnchor = before && nd < c.dist ? before : null;
    void g;
  }
  minZoom() { return Math.max(2.2, SPECIES[this.game.age].h * 4.5); }
  maxZoom() { return SPECIES[this.game.age].zoomMax * (this.game.flags.has('map') ? 1.3 : 1); }

  keydown(e) {
    if (e.repeat && !/^(Key[WASDQE]|Arrow)/.test(e.code)) return;
    if (this.ui.key(e)) { e.preventDefault(); return; }
    this.keys.add(e.code);
    const g = this.game;
    if (!g || this.blocked) return;
    if (/^(Arrow|Space|Tab)/.test(e.code)) e.preventDefault();
    if (e.code === 'Escape') {
      if (g.placing) g.placing = null;
      else if (g.selection.length) g.select([]);
      else this.ui.openMenu();
    } else if (e.code === 'KeyR' && g.placing) g.placing.rot = (g.placing.rot || 0) + Math.PI / 4;
    else if (e.code === 'KeyH' || e.code === 'Home') {
      const h = g.hubs()[0] || g.anyUnit();
      if (h) this.jump(h.x, h.z);
    } else if (e.code === 'Period' || e.code === 'Tab') {
      // next idle member
      const idle = g.units.filter((u) => !u.deadT && !u.aboard && !u.hidden && u.job.type === 'idle');
      if (idle.length) { this.idleI = ((this.idleI || 0) + 1) % idle.length; const u = idle[this.idleI]; g.select([u]); this.jump(u.x, u.z); }
    } else if (e.code === 'KeyF' && g.selection.length) { const s = g.selection[0]; this.jump(s.x, s.z); }
    else if (/^Digit[0-9]$/.test(e.code) && (e.ctrlKey || e.metaKey)) { this.groups[e.code] = g.selUnits().map((u) => u.id); e.preventDefault(); }
    else if (/^Digit[0-9]$/.test(e.code) && e.altKey && this.groups[e.code]) { g.select(this.groups[e.code].map((id) => g.byId.get(id)).filter((u) => u && !u.deadT && !u.aboard)); e.preventDefault(); }
  }

  jump(x, z) { this.glide = { x, z }; }

  update(dt) {
    const g = this.game, r = this.r, c = r.cam;
    if (!g) return;
    if (g.cine) { this.cineCam(dt); return; }
    if (this.saved) { c.dist = lerp(c.dist, this.saved.dist, 1 - Math.exp(-3 * dt)); c.lift = lerp(c.lift, 0, 1 - Math.exp(-3 * dt)); if (Math.abs(c.dist - this.saved.dist) < 0.1) this.saved = null; }
    if (this.blocked) return;
    // pan
    const K = this.keys;
    let fx = 0, fz = 0;
    if (K.has('KeyW') || K.has('ArrowUp')) fz -= 1;
    if (K.has('KeyS') || K.has('ArrowDown')) fz += 1;
    if (K.has('KeyA') || K.has('ArrowLeft')) fx -= 1;
    if (K.has('KeyD') || K.has('ArrowRight')) fx += 1;
    if (this.inside && !this.panDrag && !this.box && document.hasFocus() && !this.ui.over(this.mx, this.my)) {
      const m = 6;
      if (this.mx < m) fx -= 1; else if (this.mx > r.w - m) fx += 1;
      if (this.my < m) fz -= 1; else if (this.my > r.h - m) fz += 1;
    }
    if (fx || fz) {
      this.glide = null;
      const l = Math.hypot(fx, fz), sp = (c.dist * 1.15 + 3) * (K.has('ShiftLeft') || K.has('ShiftRight') ? 3.2 : 1) * dt;
      const s = Math.sin(c.yaw), co = Math.cos(c.yaw);
      c.x += (fx * co + fz * s) / l * sp; c.z += (-fx * s + fz * co) / l * sp;
    }
    if (K.has('KeyQ')) c.yaw += dt * 1.6;
    if (K.has('KeyE')) c.yaw -= dt * 1.6;
    if (this.glide) {
      const k = 1 - Math.exp(-7 * dt);
      c.x = lerp(c.x, this.glide.x, k); c.z = lerp(c.z, this.glide.z, k);
      if (dist(c.x, c.z, this.glide.x, this.glide.z) < 0.3) this.glide = null;
    }
    // zoom (eased, towards the pointer when zooming in)
    const max = this.maxZoom(), min = this.minZoom();
    if (this.zoomTo) {
      const nd = lerp(c.dist, this.zoomTo, 1 - Math.exp(-12 * dt));
      if (this.zoomAnchor) { const f = 1 - nd / c.dist; c.x += (this.zoomAnchor.x - c.x) * f; c.z += (this.zoomAnchor.z - c.z) * f; }
      c.dist = nd;
      if (Math.abs(c.dist - this.zoomTo) < 0.02) this.zoomTo = null;
    }
    if (c.dist > max) c.dist = lerp(c.dist, max, 1 - Math.exp(-4 * dt));
    if (c.dist < min) c.dist = lerp(c.dist, min, 1 - Math.exp(-4 * dt));

    // hover + placement
    g.hover = null; g.hoverNode = -1;
    if (this.inside && !this.ui.over(this.mx, this.my) && !this.panDrag) {
      if (g.placing) this.updatePlacing();
      else if (!this.box) {
        this.hoverT = (this.hoverT || 0) - dt;
        if (this.hoverT <= 0 || this.mx !== this.hx || this.my !== this.hy) {
          this.hoverT = 0.12; this.hx = this.mx; this.hy = this.my;
          this.hit = this.pickAt(this.mx, this.my);
        }
        const h = this.hit;
        if (h) { g.hover = h.unit || h.mob || h.ship || h.bld || h.site || null; g.hoverNode = h.node; if (h.mob && h.mob.gone) g.hover = null; }
      }
    }
    this.ui.setCursor(g.placing ? 'crosshair' : g.hover && g.hover.kind === 'mob' && g.selUnits().length ? 'crosshair' : (g.hover || g.hoverNode >= 0) ? 'pointer' : 'default');
  }

  updatePlacing() {
    const g = this.game, pl = g.placing;
    const p = this.r.pick(this.mx, this.my);
    if (!p) { pl.valid = false; return; }
    const res = g.canPlace(pl.type, p.x, p.z, pl.rot || 0);
    pl.valid = res.ok && g.has(g.netAt(p.x, p.z) || g.mainNet(), BUILDINGS[pl.type].cost) || (res.ok && !g.buildings.some((b) => b.role === 'hub') && BUILDINGS[pl.type].role === 'hub');
    pl.why = res.why || (res.ok && !pl.valid ? 'cost' : null);
    pl.x = res.ok ? res.x : p.x; pl.z = res.ok ? res.z : p.z;
    if (res.ok && res.rot !== undefined && (BUILDINGS[pl.type].coast || BUILDINGS[pl.type].onSite)) pl.rot = res.rot;
    pl.y = Math.max(BUILDINGS[pl.type].coast ? 0.05 : 0.1, g.world.heightAt(pl.x, pl.z));
  }

  cineCam(dt) {
    const g = this.game, c = this.r.cam, ci = g.cine;
    if (!this.saved) this.saved = { dist: c.dist };
    if (ci.type === 'evolve') {
      const u = ci.unit, h = Math.max(SPECIES[ci.from].h, SPECIES[ci.to].h);
      const k = 1 - Math.exp(-2.2 * dt);
      c.x = lerp(c.x, u.x, k); c.z = lerp(c.z, u.z, k);
      c.dist = lerp(c.dist, h * 7 + 2.5, k);
      c.lift = lerp(c.lift || 0, h * 0.5, k);
      c.yaw += dt * 0.35;
    } else if (ci.type === 'ascend') {
      const h = g.hubs()[0];
      const k = 1 - Math.exp(-1.2 * dt);
      if (h) { c.x = lerp(c.x, h.x, k); c.z = lerp(c.z, h.z, k); }
      c.dist = lerp(c.dist, 60 + ci.t * 14, k);
      c.yaw += dt * 0.2;
    }
  }
}

export { MOBS };

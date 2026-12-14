// Entity visuals: keeps scene objects in step with the simulation.
import * as THREE from 'three';
import { SPECIES, MOBS, BUILDINGS, NODES } from './data.js';
import { MAT, getModel, instance, tintedMaterial, flashMaterial, flatGeometry } from './assets.js';
import { makeRig, animate } from './anim.js';
import { clamp, clamp01, lerp, damp, angLerp, ease, smoothstep, TAU } from './util.js';

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), _c = new THREE.Color();
const _wp = new THREE.Vector3();

function setMaterial(obj, mat) {
  obj.traverse((o) => { if (o.isMesh && !o.userData.keepMat) o.material = mat; });
}

let flameGeo = null;
function makeFlame() {
  if (!flameGeo) {
    const a = new THREE.ConeGeometry(0.32, 1.0, 7); a.translate(0, 0.5, 0);
    const b = new THREE.ConeGeometry(0.17, 0.6, 6); b.translate(0, 0.32, 0);
    const na = a.attributes.position.count, nb = b.attributes.position.count;
    const pos = new Float32Array((na + nb) * 3), nor = new Float32Array((na + nb) * 3), col = new Float32Array((na + nb) * 3);
    pos.set(a.attributes.position.array); pos.set(b.attributes.position.array, na * 3);
    nor.set(a.attributes.normal.array); nor.set(b.attributes.normal.array, na * 3);
    for (let i = 0; i < na; i++) { col[i * 3] = 1; col[i * 3 + 1] = 0.42; col[i * 3 + 2] = 0.06; }
    for (let i = 0; i < nb; i++) { col[(na + i) * 3] = 1; col[(na + i) * 3 + 1] = 0.9; col[(na + i) * 3 + 2] = 0.3; }
    const idx = [];
    for (let i = 0; i < a.index.count; i++) idx.push(a.index.getX(i));
    for (let i = 0; i < b.index.count; i++) idx.push(b.index.getX(i) + na);
    flameGeo = new THREE.BufferGeometry();
    flameGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    flameGeo.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
    flameGeo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    flameGeo.setAttribute('glow', new THREE.BufferAttribute(new Float32Array(na + nb).fill(1), 1));
    flameGeo.setIndex(idx);
  }
  const m = new THREE.Mesh(flameGeo, MAT.entity);
  m.userData.keepMat = true;
  return m;
}

// -------------------------------------------------------------- creature --
class CreatureVis {
  constructor(vis, e, modelName, tint) {
    this.vis = vis;
    this.holder = new THREE.Group();
    this.modelName = modelName;
    this.tint = tint || 0;
    this.build(modelName);
    this.tool = null; this.toolName = null; this.carryObj = null; this.carryName = null;
    this.look = '';
    this.holder.rotation.y = e.face || 0;
    vis.scene.add(this.holder);
  }
  build(modelName) {
    if (this.model) this.holder.remove(this.model);
    this.model = instance(modelName);
    this.rig = makeRig(this.model);
    this.rig.scaleH = getModel(modelName).height;
    this.holder.add(this.model);
    for (const h of this.rig.hero) h.visible = false;
    this.baseMat = this.tint ? tintedMaterial(this.tint) : MAT.entity;
    if (this.tint) setMaterial(this.model, this.baseMat);
    this.toolName = null; this.tool = null; this.carryName = null; this.carryObj = null;
    this.look = '';
  }
  setTool(name) {
    if (name === this.toolName) return;
    const hand = this.rig.parts.handR;
    if (this.tool && this.tool.parent) this.tool.parent.remove(this.tool);
    this.tool = null; this.toolName = name;
    if (name && hand) {
      this.tool = instance(name);
      this.tool.rotation.x = Math.PI / 2;
      // tools are modelled at human scale; shrink for small hands
      const k = clamp(this.rig.scaleH / 1.6, 0.25, 1.1);
      this.tool.scale.setScalar(name === 'tool_stick' ? k * 1.6 : k);
      hand.add(this.tool);
    }
  }
  setCarry(name) {
    if (name === this.carryName) return;
    const at = this.rig.parts.carry || this.rig.parts.body;
    if (this.carryObj && this.carryObj.parent) this.carryObj.parent.remove(this.carryObj);
    this.carryObj = null; this.carryName = name;
    if (name && at) {
      this.carryObj = instance(name);
      const k = clamp(this.rig.scaleH / 1.3, 0.3, 1.2);
      this.carryObj.scale.setScalar(k);
      at.add(this.carryObj);
    }
  }
  update(e, dt, time, scale) {
    const h = this.holder;
    h.position.set(e.x + (e.ox || 0), e.y + (e.oy || 0), e.z + (e.oz || 0));
    h.rotation.y = angLerp(h.rotation.y, e.face || 0, 1 - Math.exp(-14 * dt));
    let s = scale;
    if (e.deadT > 1.1) s *= Math.max(0.001, 1 - (e.deadT - 1.1) / 0.8);
    if (e.bornT !== undefined && e.bornT < 0.6) s *= ease.outBack(clamp01(e.bornT / 0.6));
    h.scale.setScalar(s);
    const impact = animate(this.rig, e, dt, time);
    // look: flash when hit, grey when old
    const look = e.hitT > 0.5 ? 'hit' : e.elder ? 'old' : '';
    if (look !== this.look && !this.evo) {
      this.look = look;
      setMaterial(this.model, look === 'hit' ? tintedMaterial(0xff9a8a) : look === 'old' ? tintedMaterial(0xc4c0c8) : this.baseMat);
    }
    return impact;
  }
  dispose() { this.vis.scene.remove(this.holder); }
}

// -------------------------------------------------------------- building --
class BuildingVis {
  constructor(vis, b) {
    this.vis = vis;
    this.holder = new THREE.Group();
    this.type = null;
    this.setType(b.type);
    vis.scene.add(this.holder);
    this.shown = -1; this.pop = 0; this.smokeT = Math.random(); this.t = Math.random() * 10;
  }
  setType(type) {
    if (this.model) this.holder.remove(this.model);
    this.type = type;
    const def = BUILDINGS[type];
    this.def = def;
    this.model = instance(def ? def.model : type);
    this.holder.add(this.model);
    this.parts = []; this.spins = []; this.rolls = []; this.bobs = []; this.nodes = {};
    for (const c of this.model.children) {
      if (c.isMesh || c.children.some((k) => k.isMesh)) {
        if (/^p\d\d/.test(c.name)) this.parts.push(c);
        else this.parts.push(c);
      } else this.nodes[c.name] = c;
    }
    this.model.traverse((o) => {
      if (/spin/.test(o.name)) this.spins.push(o);
      else if (/roll/.test(o.name)) this.rolls.push(o);
      else if (/bob/.test(o.name)) { this.bobs.push(o); o.userData.y0 = o.position.y; }
    });
    this.parts.sort((a, b) => (a.name < b.name ? -1 : 1));
    for (const p of this.parts) p.userData.y0 = p.position.y;
    this.height = getModel(def ? def.model : type).height;
    if (this.flame) { this.flame = null; }
    if (this.nodes.fire) {
      this.flame = makeFlame();
      this.flame.position.copy(this.nodes.fire.position);
      const fs = clamp(this.height * 0.22, 0.4, 1.6);
      this.flame.userData.s = fs;
      this.model.add(this.flame);
    }
    this.shown = -1;
  }
  update(b, dt, time, night) {
    if (b.type !== this.type) { this.setType(b.type); this.pop = 0; }
    const h = this.holder;
    this.t += dt;
    h.position.set(b.x, b.y, b.z);
    h.rotation.y = b.rot || 0;
    const p = b.done ? 1 : clamp01(b.progress);
    if (p !== this.shown) {
      const n = this.parts.length;
      for (let i = 0; i < n; i++) {
        const part = this.parts[i];
        const local = clamp01(p * n - i);
        part.visible = local > 0.001;
        if (part.visible) {
          const e = local >= 1 ? 1 : ease.outBack(local);
          const w = lerp(0.72, 1, ease.outCubic(local));
          part.scale.set(w, Math.max(0.001, e), w);
        }
      }
      if (this.shown >= 0 && this.shown < 1 && p >= 1) this.pop = 1;
      this.shown = p;
    }
    if (this.pop > 0) {
      this.pop = Math.max(0, this.pop - dt * 1.6);
      const k = 1 + Math.sin(this.pop * Math.PI * 3) * 0.07 * this.pop;
      h.scale.set(1 / Math.sqrt(k), k, 1 / Math.sqrt(k));
    } else h.scale.set(1, 1, 1);
    if (b.hitT > 0) { h.position.x += Math.sin(time * 70) * 0.06 * b.hitT; }
    if (b.done) {
      for (const o of this.spins) o.rotation.y += dt * 0.9;
      for (const o of this.rolls) o.rotation.z += dt * 1.2;
      for (const o of this.bobs) o.position.y = o.userData.y0 + Math.sin(this.t * 1.4 + o.userData.y0) * 0.18;
    }
    const fx = this.vis.r.fx;
    const active = b.done && (b.workers === undefined || b.workers > 0 || this.def.role === 'hub' || this.def.role === 'shelter');
    if (this.flame) {
      this.flame.visible = b.done;
      const fs = this.flame.userData.s;
      this.flame.scale.set(fs * (0.9 + Math.sin(time * 17 + this.t) * 0.12), fs * (1 + Math.sin(time * 23 + this.t * 2) * 0.22), fs * (0.9 + Math.cos(time * 19) * 0.12));
      if (b.done && Math.random() < dt * 4) {
        this.flame.getWorldPosition(_wp);
        fx.emit('spark', { x: _wp.x + (Math.random() - 0.5) * 0.3 * fs, y: _wp.y + fs * 0.6, z: _wp.z + (Math.random() - 0.5) * 0.3 * fs, vy: 1.5 + Math.random() * 2, vx: (Math.random() - 0.5), vz: (Math.random() - 0.5), life: 0.8, size: 0.07 * fs + 0.03, size2: 0, color: 0xffc040, grav: 0.5 });
      }
    }
    this.smokeT -= dt;
    if (this.smokeT <= 0) {
      this.smokeT = 0.45 + Math.random() * 0.3;
      if (active && this.nodes.smoke) {
        this.nodes.smoke.getWorldPosition(_wp);
        const k = clamp(this.height * 0.1, 0.25, 1.2);
        fx.emit('puff', { x: _wp.x, y: _wp.y, z: _wp.z, vx: 0.3 + Math.random() * 0.3, vy: 1.2 + Math.random() * 0.6, vz: (Math.random() - 0.5) * 0.3, life: 2.6, size: k * 0.6, size2: k * 2.2, color: this.def.age >= 6 ? 0x9a9aa0 : 0xe8e8ee, spin: 0.5, grav: 0.15 });
      }
      if (!b.done && b.building > 0) {
        const a = Math.random() * TAU, rr = this.def.r * (0.5 + Math.random() * 0.6);
        fx.emit('puff', { x: b.x + Math.cos(a) * rr, y: b.y + 0.2, z: b.z + Math.sin(a) * rr, vy: 0.8, life: 1.0, size: 0.3 * Math.min(2, this.def.r), size2: 0.8 * Math.min(2, this.def.r), color: 0xe0d0b0, spin: 1, grav: 0.1 });
      }
      if (b.done && b.hp < b.maxHp * 0.5) {
        fx.emit('puff', { x: b.x + (Math.random() - 0.5) * this.def.r, y: b.y + this.height * 0.7, z: b.z + (Math.random() - 0.5) * this.def.r, vy: 1.6, life: 2.2, size: 0.5, size2: 1.8, color: 0x4a4a50, spin: 0.5, grav: 0.2 });
      }
    }
  }
  collapse() {
    const r = this.vis.r;
    this.model.updateMatrixWorld(true);
    this.holder.remove(this.model);
    this.vis.scene.add(this.model);
    this.model.position.copy(this.holder.position); this.model.rotation.copy(this.holder.rotation);
    for (const k in this.nodes) this.model.remove(this.nodes[k]);
    r.scatter(this.model, this.holder.position.x, this.holder.position.y, this.holder.position.z, 3.5, { rock: true });
    this.model = null;
  }
  dispose() { this.vis.scene.remove(this.holder); }
}

// ------------------------------------------------------------------ main --
export class Visuals {
  constructor(r) {
    this.r = r; this.scene = r.scene;
    this.units = new Map(); this.mobs = new Map(); this.blds = new Map(); this.ships = new Map(); this.sites = new Map(); this.projs = new Map();
    // rings
    const rg = new THREE.RingGeometry(0.82, 1.0, 28); rg.rotateX(-Math.PI / 2);
    this.rings = new THREE.InstancedMesh(rg, new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.9, depthWrite: false, depthTest: false }), 256);
    this.rings.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(256 * 3).fill(1), 3);
    this.rings.frustumCulled = false; this.rings.renderOrder = 5;
    this.scene.add(this.rings);
    const bg = new THREE.PlaneGeometry(2, 2); bg.rotateX(-Math.PI / 2);
    const bc = document.createElement('canvas'); bc.width = bc.height = 64;
    const bx = bc.getContext('2d'), grd = bx.createRadialGradient(32, 32, 4, 32, 32, 31);
    grd.addColorStop(0, '#fff'); grd.addColorStop(0.55, '#bbb'); grd.addColorStop(1, '#000');
    bx.fillStyle = '#000'; bx.fillRect(0, 0, 64, 64); bx.fillStyle = grd; bx.fillRect(0, 0, 64, 64);
    this.blobs = new THREE.InstancedMesh(bg, new THREE.MeshBasicMaterial({ color: 0x102030, alphaMap: new THREE.CanvasTexture(bc), transparent: true, opacity: 0.26, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), 600);
    this.blobs.frustumCulled = false; this.blobs.renderOrder = 1;
    this.scene.add(this.blobs);
    // night light pools
    const lg = new THREE.CircleGeometry(1, 20); lg.rotateX(-Math.PI / 2);
    const lc = new Float32Array(lg.attributes.position.count * 3);
    for (let i = 0; i < lg.attributes.position.count; i++) { const c = i === 0 ? 1 : 0; lc[i * 3] = c; lc[i * 3 + 1] = c * 0.75; lc[i * 3 + 2] = c * 0.4; }
    lg.setAttribute('color', new THREE.BufferAttribute(lc, 3));
    this.lights = new THREE.InstancedMesh(lg, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3 }), 96);
    this.lights.frustumCulled = false; this.lights.renderOrder = 1;
    this.scene.add(this.lights);
    this.pings = [];
    this.ghost = null; this.ghostType = null;
    this.beamGeo = new THREE.CylinderGeometry(0.5, 0.9, 1, 10, 1, true); this.beamGeo.translate(0, 0.5, 0);
    this.bolt = null; this.boltT = 0;
    this.rainT = 0;
    this.pathLine = null;
  }

  ping(x, z, color = 0x7dff8a, size = 1) { this.pings.push({ x, z, t: 0, color, size }); }

  lightning(x, z) {
    const y0 = Math.max(0, this.r.world.heightAt(x, z));
    const pts = [];
    let px = x, pz = z;
    for (let y = y0; y < y0 + 130; y += 9) { pts.push(new THREE.Vector3(px, y, pz)); px += (Math.random() - 0.5) * 9; pz += (Math.random() - 0.5) * 9; }
    if (this.bolt) this.scene.remove(this.bolt);
    const geo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 24, 0.35, 5, false);
    this.bolt = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: 0xfffbe0, fog: false }));
    this.scene.add(this.bolt);
    this.boltT = 0.28;
    this.r.sky.flash = 1;
    this.r.fx.burst('spark', x, y0 + 0.5, z, 30, { speed: 7, up: 8, size: 0.3, life: 1.0, color: [0xfff0a0, 0xffc040, 0xffffff] });
    this.r.fx.burst('puff', x, y0 + 0.5, z, 8, { speed: 2, up: 2, size: 1, size2: 2.5, life: 1.6, color: 0x555560 });
  }

  unitScale(u) {
    let s = 1;
    if (u.growth !== undefined) s *= lerp(0.6, 1, clamp01(u.growth));
    if (u.hero) s *= 1.2;
    return s;
  }

  sync(game, dt) {
    const r = this.r, cam = r.cam, time = r.time, w = r.world;
    const R = clamp(cam.dist * 3.2 + 70, 90, 900), R2 = R * R;
    const night = r.sky.night;
    let ringN = 0, blobN = 0, lightN = 0;
    const ringArr = this.rings.instanceMatrix.array, ringCol = this.rings.instanceColor.array;
    const blobArr = this.blobs.instanceMatrix.array, lightArr = this.lights.instanceMatrix.array;
    const addRing = (x, y, z, rad, color) => {
      if (ringN >= 256) return;
      _m.makeScale(rad, 1, rad).setPosition(x, y + 0.05, z).toArray(ringArr, ringN * 16);
      _c.setHex(color); ringCol[ringN * 3] = _c.r; ringCol[ringN * 3 + 1] = _c.g; ringCol[ringN * 3 + 2] = _c.b;
      ringN++;
    };
    const addBlob = (x, y, z, rad) => {
      if (blobN >= 600) return;
      _m.makeScale(rad, 1, rad).setPosition(x, y + 0.02, z).toArray(blobArr, blobN * 16);
      blobN++;
    };
    const addLight = (x, y, z, rad) => {
      if (lightN >= 96 || night < 0.05) return;
      _m.makeScale(rad, 1, rad).setPosition(x, y + 0.06, z).toArray(lightArr, lightN * 16);
      lightN++;
    };
    const mark = (map) => { for (const v of map.values()) v.keep = false; };
    const sweep = (map) => { for (const [id, v] of map) if (!v.keep) { v.dispose(); map.delete(id); } };

    // ---- units
    mark(this.units);
    for (const u of game.units) {
      if (u.aboard || u.hidden) continue;
      const dx = u.x - cam.x, dz = u.z - cam.z;
      if (dx * dx + dz * dz > R2) continue;
      let v = this.units.get(u.id);
      const model = SPECIES[u.sp].model;
      if (!v) { v = new CreatureVis(this, u, model); this.units.set(u.id, v); }
      v.keep = true;
      if (u.evo) this.evolveVis(v, u, dt, game);
      else if (v.modelName !== model) { v.modelName = model; v.build(model); }
      const hero = !!u.hero;
      if (v.heroShown !== hero) { v.heroShown = hero; for (const h of v.rig.hero) h.visible = hero; }
      v.setTool(u.tool || null);
      v.setCarry(u.carryModel || null);
      const impact = v.update(u, dt, time, this.unitScale(u) * (v.evoScale || 1));
      if (impact) game.onImpact(u);
      const sel = SPECIES[u.sp].sel * (u.hero ? 1.2 : 1);
      if (!u.deadT) addBlob(u.x + (u.ox || 0), w.groundY(u.x, u.z), u.z + (u.oz || 0), sel * 0.85);
      if (u.selected && !u.deadT) addRing(u.x, w.groundY(u.x, u.z), u.z, sel * 1.5 + 0.08, u.hero ? 0xffd34a : 0x7dff8a);
      else if (game.hover === u) addRing(u.x, w.groundY(u.x, u.z), u.z, sel * 1.5 + 0.08, 0xffffff);
    }
    sweep(this.units);

    // ---- mobs
    mark(this.mobs);
    for (const m of game.mobs) {
      const dx = m.x - cam.x, dz = m.z - cam.z;
      if (dx * dx + dz * dz > R2 || !w.seen(m.x, m.z)) continue;
      let v = this.mobs.get(m.id);
      if (!v) {
        const def = MOBS[m.type];
        v = new CreatureVis(this, m, m.model || def.model, m.type === 'raider' ? 0xff8f7a : (m.elite ? 0xd8a0a0 : 0));
        this.mobs.set(m.id, v);
      }
      v.keep = true;
      if (m.tool !== undefined) v.setTool(m.tool);
      v.update(m, dt, time, m.scale || 1);
      const rad = (m.r || 0.5) * (m.scale || 1);
      if (!m.deadT) addBlob(m.x + (m.ox || 0), w.groundY(m.x, m.z), m.z + (m.oz || 0), rad * 1.2);
      if (game.hover === m && !m.deadT) addRing(m.x, w.groundY(m.x, m.z), m.z, rad * 1.6 + 0.1, 0xff6a5a);
      else if (m.targeted > 0 && !m.deadT) addRing(m.x, w.groundY(m.x, m.z), m.z, rad * 1.6 + 0.1, 0xff3a3a);
    }
    sweep(this.mobs);

    // ---- buildings
    mark(this.blds);
    const BR = R + 60;
    for (const b of game.buildings) {
      const dx = b.x - cam.x, dz = b.z - cam.z;
      if (dx * dx + dz * dz > BR * BR) continue;
      let v = this.blds.get(b.id);
      if (!v) { v = new BuildingVis(this, b); this.blds.set(b.id, v); }
      v.keep = true;
      v.update(b, dt, time, night);
      const def = BUILDINGS[b.type];
      if (b.selected) addRing(b.x, b.y, b.z, def.r * 1.25 + 0.3, 0x7dff8a);
      else if (game.hover === b) addRing(b.x, b.y, b.z, def.r * 1.25 + 0.3, 0xffffff);
      if (b.done && (def.fire || def.role === 'hub' || def.role === 'kitchen' || def.age >= 5)) addLight(b.x, b.y, b.z, def.r * 3.2 + 3);
    }
    for (const [id, v] of this.blds) if (!v.keep) { const gone = !game.buildingById(id); if (gone && v.model) v.collapse(); v.dispose(); this.blds.delete(id); }

    // ---- ships
    mark(this.ships);
    for (const s of game.ships) {
      const dx = s.x - cam.x, dz = s.z - cam.z;
      if (dx * dx + dz * dz > BR * BR || s.away) continue;
      let v = this.ships.get(s.id);
      if (!v) {
        const holder = new THREE.Group();
        const model = instance(s.type);
        holder.add(model);
        this.scene.add(holder);
        v = { holder, model, rig: makeRig(model), dispose: () => this.scene.remove(holder) };
        const fire = model.getObjectByName('fire');
        if (fire) { v.flame = makeFlame(); v.flame.rotation.x = Math.PI; v.flame.scale.setScalar(2.2); v.flame.position.copy(fire.position); model.add(v.flame); v.flame.visible = false; }
        holder.rotation.y = s.face || 0;
        this.ships.set(s.id, v);
      }
      v.keep = true;
      const star = s.star;
      const bob = star ? 0 : Math.sin(time * 1.3 + s.id) * 0.08;
      v.holder.position.set(s.x, (s.y || 0) + bob, s.z);
      v.holder.rotation.y = angLerp(v.holder.rotation.y, s.face || 0, 1 - Math.exp(-4 * dt));
      if (!star) { v.model.rotation.z = Math.sin(time * 1.1 + s.id) * 0.03; v.model.rotation.x = Math.cos(time * 0.9 + s.id) * 0.02; }
      const p = s.done ? 1 : clamp01(s.progress);
      v.holder.scale.set(lerp(0.75, 1, p), Math.max(0.02, ease.outCubic(p)), lerp(0.75, 1, p));
      for (const o of v.rig.spins) o.rotation.y += dt * 4;
      for (const o of v.rig.rolls) o.rotation.x += dt * (s.moving ? 3 : 0);
      if (v.flame) v.flame.visible = !!s.launching;
      if (s.launching) {
        r.fx.emit('puff', { x: s.x + (Math.random() - 0.5) * 2, y: s.y + 0.5, z: s.z + (Math.random() - 0.5) * 2, vx: (Math.random() - 0.5) * 8, vy: 1, vz: (Math.random() - 0.5) * 8, life: 2.5, size: 1.5, size2: 5, color: 0xf0f0f0, grav: 0.2, spin: 0.4 });
        r.fx.emit('spark', { x: s.x, y: s.y - 0.5, z: s.z, vy: -12, vx: (Math.random() - 0.5) * 3, vz: (Math.random() - 0.5) * 3, life: 0.5, size: 0.8, size2: 0, color: 0xffb040, grav: 0 });
      }
      if (s.moving && !star && Math.random() < dt * 14) {
        const bx = s.x - Math.sin(s.face) * (s.len || 3) * 0.45, bz = s.z - Math.cos(s.face) * (s.len || 3) * 0.45;
        r.fx.emit('foam', { x: bx + (Math.random() - 0.5) * 1.2, y: 0.06, z: bz + (Math.random() - 0.5) * 1.2, life: 2.2, size: 0.5, size2: 1.9, color: 0xffffff, grav: 0 });
      }
      if (s.selected) addRing(s.x, 0.1, s.z, (s.len || 3) * 0.7, 0x7dff8a);
      else if (game.hover === s) addRing(s.x, 0.1, s.z, (s.len || 3) * 0.7, 0xffffff);
    }
    sweep(this.ships);

    // ---- port beacons
    for (const site of w.sites) {
      const dx = site.x - cam.x, dz = site.z - cam.z;
      const d2 = dx * dx + dz * dz;
      const seen = w.seen(site.x, site.z);
      const current = site.age === game.age && !site.secured;
      const want = d2 < 1600 * 1600 && (seen || current);
      let v = this.sites.get(site.id);
      if (!want) { if (v) { this.scene.remove(v.holder); this.sites.delete(site.id); } continue; }
      if (!v) {
        const holder = new THREE.Group();
        const model = instance('site_beacon');
        holder.add(model);
        const beam = new THREE.Mesh(this.beamGeo, new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, fog: false }));
        const top = model.getObjectByName('beam');
        beam.position.y = top ? top.position.y : 7;
        beam.scale.set(1.2, 420, 1.2);
        holder.add(beam);
        const y = Math.max(0, w.heightAt(site.x, site.z));
        holder.position.set(site.x, y, site.z);
        holder.rotation.y = site.dir + Math.PI;
        this.scene.add(holder);
        v = { holder, model, beam, crystal: model.getObjectByName('crystal'), state: -1 };
        this.sites.set(site.id, v);
      }
      v.model.visible = seen && !site.built;
      const st = site.secured ? 2 : current ? 1 : 0;
      if (st !== v.state) {
        v.state = st;
        v.beam.material.color.setHex(st === 2 ? 0xffe9a0 : 0xd8f0ff);
        if (v.crystal) v.crystal.material = st === 2 ? tintedMaterial(0xfff0b0) : MAT.entity;
      }
      v.beam.visible = st > 0;
      v.beam.material.opacity = st === 2 ? 0.34 + Math.sin(time * 2 + site.id) * 0.06 : 0.16 + Math.sin(time * 1.3 + site.id) * 0.05;
      const bw = clamp(cam.dist * 0.012, 0.5, 4) * (st === 2 ? 1.3 : 1);
      v.beam.scale.set(bw, 420, bw);
      if (game.hover === site) addRing(site.x, v.holder.position.y, site.z, 3.2, 0xffffff);
    }

    // ---- projectiles
    mark(this.projs);
    for (const p of game.projectiles) {
      let v = this.projs.get(p.id);
      if (!v) {
        const o = instance(p.model);
        this.scene.add(o);
        v = { o, dispose: () => this.scene.remove(o) };
        this.projs.set(p.id, v);
      }
      v.keep = true;
      v.o.position.set(p.x, p.y, p.z);
      v.o.scale.setScalar(p.scale || 1);
      v.o.rotation.y = Math.atan2(p.vx, p.vz);
      v.o.rotation.x = -Math.atan2(p.vy, Math.hypot(p.vx, p.vz));
    }
    sweep(this.projs);

    // ---- selection of nodes (hover highlight)
    if (game.hoverNode >= 0) {
      const n = w.nodes, i = game.hoverNode;
      const def = w.nodeDef(i);
      addRing(n.x[i], w.groundY(n.x[i], n.z[i]), n.z[i], Math.max(0.35, (def.r || 0.4) * n.scale[i] * 1.5), 0xffffff);
    }
    // ---- pings (move orders, alerts)
    let pn = 0;
    for (let i = 0; i < this.pings.length; i++) {
      const p = this.pings[i];
      p.t += dt;
      if (p.t > 0.7) continue;
      const f = p.t / 0.7;
      addRing(p.x, w.groundY(p.x, p.z), p.z, (0.3 + f * 1.3) * p.size * clamp(cam.dist * 0.05, 0.3, 6), p.color);
      this.pings[pn++] = p;
    }
    this.pings.length = pn;

    this.rings.count = ringN; this.rings.instanceMatrix.needsUpdate = true; this.rings.instanceColor.needsUpdate = true;
    this.blobs.count = blobN; this.blobs.instanceMatrix.needsUpdate = true;
    this.blobs.material.opacity = 0.26 * (1 - night * 0.5);
    this.lights.count = lightN; this.lights.instanceMatrix.needsUpdate = true;
    this.lights.material.opacity = 0.55 * night;

    // ---- placement ghost
    const pl = game.placing;
    if (pl && pl.valid !== undefined) {
      if (this.ghostType !== pl.type) {
        if (this.ghost) this.scene.remove(this.ghost);
        this.ghost = instance(pl.model || pl.type);
        this.ghostType = pl.type;
        this.scene.add(this.ghost);
        this.ghostOk = null;
      }
      this.ghost.position.set(pl.x, pl.y, pl.z);
      this.ghost.rotation.y = pl.rot || 0;
      if (this.ghostOk !== pl.valid) { this.ghostOk = pl.valid; setMaterial(this.ghost, pl.valid ? MAT.ghostOk : MAT.ghostBad); }
    } else if (this.ghost) { this.scene.remove(this.ghost); this.ghost = null; this.ghostType = null; }

    // ---- weather
    if (this.boltT > 0) { this.boltT -= dt; if (this.boltT <= 0 && this.bolt) { this.scene.remove(this.bolt); this.bolt.geometry.dispose(); this.bolt = null; } }
    const rain = game.weather ? game.weather.rain : 0;
    r.sky.storm = damp(r.sky.storm, rain, 1.5, dt);
    if (rain > 0.05) {
      const count = Math.round(rain * 260 * dt * 3);
      const span = clamp(cam.dist * 1.6, 12, 160);
      for (let i = 0; i < count; i++) {
        r.fx.emit('rain', { x: cam.x + (Math.random() - 0.5) * span * 2, y: cam.ty + span * 0.9 * Math.random() + 4, z: cam.z + (Math.random() - 0.5) * span * 2, vx: -3, vy: -34, life: 0.5, size: clamp(cam.dist * 0.035, 0.5, 4), color: 0xcfe8ff });
      }
    }
  }

  // Pokemon-style change: the body whites out, flickers between both shapes
  // faster and faster, then settles into the new form with a burst.
  evolveVis(v, u, dt, game) {
    const e = u.evo;
    if (!v.evo) {
      v.evo = { mat: flashMaterial(), old: v.model, oldRig: v.rig, neu: null };
      setMaterial(v.model, v.evo.mat);
      const nm = instance(SPECIES[e.to].model);
      nm.traverse((o) => { if (/^hero_/.test(o.name)) o.visible = !!u.hero; });
      setMaterial(nm, v.evo.mat);
      nm.visible = false;
      v.holder.add(nm);
      v.evo.neu = nm;
      v.evo.neuRig = makeRig(nm);
      v.evo.ratio = SPECIES[e.to].h / SPECIES[e.from].h;
      // a pillar of light and a turning fan of rays on the ground
      const H = Math.max(SPECIES[e.to].h, SPECIES[e.from].h);
      const cv = document.createElement('canvas'); cv.width = 8; cv.height = 64;
      const cx = cv.getContext('2d'), gr = cx.createLinearGradient(0, 64, 0, 0);
      gr.addColorStop(0, '#fff'); gr.addColorStop(0.45, '#666'); gr.addColorStop(1, '#000');
      cx.fillStyle = gr; cx.fillRect(0, 0, 8, 64);
      const pg = new THREE.CylinderGeometry(H * 0.75, H * 0.55, H * 9, 20, 1, true); pg.translate(0, H * 4.5, 0);
      const pillar = new THREE.Mesh(pg, new THREE.MeshBasicMaterial({ color: 0xfff2b8, alphaMap: new THREE.CanvasTexture(cv), transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, fog: false }));
      const rc = document.createElement('canvas'); rc.width = rc.height = 256;
      const rx = rc.getContext('2d'); rx.fillStyle = '#000'; rx.fillRect(0, 0, 256, 256);
      for (let i = 0; i < 12; i++) { rx.beginPath(); rx.moveTo(128, 128); rx.arc(128, 128, 127, i / 12 * 6.283, (i + 0.42) / 12 * 6.283); rx.closePath(); const g2 = rx.createRadialGradient(128, 128, 0, 128, 128, 127); g2.addColorStop(0, '#fff'); g2.addColorStop(0.35, '#777'); g2.addColorStop(1, '#000'); rx.fillStyle = g2; rx.fill(); }
      const rg = new THREE.PlaneGeometry(2, 2); rg.rotateX(-Math.PI / 2);
      const rays = new THREE.Mesh(rg, new THREE.MeshBasicMaterial({ color: 0xffe9a0, alphaMap: new THREE.CanvasTexture(rc), transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
      rays.scale.setScalar(H * 4.2); rays.position.y = 0.06;
      pillar.renderOrder = rays.renderOrder = 6;
      const stage = new THREE.Group(); stage.add(pillar, rays); stage.position.set(u.x, u.y, u.z);
      this.scene.add(stage);
      v.evo.stage = stage; v.evo.pillar = pillar; v.evo.rays = rays; v.evo.H = H;
    }
    {
      const E0 = v.evo, t0 = e.t, H = E0.H;
      const glow = smoothstep(0.05, 0.3, t0) * (1 - smoothstep(0.9, 1, t0));
      E0.pillar.material.opacity = glow * (0.5 + 0.12 * Math.sin(t0 * 60));
      E0.rays.material.opacity = glow * 0.55;
      E0.rays.rotation.y += dt * 1.4; E0.pillar.rotation.y -= dt * 0.6;
      E0.pillar.scale.set(1 + 0.08 * Math.sin(t0 * 45), 1, 1 + 0.08 * Math.sin(t0 * 45));
      this.r.sky.dimTarget = glow;
      E0.acc = (E0.acc || 0) + dt * (t0 < 0.78 ? 46 : 0) * glow;
      while (E0.acc > 1) {
        E0.acc -= 1;
        const a = Math.random() * TAU, rr = H * (1.6 + Math.random() * 1.6);
        this.r.fx.emit('spark', { x: u.x + Math.cos(a) * rr, y: u.y + Math.random() * H * 0.4, z: u.z + Math.sin(a) * rr, vx: -Math.cos(a) * rr * 1.1 - Math.sin(a) * rr * 0.9, vy: H * (1.2 + Math.random() * 1.6), vz: -Math.sin(a) * rr * 1.1 + Math.cos(a) * rr * 0.9, life: 0.85, size: H * 0.16 + 0.04, size2: 0, color: [0xffffff, 0xfff0a0, 0xa0e8ff][(Math.random() * 3) | 0], grav: 0 });
      }
    }
    const E = v.evo, t = e.t;
    const flash = E.mat.userData.flash.value;
    if (t < 0.3) { flash.w = ease.outCubic(t / 0.3); E.old.visible = true; E.neu.visible = false; v.evoScale = 1 + Math.sin(t * 40) * 0.04; }
    else if (t < 0.78) {
      flash.w = 1;
      const f = (t - 0.3) / 0.48;
      const freq = lerp(3, 22, f * f);
      const showNew = Math.sin(f * freq * Math.PI) > lerp(0.6, -0.6, f);
      E.old.visible = !showNew; E.neu.visible = showNew;
      // normalise so both silhouettes pulse around a similar size
      E.neu.scale.setScalar(1);
      v.evoScale = 1 + Math.sin(t * 50) * 0.05;
    } else {
      const f = (t - 0.78) / 0.22;
      E.old.visible = false; E.neu.visible = true;
      flash.w = 1 - ease.inOut(f);
      v.evoScale = 1 + Math.sin(f * Math.PI) * 0.18;
      if (!E.burst) {
        E.burst = true;
        const y = u.y + SPECIES[e.to].h * 0.6;
        this.r.fx.burst('star', u.x, y, u.z, 26, { speed: 4 * SPECIES[e.to].h + 1.5, up: 3 * SPECIES[e.to].h + 1, size: 0.3 * SPECIES[e.to].h + 0.1, life: 1.4 });
        this.r.fx.burst('spark', u.x, y, u.z, 30, { speed: 5 * SPECIES[e.to].h + 1.5, up: 4, size: 0.12 * SPECIES[e.to].h + 0.05, life: 1.2, color: [0xffffff, 0xfff0a0, 0xa0e8ff] });
        this.ping(u.x, u.z, 0xfff0a0, SPECIES[e.to].h * 3 + 2);
        this.r.cam.shake = Math.max(this.r.cam.shake, clamp(this.r.cam.dist * 0.02, 0.06, 0.5));
      }
    }
    if (t >= 1) {
      // hand the new body over to the regular path
      v.holder.remove(E.old);
      v.model = E.neu; v.rig = E.neuRig; v.rig.scaleH = SPECIES[e.to].h;
      v.modelName = SPECIES[e.to].model;
      setMaterial(v.model, MAT.entity);
      v.baseMat = MAT.entity; v.look = '';
      v.toolName = null; v.tool = null; v.carryName = null; v.carryObj = null; v.heroShown = undefined;
      this.scene.remove(E.stage);
      E.pillar.geometry.dispose(); E.pillar.material.alphaMap.dispose(); E.pillar.material.dispose();
      E.rays.geometry.dispose(); E.rays.material.alphaMap.dispose(); E.rays.material.dispose();
      v.evo = null; v.evoScale = 1;
    }
  }
}

// Core renderer: scene, camera, instanced world nodes, particles, pieces.
import * as THREE from 'three';
import { NODES, NODE_IDS, WORLD_SIZE } from './data.js';
import { GroundCover } from './cover.js';
import { Terrain, Water, Sky, env } from './terrain.js';
import { MAT, getModel, flatGeometry, instance, uniforms, initIcons } from './assets.js';
import { clamp, clamp01, lerp, smoothstep, damp, ease, TAU, hash2 } from './util.js';
import { Visuals } from './visuals.js';

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3(), _e = new THREE.Euler();
const _v = new THREE.Vector3(), _c = new THREE.Color();

// ---------------------------------------------------------------- nodes --
function lodGeometry(name) {
  const model = getModel(name);
  if (model.lod) return model.lod;
  const flat = flatGeometry(name);
  const pos = flat.attributes.position, col = flat.attributes.color;
  const box = flat.boundingBox;
  const H = box.max.y;
  const cut = H * 0.42;
  const top = [0, 0, 0, 0], bot = [0, 0, 0, 0];
  const cb = new THREE.Box3();
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i);
    const t = y > cut ? top : bot;
    t[0] += col.getX(i); t[1] += col.getY(i); t[2] += col.getZ(i); t[3]++;
    if (y > cut) cb.expandByPoint(_v.fromBufferAttribute(pos, i));
  }
  const parts = [];
  const def = NODES[name];
  if (def && def.tree && top[3] > 0 && bot[3] > 0) {
    const cs = new THREE.Vector3(); cb.getSize(cs);
    const cc = new THREE.Vector3(); cb.getCenter(cc);
    const can = new THREE.IcosahedronGeometry(0.5, 1);
    can.scale(cs.x * 0.95, cs.y, cs.z * 0.95); can.translate(cc.x, cc.y, cc.z);
    parts.push([can, top]);
    const tr = new THREE.CylinderGeometry(Math.max(0.12, (box.max.x - box.min.x) * 0.045), Math.max(0.16, (box.max.x - box.min.x) * 0.06), cut * 1.2, 5, 1, true);
    tr.translate(cc.x * 0.4, cut * 0.6, cc.z * 0.4);
    parts.push([tr, bot]);
  } else {
    const all = [top[0] + bot[0], top[1] + bot[1], top[2] + bot[2], top[3] + bot[3]];
    const sz = new THREE.Vector3(); box.getSize(sz);
    const ctr = new THREE.Vector3(); box.getCenter(ctr);
    const g = new THREE.IcosahedronGeometry(0.5, 0);
    g.scale(sz.x, sz.y, sz.z); g.translate(ctr.x, ctr.y, ctr.z);
    parts.push([g, all]);
  }
  let vc = 0;
  for (const [g] of parts) vc += g.toNonIndexed().attributes.position.count;
  const P = new Float32Array(vc * 3), N = new Float32Array(vc * 3), C = new Float32Array(vc * 3), G = new Float32Array(vc);
  let o = 0;
  for (const [g0, avg] of parts) {
    const g = g0.toNonIndexed(); g.computeVertexNormals();
    P.set(g.attributes.position.array, o * 3); N.set(g.attributes.normal.array, o * 3);
    for (let i = 0; i < g.attributes.position.count; i++) { C[(o + i) * 3] = avg[0] / avg[3]; C[(o + i) * 3 + 1] = avg[1] / avg[3]; C[(o + i) * 3 + 2] = avg[2] / avg[3]; }
    o += g.attributes.position.count;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(P, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(N, 3));
  out.setAttribute('color', new THREE.BufferAttribute(C, 3));
  out.setAttribute('glow', new THREE.BufferAttribute(G, 1));
  model.lod = out;
  return out;
}

class NodeRenderer {
  constructor(scene, world) {
    this.scene = scene; this.world = world;
    this.batches = new Map();
    this.slots = new Map();   // node index -> [batch, slot]
    this.shakes = new Map();  // node index -> time left
    this.last = { x: -1e9, z: 0, zoom: 0, yaw: 0, ver: -1, t: 0 };
    this.frustum = new THREE.Frustum();
    this.hidden = new Set();  // nodes drawn by something else for now
  }
  batch(key, geoFn, shadow) {
    let b = this.batches.get(key);
    if (!b) {
      const geo = geoFn();
      const mesh = new THREE.InstancedMesh(geo, MAT.node, 256);
      mesh.castShadow = shadow; mesh.receiveShadow = true; mesh.frustumCulled = false;
      mesh.count = 0;
      this.scene.add(mesh);
      b = { mesh, cap: 256, n: 0, geo, shadow };
      this.batches.set(key, b);
    }
    return b;
  }
  grow(b) {
    const cap = b.cap * 2;
    const mesh = new THREE.InstancedMesh(b.geo, MAT.node, cap);
    mesh.castShadow = b.shadow; mesh.receiveShadow = true; mesh.frustumCulled = false;
    mesh.instanceMatrix.array.set(b.mesh.instanceMatrix.array);
    this.scene.remove(b.mesh); b.mesh.dispose();
    this.scene.add(mesh);
    b.mesh = mesh; b.cap = cap;
  }
  matrixFor(i, wob) {
    const n = this.world.nodes, def = this.world.nodeDef(i);
    const x = n.x[i], z = n.z[i];
    let y = def.water ? (def.under ? this.world.heightAt(x, z) : 0) : this.world.heightAt(x, z) - (def.flat ? 0 : 0.04);
    _p.set(x, y, z);
    _e.set(wob ? Math.sin(wob * 38) * 0.05 * Math.min(1, wob * 3) : 0, n.rot[i], wob ? Math.cos(wob * 31) * 0.05 * Math.min(1, wob * 3) : 0, 'YXZ');
    _q.setFromEuler(_e);
    const s = n.scale[i];
    _s.set(s, s, s);
    return _m.compose(_p, _q, _s);
  }
  refresh(camera, cx, cz, zoom) {
    const w = this.world, n = w.nodes;
    for (const b of this.batches.values()) b.n = 0;
    this.slots.clear();
    camera.updateMatrixWorld();
    _m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    this.frustum.setFromProjectionMatrix(_m);
    const radius = clamp(zoom * 2.7 + 70, 90, 760);
    const softR = clamp(zoom * 1.5 + 30, 40, 240);
    const lod = zoom > 135;
    const sph = new THREE.Sphere();
    const fr = this.frustum;
    w.forNodes(cx, cz, radius, (i, d2) => {
      const st = n.state[i];
      if (st >= 2 || this.hidden.has(i)) return;
      const def = w.nodeDef(i);
      if (st === 1 && !def.berries) return;
      if (def.soft && d2 > softR * softR) return;
      const x = n.x[i], z = n.z[i];
      if (!w.seen(x, z)) return;
      const model = getModel(def.model);
      const y = w.heightAt(x, z);
      sph.center.set(x, y + model.height * 0.5, z); sph.radius = Math.max(model.height, model.radius * 2) * n.scale[i] * 0.75 + 1;
      // keep objects just outside the view so their shadows still land in it
      sph.radius += 6;
      if (!fr.intersectsSphere(sph)) return;
      const useLod = lod && !def.soft && (def.tree || def.rock) && d2 > 90 * 90;
      const dep = st === 1;
      const key = def.id + (dep ? ':d' : useLod ? ':l' : '');
      const b = this.batch(key, () => (dep ? flatGeometry(def.model, true) : useLod ? lodGeometry(def.model) : flatGeometry(def.model)), !def.soft && !def.flat);
      if (b.n >= b.cap) this.grow(b);
      this.matrixFor(i, 0).toArray(b.mesh.instanceMatrix.array, b.n * 16);
      this.slots.set(i, [b, b.n]);
      b.n++;
    });
    for (const b of this.batches.values()) {
      b.mesh.count = b.n;
      b.mesh.instanceMatrix.needsUpdate = true;
      b.mesh.visible = b.n > 0;
    }
  }
  update(camera, cam, dt, force) {
    const L = this.last;
    L.t += dt;
    const moved = Math.hypot(cam.x - L.x, cam.z - L.z) > Math.max(2, cam.dist * 0.04) || Math.abs(cam.dist - L.zoom) > L.zoom * 0.05 || Math.abs(cam.yaw - L.yaw) > 0.03;
    const changed = L.ver !== this.world.nodeVersion || L.fog !== this.world.fogVersion;
    if (force || (moved && L.t > 0.08) || (changed && L.t > 0.35)) {
      this.refresh(camera, cam.x, cam.z, cam.dist);
      L.x = cam.x; L.z = cam.z; L.zoom = cam.dist; L.yaw = cam.yaw; L.ver = this.world.nodeVersion; L.fog = this.world.fogVersion; L.t = 0;
    }
    if (this.shakes.size) {
      for (const [i, t] of this.shakes) {
        const slot = this.slots.get(i);
        const nt = t - dt;
        if (slot) {
          this.matrixFor(i, Math.max(0, nt)).toArray(slot[0].mesh.instanceMatrix.array, slot[1] * 16);
          slot[0].mesh.instanceMatrix.needsUpdate = true;
        }
        if (nt <= 0) this.shakes.delete(i); else this.shakes.set(i, nt);
      }
    }
  }
  shake(i) { this.shakes.set(i, 0.35); }
}

// ------------------------------------------------------------ particles --
const PTYPES = {
  puff: { geo: () => new THREE.SphereGeometry(0.5, 12, 8), cap: 300, grav: 0.4, color: true, soft: true },
  chip: { model: 'fx_chip', cap: 160, grav: -14, color: true },
  shard: { model: 'fx_shard', cap: 160, grav: -14, color: true },
  leaf: { model: 'fx_leaf', cap: 200, grav: -2.2, color: true, flutter: true },
  star: { model: 'fx_star', cap: 120, grav: 0.6, glow: true },
  spark: { geo: () => new THREE.SphereGeometry(0.5, 5, 4), cap: 300, grav: -5, glow: true, color: true },
  drop: { geo: () => new THREE.SphereGeometry(0.5, 5, 4), cap: 200, grav: -12, color: true },
  heart: { model: 'icon_heart', cap: 40, grav: 0.8 },
  rain: { geo: () => new THREE.BoxGeometry(0.02, 0.9, 0.02), cap: 500, grav: 0, color: true, basic: true },
  foam: { geo: () => { const g = new THREE.CircleGeometry(0.5, 9); g.rotateX(-Math.PI / 2); return g; }, cap: 260, grav: 0, color: true, basic: true },
};
class Particles {
  constructor(scene) {
    this.types = {};
    for (const k in PTYPES) {
      const t = PTYPES[k];
      let geo;
      if (t.model) geo = flatGeometry(t.model).clone();
      else {
        geo = t.geo();
        const n = geo.attributes.position.count;
        geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(1), 3));
        geo.setAttribute('glow', new THREE.BufferAttribute(new Float32Array(n).fill(t.glow ? 1 : 0), 1));
      }
      if (t.color && t.model) {
        // neutralise baked colour so instance colour drives it
        const c = geo.attributes.color;
        for (let i = 0; i < c.count; i++) { const l = (c.getX(i) + c.getY(i) + c.getZ(i)) / 3; const v = 0.75 + l * 0.25; c.setXYZ(i, v, v, v); }
      }
      const mat = t.basic ? new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.45 })
        : t.soft ? new THREE.MeshLambertMaterial({ vertexColors: true, emissive: 0xffffff, emissiveIntensity: 0.28, transparent: true, opacity: 0.8, depthWrite: false }) : MAT.entity;
      const mesh = new THREE.InstancedMesh(geo, mat, t.cap);
      mesh.frustumCulled = false; mesh.count = 0; mesh.castShadow = false;
      if (t.soft) mesh.renderOrder = 4;
      if (t.color || t.basic) mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(t.cap * 3).fill(1), 3);
      scene.add(mesh);
      this.types[k] = { def: t, mesh, list: [] };
    }
  }
  // o: {x,y,z, vx,vy,vz, life, size, size2, color, spin}
  emit(type, o) {
    const T = this.types[type];
    if (!T || T.list.length >= T.def.cap) return;
    T.list.push({
      x: o.x, y: o.y, z: o.z, vx: o.vx || 0, vy: o.vy || 0, vz: o.vz || 0, life: o.life || 1, t: -(o.delay || 0),
      s0: o.size || 0.3, s1: o.size2 !== undefined ? o.size2 : (o.size || 0.3), c: o.color !== undefined ? o.color : 0xffffff,
      rx: Math.random() * 6, ry: Math.random() * 6, rz: Math.random() * 6, sp: o.spin !== undefined ? o.spin : 3, floor: o.floor !== undefined ? o.floor : -1e9, g: o.grav,
    });
  }
  burst(type, x, y, z, n, o = {}) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * TAU, sp = (o.speed || 2) * (0.4 + Math.random() * 0.8);
      this.emit(type, {
        x: x + (Math.random() - 0.5) * (o.spread || 0.3), y: y + Math.random() * (o.spreadY || 0.2), z: z + (Math.random() - 0.5) * (o.spread || 0.3),
        vx: Math.cos(a) * sp, vy: (o.up !== undefined ? o.up : 2.5) * (0.5 + Math.random() * 0.8), vz: Math.sin(a) * sp,
        life: (o.life || 0.8) * (0.7 + Math.random() * 0.6), size: (o.size || 0.25) * (0.7 + Math.random() * 0.6), size2: o.size2,
        color: Array.isArray(o.color) ? o.color[(Math.random() * o.color.length) | 0] : o.color, floor: o.floor, grav: o.grav, spin: o.spin, delay: o.delay,
      });
    }
  }
  update(dt) {
    for (const k in this.types) {
      const T = this.types[k], L = T.list, def = T.def;
      let n = 0;
      for (let i = 0; i < L.length; i++) {
        const p = L[i];
        p.t += dt;
        if (p.t >= p.life) continue;
        if (p.t < 0) { _m.makeScale(0, 0, 0).toArray(T.mesh.instanceMatrix.array, n * 16); L[n++] = p; continue; }
        const g = p.g !== undefined ? p.g : def.grav;
        p.vy += g * dt;
        if (def.flutter) { p.vx += Math.sin(p.t * 6 + p.rx) * dt * 2; p.vz += Math.cos(p.t * 5 + p.rz) * dt * 2; p.vy = Math.max(p.vy, -1.6); }
        p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt;
        if (p.y < p.floor) { p.y = p.floor; p.vy *= -0.35; p.vx *= 0.6; p.vz *= 0.6; }
        const f = p.t / p.life;
        let s = lerp(p.s0, p.s1, f);
        s *= f < 0.12 ? f / 0.12 : f > 0.75 ? (1 - f) / 0.25 : 1;
        _p.set(p.x, p.y, p.z);
        if (def.basic || def.soft) _q.identity(); else { _e.set(p.rx + p.t * p.sp, p.ry + p.t * p.sp * 0.7, p.rz); _q.setFromEuler(_e); }
        _s.set(s, s, s);
        _m.compose(_p, _q, _s).toArray(T.mesh.instanceMatrix.array, n * 16);
        if (T.mesh.instanceColor) { _c.setHex(p.c); T.mesh.instanceColor.array[n * 3] = _c.r; T.mesh.instanceColor.array[n * 3 + 1] = _c.g; T.mesh.instanceColor.array[n * 3 + 2] = _c.b; }
        L[n++] = p;
      }
      L.length = n;
      T.mesh.count = n;
      T.mesh.visible = n > 0;
      if (n) { T.mesh.instanceMatrix.needsUpdate = true; if (T.mesh.instanceColor) T.mesh.instanceColor.needsUpdate = true; }
    }
  }
}

// -------------------------------------------------------------- renderer --
export class Renderer {
  constructor(canvas) {
    this.canvas = canvas;
    const r = this.gl = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFSoftShadowMap;
    r.toneMapping = THREE.NoToneMapping;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(36, 1, 0.3, 3000);
    this.cam = { x: 2048, z: 2048, dist: 14, yaw: 0.6, ty: 0, shake: 0, lift: 0 };
    this.time = 0;
    this.pieces = [];
    this.ray = new THREE.Raycaster();
    initIcons(r);
    this.resize();
  }
  init(world) {
    this.world = world;
    this.terrain = new Terrain(this.scene, world);
    this.water = new Water(this.scene);
    this.sky = new Sky(this.scene);
    this.nodes = new NodeRenderer(this.scene, world);
    this.cover = new GroundCover(this.scene, world);
    this.fx = new Particles(this.scene);
    this.visuals = new Visuals(this);
    world.fogVersion = 0;
  }
  resize() {
    const w = window.innerWidth, h = window.innerHeight;
    this.gl.setSize(w, h, false);
    this.canvas.style.width = w + 'px'; this.canvas.style.height = h + 'px';
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.w = w; this.h = h;
  }
  pitch() { return lerp(0.44, 1.0, smoothstep(4, 150, this.cam.dist)); }
  updateCamera(dt) {
    const c = this.cam, w = this.world;
    c.x = clamp(c.x, 30, WORLD_SIZE - 30); c.z = clamp(c.z, 30, WORLD_SIZE - 30);
    const gy = Math.max(0, w.heightAt(c.x, c.z));
    c.ty = c.ty === 0 ? gy : damp(c.ty, gy, 6, dt);
    const p = this.pitch();
    let sx = 0, sy = 0;
    if (c.shake > 0) { sx = (Math.random() - 0.5) * c.shake; sy = (Math.random() - 0.5) * c.shake; c.shake = Math.max(0, c.shake - dt * 2.5); }
    const tx = c.x + sx, ty = c.ty + (c.lift || 0) + sy, tz = c.z;
    this.camera.position.set(tx + Math.sin(c.yaw) * Math.cos(p) * c.dist, ty + Math.sin(p) * c.dist, tz + Math.cos(c.yaw) * Math.cos(p) * c.dist);
    // never dip under the terrain
    const camG = w.heightAt(this.camera.position.x, this.camera.position.z) + 0.6;
    if (this.camera.position.y < camG) this.camera.position.y = camG;
    this.camera.lookAt(tx, ty, tz);
    this.camera.near = Math.max(0.1, c.dist * 0.05); this.camera.far = Math.max(1200, c.dist * 9 + 600);
    this.camera.updateProjectionMatrix();
    this.camera.updateMatrixWorld();
    this.target = _v.set(tx, ty, tz).clone();
  }
  // Ground point under a screen position (ray-march the heightfield).
  pick(sx, sy) {
    const ndc = new THREE.Vector2((sx / this.w) * 2 - 1, -(sy / this.h) * 2 + 1);
    this.ray.setFromCamera(ndc, this.camera);
    const o = this.ray.ray.origin, d = this.ray.ray.direction;
    const w = this.world;
    let t = 0, step = Math.max(0.5, this.cam.dist * 0.02);
    let prev = 0;
    for (let i = 0; i < 600; i++) {
      const x = o.x + d.x * t, y = o.y + d.y * t, z = o.z + d.z * t;
      const g = Math.max(w.heightAt(x, z), 0);
      if (y <= g) {
        let a = prev, b = t;
        for (let k = 0; k < 12; k++) {
          const m = (a + b) / 2;
          const mx = o.x + d.x * m, my = o.y + d.y * m, mz = o.z + d.z * m;
          if (my <= Math.max(w.heightAt(mx, mz), 0)) b = m; else a = m;
        }
        return { x: o.x + d.x * b, y: o.y + d.y * b, z: o.z + d.z * b };
      }
      prev = t;
      t += step;
      if (t > 4000) break;
    }
    return null;
  }
  project(x, y, z, out) {
    _v.set(x, y, z).project(this.camera);
    out = out || {};
    out.x = (_v.x * 0.5 + 0.5) * this.w; out.y = (-_v.y * 0.5 + 0.5) * this.h; out.behind = _v.z > 1;
    return out;
  }
  // world size of one pixel at a point (for picking radii)
  pxScale(x, y, z) {
    const d = this.camera.position.distanceTo(_v.set(x, y, z));
    return (this.h / 2) / (Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)) * d);
  }

  // Break a world node apart (felled tree, smashed rock, picked plant).
  breakNode(i, fromX, fromZ) {
    const w = this.world, n = w.nodes, def = w.nodeDef(i);
    const x = n.x[i], z = n.z[i], y = w.heightAt(x, z);
    if (!w.seen(x, z) || Math.hypot(x - this.cam.x, z - this.cam.z) > this.cam.dist * 3 + 120) return;
    const obj = instance(def.model);
    const away = Math.atan2(x - fromX, z - fromZ);
    if (def.tree && !def.soft) {
      // holder tips over in the `away` direction; the tree keeps its own yaw inside
      const holder = new THREE.Group();
      holder.position.set(x, y, z);
      obj.rotation.y = n.rot[i] - away; obj.scale.setScalar(n.scale[i]);
      holder.add(obj);
      this.scene.add(holder);
      this.pieces.push({ kind: 'fell', obj: holder, t: 0, away, x, y, z, h: getModel(def.model).height * n.scale[i], def });
    } else {
      obj.position.set(x, y, z); obj.rotation.y = n.rot[i]; obj.scale.setScalar(n.scale[i]);
      this.scene.add(obj);
      this.scatter(obj, x, y, z, def.rock ? 4 : 2, def);
    }
  }
  scatter(obj, x, y, z, power, def, tilt) {
    obj.updateMatrixWorld(true);
    const kids = [];
    obj.traverse((o) => { if (o.isMesh) kids.push(o); });
    for (const k of kids) {
      k.getWorldPosition(_p); k.getWorldQuaternion(_q); k.getWorldScale(_s);
      this.scene.add(k);
      k.position.copy(_p); k.quaternion.copy(_q); k.scale.copy(_s);
      const a = Math.random() * TAU;
      this.pieces.push({
        kind: 'piece', obj: k, t: 0, life: 1.6 + Math.random() * 0.8,
        vx: Math.cos(a) * power * (0.4 + Math.random()), vy: power * (0.8 + Math.random() * 0.9), vz: Math.sin(a) * power * (0.4 + Math.random()),
        rx: (Math.random() - 0.5) * 8, rz: (Math.random() - 0.5) * 8, s0: _s.x, floor: Math.max(this.world.heightAt(_p.x, _p.z), 0) + 0.15,
      });
    }
    this.scene.remove(obj);
    const isRock = def && def.rock;
    this.fx.burst('puff', x, y + 0.3, z, 7, { speed: 2.2, up: 1.2, size: 0.7, size2: 1.4, life: 0.9, color: isRock ? 0xcfc8bc : 0xe8dcc0, spread: 1 });
    if (isRock) this.fx.burst('chip', x, y + 0.5, z, 12, { speed: 4, up: 5, size: 0.35, life: 1.1, color: [0x9aa3ad, 0x7c8690, 0xc9d1d8], floor: y });
    else if (def && def.tree) {
      this.fx.burst('leaf', x, y + (tilt ? 0.8 : 2), z, 22, { speed: 3, up: 3, size: 0.5, life: 2.2, color: [0x4fb83a, 0x8fd94a, 0x2f8f3a], spread: 3 });
      this.fx.burst('shard', x, y + 0.5, z, 10, { speed: 3.5, up: 4.5, size: 0.4, life: 1.2, color: [0xb07a48, 0xd8a870], floor: y });
    } else this.fx.burst('leaf', x, y + 0.3, z, 6, { speed: 1.5, up: 2, size: 0.3, life: 1.2, color: [0x4fb83a, 0x8fd94a] });
  }
  updatePieces(dt) {
    const P = this.pieces;
    let n = 0;
    for (let i = 0; i < P.length; i++) {
      const p = P[i];
      p.t += dt;
      if (p.kind === 'fell') {
        // tip over, accelerate, crash, then burst into parts
        const d = clamp01(p.t / 1.25);
        const ang = ease.inCubic(d) * 1.5;
        _e.set(ang, p.away, 0, 'YXZ');
        p.obj.quaternion.setFromEuler(_e);
        if (d >= 1) {
          const cx = p.x + Math.sin(p.away) * p.h * 0.55, cz = p.z + Math.cos(p.away) * p.h * 0.55;
          this.scatter(p.obj, cx, Math.max(0, this.world.heightAt(cx, cz)), cz, 3.2, p.def, true);
          this.cam.shake = Math.max(this.cam.shake, 0.12 * clamp01(40 / this.cam.dist));
          if (this.onSound) this.onSound('crash', p.x, p.z);
          continue;
        }
      } else {
        p.vy -= 16 * dt;
        p.obj.position.x += p.vx * dt; p.obj.position.y += p.vy * dt; p.obj.position.z += p.vz * dt;
        if (p.obj.position.y < p.floor) { p.obj.position.y = p.floor; p.vy = Math.abs(p.vy) * 0.3; p.vx *= 0.5; p.vz *= 0.5; p.rx *= 0.4; p.rz *= 0.4; }
        p.obj.rotation.x += p.rx * dt; p.obj.rotation.z += p.rz * dt;
        const f = p.t / p.life;
        if (f > 0.6) p.obj.scale.setScalar(p.s0 * Math.max(0.001, 1 - (f - 0.6) / 0.4));
        if (f >= 1) { this.scene.remove(p.obj); continue; }
      }
      P[n++] = p;
    }
    P.length = n;
  }

  frame(game, dt) {
    this.time += dt;
    uniforms.uTime.value = this.time;
    this.updateCamera(dt);
    const c = this.cam;
    const viewR = clamp(c.dist * 5.2 + 260, 380, 1500);
    this.terrain.update(c.x, c.z, viewR, this.first ? 3 : 400);
    this.first = true;
    this.water.update(c.x, c.z);
    this.sky.update(game ? game.tod() : 0.2, this.target, c.dist, dt);
    this.nodes.update(this.camera, c, dt);
    this.cover.update(c, game);
    if (game) this.visuals.sync(game, dt);
    this.updatePieces(dt);
    this.fx.update(dt);
    this.gl.render(this.scene, this.camera);
  }
}

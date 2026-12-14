// Ground cover: grass tufts, flowers and pebbles instanced around the camera.
// Purely decorative; placement is a deterministic hash of world position.
import * as THREE from 'three';
import { BN, BC } from './world.js';
import { uniforms as assetUniforms } from './assets.js';
import { clamp, smoothstep, noise2 } from './util.js';

const C = (list) => list.map((h) => new THREE.Color(h));
// d: density, s: size, fl / pb: share of flowers / pebbles, the rest are tufts
const SPEC = [
  null, // ocean
  { d: 0.07, s: 0.9, fl: 0, pb: 0.8, tuft: C(['#cfd87a']), peb: C(['#ffffff', '#f4b8a0', '#c8b8a8', '#ffe0c0']) },
  { d: 0.8, s: 1, fl: 0.1, pb: 0.01, tuft: C(['#86dc4e', '#6fcf48', '#9ae656']), flo: C(['#ffffff', '#ffe066', '#ff9ec4', '#ffffff']), peb: C(['#c9d1d8']) },
  { d: 0.62, s: 1.1, fl: 0.04, pb: 0.02, tuft: C(['#5fc246', '#4fb040', '#72cc4e']), flo: C(['#ffffff', '#c9a0ff']), peb: C(['#9aa3ad']) },
  { d: 0.8, s: 1.5, fl: 0.05, pb: 0, tuft: C(['#44b848', '#32a44a', '#5cc850']), flo: C(['#ff6a6a', '#ffb347', '#ff7ad9']) },
  { d: 0.14, s: 0.9, fl: 0.03, pb: 0.55, tuft: C(['#d8c070', '#c8b060']), flo: C(['#ff7ad9']), peb: C(['#d8b078', '#c89a6a', '#e8c890']) },
  { d: 0.62, s: 1.6, fl: 0.02, pb: 0.02, tuft: C(['#8fb058', '#7a9a50', '#a4be62']), flo: C(['#f0e68c']), peb: C(['#7a7a64']) },
  { d: 0.08, s: 0.9, fl: 0, pb: 0.6, tuft: C(['#b8c8a0']), peb: C(['#aab4c0', '#c8d0dc']) },
  { d: 0.2, s: 0.9, fl: 0, pb: 0.6, tuft: C(['#9aa878']), peb: C(['#8a8580', '#a59f98', '#787470']) },
  { d: 0.62, s: 1, fl: 0.05, pb: 0.03, tuft: C(['#e6d85a', '#f0b848', '#e89a3c']), flo: C(['#ff8a3c', '#ffd24a']), peb: C(['#9a8f7c']) },
  { d: 0.15, s: 1, fl: 0, pb: 0.8, tuft: C(['#7a5a48']), peb: C(['#3a3030', '#4c3c3c', '#2a2224']) },
  { d: 0.5, s: 1.1, fl: 0.15, pb: 0.03, tuft: C(['#a585e0', '#8a90e8']), flo: C(['#ff7ad9', '#7ae0ff', '#ffe066']), peb: C(['#6a6088']) },
  { d: 0.3, s: 1, fl: 0, pb: 0.3, tuft: C(['#b8f0e8', '#d0f4fa']), peb: C(['#7ae0ff', '#b08cff', '#ffffff']) },
  { d: 0.5, s: 1.1, fl: 0, pb: 0.06, tuft: C(['#84a48e', '#6f9088']), peb: C(['#6a7078']) },
  { d: 0.5, s: 1, fl: 0.03, pb: 0.04, tuft: C(['#56b066', '#48a268', '#68bc70']), flo: C(['#ffffff', '#9ad0ff']), peb: C(['#8a8c84']) },
];

function ih(i, j, k) {
  let n = (Math.imul(i, 374761393) + Math.imul(j, 668265263) + Math.imul(k, 1274126177)) | 0;
  n = Math.imul(n ^ (n >>> 13), 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}

class Builder {
  constructor() { this.p = []; this.c = []; this.f = []; }
  // two-sided triangle with an upward normal so it is lit like the ground
  tri(a, b, c, ca, cb, cc, fix = 0) {
    for (const [v, col] of [[a, ca], [b, cb], [c, cc], [c, cc], [b, cb], [a, ca]]) {
      this.p.push(v[0], v[1], v[2]); this.c.push(col[0], col[1], col[2]); this.f.push(fix);
    }
  }
  blade(ang, r0, lean, h, w, lo, mid, hi, fix = 0) {
    const ca = Math.cos(ang), sa = Math.sin(ang), px = -sa * w, pz = ca * w;
    const bx = ca * r0, bz = sa * r0, mx = ca * (r0 + lean * 0.35), mz = sa * (r0 + lean * 0.35), tx = ca * (r0 + lean), tz = sa * (r0 + lean);
    const b0 = [bx - px, 0, bz - pz], b1 = [bx + px, 0, bz + pz];
    const m0 = [mx - px * 0.7, h * 0.55, mz - pz * 0.7], m1 = [mx + px * 0.7, h * 0.55, mz + pz * 0.7];
    const t = [tx, h, tz];
    this.tri(b0, b1, m1, lo, lo, mid, fix); this.tri(b0, m1, m0, lo, mid, mid, fix); this.tri(m0, m1, t, mid, mid, hi, fix);
  }
  fan(cx, cy, cz, r, n, tilt, cCenter, cRim, fix = 0) {
    for (let i = 0; i < n; i++) {
      const a0 = i / n * Math.PI * 2, a1 = (i + 1) / n * Math.PI * 2;
      const p0 = [cx + Math.cos(a0) * r, cy + Math.cos(a0) * r * tilt, cz + Math.sin(a0) * r];
      const p1 = [cx + Math.cos(a1) * r, cy + Math.cos(a1) * r * tilt, cz + Math.sin(a1) * r];
      this.tri([cx, cy, cz], p1, p0, cCenter, cRim, cRim, fix);
    }
  }
  build() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.c, 3));
    g.setAttribute('fix', new THREE.Float32BufferAttribute(this.f, 1));
    const n = new Float32Array(this.p.length);
    for (let i = 1; i < n.length; i += 3) n[i] = 1;
    g.setAttribute('normal', new THREE.BufferAttribute(n, 3));
    return g;
  }
}

function tuftGeo() {
  const b = new Builder();
  const lo = [0.56, 0.62, 0.54], mid = [0.86, 0.9, 0.82], hi = [1.1, 1.16, 0.96];
  const n = 9;
  for (let i = 0; i < n; i++) {
    const a = i / n * Math.PI * 2 + (i % 2) * 0.3;
    b.blade(a, 0.02 + (i % 2) * 0.03, 0.05 + (i % 3) * 0.045, 0.13 + ((i * 7) % 5) * 0.03, 0.022, lo, mid, hi);
  }
  return b.build();
}
function flowerGeo() {
  const b = new Builder();
  const g0 = [0.16, 0.42, 0.12], g1 = [0.3, 0.62, 0.2];
  for (let i = 0; i < 3; i++) b.blade(i * 2.1 + 0.4, 0.015, 0.08, 0.13, 0.02, g0, g1, g1, 1);
  b.blade(0, 0, 0.02, 0.27, 0.013, g0, g1, g1, 1);
  b.fan(0.02, 0.275, 0, 0.062, 6, 0.25, [1, 1, 1], [0.94, 0.94, 0.94], 0);
  b.fan(0.02, 0.283, 0, 0.024, 5, 0.25, [1, 0.72, 0.1], [1, 0.72, 0.1], 1);
  return b.build();
}
function pebbleGeo() {
  const g = new THREE.IcosahedronGeometry(0.08, 0);
  g.scale(1, 0.55, 0.8); g.translate(0, 0.02, 0);
  g.computeVertexNormals();
  const n = g.attributes.position.count, col = new Float32Array(n * 3), fix = new Float32Array(n);
  for (let i = 0; i < n; i++) { const k = 0.78 + 0.3 * clamp(g.attributes.normal.getY(i), 0, 1); col[i * 3] = col[i * 3 + 1] = col[i * 3 + 2] = k; }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  g.setAttribute('fix', new THREE.BufferAttribute(fix, 1));
  return g;
}

function coverMaterial(sway) {
  const m = new THREE.MeshLambertMaterial({ vertexColors: true });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = assetUniforms.uTime;
    sh.uniforms.uWind = assetUniforms.uWind;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float fix;\nuniform float uTime;\nuniform float uWind;')
      .replace('#include <color_vertex>', '#include <color_vertex>\n vColor.rgb = mix(vColor.rgb, color.rgb, fix);')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        ${sway ? `vec4 wp0 = instanceMatrix * vec4(transformed, 1.0);
        float bend = transformed.y * transformed.y * 9.0 * uWind;
        float ph = wp0.x * 0.7 + wp0.z * 0.55 + uTime * 2.1;
        transformed.x += (sin(ph) * 0.035 + sin(ph * 2.7 + 1.0) * 0.012) * bend;
        transformed.z += cos(ph * 0.8 + 1.3) * 0.028 * bend;` : ''}`);
  };
  m.customProgramCacheKey = () => 'wo-cover' + (sway ? 's' : '');
  return m;
}

const CELL = 0.5;
const _col = new THREE.Color();

export class GroundCover {
  constructor(scene, world) {
    this.world = world;
    const mk = (geo, cap, sway) => {
      const mesh = new THREE.InstancedMesh(geo, coverMaterial(sway), cap);
      mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(cap * 3), 3);
      mesh.frustumCulled = false; mesh.receiveShadow = true; mesh.castShadow = false; mesh.count = 0;
      mesh.matrixAutoUpdate = false;
      scene.add(mesh);
      return { mesh, cap, n: 0 };
    };
    this.tuft = mk(tuftGeo(), 17000, true);
    this.flower = mk(flowerGeo(), 2200, true);
    this.pebble = mk(pebbleGeo(), 2200, false);
    this.last = { x: -1e9, z: 0, r: 0, fog: -1, b: -1, k: -1 };
  }

  put(L, x, y, z, rot, s, sy, col, k) {
    if (L.n >= L.cap) return;
    const a = L.mesh.instanceMatrix.array, o = L.n * 16, c = Math.cos(rot) * s, sn = Math.sin(rot) * s;
    a[o] = c; a[o + 1] = 0; a[o + 2] = -sn; a[o + 3] = 0;
    a[o + 4] = 0; a[o + 5] = sy; a[o + 6] = 0; a[o + 7] = 0;
    a[o + 8] = sn; a[o + 9] = 0; a[o + 10] = c; a[o + 11] = 0;
    a[o + 12] = x; a[o + 13] = y; a[o + 14] = z; a[o + 15] = 1;
    const ca = L.mesh.instanceColor.array;
    ca[L.n * 3] = col.r * k; ca[L.n * 3 + 1] = col.g * k; ca[L.n * 3 + 2] = col.b * k;
    L.n++;
  }

  update(cam, game) {
    const layers = [this.tuft, this.flower, this.pebble];
    const fade = 1 - smoothstep(40, 66, cam.dist);
    if (fade <= 0) { for (const L of layers) L.mesh.visible = false; this.last.x = -1e9; return; }
    const R = clamp(cam.dist * 1.5 + 8, 14, 36);
    const l = this.last, w = this.world;
    const nb = game ? game.buildings.length : 0, fk = Math.round(fade * 8);
    if (Math.hypot(cam.x - l.x, cam.z - l.z) < R * 0.12 && Math.abs(R - l.r) < 2 && l.fog === w.fogVersion && l.b === nb && l.k === fk) return;
    l.x = cam.x; l.z = cam.z; l.r = R; l.fog = w.fogVersion; l.b = nb; l.k = fk;
    for (const L of layers) L.n = 0;
    // the visible ground sits ahead of the camera target, so shift the patch that way
    const ox = cam.x - Math.sin(cam.yaw) * R * 0.18, oz = cam.z - Math.cos(cam.yaw) * R * 0.18;
    const near = [];
    if (game) for (const b of game.buildings) if (Math.hypot(b.x - ox, b.z - oz) < R + 12) near.push(b);
    const i0 = Math.floor((ox - R) / CELL), i1 = Math.ceil((ox + R) / CELL), j0 = Math.floor((oz - R) / CELL), j1 = Math.ceil((oz + R) / CELL);
    const fog = w.fog, biome = w.biome;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const h = ih(i, j, 1);
      const x = (i + ih(i, j, 2)) * CELL, z = (j + ih(i, j, 3)) * CELL;
      const d = Math.hypot(x - ox, z - oz);
      if (d > R) continue;
      const bi = clamp(Math.floor(z / BC), 0, BN - 1) * BN + clamp(Math.floor(x / BC), 0, BN - 1);
      const sp = SPEC[biome[bi]];
      if (!sp || fog[bi] < 110) continue;
      const clump = smoothstep(0.28, 0.6, noise2(x * 0.16, z * 0.16, 91) * 0.5 + 0.5);
      if (h > sp.d * (0.25 + 0.75 * clump)) continue;
      const y = w.heightAt(x, z);
      if (y < 0.4) continue;
      let blocked = false;
      for (const b of near) { const br = b.r || 2; if ((b.x - x) * (b.x - x) + (b.z - z) * (b.z - z) < br * br) { blocked = true; break; } }
      if (blocked) continue;
      const edge = smoothstep(R, R * 0.72, d) * fade;
      const t = ih(i, j, 4), v = ih(i, j, 5), rot = ih(i, j, 6) * 6.283;
      const patch = smoothstep(0.5, 0.68, noise2(x * 0.06, z * 0.06, 17) * 0.5 + 0.5);
      if (sp.flo && t < sp.fl * (0.3 + 2.2 * patch)) {
        const s = sp.s * (0.6 + 0.4 * v) * edge;
        this.put(this.flower, x, y, z, rot, s, s, sp.flo[(v * 97 | 0) % sp.flo.length], 1);
      } else if (sp.peb && t > 1 - sp.pb) {
        const s = (0.7 + 1.3 * v * v) * edge;
        this.put(this.pebble, x, y, z, rot, s, s, sp.peb[(v * 97 | 0) % sp.peb.length], 0.9 + 0.2 * h);
      } else {
        const s = sp.s * (0.7 + 0.5 * v) * edge;
        this.put(this.tuft, x, y, z, rot, s, s * (0.75 + 0.75 * ih(i, j, 7)), sp.tuft[(v * 97 | 0) % sp.tuft.length], 0.92 + 0.16 * h);
      }
    }
    for (const L of layers) {
      L.mesh.count = L.n; L.mesh.visible = L.n > 0;
      L.mesh.instanceMatrix.needsUpdate = true; L.mesh.instanceColor.needsUpdate = true;
    }
  }
}

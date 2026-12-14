// Terrain chunks, water, sky and lighting.
import * as THREE from 'three';
import { WORLD_SIZE } from './data.js';
import { HN, HC, BN, BC, BIOMES } from './world.js';
import { clamp, clamp01, lerp, smoothstep, noise2 } from './util.js';
import { uniforms as assetUniforms } from './assets.js';

export const env = {
  uFow: { value: null },
  uFowColor: { value: new THREE.Color(0.82, 0.9, 0.97) },
  uTime: assetUniforms.uTime,
  uWorld: { value: WORLD_SIZE },
  uHeight: { value: null },
  uSunDir: { value: new THREE.Vector3(0.4, 0.8, 0.3) },
  uSunColor: { value: new THREE.Color(1, 1, 1) },
  uSkyColor: { value: new THREE.Color(0.6, 0.85, 1) },
  uNight: { value: 0 },
};

const hex = (h) => new THREE.Color(h);
const PAL = {
  ocean: [hex('#e6d8a0'), hex('#cfc590'), hex('#9a8f84')],
  beach: [hex('#f8e6a8'), hex('#f2d98e'), hex('#b8a88a')],
  meadow: [hex('#8ee053'), hex('#74d24c'), hex('#9a9484')],
  forest: [hex('#62c148'), hex('#4fae42'), hex('#8f8a7c')],
  jungle: [hex('#43b545'), hex('#31a04c'), hex('#7f8a70')],
  desert: [hex('#f4cf82'), hex('#ebb968'), hex('#c89a6a')],
  swamp: [hex('#7fa04e'), hex('#6c8e52'), hex('#7a7a64')],
  snow: [hex('#f6f9ff'), hex('#e4eefa'), hex('#aab4c0')],
  mountain: [hex('#a59f98'), hex('#948f8c'), hex('#8a8580')],
  autumn: [hex('#cfc84e'), hex('#dcae42'), hex('#9a8f7c')],
  ember: [hex('#5e4a42'), hex('#4c3c3c'), hex('#3a3030')],
  shroom: [hex('#8f6fcc'), hex('#7380d4'), hex('#6a6088')],
  crystal: [hex('#a0e2dc'), hex('#bceaf2'), hex('#8aa8b8')],
  storm: [hex('#73907e'), hex('#62807c'), hex('#6a7078')],
  pine: [hex('#54ad64'), hex('#479f6a'), hex('#8a8c84')],
};
const PALI = BIOMES.map((b) => PAL[b]);
const DEEP = hex('#2f7896');
const WET = hex('#d9c88c');
const BANK = hex('#c9a468');

const NOISE_GLSL = `
float wo_hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); }
float wo_noise(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(wo_hash(i),wo_hash(i+vec2(1.,0.)),f.x), mix(wo_hash(i+vec2(0.,1.)),wo_hash(i+vec2(1.,1.)),f.x), f.y); }
vec3 wo_fow(vec3 col, vec3 wp, vec3 fowColor, sampler2D fowTex, float world, float time){
  float f = texture2D(fowTex, wp.xz / world).r;
  float n = wo_noise(wp.xz * 0.018 + vec2(time * 0.02, time * 0.013)) * 0.6 + wo_noise(wp.xz * 0.06 - vec2(time * 0.03, 0.0)) * 0.4;
  float puff = wo_noise(wp.xz * 0.19 + vec2(time * 0.04, -time * 0.025));
  float e = f + (n - 0.5) * 0.3 + (puff - 0.5) * 0.12;
  vec3 cloud = mix(fowColor, vec3(1.0), 0.45) * (0.9 + 0.12 * n + 0.05 * puff);
  // a soft shadow under the cloud bank, then the bank itself
  col *= 1.0 - 0.22 * (1.0 - smoothstep(0.42, 0.72, e));
  return mix(cloud, col, smoothstep(0.34, 0.48, e));
}`;

const CS = 32;                 // cells per chunk
const CW = CS * HC;            // chunk world size (128)
const CN = HN / CS;            // chunks per side (32)

export class Terrain {
  constructor(scene, world) {
    this.scene = scene;
    this.world = world;
    this.chunks = new Map();
    this.queue = [];
    this.group = new THREE.Group();
    scene.add(this.group);
    const fowTex = new THREE.DataTexture(world.fog, BN, BN, THREE.RedFormat, THREE.UnsignedByteType);
    fowTex.magFilter = fowTex.minFilter = THREE.LinearFilter;
    fowTex.needsUpdate = true;
    env.uFow.value = fowTex;
    this.fowTex = fowTex;
    this.heightData = new Uint8Array(HN * HN);
    const ht = new THREE.DataTexture(this.heightData, HN, HN, THREE.RedFormat, THREE.UnsignedByteType);
    ht.magFilter = ht.minFilter = THREE.LinearFilter;
    env.uHeight.value = ht;
    this.heightTex = ht;
    this.refreshHeightTex();
    const mat = new THREE.MeshLambertMaterial({ vertexColors: true });
    mat.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, { uFow: env.uFow, uFowColor: env.uFowColor, uTime: env.uTime, uWorld: env.uWorld });
      sh.vertexShader = sh.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vWPos;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vWPos;\nuniform sampler2D uFow;\nuniform vec3 uFowColor;\nuniform float uTime;\nuniform float uWorld;' + NOISE_GLSL)
        .replace('#include <color_fragment>', `#include <color_fragment>
          vec2 gp = vWPos.xz;
          float px = length(fwidth(gp));
          float dn = wo_noise(gp * 1.3) * 0.5 + wo_noise(gp * 0.21) * 0.5;
          diffuseColor.rgb *= 0.92 + 0.16 * dn;
          float grassy = smoothstep(0.04, 0.2, diffuseColor.g - max(diffuseColor.r, diffuseColor.b));
          // painted patches: crisp-edged light and dark blotches at two scales
          float n1 = wo_noise(gp * 0.34 + vec2(13.7, 4.1));
          float n2 = wo_noise(gp * 0.11 + vec2(2.3, 31.9));
          float n3 = wo_noise(gp * 0.9 + vec2(71.0, 9.0));
          float a1 = max(fwidth(n1) * 1.5, 0.012), a2 = max(fwidth(n2) * 1.5, 0.008), a3 = max(fwidth(n3) * 1.5, 0.02);
          float lightP = smoothstep(0.56 - a1, 0.56 + a1, n1);
          float darkP = smoothstep(0.6 - a2, 0.6 + a2, n2);
          float fleck = smoothstep(0.7 - a3, 0.7 + a3, n3) * (1.0 - smoothstep(0.05, 0.22, px));
          vec3 warm = mix(vec3(1.06, 1.05, 1.0), vec3(1.1, 1.13, 0.9), grassy);
          diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * warm, lightP * 0.75);
          diffuseColor.rgb *= 1.0 - darkP * mix(0.05, 0.1, grassy);
          diffuseColor.rgb *= 1.0 + fleck * mix(-0.06, 0.07, grassy);
          // little blade strokes in the grass, sand ripples elsewhere; both fade with distance
          float near = 1.0 - smoothstep(0.02, 0.07, px);
          if (near > 0.0) {
            vec2 q = gp * 2.6; vec2 id = floor(q); vec2 f = fract(q) - 0.5;
            float h = wo_hash(id);
            f += (vec2(wo_hash(id + 3.1), wo_hash(id + 7.7)) - 0.5) * 0.55;
            float lean = (h - 0.5) * 1.6;
            float d = abs(f.x - lean * f.y);
            float len = 0.1 + 0.16 * wo_hash(id + 1.7);
            float blade = (1.0 - smoothstep(0.025, 0.06, d)) * (1.0 - smoothstep(len - 0.04, len, abs(f.y))) * step(0.42, h);
            vec3 tip = diffuseColor.rgb * vec3(1.16, 1.2, 0.86) + vec3(0.01, 0.03, 0.0);
            vec3 root = diffuseColor.rgb * vec3(0.84, 0.9, 0.86);
            diffuseColor.rgb = mix(diffuseColor.rgb, h > 0.72 ? root : tip, blade * near * grassy * 0.8);
            float sandy = (1.0 - grassy) * smoothstep(0.1, 0.3, diffuseColor.r - diffuseColor.b);
            float rip = sin(gp.x * 2.3 + gp.y * 5.2 + wo_noise(gp * 0.5) * 7.0);
            diffuseColor.rgb *= 1.0 + smoothstep(0.55, 0.95, rip) * 0.05 * sandy * near;
          }
          float cs = wo_noise(gp * 0.006 + vec2(uTime * 0.012, uTime * 0.007));
          diffuseColor.rgb *= 1.0 - 0.16 * smoothstep(0.55, 0.8, cs);`)
        .replace('#include <opaque_fragment>', 'outgoingLight = wo_fow(outgoingLight, vWPos, uFowColor, uFow, uWorld, uTime);\n#include <opaque_fragment>');
    };
    this.material = mat;
  }

  refreshHeightTex() {
    const h = this.world.h, W = HN + 1, d = this.heightData;
    for (let j = 0; j < HN; j++) for (let i = 0; i < HN; i++) {
      d[j * HN + i] = clamp(Math.round((h[j * W + i] + 12) / 14 * 255), 0, 255);
    }
    this.heightTex.needsUpdate = true;
  }

  colorAt(x, z, y, slope, out) {
    const w = this.world;
    // bilinear blend of the four nearest biome cells
    const fx = clamp(x / BC - 0.5, 0, BN - 1.001), fz = clamp(z / BC - 0.5, 0, BN - 1.001);
    const i = Math.floor(fx), j = Math.floor(fz), u = fx - i, v = fz - j;
    const nz = noise2(x * 0.05, z * 0.05, 77) * 0.5 + 0.5;
    let r = 0, g = 0, b = 0, rr = 0, rg = 0, rb = 0;
    for (let k = 0; k < 4; k++) {
      const ii = i + (k & 1), jj = j + (k >> 1);
      const wgt = ((k & 1) ? u : 1 - u) * ((k >> 1) ? v : 1 - v);
      const p = PALI[w.biome[jj * BN + ii]];
      r += lerp(p[0].r, p[1].r, nz) * wgt; g += lerp(p[0].g, p[1].g, nz) * wgt; b += lerp(p[0].b, p[1].b, nz) * wgt;
      rr += p[2].r * wgt; rg += p[2].g * wgt; rb += p[2].b * wgt;
    }
    // rock on steep slopes
    // earthy banks low down, bare rock on steep slopes higher up
    const st = smoothstep(0.62, 1.05, slope) * smoothstep(0.6, 2.5, y);
    const hi = smoothstep(5, 14, y);
    rr = lerp(BANK.r, rr, hi); rg = lerp(BANK.g, rg, hi); rb = lerp(BANK.b, rb, hi);
    r = lerp(r, rr, st * lerp(0.7, 1, hi)); g = lerp(g, rg, st * lerp(0.7, 1, hi)); b = lerp(b, rb, st * lerp(0.7, 1, hi));
    // snow caps
    const sn = smoothstep(42, 50, y + nz * 4) * (1 - st * 0.6);
    r = lerp(r, 0.96, sn); g = lerp(g, 0.98, sn); b = lerp(b, 1.0, sn);
    // wet sand and seabed
    if (y < 0.5) {
      const wt = smoothstep(0.5, -0.1, y);
      r = lerp(r, WET.r, wt); g = lerp(g, WET.g, wt); b = lerp(b, WET.b, wt);
      const dp = smoothstep(-0.5, -9, y);
      r = lerp(r, DEEP.r, dp); g = lerp(g, DEEP.g, dp); b = lerp(b, DEEP.b, dp);
    }
    out[0] = r; out[1] = g; out[2] = b;
  }

  buildChunk(ci, cj) {
    const w = this.world, h = w.h, W = HN + 1;
    const n = CS + 1;
    const pos = new Float32Array(n * n * 3), nor = new Float32Array(n * n * 3), col = new Float32Array(n * n * 3);
    const c = [0, 0, 0];
    let minY = 1e9, maxY = -1e9;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const gi = ci * CS + i, gj = cj * CS + j;
      const y = h[gj * W + gi];
      const k = (j * n + i) * 3;
      const x = gi * HC, z = gj * HC;
      pos[k] = x; pos[k + 1] = y; pos[k + 2] = z;
      const l = h[gj * W + Math.max(0, gi - 1)], r = h[gj * W + Math.min(HN, gi + 1)];
      const d = h[Math.max(0, gj - 1) * W + gi], u = h[Math.min(HN, gj + 1) * W + gi];
      const nx = (l - r) / (2 * HC), nz = (d - u) / (2 * HC);
      const len = Math.hypot(nx, 1, nz);
      nor[k] = nx / len; nor[k + 1] = 1 / len; nor[k + 2] = nz / len;
      this.colorAt(x, z, y, Math.hypot(nx, nz), c);
      col[k] = c[0]; col[k + 1] = c[1]; col[k + 2] = c[2];
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
    if (!Terrain.index) {
      const idx = new Uint16Array(CS * CS * 6);
      let q = 0;
      for (let j = 0; j < CS; j++) for (let i = 0; i < CS; i++) {
        const a = j * n + i, b = a + 1, cc = a + n, d = cc + 1;
        idx[q++] = a; idx[q++] = cc; idx[q++] = b; idx[q++] = b; idx[q++] = cc; idx[q++] = d;
      }
      Terrain.index = new THREE.BufferAttribute(idx, 1);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    geo.setIndex(Terrain.index);
    const cx = (ci + 0.5) * CW, cz = (cj + 0.5) * CW;
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(cx, (minY + maxY) / 2, cz), Math.hypot(CW * 0.71, (maxY - minY) / 2));
    const mesh = new THREE.Mesh(geo, this.material);
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    this.group.add(mesh);
    return mesh;
  }

  // Rebuild chunks touched by terrain edits (flattening under buildings).
  applyDirty() {
    const w = this.world;
    if (!w.terrainDirty || !w.terrainDirty.length) return;
    for (const [x, z, r] of w.terrainDirty) {
      const i0 = clamp(Math.floor((x - r) / CW), 0, CN - 1), i1 = clamp(Math.floor((x + r) / CW), 0, CN - 1);
      const j0 = clamp(Math.floor((z - r) / CW), 0, CN - 1), j1 = clamp(Math.floor((z + r) / CW), 0, CN - 1);
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const key = j * CN + i;
        const m = this.chunks.get(key);
        if (m) { this.group.remove(m); m.geometry.dispose(); this.chunks.set(key, this.buildChunk(i, j)); }
      }
    }
    w.terrainDirty.length = 0;
    this.refreshHeightTex();
  }

  update(cx, cz, radius, budget = 3) {
    if (this.world.fogDirty) { this.fowTex.needsUpdate = true; this.world.fogDirty = false; }
    this.applyDirty();
    const i0 = clamp(Math.floor((cx - radius) / CW), 0, CN - 1), i1 = clamp(Math.floor((cx + radius) / CW), 0, CN - 1);
    const j0 = clamp(Math.floor((cz - radius) / CW), 0, CN - 1), j1 = clamp(Math.floor((cz + radius) / CW), 0, CN - 1);
    const need = [];
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const key = j * CN + i;
      const m = this.chunks.get(key);
      if (m) { m.userData.used = performance.now(); continue; }
      need.push([Math.hypot((i + 0.5) * CW - cx, (j + 0.5) * CW - cz), i, j, key]);
    }
    if (need.length) {
      need.sort((a, b) => a[0] - b[0]);
      for (let k = 0; k < Math.min(budget, need.length); k++) {
        const m = this.buildChunk(need[k][1], need[k][2]);
        m.userData.used = performance.now();
        this.chunks.set(need[k][3], m);
      }
    }
    if (this.chunks.size > 420) {
      const now = performance.now();
      for (const [key, m] of this.chunks) {
        if (now - m.userData.used > 20000) { this.group.remove(m); m.geometry.dispose(); this.chunks.delete(key); }
      }
    }
    return need.length;
  }
}

export class Water {
  constructor(scene) {
    const geo = new THREE.PlaneGeometry(1, 1, 1, 1);
    geo.rotateX(-Math.PI / 2);
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      fog: true,
      uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {}]),
      vertexShader: `
        varying vec3 vWPos;
        #include <fog_pars_vertex>
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWPos = wp.xyz;
          vec4 mvPosition = viewMatrix * wp;
          gl_Position = projectionMatrix * mvPosition;
          #include <fog_vertex>
        }`,
      fragmentShader: `
        varying vec3 vWPos;
        uniform sampler2D uHeight; uniform sampler2D uFow; uniform vec3 uFowColor;
        uniform float uTime; uniform float uWorld; uniform vec3 uSunDir; uniform vec3 uSunColor; uniform vec3 uSkyColor; uniform float uNight;
        #include <fog_pars_fragment>
        ${NOISE_GLSL}
        void main() {
          vec2 uv = vWPos.xz / uWorld;
          float edge = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0);
          float hgt = mix(-12.0, texture2D(uHeight, uv).r * 14.0 - 12.0, edge);
          float depth = -hgt;
          if (depth < -0.02) discard;
          vec2 p = vWPos.xz;
          float t = uTime;
          // layered ripples
          float w1 = wo_noise(p * 0.35 + vec2(t * 0.35, t * 0.2));
          float w2 = wo_noise(p * 0.9 - vec2(t * 0.3, -t * 0.45));
          float w3 = wo_noise(p * 0.08 + vec2(-t * 0.08, t * 0.05));
          float e = 0.35;
          float hx = wo_noise((p + vec2(e, 0.0)) * 0.35 + vec2(t * 0.35, t * 0.2)) - w1 + (wo_noise((p + vec2(e, 0.0)) * 0.9 - vec2(t * 0.3, -t * 0.45)) - w2) * 0.5;
          float hz = wo_noise((p + vec2(0.0, e)) * 0.35 + vec2(t * 0.35, t * 0.2)) - w1 + (wo_noise((p + vec2(0.0, e)) * 0.9 - vec2(t * 0.3, -t * 0.45)) - w2) * 0.5;
          vec3 n = normalize(vec3(-hx * 1.6, 1.0, -hz * 1.6));
          vec3 view = normalize(cameraPosition - vWPos);
          vec3 shallow = vec3(0.22, 0.90, 0.86);
          vec3 mid = vec3(0.08, 0.62, 0.90);
          vec3 deep = vec3(0.04, 0.34, 0.74);
          vec3 col = mix(shallow, mid, smoothstep(0.0, 2.6, depth));
          col = mix(col, deep, smoothstep(2.0, 11.0, depth));
          col *= 0.9 + 0.2 * w3;
          col *= mix(1.0, 0.42, uNight);
          float fres = pow(1.0 - max(dot(n, view), 0.0), 3.0);
          col = mix(col, uSkyColor, fres * 0.55);
          vec3 r = reflect(-view, n);
          float glint = pow(max(dot(r, uSunDir), 0.0), 180.0) * 1.4 + pow(max(dot(r, uSunDir), 0.0), 24.0) * 0.12;
          col += uSunColor * glint * (1.0 - uNight * 0.6);
          // caustic sparkle in the shallows
          float ca = smoothstep(0.72, 0.9, wo_noise(p * 1.7 + vec2(t * 0.5, -t * 0.4)) * 0.5 + wo_noise(p * 2.3 - vec2(t * 0.4, t * 0.3)) * 0.5);
          col += ca * 0.22 * smoothstep(3.5, 0.3, depth) * (1.0 - uNight * 0.7);
          // shore foam: animated bands hugging the coast
          float band = sin(depth * 5.0 - t * 1.6 + w1 * 3.0) * 0.5 + 0.5;
          float foam = smoothstep(0.55, 0.0, depth) * (0.55 + 0.45 * w2) + smoothstep(1.3, 0.2, depth) * smoothstep(0.75, 1.0, band) * 0.6;
          foam = clamp(foam, 0.0, 1.0) * edge;
          col = mix(col, vec3(1.0) * mix(1.0, 0.55, uNight), foam);
          float alpha = mix(0.5, 0.94, smoothstep(0.0, 3.0, depth));
          alpha = max(alpha, foam * 0.95);
          alpha *= smoothstep(-0.02, 0.06, depth);
          col = wo_fow(col, vWPos, uFowColor, uFow, uWorld, uTime);
          float fowv = texture2D(uFow, uv).r;
          alpha = mix(1.0, alpha, smoothstep(0.12, 0.62, fowv));
          gl_FragColor = vec4(col, alpha);
          #include <fog_fragment>
          #include <colorspace_fragment>
        }`,
    });
    Object.assign(mat.uniforms, {
      uHeight: env.uHeight, uFow: env.uFow, uFowColor: env.uFowColor, uTime: env.uTime, uWorld: env.uWorld,
      uSunDir: env.uSunDir, uSunColor: env.uSunColor, uSkyColor: env.uSkyColor, uNight: env.uNight,
    });
    this.mesh = new THREE.Mesh(geo, mat);
    this.mesh.scale.set(9000, 1, 9000);
    this.mesh.renderOrder = 2;
    this.mesh.frustumCulled = false;
    scene.add(this.mesh);
  }
  update(cx, cz) {
    this.mesh.position.set(cx, 0, cz);
  }
}

// Day / night cycle and lights.
const KEYS = [
  // t, sun colour, sun intensity, sky top (hemi), ground, horizon / fog, ambient intensity, night
  { t: 0.00, sun: '#ffb070', si: 1.6, sky: '#ffd6a8', gr: '#8a7a70', fog: '#ffd9b8', hi: 1.0, n: 0.25 },
  { t: 0.07, sun: '#fff0d0', si: 2.6, sky: '#bfe6ff', gr: '#a8b890', fog: '#c8ecff', hi: 1.25, n: 0 },
  { t: 0.30, sun: '#fff8e6', si: 3.0, sky: '#b0e0ff', gr: '#b0c090', fog: '#bfe8ff', hi: 1.3, n: 0 },
  { t: 0.52, sun: '#fff0d0', si: 2.6, sky: '#bfe2ff', gr: '#a8b890', fog: '#c8e8ff', hi: 1.25, n: 0 },
  { t: 0.60, sun: '#ff9a58', si: 1.8, sky: '#ffc6a0', gr: '#8a7068', fog: '#ffc8a8', hi: 1.0, n: 0.2 },
  { t: 0.66, sun: '#9a8ad8', si: 0.9, sky: '#6a78c8', gr: '#3a4068', fog: '#5a68a8', hi: 0.85, n: 0.75 },
  { t: 0.72, sun: '#8aa0ff', si: 0.75, sky: '#4a5cb0', gr: '#2a3058', fog: '#34427e', hi: 0.8, n: 1 },
  { t: 0.93, sun: '#8aa0ff', si: 0.75, sky: '#4a5cb0', gr: '#2a3058', fog: '#34427e', hi: 0.8, n: 1 },
  { t: 1.00, sun: '#ffb070', si: 1.6, sky: '#ffd6a8', gr: '#8a7a70', fog: '#ffd9b8', hi: 1.0, n: 0.25 },
];
for (const k of KEYS) { k.sunC = hex(k.sun); k.skyC = hex(k.sky); k.grC = hex(k.gr); k.fogC = hex(k.fog); }

export class Sky {
  constructor(scene) {
    this.scene = scene;
    this.sun = new THREE.DirectionalLight(0xffffff, 3);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.bias = -0.0006;
    this.sun.shadow.normalBias = 0.04;
    scene.add(this.sun);
    scene.add(this.sun.target);
    this.hemi = new THREE.HemisphereLight(0xbfe6ff, 0xa8b890, 1.2);
    scene.add(this.hemi);
    scene.fog = new THREE.Fog(0xbfe8ff, 300, 1200);
    scene.background = new THREE.Color(0xbfe8ff);
    this.night = 0;
    this.storm = 0; // 0..1 darkening during storms
    this.dim = 0; this.dimTarget = 0; // stage lighting for cinematics
    this.flash = 0;
  }
  // tod in [0,1): 0 dawn, 0.3 noon, 0.6 dusk, 0.66..0.93 night
  update(tod, target, zoom, dt) {
    let a = KEYS[0], b = KEYS[1];
    for (let i = 0; i < KEYS.length - 1; i++) if (tod >= KEYS[i].t && tod <= KEYS[i + 1].t) { a = KEYS[i]; b = KEYS[i + 1]; break; }
    const f = clamp01((tod - a.t) / Math.max(1e-5, b.t - a.t));
    const st = this.storm;
    this.dim += (this.dimTarget - this.dim) * Math.min(1, dt * 3.5); this.dimTarget = 0;
    const dm = 1 - this.dim * 0.62;
    this.sun.color.copy(a.sunC).lerp(b.sunC, f);
    this.sun.intensity = lerp(a.si, b.si, f) * (1 - st * 0.55) * dm + this.flash * 6;
    this.hemi.color.copy(a.skyC).lerp(b.skyC, f);
    this.hemi.groundColor.copy(a.grC).lerp(b.grC, f);
    this.hemi.intensity = lerp(a.hi, b.hi, f) * (1 - st * 0.25) * dm + this.flash * 2;
    const fogC = this.scene.fog.color.copy(a.fogC).lerp(b.fogC, f);
    fogC.lerp(new THREE.Color(0x66707c), st * 0.6);
    if (this.flash > 0) fogC.lerp(new THREE.Color(0xffffff), Math.min(1, this.flash));
    this.scene.background.copy(fogC);
    this.night = lerp(a.n, b.n, f);
    env.uNight.value = this.night;
    env.uFowColor.value.copy(fogC).lerp(new THREE.Color(1, 1, 1), 0.35 * (1 - this.night));
    env.uSkyColor.value.copy(fogC);
    env.uSunColor.value.copy(this.sun.color);
    assetUniforms.uGlow.value = 1.1 + this.night * 1.3;
    assetUniforms.uRim.value.copy(this.hemi.color).multiplyScalar(0.8);
    // sun path: rises in the east, arcs over, a soft moon at night
    let ang, elev;
    if (tod < 0.63) { ang = tod / 0.63 * Math.PI; elev = Math.sin(ang) * 0.95 + 0.16; }
    else { ang = (tod - 0.63) / 0.37 * Math.PI; elev = Math.sin(ang) * 0.6 + 0.45; }
    const dir = new THREE.Vector3(Math.cos(ang) * 0.8, elev, 0.45).normalize();
    env.uSunDir.value.copy(dir);
    const S = clamp(zoom * 1.15, 14, 300);
    const cam = this.sun.shadow.camera;
    if (Math.abs(cam.right - S) > 0.5) {
      cam.left = -S; cam.right = S; cam.top = S; cam.bottom = -S;
      cam.near = 10; cam.far = 1400;
      cam.updateProjectionMatrix();
    }
    this.sun.target.position.copy(target);
    this.sun.position.copy(target).addScaledVector(dir, 600);
    this.scene.fog.near = Math.max(120, zoom * 2.2);
    this.scene.fog.far = Math.max(520, zoom * 6.5 + 300);
    if (this.flash > 0) this.flash = Math.max(0, this.flash - dt * 4);
  }
}

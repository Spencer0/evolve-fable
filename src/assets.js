// Model loading. Blender packs (.glb) are converted into lightweight
// templates: every named part becomes one mesh with baked vertex colours and a
// glow attribute, all sharing a handful of materials.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export const PACKS = ['chars', 'mobs', 'nature', 'props', 'bld_a', 'bld_b', 'bld_c'];
export const MODELS = {};
export const uniforms = {
  uTime: { value: 0 },
  uGlow: { value: 1.2 },
  uRim: { value: new THREE.Color(0.55, 0.75, 1.0) },
  uWind: { value: 1 },
};

function patch(mat, opts = {}) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = uniforms.uTime;
    sh.uniforms.uGlow = uniforms.uGlow;
    sh.uniforms.uRim = uniforms.uRim;
    sh.uniforms.uWind = uniforms.uWind;
    if (opts.flash) sh.uniforms.uFlash = opts.flash;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float glow;\nvarying float vGlow;\nuniform float uTime;\nuniform float uWind;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vGlow = glow;
        ${opts.wind ? `
        #ifdef USE_INSTANCING
          vec4 wp0 = instanceMatrix * vec4(transformed, 1.0);
          float sway = max(0.0, transformed.y - 0.5) * uWind;
          float ph = wp0.x * 0.33 + wp0.z * 0.27 + uTime * 1.7;
          transformed.x += sin(ph) * 0.03 * sway;
          transformed.z += cos(ph * 0.83 + 1.3) * 0.026 * sway;
        #endif` : ''}`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying float vGlow;\nuniform float uGlow;\nuniform vec3 uRim;' + (opts.flash ? '\nuniform vec4 uFlash;' : ''))
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n totalEmissiveRadiance += vColor.rgb * vGlow * uGlow; diffuseColor.rgb *= (1.0 - vGlow * 0.6);')
      .replace('#include <opaque_fragment>', `
        float rim = pow(1.0 - saturate(dot(normalize(vNormal), normalize(vViewPosition))), 3.0);
        outgoingLight += rim * uRim * 0.22 * (0.4 + diffuseColor.rgb);
        ${opts.flash ? 'outgoingLight = mix(outgoingLight, uFlash.rgb, uFlash.a);' : ''}
        #include <opaque_fragment>`);
  };
  mat.customProgramCacheKey = () => 'wo' + (opts.wind ? 'w' : '') + (opts.flash ? 'f' : '');
  return mat;
}

export const MAT = {
  entity: patch(new THREE.MeshLambertMaterial({ vertexColors: true })),
  node: patch(new THREE.MeshLambertMaterial({ vertexColors: true }), { wind: true }),
  ghostOk: new THREE.MeshBasicMaterial({ color: 0x66ff88, transparent: true, opacity: 0.45, depthWrite: false }),
  ghostBad: new THREE.MeshBasicMaterial({ color: 0xff5555, transparent: true, opacity: 0.45, depthWrite: false }),
};
const tintCache = new Map();
export function tintedMaterial(hex) {
  let m = tintCache.get(hex);
  if (!m) {
    m = patch(new THREE.MeshLambertMaterial({ vertexColors: true, color: hex }));
    tintCache.set(hex, m);
  }
  return m;
}
// Per-entity material with a flash uniform (white-out for evolution, hit flashes).
export function flashMaterial() {
  const flash = { value: new THREE.Vector4(1, 1, 1, 0) };
  const m = patch(new THREE.MeshLambertMaterial({ vertexColors: true }), { flash });
  m.userData.flash = flash;
  return m;
}

const cleanName = (n) => (n || '').replace(/\.\d{3,}$/, '');

function bake(prims, owner) {
  let vcount = 0, icount = 0;
  for (const p of prims) {
    vcount += p.geometry.attributes.position.count;
    icount += p.geometry.index ? p.geometry.index.count : p.geometry.attributes.position.count;
  }
  const pos = new Float32Array(vcount * 3), nor = new Float32Array(vcount * 3);
  const col = new Float32Array(vcount * 3), glow = new Float32Array(vcount);
  const idx = vcount > 65535 ? new Uint32Array(icount) : new Uint16Array(icount);
  let vo = 0, io = 0;
  const v = new THREE.Vector3(), nm = new THREE.Matrix3();
  for (const p of prims) {
    const g = p.geometry;
    const pa = g.attributes.position, na = g.attributes.normal;
    const local = p !== owner;
    if (local) { p.updateMatrix(); nm.getNormalMatrix(p.matrix); }
    const m = p.material;
    const c = m.color || new THREE.Color(1, 1, 1);
    const em = m.emissive && (m.emissive.r + m.emissive.g + m.emissive.b) > 0.001 ? 1 : 0;
    const cc = em ? m.emissive : c;
    for (let i = 0; i < pa.count; i++) {
      v.fromBufferAttribute(pa, i);
      if (local) v.applyMatrix4(p.matrix);
      pos[(vo + i) * 3] = v.x; pos[(vo + i) * 3 + 1] = v.y; pos[(vo + i) * 3 + 2] = v.z;
      if (na) {
        v.fromBufferAttribute(na, i);
        if (local) v.applyMatrix3(nm).normalize();
        nor[(vo + i) * 3] = v.x; nor[(vo + i) * 3 + 1] = v.y; nor[(vo + i) * 3 + 2] = v.z;
      }
      col[(vo + i) * 3] = cc.r; col[(vo + i) * 3 + 1] = cc.g; col[(vo + i) * 3 + 2] = cc.b;
      glow[vo + i] = em;
    }
    if (g.index) for (let i = 0; i < g.index.count; i++) idx[io++] = g.index.getX(i) + vo;
    else for (let i = 0; i < pa.count; i++) idx[io++] = vo + i;
    vo += pa.count;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  out.setAttribute('color', new THREE.BufferAttribute(col, 3));
  out.setAttribute('glow', new THREE.BufferAttribute(glow, 1));
  out.setIndex(new THREE.BufferAttribute(idx, 1));
  return out;
}

function convert(src) {
  const name = cleanName(src.userData.name || src.name);
  const prims = [];
  if (src.isMesh) prims.push(src);
  else for (const c of src.children) if (c.isMesh && !c.userData.name) prims.push(c);
  let out;
  if (prims.length) {
    out = new THREE.Mesh(bake(prims, src), MAT.entity);
    out.castShadow = true;
    out.receiveShadow = true;
  } else out = new THREE.Group();
  out.name = name;
  out.position.copy(src.position);
  out.quaternion.copy(src.quaternion);
  out.scale.copy(src.scale);
  for (const c of src.children) if (!prims.includes(c)) out.add(convert(c));
  return out;
}

// Merge a template into one geometry in root space (for instancing / icons).
function flatten(root, filter) {
  root.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const parts = [];
  root.traverse((o) => {
    if (o.isMesh && (!filter || filter(o))) parts.push(o);
  });
  if (!parts.length) return null;
  let vcount = 0, icount = 0;
  for (const p of parts) { vcount += p.geometry.attributes.position.count; icount += p.geometry.index.count; }
  const pos = new Float32Array(vcount * 3), nor = new Float32Array(vcount * 3);
  const col = new Float32Array(vcount * 3), glow = new Float32Array(vcount);
  const idx = vcount > 65535 ? new Uint32Array(icount) : new Uint16Array(icount);
  let vo = 0, io = 0;
  const v = new THREE.Vector3(), m = new THREE.Matrix4(), nm = new THREE.Matrix3();
  for (const p of parts) {
    m.multiplyMatrices(inv, p.matrixWorld);
    nm.getNormalMatrix(m);
    const g = p.geometry, pa = g.attributes.position, na = g.attributes.normal;
    for (let i = 0; i < pa.count; i++) {
      v.fromBufferAttribute(pa, i).applyMatrix4(m);
      pos[(vo + i) * 3] = v.x; pos[(vo + i) * 3 + 1] = v.y; pos[(vo + i) * 3 + 2] = v.z;
      v.fromBufferAttribute(na, i).applyMatrix3(nm).normalize();
      nor[(vo + i) * 3] = v.x; nor[(vo + i) * 3 + 1] = v.y; nor[(vo + i) * 3 + 2] = v.z;
    }
    col.set(g.attributes.color.array, vo * 3);
    glow.set(g.attributes.glow.array, vo);
    for (let i = 0; i < g.index.count; i++) idx[io++] = g.index.getX(i) + vo;
    vo += pa.count;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  out.setAttribute('color', new THREE.BufferAttribute(col, 3));
  out.setAttribute('glow', new THREE.BufferAttribute(glow, 1));
  out.setIndex(new THREE.BufferAttribute(idx, 1));
  out.computeBoundingSphere();
  out.computeBoundingBox();
  return out;
}

function register(name, root) {
  root.position.set(0, 0, 0);
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(root);
  const size = new THREE.Vector3();
  box.getSize(size);
  MODELS[name] = { name, root, height: box.max.y, radius: Math.max(size.x, size.z) / 2, box, flat: null, flatNoBerries: null };
}

function placeholder(name) {
  const g = new THREE.Group();
  g.name = name;
  const isB = name.startsWith('bld_'), isT = name.startsWith('tree_');
  const h = isB ? 3 : isT ? 5 : name.startsWith('char_') ? 1 : 0.6;
  const geo = isB ? new THREE.BoxGeometry(h, h, h) : new THREE.ConeGeometry(h * 0.3, h, 8);
  geo.translate(0, h / 2, 0);
  const n = geo.attributes.position.count;
  const col = new Float32Array(n * 3);
  let hsh = 0;
  for (let i = 0; i < name.length; i++) hsh = (hsh * 31 + name.charCodeAt(i)) | 0;
  const c = new THREE.Color().setHSL(((hsh >>> 0) % 360) / 360, 0.6, 0.55);
  for (let i = 0; i < n; i++) { col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b; }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  geo.setAttribute('glow', new THREE.BufferAttribute(new Float32Array(n), 1));
  const m = new THREE.Mesh(geo, MAT.entity);
  m.name = isB ? 'p00_main' : 'body';
  m.castShadow = true;
  g.add(m);
  register(name, g);
  MODELS[name].placeholder = true;
  return MODELS[name];
}

export function getModel(name) {
  return MODELS[name] || placeholder(name);
}
export function hasModel(name) {
  return !!MODELS[name] && !MODELS[name].placeholder;
}
// A fresh instance of a model (shared geometry, own transforms).
export function instance(name) {
  return getModel(name).root.clone(true);
}
export function flatGeometry(name, noBerries = false) {
  const m = getModel(name);
  if (noBerries) {
    if (!m.flatNoBerries) m.flatNoBerries = flatten(m.root, (o) => o.name !== 'berries') || flatGeometry(name);
    return m.flatNoBerries;
  }
  if (!m.flat) m.flat = flatten(m.root);
  return m.flat;
}

export async function loadAssets(onProgress) {
  const loader = new GLTFLoader();
  let done = 0;
  await Promise.all(PACKS.map(async (p) => {
    try {
      const gltf = await loader.loadAsync(`assets/models/${p}.glb`);
      for (const child of [...gltf.scene.children]) {
        const name = child.userData.name || child.name;
        register(name, convert(child));
      }
    } catch (e) {
      console.warn('pack missing', p, e && e.message);
    }
    done++;
    if (onProgress) onProgress(done / PACKS.length);
  }));
}

// ------------------------------------------------------------------ icons --
// Models rendered once into small canvases, used by the 2D interface.
let iconRenderer = null, iconScene, iconCam, iconTarget;
const icons = new Map();
export function initIcons(renderer) {
  iconRenderer = renderer;
  iconScene = new THREE.Scene();
  iconScene.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 1.5));
  const d = new THREE.DirectionalLight(0xffffff, 2.2);
  d.position.set(2, 4, 3);
  iconScene.add(d);
  iconCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 100);
}
export function icon(name, size = 96) {
  const key = name + '@' + size;
  let cv = icons.get(key);
  if (cv) return cv;
  cv = document.createElement('canvas');
  cv.width = cv.height = size;
  icons.set(key, cv);
  if (!iconRenderer) return cv;
  const model = getModel(name);
  const obj = model.root.clone(true);
  obj.traverse((o) => { if (o.name && o.name.startsWith('hero_')) o.visible = false; });
  const box = model.box;
  const c = new THREE.Vector3(), s = new THREE.Vector3();
  box.getCenter(c); box.getSize(s);
  const R = Math.max(s.x, s.y, s.z) * 0.62 + 0.001;
  obj.position.sub(c);
  const holder = new THREE.Group();
  holder.add(obj);
  holder.rotation.y = name.startsWith('tool_') ? 0.5 : -0.6;
  iconScene.add(holder);
  iconCam.left = -R; iconCam.right = R; iconCam.top = R; iconCam.bottom = -R;
  iconCam.position.set(0, R * 1.3, R * 3);
  iconCam.lookAt(0, 0, 0);
  iconCam.updateProjectionMatrix();
  const S = size * 2;
  if (!iconTarget || iconTarget.width !== S) iconTarget = new THREE.WebGLRenderTarget(S, S, { samples: 4 });
  const prevTarget = iconRenderer.getRenderTarget();
  const prevClear = new THREE.Color();
  iconRenderer.getClearColor(prevClear);
  const prevAlpha = iconRenderer.getClearAlpha();
  const prevShadow = iconRenderer.shadowMap.enabled;
  iconRenderer.shadowMap.enabled = false;
  iconRenderer.setRenderTarget(iconTarget);
  iconRenderer.setClearColor(0x000000, 0);
  iconRenderer.clear();
  iconRenderer.render(iconScene, iconCam);
  const px = new Uint8Array(S * S * 4);
  iconRenderer.readRenderTargetPixels(iconTarget, 0, 0, S, S, px);
  iconRenderer.setRenderTarget(prevTarget);
  iconRenderer.setClearColor(prevClear, prevAlpha);
  iconRenderer.shadowMap.enabled = prevShadow;
  iconScene.remove(holder);
  // flip Y and convert linear -> sRGB, then downsample
  const tmp = document.createElement('canvas');
  tmp.width = tmp.height = S;
  const tctx = tmp.getContext('2d');
  const img = tctx.createImageData(S, S);
  const toS = (v) => { v /= 255; return Math.round((v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - 0.055) * 255); };
  const lut = new Uint8Array(256);
  for (let i = 0; i < 256; i++) lut[i] = toS(i);
  for (let y = 0; y < S; y++) {
    const src = (S - 1 - y) * S * 4, dst = y * S * 4;
    for (let x = 0; x < S * 4; x += 4) {
      const a = px[src + x + 3];
      // un-premultiply
      const k = a > 0 ? 255 / a : 0;
      img.data[dst + x] = lut[Math.min(255, Math.round(px[src + x] * k))];
      img.data[dst + x + 1] = lut[Math.min(255, Math.round(px[src + x + 1] * k))];
      img.data[dst + x + 2] = lut[Math.min(255, Math.round(px[src + x + 2] * k))];
      img.data[dst + x + 3] = a;
    }
  }
  tctx.putImageData(img, 0, 0);
  const ctx = cv.getContext('2d');
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(tmp, 0, 0, size, size);
  return cv;
}

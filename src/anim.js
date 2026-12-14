// Procedural animation for part-based rigs. Models are rigid named parts
// (body, head, armL, legFR, tail, wingL, seg1 ...); poses are computed from
// the entity's animation name and timers, then eased towards.
import { clamp, clamp01, lerp, damp, ease, TAU } from './util.js';

export function makeRig(root) {
  const rig = { root, parts: {}, legs: [], segs: [], spins: [], rolls: [], bobs: [], hero: [], rest: new Map(), biped: false };
  root.traverse((o) => {
    if (o === root) return;
    const n = o.name;
    rig.rest.set(o, { x: o.position.x, y: o.position.y, z: o.position.z });
    if (/^(body|head|armL|armR|legL|legR|tail|wingL|wingR|handR|carry|jaw)$/.test(n)) rig.parts[n] = o;
    if (/^leg/.test(n)) rig.legs.push(o);
    if (/^seg\d/.test(n)) rig.segs.push(o);
    if (/spin/.test(n)) rig.spins.push(o);
    else if (/roll/.test(n)) rig.rolls.push(o);
    else if (/bob/.test(n)) rig.bobs.push(o);
    if (/^hero_/.test(n)) rig.hero.push(o);
  });
  rig.biped = !!(rig.parts.legL && rig.parts.legR);
  rig.legs.sort((a, b) => (a.name < b.name ? -1 : 1));
  rig.segs.sort((a, b) => (a.name < b.name ? -1 : 1));
  // target pose storage
  rig.pose = {};
  return rig;
}

function setRot(o, x, y, z, k, dt) {
  if (!o) return;
  o.rotation.x = damp(o.rotation.x, x, k, dt);
  o.rotation.y = damp(o.rotation.y, y, k, dt);
  o.rotation.z = damp(o.rotation.z, z, k, dt);
}

// e: { anim, animT, phase, speedNow, atkT, hitT, deadT, carry, seed }
// Returns true when an "impact" moment passes (chop hits, hammer strikes).
export function animate(rig, e, dt, time) {
  const P = rig.parts;
  const t = e.animT || 0;
  const s = (e.seed || 0) * 6.283;
  const k = 16; // easing rate
  let impact = false;
  const root = rig.root;
  let rootRX = 0, rootRZ = 0, rootY = 0, rootRY = 0;
  let bodyRX = 0, bodyRY = 0, bodyRZ = 0, bodyY = 0;
  let headRX = 0, headRY = 0, headRZ = 0;
  let aLX = 0, aLZ = 0, aRX = 0, aRZ = 0, aLY = 0, aRY = 0;
  let lLX = 0, lRX = 0;
  let tailRX = 0, tailRY = 0;
  const anim = e.anim || 'idle';
  const breathe = Math.sin(time * 2.1 + s);

  if (rig.biped) {
    const arms = P.armL && P.armR;
    switch (anim) {
      case 'walk': case 'run': case 'carry': case 'flee': {
        const ph = (e.phase || 0);
        const sw = Math.sin(ph), amp = anim === 'walk' || anim === 'carry' ? 0.75 : 1.0;
        lLX = -sw * amp; lRX = sw * amp;
        aLX = sw * amp * 0.8; aRX = -sw * amp * 0.8;
        bodyY = Math.abs(Math.cos(ph)) * 0.06;
        bodyRX = anim === 'run' || anim === 'flee' ? 0.22 : 0.1;
        bodyRZ = Math.sin(ph) * 0.05;
        headRX = -0.05;
        tailRY = Math.sin(ph) * 0.4; tailRX = 0.2;
        if (anim === 'flee') { aLX = -2.7 + Math.sin(ph * 2) * 0.3; aRX = -2.7 - Math.sin(ph * 2) * 0.3; }
        break;
      }
      case 'swim': {
        const ph = time * 5 + s;
        bodyRX = 1.15; headRX = -0.9;
        aLX = -1.6 + Math.sin(ph) * 1.0; aRX = -1.6 - Math.sin(ph) * 1.0;
        lLX = 0.9 + Math.sin(ph * 1.5) * 0.5; lRX = 0.9 - Math.sin(ph * 1.5) * 0.5;
        rootY = Math.sin(time * 3 + s) * 0.03;
        tailRX = -0.8;
        break;
      }
      case 'forage': {
        const ph = t * 5;
        bodyRX = 0.65 + Math.sin(ph * 0.5) * 0.06; headRX = 0.15;
        aLX = -1.1 + Math.sin(ph) * 0.55; aRX = -1.1 - Math.sin(ph) * 0.55;
        tailRX = -0.5; tailRY = Math.sin(ph * 0.5) * 0.3;
        if (Math.floor(ph / TAU) !== Math.floor((ph - dt * 5) / TAU)) impact = true;
        break;
      }
      case 'dig': {
        const ph = t * 11;
        bodyRX = 0.8; headRX = 0.1; bodyY = -0.02 + Math.sin(ph) * 0.01;
        aLX = -0.9 + Math.sin(ph) * 0.7; aRX = -0.9 - Math.sin(ph) * 0.7;
        tailRX = -0.7; tailRY = Math.sin(ph * 0.3) * 0.5;
        if (Math.floor(ph / TAU) !== Math.floor((ph - dt * 11) / TAU)) impact = true;
        break;
      }
      case 'chop': case 'mine': case 'build': case 'craft': {
        const rate = anim === 'build' || anim === 'craft' ? 1.7 : 1.15;
        const c = (t * rate) % 1;
        // wind up (0..0.55), strike (0.55..0.7), recover
        let a;
        if (c < 0.55) a = lerp(-0.2, -2.7, ease.inOut(c / 0.55));
        else if (c < 0.7) a = lerp(-2.7, 0.15, ease.inCubic((c - 0.55) / 0.15));
        else a = lerp(0.15, -0.2, (c - 0.7) / 0.3);
        aRX = a; aRZ = 0.12;
        aLX = anim === 'mine' ? a * 0.9 : -0.5 + a * 0.15;
        bodyRX = 0.1 + (a + 1.2) * 0.14; bodyRY = (a + 1.2) * -0.12;
        headRX = 0.05;
        const pc = ((t - dt) * rate) % 1;
        if (pc < 0.7 && c >= 0.7) impact = true;
        if (pc > c && c < 0.7 && pc >= 0.7) impact = true;
        break;
      }
      case 'push': {
        const ph = t * 4;
        bodyRX = 0.5 + Math.sin(ph) * 0.12; aLX = -1.5; aRX = -1.5;
        lLX = 0.5; lRX = -0.3 + Math.sin(ph) * 0.2; headRX = -0.2;
        if (Math.floor(ph / TAU) !== Math.floor((ph - dt * 4) / TAU)) impact = true;
        break;
      }
      case 'fish': {
        bodyRX = 0.25; aRX = -1.9 + Math.sin(t * 1.2) * 0.15; aLX = -0.4; headRX = 0.25;
        const c = (t * 0.45) % 1;
        if (c > 0.85) { aRX = lerp(-1.9, -0.2, (c - 0.85) / 0.15); bodyRX = 0.55; }
        const pc = ((t - dt) * 0.45) % 1;
        if (pc > c) impact = true;
        break;
      }
      case 'climb': {
        const ph = t * 7;
        bodyRX = -0.15; headRX = -0.5;
        aLX = -2.6 + Math.sin(ph) * 0.5; aRX = -2.6 - Math.sin(ph) * 0.5;
        lLX = -0.9 - Math.sin(ph) * 0.5; lRX = -0.9 + Math.sin(ph) * 0.5;
        tailRX = 0.6; tailRY = Math.sin(ph * 0.5) * 0.6;
        break;
      }
      case 'sit': case 'study': {
        lLX = -1.5; lRX = -1.5; bodyY = -0.42; bodyRX = 0.08;
        if (anim === 'study') {
          aRX = -2.35; aRZ = -0.5; headRZ = Math.sin(time * 0.8 + s) * 0.14; headRX = -0.12 + Math.sin(time * 0.5 + s) * 0.1;
          aLX = -0.5;
        } else { aLX = -0.6; aRX = -0.6; headRY = Math.sin(time * 0.6 + s) * 0.5; }
        tailRY = Math.sin(time * 1.2 + s) * 0.4;
        break;
      }
      case 'cook': {
        const ph = t * 4;
        bodyRX = 0.3; aRX = -1.3 + Math.sin(ph) * 0.25; aRZ = Math.cos(ph) * 0.3; aLX = -0.3; headRX = 0.2;
        break;
      }
      case 'art': {
        const ph = t * 6;
        aRX = -1.7 + Math.sin(ph) * 0.35; aRZ = Math.sin(ph * 0.5) * 0.4; aLX = -0.4;
        bodyRY = Math.sin(ph * 0.25) * 0.2; headRZ = Math.sin(ph * 0.5) * 0.15;
        break;
      }
      case 'dance': {
        const ph = t * 7;
        bodyY = Math.abs(Math.sin(ph)) * 0.12; rootRY = Math.sin(t * 1.6) * 0.9;
        aLX = -2.6 + Math.sin(ph) * 0.5; aRX = -2.6 - Math.sin(ph) * 0.5; aLZ = 0.4; aRZ = -0.4;
        lLX = Math.sin(ph) * 0.5; lRX = -Math.sin(ph) * 0.5; headRZ = Math.sin(ph) * 0.2;
        tailRY = Math.sin(ph) * 0.8;
        break;
      }
      case 'cheer': {
        const ph = t * 9;
        rootY = Math.abs(Math.sin(ph * 0.5)) * 0.25;
        aLX = -2.9; aRX = -2.9; aLZ = 0.35 + Math.sin(ph) * 0.2; aRZ = -0.35 - Math.sin(ph) * 0.2; headRX = -0.3;
        break;
      }
      case 'look': {
        bodyRX = 0.35; headRZ = Math.sin(t * 2.4) * 0.3; headRX = 0.1;
        aRX = -2.3; aRZ = -0.45; aLX = -0.3;
        tailRY = Math.sin(t * 3) * 0.5;
        break;
      }
      case 'guard': {
        headRY = Math.sin(time * 0.7 + s) * 0.7; bodyY = breathe * 0.006;
        aRX = -0.35; aLX = 0.05;
        tailRY = Math.sin(time + s) * 0.2;
        break;
      }
      case 'hurt': { bodyRX = -0.35; headRX = -0.3; aLX = -0.8; aRX = -0.8; aLZ = 0.6; aRZ = -0.6; break; }
      case 'born': {
        rootY = Math.abs(Math.sin(t * 6)) * 0.2 * Math.max(0, 1 - t / 2); aLX = -2.8; aRX = -2.8; break;
      }
      default: { // idle
        bodyY = breathe * 0.008;
        headRY = Math.sin(time * 0.5 + s * 1.7) * 0.45; headRX = Math.sin(time * 0.33 + s) * 0.08;
        aLX = breathe * 0.04; aRX = -breathe * 0.04;
        tailRY = Math.sin(time * 1.4 + s) * 0.35;
      }
    }
    if (e.carry && (anim === 'walk' || anim === 'carry' || anim === 'idle' || anim === 'run')) {
      aLX = -2.9 + Math.sin((e.phase || 0) * 2) * 0.05; aRX = -2.9 - Math.sin((e.phase || 0) * 2) * 0.05; aLZ = 0.25; aRZ = -0.25;
    }
    // attack swing overlays everything
    if (e.atkT > 0 && e.atkT < 1) {
      const a = e.atkT;
      const sw = a < 0.4 ? lerp(-0.3, -2.9, ease.outCubic(a / 0.4)) : a < 0.6 ? lerp(-2.9, 0.4, (a - 0.4) / 0.2) : lerp(0.4, -0.3, (a - 0.6) / 0.4);
      aRX = sw; aRZ = 0.1; bodyRX = a > 0.4 && a < 0.7 ? 0.35 : -0.1; aLX = -0.8;
      lLX = -0.4; lRX = 0.4;
    }
    if (e.hitT > 0) { bodyRX = -0.4 * e.hitT; headRX = -0.3 * e.hitT; }
    setRot(P.body, bodyRX, bodyRY, bodyRZ, k, dt);
    if (P.body) { const r = rig.rest.get(P.body); P.body.position.y = damp(P.body.position.y, r.y + bodyY * (rig.scaleH || 1), k, dt); }
    setRot(P.head, headRX, headRY, headRZ, k, dt);
    if (arms) { setRot(P.armL, aLX, aLY, aLZ, k, dt); setRot(P.armR, aRX, aRY, aRZ, k, dt); }
    setRot(P.legL, lLX, 0, 0, k, dt); setRot(P.legR, lRX, 0, 0, k, dt);
    setRot(P.tail, tailRX, tailRY, 0, k * 0.6, dt);
  } else {
    // creatures: any number of legs, optional wings, snake segments
    const moving = anim === 'walk' || anim === 'run' || anim === 'flee';
    const ph = e.phase || 0;
    let headRX2 = 0, headRY2 = 0;
    if (moving) {
      bodyY = Math.abs(Math.sin(ph)) * 0.04; bodyRX = Math.sin(ph * 2) * 0.03;
      headRX2 = Math.sin(ph) * 0.06; tailRY = Math.sin(ph) * 0.4;
    } else {
      bodyY = breathe * 0.01;
      headRY2 = Math.sin(time * 0.6 + s) * 0.4; headRX2 = anim === 'graze' ? 0.6 + Math.sin(time * 3) * 0.05 : Math.sin(time * 0.4 + s) * 0.08;
      tailRY = Math.sin(time * 1.6 + s) * 0.3;
    }
    for (let i = 0; i < rig.legs.length; i++) {
      const lg = rig.legs[i];
      const off = (i % 2 === 0 ? 0 : Math.PI) + (i >> 1) * 1.2;
      const tx = moving ? Math.sin(ph + off) * 0.6 : 0;
      lg.rotation.x = damp(lg.rotation.x, tx, k, dt);
    }
    if (e.atkT > 0 && e.atkT < 1) {
      const a = e.atkT;
      headRX2 = a < 0.45 ? -0.5 * (a / 0.45) : lerp(-0.5, 0.5, clamp01((a - 0.45) / 0.15));
      bodyRX = a > 0.45 && a < 0.75 ? 0.18 : -0.1;
    }
    if (e.hitT > 0) { bodyRX = -0.25 * e.hitT; }
    if (P.wingL && P.wingR) {
      const fl = Math.sin(time * (e.gliding ? 3 : 11) + s) * (e.gliding ? 0.15 : 0.7);
      P.wingL.rotation.z = fl; P.wingR.rotation.z = -fl;
    }
    if (rig.segs.length) {
      const sp = moving ? 7 : 2, amp = moving ? 0.45 : 0.2;
      for (let i = 0; i < rig.segs.length; i++) rig.segs[i].rotation.y = Math.sin(time * sp - i * 0.9 + s) * amp;
      if (P.body) P.body.rotation.y = Math.sin(time * sp + 0.9 + s) * amp * 0.5;
    }
    if (P.body) {
      const r = rig.rest.get(P.body);
      P.body.position.y = damp(P.body.position.y, r.y + bodyY * (rig.scaleH || 1), k, dt);
      if (!rig.segs.length) setRot(P.body, bodyRX, 0, 0, k, dt);
    }
    setRot(P.head, headRX2, headRY2, 0, k, dt);
    setRot(P.tail, 0, tailRY, 0, k * 0.6, dt);
    if (P.armL && P.armR) { // crab claws / wraith arms
      P.armL.rotation.x = damp(P.armL.rotation.x, e.atkT > 0 && e.atkT < 1 ? -1.4 : Math.sin(time * 2 + s) * 0.2, k, dt);
      P.armR.rotation.x = damp(P.armR.rotation.x, e.atkT > 0 && e.atkT < 1 ? -1.4 : -Math.sin(time * 2 + s) * 0.2, k, dt);
    }
  }
  for (const o of rig.spins) o.rotation.y += dt * 9;
  for (const o of rig.rolls) o.rotation.x += dt * (e.speedNow || 0) * 2;
  // death: topple over
  if (e.deadT > 0) {
    const d = clamp01(e.deadT / 0.7);
    rootRX = 0; rootRZ = ease.outBounce(d) * 1.5;
    rootY = Math.sin(d * Math.PI) * 0.2 * (rig.scaleH || 1);
  }
  root.rotation.x = rootRX; root.rotation.z = rootRZ; root.rotation.y = damp(root.rotation.y, rootRY, 8, dt);
  root.position.y = rootY;
  return impact;
}

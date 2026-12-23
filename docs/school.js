// First-person walk through the joined building: lobby, auditorium, ground-floor corridor, stairs, second floor.
// Patterns (tiling textures) and light (one baked map per zone) are separate, so surfaces stay sharp and free of noise.
// Data is in Blender metres with +Z up; Blender (x, y, z) is three (x, z, -y).
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { makeRenderer, runLoop } from "./view3d.js";

const EYE = 1.6, HEAD = 1.72, WALK = 1.9, RUN = 3.8, RADIUS = 0.24, STEP_UP = 0.24, GRAVITY = 13, JUMP = 3.9;

const VERT = `
#ifndef USE_UV1
attribute vec2 uv1;
#endif
#if !defined(USE_COLOR) && !defined(USE_COLOR_ALPHA)
attribute vec4 color;
#endif
varying vec2 vUv, vUv1; varying vec3 vTint, vWorld; varying vec4 vClip;
#ifdef SHINY
varying vec3 vN;
#endif
void main() {
  vUv = uv; vUv1 = uv1; vTint = color.rgb;
  vec4 w = modelMatrix * vec4(position, 1.0);
  vWorld = w.xyz;
#ifdef SHINY
  vN = normalize(mat3(modelMatrix) * normal);
#endif
  gl_Position = projectionMatrix * viewMatrix * w;
  vClip = gl_Position;
}`;
const FRAG = `
uniform sampler2D map, light, mirror; uniform samplerCube env;
uniform float raw, gain, expo, glow, opacity, f0, gloss, planeY, mirrorOn; uniform vec3 boxLo, boxHi, probe;
varying vec2 vUv, vUv1; varying vec3 vTint, vWorld; varying vec4 vClip;
#ifdef SHINY
varying vec3 vN;
#endif
vec3 shoulder(vec3 c) {            // linear to 0.72, then rolls off to white
  vec3 h = max(c - 0.72, 0.0);
  return min(c, 0.72) + 0.28 * (1.0 - exp(-h / 0.28));
}
void main() {
  vec3 c = vTint;
#ifdef MAP
  c *= texture2D(map, vUv).rgb * gain;
#endif
#ifdef LIT
  c *= texture2D(light, vUv1).rgb * 2.0 * expo;
#endif
  c *= glow;
  float a = opacity;
#ifdef SHINY
  vec3 v = normalize(vWorld - cameraPosition), n = normalize(vN);
  if (dot(n, v) > 0.0) n = -n;
  float cosv = clamp(-dot(n, v), 0.0, 1.0);
  float fr = f0 + (gloss - f0) * pow(1.0 - cosv, 5.0);
  vec3 r = reflect(v, n), refl = vec3(0.0);
  #ifdef FLOOR
  if (mirrorOn > 0.5 && abs(vWorld.y - planeY) < 0.03 && n.y > 0.9) {
    vec2 s = vClip.xy / vClip.w * 0.5 + 0.5;
    float far = clamp(length(vWorld - cameraPosition) / 9.0, 0.15, 1.0), sum = 0.0;
    for (int i = -4; i <= 4; i++) {   // polished terrazzo: reflections smear up and down
      float w = exp(-float(i * i) * 0.12);
      refl += w * textureLod(mirror, s + vec2(0.0, float(i) * 0.016 / (0.6 + far)), 2.2).rgb; sum += w;
    }
    refl /= sum;
    c = mix(c, refl, fr);
  }
  #else
  vec3 t = max((boxHi - vWorld) / r, (boxLo - vWorld) / r);      // the zone's cube picture, placed on its walls
  vec3 q = vWorld + r * max(min(min(t.x, t.y), t.z), 0.0) - probe;
  refl = textureLod(env, q, ROUGH).rgb;
  c = c * (1.0 - fr) + refl * fr * mix(vec3(1.0), vTint * 1.6, METAL);
  a = max(a, fr);
  #endif
#endif
  if (raw > 0.5) { gl_FragColor = vec4(c, a); return; }      // pictures used inside reflections stay linear
  c = shoulder(c);
  c = mix(c * 12.92, 1.055 * pow(max(c, 1e-5), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
  gl_FragColor = vec4(c, a);
}`;
// kind -> what it shares with others: f0 = reflectance facing it, gloss = at a grazing angle
const SHINE = {
  floor: { f0: 0.05, gloss: 0.62, floor: true }, dark: { f0: 0.05, gloss: 0.55, floor: true },
  glass: { f0: 0.09, gloss: 0.85, rough: 0, metal: 0.7 }, clear: { f0: 0.05, gloss: 0.8, rough: 0, metal: 0 },
  metal: { f0: 0.32, gloss: 0.7, rough: 3.6, metal: 1 }, granite: { f0: 0.05, gloss: 0.6, rough: 1.5, metal: 0 },
  stone: { f0: 0.03, gloss: 0.4, rough: 2.5, metal: 0 }
};
const FLOORS = [0, 1.5, 3, 4.2];

export function createSchoolWalk(host, base, options) {
  const opts = options || {};
  const renderer = makeRenderer(host, "건물 걸어 보기");
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // the shader writes sRGB itself
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.autoClear = true;
  const canvas = renderer.domElement;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x050608);
  const world = new THREE.Group();
  scene.add(world);
  const camera = new THREE.PerspectiveCamera(70, 4 / 3, 0.04, 90);
  camera.rotation.order = "YXZ";
  const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const phone = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
  if (phone) renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));

  let feet = 0, yaw = 0, pitch = 0, vy = 0, grounded = true, moved = false, alive = true, loaded = false, pending = 1;
  let solids = [], doors = [];
  const shared = {
    raw: { value: 0 }, expo: { value: opts.exposure || 1.2 }, mirror: { value: null }, mirrorOn: { value: 0 }, planeY: { value: 0 }
  };
  const texLoader = new THREE.TextureLoader(), glb = new GLTFLoader();
  const textures = {}, disposables = [];
  async function again(job) {                                   // a dropped connection should not end the walk
    for (let k = 0; ; k++) {
      try { return await job(); } catch (err) { if (k >= 3 || !alive) throw err; await new Promise((r) => setTimeout(r, 400 * (k + 1))); }
    }
  }
  const loadTex = (url, srgb, repeat) => again(() => new Promise((ok, no) => texLoader.load(url, (t) => {
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = maxAniso; }
    t.flipY = false;
    disposables.push(t);
    ok(t);
  }, undefined, no)));

  // -- loading: small shared files first, then one zone after another (lobby first, so walking can start early)
  const get = (u) => again(() => fetch(u).then((r) => { if (!r.ok) throw new Error(u + " " + r.status); return r.json(); }));
  const zones = {};
  const progress = document.createElement("p");
  progress.className = "hint load";
  progress.textContent = "불러오는 중…";
  host.appendChild(progress);

  function material(name, zone, pat) {
    const parts = name.replace(/[.]\d{3}$/, "").split("|"), kind = parts[0];
    const image = kind === "img" ? pat[parts[1]] : pat[kind], shine = SHINE[kind], defines = {};
    const uniforms = {
      map: { value: null }, light: { value: null }, gain: { value: 1 }, glow: { value: 1 }, opacity: { value: 1 },
      f0: { value: 0 }, gloss: { value: 0 }, env: { value: null }, boxLo: { value: new THREE.Vector3() },
      boxHi: { value: new THREE.Vector3() }, probe: { value: new THREE.Vector3() },
      raw: shared.raw, expo: shared.expo, mirror: shared.mirror, mirrorOn: shared.mirrorOn, planeY: shared.planeY
    };
    if (image) {
      defines.MAP = 1;
      uniforms.map.value = textures[image.file];
      if (!image.colored && !image.image) uniforms.gain.value = 1 / ((image.mean[0] + image.mean[1] + image.mean[2]) / 3);
    }
    const lit = !(kind === "emit" || kind === "glass" || kind === "clear" || (image && image.glow));
    if (lit) { defines.LIT = 1; uniforms.light.value = zone.light; }
    if (kind === "emit") uniforms.glow.value = Math.max(1, Math.min(4, +parts[1] || 1));
    if (image && image.glow) uniforms.glow.value = 1.25;
    if (kind === "glass") uniforms.glow.value = 0.12;
    if (kind === "clear") uniforms.opacity.value = +parts[1] || 0.2;
    if (shine) {
      defines.SHINY = 1;
      defines.ROUGH = (shine.rough || 0).toFixed(1);
      defines.METAL = (shine.metal || 0).toFixed(1);
      if (shine.floor) defines.FLOOR = 1; else zone.shiny.push(uniforms);
      uniforms.f0.value = shine.f0; uniforms.gloss.value = shine.gloss;
    }
    const m = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms, defines, transparent: kind === "clear" });
    if (kind === "clear") m.depthWrite = false;
    m.name = name;
    return m;
  }

  // Rooms upstairs cannot be seen from the ground floor, so they are not drawn there.
  function showRooms(all) {
    for (const z of Object.values(zones)) if (z.up) { const on = all || feet > z.up; for (const n of z.nodes) n.visible = on; }
  }

  // Reflections in glass and metal: one cube picture per zone, taken once from a point inside it.
  function capture(zone) {
    if (!zone.shiny.length || !zone.cube) return;
    showRooms(true);
    const target = new THREE.WebGLCubeRenderTarget(phone ? 256 : 512, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    const cube = new THREE.CubeCamera(0.05, 80, target);
    const [lo, hi, p] = zone.cube;
    cube.position.set(p[0], p[2], -p[1]);
    shared.mirrorOn.value = 0;
    shared.raw.value = 1;
    cube.update(renderer, scene);
    shared.raw.value = 0;
    disposables.push(target);
    for (const u of zone.shiny) {
      u.env.value = target.texture;
      u.boxLo.value.set(lo[0], lo[2], -hi[1]); u.boxHi.value.set(hi[0], hi[2], -lo[1]);
      u.probe.value.copy(cube.position);
    }
  }

  async function load() {
    const [data, pat] = await Promise.all([get(base + "school/school.json"), get(base + "tex/patterns.json")]);
    solids = data.solid.map((b) => ({ x0: b[0], y0: b[1], z0: b[2], x1: b[3], y1: b[4], z1: b[5] }));
    const s = opts.start || data.start;
    camera.position.set(s[0], EYE, -s[1]); feet = s[2]; yaw = THREE.MathUtils.degToRad(s[3] || 0);
    makeDoors(data.doors);
    pending = data.zones.length;
    let done = 0;
    const total = data.zones.length;
    await Promise.all(Object.values(pat).map((p) => loadTex(base + "tex/" + p.file, true, !p.image).then((t) => { textures[p.file] = t; })));
    for (const z of data.zones) {
      const [gltf, light] = await Promise.all([
        again(() => new Promise((ok, no) => glb.load(base + "school/" + z.id + ".glb", ok, undefined, no))),
        loadTex(base + "school/" + z.id + "_lm.jpg", true, false)]);
      if (!alive) return;
      light.anisotropy = 2;
      const zone = zones[z.id] = { id: z.id, light, shiny: [], cube: z.cube, up: z.up, nodes: [] };
      const cache = {};
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        const name = o.material.name;
        o.material.dispose();
        o.material = cache[name] || (cache[name] = material(name, zone, pat));
        o.frustumCulled = true;
      });
      for (const node of gltf.scene.children.slice()) {
        world.add(node);
        zone.nodes.push(node);
        node.updateMatrixWorld(true);
        const leaf = leafByNode[node.name];
        if (leaf) leaf.nodes.push(node);
      }
      capture(zone);
      pending -= 1; done += 1;
      progress.textContent = "불러오는 중… " + done + "/" + total;
      if (done === 1) {
        loaded = true;
        canvas.classList.add("ready");
        if (opts.onReady) opts.onReady();
      }
    }
    for (const z of Object.values(zones)) capture(z);           // again, now that neighbouring zones are there
    progress.remove();
  }
  load().catch((err) => { console.error("school failed to load", err); progress.textContent = "불러오지 못했습니다. 새로고침해 주세요."; });

  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    progress.textContent = "그래픽 메모리가 부족해 화면이 멈췄습니다. 다른 탭을 닫고 새로고침해 주세요.";
    host.appendChild(progress);
  });

  // -- doors: the modelled leaves, turning on their hinges
  const leafByNode = {};
  function makeDoors(list) {
    doors = list.map((d) => {
      const along = d.along === "x", half = d.w / 2, t = Math.max(d.t, 0.05) / 2;
      const box = along ? { x0: d.c[0] - half, x1: d.c[0] + half, y0: d.c[1] - t, y1: d.c[1] + t }
        : { x0: d.c[0] - t, x1: d.c[0] + t, y0: d.c[1] - half, y1: d.c[1] + half };
      box.z0 = d.c[2]; box.z1 = d.c[2] + d.h;
      const door = { id: d.id, c: d.c, w: d.w, along, locked: d.locked, box, open: false, angle: 0, target: 0, shut: !d.locked, leaves: [] };
      for (const l of d.leaves) {
        const a = THREE.MathUtils.degToRad(l.rz);
        const leaf = { nodes: [], nx: -Math.sin(a), ny: Math.cos(a) };      // where the free edge goes for a positive turn
        leaf.sign = along ? Math.sign(leaf.ny) : Math.sign(leaf.nx);
        leafByNode[l.node] = leaf;
        door.leaves.push(leaf);
      }
      return door;
    });
  }
  const px = () => camera.position.x, py = () => -camera.position.z;
  // The door the walker could use now: close by, on this floor and ahead.
  function nearDoor() {
    let best = null, bestD = 2.1;
    const fx = -Math.sin(yaw), fy = Math.cos(yaw);
    for (const d of doors) {
      if (Math.abs(feet - d.c[2]) > 0.8) continue;
      const cx = d.along ? THREE.MathUtils.clamp(px(), d.box.x0, d.box.x1) : d.c[0];
      const cy = d.along ? d.c[1] : THREE.MathUtils.clamp(py(), d.box.y0, d.box.y1);
      const dx = cx - px(), dy = cy - py(), dist = Math.hypot(dx, dy);
      if (dist >= bestD || (dist > 0.5 && (dx * fx + dy * fy) / dist < 0.45)) continue;
      best = d; bestD = dist;
    }
    return best;
  }
  function useDoor() {
    const d = nearDoor();
    if (!d) return false;
    if (d.locked) { shake = 0.35; return false; }
    d.open = !d.open;
    if (d.open) {
      const side = d.along ? py() - d.c[1] : px() - d.c[0];
      d.target = (side > 0 ? -1 : 1) * 1.5;                       // swings away from the walker
      d.shut = false;
    } else d.target = 0;
    return true;
  }
  let shake = 0;
  const prompt = document.createElement("button");
  prompt.type = "button";
  prompt.className = "hint use";
  prompt.style.display = "none";
  prompt.addEventListener("click", () => { useDoor(); canvas.focus({ preventScroll: true }); });
  host.appendChild(prompt);
  let promptText = "";
  function overlaps(b, x, y, r) { return x + r > b.x0 && x - r < b.x1 && y + r > b.y0 && y - r < b.y1; }
  function updateDoors(dt) {
    for (const d of doors) {
      if (d.angle !== d.target) {
        const step = 2.8 * dt, diff = d.target - d.angle;
        d.angle = Math.abs(diff) <= step ? d.target : d.angle + Math.sign(diff) * step;
        for (const l of d.leaves) for (const n of l.nodes) n.rotation.y = d.angle * l.sign;
      }
      // A closed leaf is solid again once nobody stands in the doorway.
      if (!d.shut && !d.locked && !d.open && d.angle === 0 && !overlaps(d.box, px(), py(), RADIUS)) d.shut = true;
    }
    shake = Math.max(0, shake - dt);
    const near = loaded ? nearDoor() : null;
    const text = !near ? "" : near.locked ? "잠긴 문" : near.open ? "E · 문 닫기" : "E · 문 열기";
    if (text !== promptText) { promptText = text; prompt.textContent = text; prompt.style.display = text ? "" : "none"; prompt.disabled = !!(near && near.locked); }
    prompt.style.translate = shake ? Math.sin(shake * 60) * 5 + "px 0" : "";
  }

  // -- collision: everything solid is an upright box
  function hits(x, y, r, lo, hi) {
    for (const b of solids) if (b.z1 > lo && b.z0 < hi && overlaps(b, x, y, r)) return true;
    for (const d of doors) if (d.shut && d.box.z1 > lo && d.box.z0 < hi && overlaps(d.box, x, y, r)) return true;
    return false;
  }
  function groundAt(x, y, from) {
    let g = -Infinity;
    for (const b of solids) if (b.z1 <= from + 1e-4 && b.z1 > g && overlaps(b, x, y, 0.1)) g = b.z1;
    return g;
  }
  let ground = 0;
  function advance(dt, input) {
    yaw += ((input.left ? 1 : 0) - (input.right ? 1 : 0)) * 1.9 * dt;
    let f = input.forward, s = input.strafe;
    const mag = Math.hypot(f, s);
    if (mag > 1) { f /= mag; s /= mag; }
    if (loaded) {
      if (mag > 0.01) {
        const speed = (input.run ? RUN : WALK) * dt, sin = Math.sin(yaw), cos = Math.cos(yaw);
        const dx = (-sin * f + cos * s) * speed, dy = (cos * f + sin * s) * speed;
        const base0 = grounded ? Math.max(feet, ground) : feet, lo = base0 + (grounded ? STEP_UP : 0.03), hi = base0 + HEAD;
        // Each axis on its own, so walking into a wall at an angle slides along it.
        if (!hits(px() + dx, py(), RADIUS, lo, hi)) camera.position.x += dx;
        if (!hits(px(), py() + dy, RADIUS, lo, hi)) camera.position.z -= dy;
        if (!moved) { moved = true; host.classList.add("moved"); }
      }
      const g = groundAt(px(), py(), (grounded ? Math.max(feet, ground) : feet) + STEP_UP);
      if (g > -Infinity) ground = g;
      if (grounded) {
        if (input.jump) { vy = JUMP; grounded = false; }
        else if (ground < feet - 0.45) { vy = 0; grounded = false; }           // stepped off an edge
        else feet += (ground - feet) * Math.min(1, dt * 13);                    // stairs: glide from tread to tread
      }
      if (!grounded) {
        vy -= GRAVITY * dt;
        let next = feet + vy * dt;
        if (vy > 0 && hits(px(), py(), RADIUS - 0.04, feet + HEAD - 0.1, next + HEAD)) { vy = 0; next = feet; }
        if (vy <= 0 && next <= ground) { next = ground; vy = 0; grounded = true; }
        feet = next;
      }
    }
    camera.position.y = feet + EYE;
    camera.rotation.set(pitch, yaw, 0);
  }

  // -- look and move: mouse (drag or click to hold), keys, touch stick
  function look(dx, dy, k) { yaw -= dx * k; pitch = THREE.MathUtils.clamp(pitch - dy * k, -1.35, 1.35); }
  const locked = () => document.pointerLockElement === canvas;
  let drag = null;
  canvas.addEventListener("pointerdown", (e) => {
    canvas.focus({ preventScroll: true });
    if (locked()) { useDoor(); return; }
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, travel: 0, mouse: e.pointerType === "mouse" };
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (locked()) { look(e.movementX, e.movementY, 0.0022); return; }
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    drag.travel += Math.abs(dx) + Math.abs(dy);
    drag.x = e.clientX; drag.y = e.clientY;
    look(-dx, -dy, 0.0042);
  });
  function endDrag(e) {
    if (!drag || e.pointerId !== drag.id) return;
    const click = drag.mouse && drag.travel < 5;
    drag = null;
    if (click && canvas.requestPointerLock) {
      try { const p = canvas.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch (err) { /* dragging still works */ }
    }
  }
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);

  const keys = new Set();
  const MOVE_KEYS = ["KeyW", "KeyA", "KeyS", "KeyD", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "ShiftLeft", "ShiftRight", "Space", "KeyE", "KeyF"];
  let active = true;
  function onKey(e) {
    if (!active || e.altKey || e.ctrlKey || e.metaKey || MOVE_KEYS.indexOf(e.code) < 0) return;
    if (e.code === "KeyE" || e.code === "KeyF") { if (e.type === "keydown" && !e.repeat) useDoor(); return; }
    if (e.type === "keydown") { keys.add(e.code); if (e.code.indexOf("Arrow") === 0 || e.code === "Space") e.preventDefault(); }
    else keys.delete(e.code);
  }
  const clearKeys = () => keys.clear();
  window.addEventListener("keydown", onKey);
  window.addEventListener("keyup", onKey);
  window.addEventListener("blur", clearKeys);

  const stick = document.createElement("div");
  stick.className = "stick";
  const knob = document.createElement("i");
  stick.appendChild(knob);
  const hop = document.createElement("button");
  hop.type = "button"; hop.className = "stick hop"; hop.textContent = "점프"; hop.setAttribute("aria-label", "점프");
  host.append(stick, hop);
  let hopping = 0;
  hop.addEventListener("pointerdown", (e) => { hopping = 2; e.preventDefault(); });
  const joy = { id: null, x: 0, y: 0 };
  function joyMove(e) {
    const r = stick.getBoundingClientRect(), half = r.width / 2;
    let x = (e.clientX - r.left - half) / half, y = (e.clientY - r.top - half) / half;
    const len = Math.hypot(x, y);
    if (len > 1) { x /= len; y /= len; }
    joy.x = x; joy.y = y;
    knob.style.transform = "translate(" + x * half * 0.6 + "px," + y * half * 0.6 + "px)";
  }
  stick.addEventListener("pointerdown", (e) => { joy.id = e.pointerId; stick.setPointerCapture(e.pointerId); joyMove(e); e.preventDefault(); });
  stick.addEventListener("pointermove", (e) => { if (e.pointerId === joy.id) joyMove(e); });
  function joyEnd(e) { if (e.pointerId !== joy.id) return; joy.id = null; joy.x = joy.y = 0; knob.style.transform = ""; }
  stick.addEventListener("pointerup", joyEnd);
  stick.addEventListener("pointercancel", joyEnd);
  function currentInput() {
    return {
      forward: (keys.has("KeyW") || keys.has("ArrowUp") ? 1 : 0) - (keys.has("KeyS") || keys.has("ArrowDown") ? 1 : 0) - joy.y,
      strafe: (keys.has("KeyD") ? 1 : 0) - (keys.has("KeyA") ? 1 : 0) + joy.x,
      left: keys.has("ArrowLeft"), right: keys.has("ArrowRight"),
      run: keys.has("ShiftLeft") || keys.has("ShiftRight"), jump: keys.has("Space") || hopping-- > 0
    };
  }

  // -- drawing: first the world upside down under the floor (half size), then the world itself with that picture in the floor
  const target = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const under = camera.clone();
  const size = new THREE.Vector2(), plane = new THREE.Plane(), clip = new THREE.Vector4(), corner = new THREE.Vector4();
  const nothing = new THREE.Texture();
  let mirrorWanted = opts.mirror !== false;
  function drawMirror() {
    let h = null;
    for (const z of FLOORS) if (feet > z - 0.12) h = z;
    shared.mirrorOn.value = 0;
    if (!mirrorWanted || h === null || !loaded) return;
    renderer.getDrawingBufferSize(size);
    const k = phone ? 0.35 : 0.5, w = Math.max(2, Math.round(size.x * k)), hh = Math.max(2, Math.round(size.y * k));
    if (target.width !== w || target.height !== hh) target.setSize(w, hh);
    camera.updateMatrixWorld();
    under.matrixAutoUpdate = false; under.matrixWorldAutoUpdate = false;
    under.matrixWorld.copy(camera.matrixWorld); under.matrixWorldInverse.copy(camera.matrixWorldInverse);
    under.projectionMatrix.copy(camera.projectionMatrix);
    // Near plane laid onto the floor, so only what stands above it is mirrored.
    plane.set(new THREE.Vector3(0, -1, 0), h - 0.004).applyMatrix4(under.matrixWorldInverse);
    clip.set(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
    const p = under.projectionMatrix.elements;
    corner.set((Math.sign(clip.x) + p[8]) / p[0], (Math.sign(clip.y) + p[9]) / p[5], -1, (1 + p[10]) / p[14]);
    clip.multiplyScalar(2 / clip.dot(corner));
    p[2] = clip.x; p[6] = clip.y; p[10] = clip.z + 1; p[14] = clip.w;
    under.projectionMatrixInverse.copy(under.projectionMatrix).invert();
    world.scale.y = -1; world.position.y = 2 * h; world.updateMatrixWorld(true);
    shared.mirror.value = nothing;
    renderer.setRenderTarget(target);
    shared.raw.value = 1;
    renderer.render(scene, under);
    shared.raw.value = 0;
    renderer.setRenderTarget(null);
    world.scale.y = 1; world.position.y = 0; world.updateMatrixWorld(true);
    shared.mirror.value = target.texture; shared.planeY.value = h; shared.mirrorOn.value = 1;
  }
  // Slow machine: give up the floor mirror first, then some resolution.
  let slow = 0, frames = 0, ratio = renderer.getPixelRatio();
  function watch(dt) {
    if (pending > 0 || ++frames < 60) return;
    slow = dt > 0.034 ? slow + 1 : Math.max(0, slow - 0.5);
    if (slow < 45) return;
    slow = 0; frames = 0;
    if (ratio > 1) { ratio = 1; renderer.setPixelRatio(1); loop.resize(); }
    else if (mirrorWanted) mirrorWanted = false;
    else if (ratio > 0.7) { ratio = 0.7; renderer.setPixelRatio(ratio); loop.resize(); }
  }
  function draw() { showRooms(false); drawMirror(); renderer.render(scene, camera); }
  const loop = runLoop(host, renderer, camera, (dt) => { advance(dt, currentInput()); updateDoors(dt); draw(); if (!opts.steady) watch(dt); });

  const still = { forward: 0, strafe: 0, left: false, right: false, run: false, jump: false };
  return {
    camera,
    pos() { return [px(), py(), feet].map((v) => +v.toFixed(3)); },               // Blender x, y and floor height
    heading() { return [+yaw.toFixed(3), +pitch.toFixed(3)]; },
    loaded() { return loaded; },
    pending() { return pending; },
    feet() { return +feet.toFixed(3); },
    useDoor,
    doors() { return doors; },
    info() { return Object.assign({}, renderer.info.render, { textures: renderer.info.memory.textures }); },
    render: draw,
    // For checks: step the walk without waiting for frames.
    simulate(input, seconds, noDraw) {
      const inp = Object.assign({}, still, input);
      for (let t = 0; t < seconds; t += 1 / 60) { advance(1 / 60, inp); updateDoors(1 / 60); }
      if (!noDraw) draw();
      return this.pos();
    },
    place(x, y, z, deg, tilt) {
      camera.position.x = x; camera.position.z = -y; feet = ground = z; vy = 0; grounded = true;
      yaw = THREE.MathUtils.degToRad(deg || 0); pitch = THREE.MathUtils.degToRad(tilt || 0);
      advance(0, still);
    },
    // Walk to a point the way a person would: face it, hold forward, open a door that is in the way.
    walkTo(x, y, seconds) {
      const inp = Object.assign({}, still, { forward: 1 });
      let stuck = 0;
      for (let t = 0; t < (seconds || 30); t += 1 / 60) {
        const dx = x - px(), dy = y - py();
        if (Math.hypot(dx, dy) < 0.1) return true;
        yaw = Math.atan2(-dx, dy);
        const ox = px(), oy = py();
        advance(1 / 60, inp); updateDoors(1 / 60);
        if (Math.hypot(px() - ox, py() - oy) < 0.006) {
          stuck += 1;
          if (stuck === 5) { const n = nearDoor(); if (n && !n.open) useDoor(); }
          if (stuck > 150) return false;
        } else stuck = 0;
      }
      return false;
    },
    setActive(on) {
      active = on;
      if (on) loop.resume(); else { keys.clear(); if (locked()) document.exitPointerLock(); loop.pause(); }
    },
    destroy() {
      alive = false;
      loop.stop();
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("keyup", onKey);
      window.removeEventListener("blur", clearKeys);
      if (locked()) document.exitPointerLock();
      world.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } });
      for (const d of disposables) d.dispose();
      target.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      for (const n of [canvas, stick, hop, prompt, progress]) n.remove();
    }
  };
}

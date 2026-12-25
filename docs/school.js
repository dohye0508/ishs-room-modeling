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
uniform sampler2D map, light, mirror, pane; uniform samplerCube env, near;
uniform float raw, lamp, gain, expo, glow, opacity, f0, gloss, planeY, mirrorOn; uniform vec3 boxLo, boxHi, probe, nearAt; uniform float nearOn, paneOn; uniform vec4 paneAt;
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
#if defined(PANE) && !defined(MILK)
  c *= mix(1.0, 9.5, smoothstep(0.18, 0.5, min(vTint.r, min(vTint.g, vTint.b))));     // a pale pane has a blind or film right behind it: it is not night glass
#endif
  if (glow > 1.9) c *= lamp;       // seen in the floor, a lamp is as bright as it really is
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
      refl += w * textureLod(mirror, s + vec2(0.0, float(i) * 0.017 * SOFT / (0.6 + far)), 0.6 + 2.1 * SOFT).rgb; sum += w;
    }
    refl /= sum;
    c = mix(c, refl, fr);
  }
  #else
  vec3 t = max((boxHi - vWorld) / r, (boxLo - vWorld) / r);      // the zone's cube picture, placed on its walls
  vec3 q = vWorld + r * max(min(min(t.x, t.y), t.z), 0.0);
  refl = textureLod(env, q - probe, ROUGH).rgb;
  if (nearOn > 0.5 && all(greaterThan(nearAt, boxLo)) && all(lessThan(nearAt, boxHi))) {      // a sharper picture, taken where the walker is
    float k = smoothstep(11.0, 6.0, length(vWorld - nearAt));
    if (k > 0.0) refl = mix(refl, textureLod(near, q - nearAt, ROUGH).rgb, k);
  }
  #ifdef PLANAR
  if (paneOn > 0.0 && abs(dot(vWorld, paneAt.xyz) - paneAt.w) < 0.05 && dot(n, paneAt.xyz) > 0.99) refl = mix(refl, texture2D(pane, vClip.xy / vClip.w * 0.5 + 0.5).rgb, paneOn);
  #endif
  float b = opacity * (1.0 - fr);                                // see-through glass dims its own tint, never what it reflects
  a = b + fr;
  c = (c * b + refl * fr * mix(vec3(1.0), vTint * 1.6, METAL)) / a;
  #endif
#endif
  if (raw > 0.5) { gl_FragColor = vec4(c, a); return; }      // pictures used inside reflections stay linear
  c = shoulder(c);
  c = mix(c * 12.92, 1.055 * pow(max(c, 1e-5), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
  gl_FragColor = vec4(c, a);
}`;
// kind -> what it shares with others: f0 = reflectance facing it, gloss = at a grazing angle
const SHINE = {
  floor: { f0: 0.04, gloss: 0.6, floor: true, soft: 1.2 }, dark: { f0: 0.05, gloss: 0.55, floor: true },
  glass: { f0: 0.1, gloss: 0.9, rough: 0, metal: 0 }, clear: { f0: 0.12, gloss: 0.85, rough: 0, metal: 0 }, milk: { f0: 0.045, gloss: 0.7, rough: 0, metal: 0 },
  metal: { f0: 0.32, gloss: 0.7, rough: 3.6, metal: 1 }, granite: { f0: 0.05, gloss: 0.6, rough: 1.5, metal: 0 },
  hide: { f0: 0.03, gloss: 0.42, rough: 3.4, metal: 0 }, stone: { f0: 0.03, gloss: 0.4, rough: 2.5, metal: 0 }, travert: { f0: 0.05, gloss: 0.6, rough: 1.5, metal: 0 },
  mir: { f0: 0.86, gloss: 0.95, rough: 0, metal: 0 }, bleach: { f0: 0.03, gloss: 0.45, floor: true, soft: 1.8 }, beigev: { f0: 0.045, gloss: 0.6, floor: true, soft: 1.2 }, svinyl: { f0: 0.04, gloss: 0.55, floor: true, soft: 1.4 },
  gloss: { f0: 0.05, gloss: 0.65, rough: 1.2, metal: 0 }, marble: { f0: 0.06, gloss: 0.62, floor: true, soft: 0.15 }, m_floor: { f0: 0.035, gloss: 0.55, floor: true, soft: 1.3 }, h_floor: { f0: 0.06, gloss: 0.62, floor: true, soft: 0.15 }, plank: { f0: 0.022, gloss: 0.4, floor: true, soft: 1.8 }, c_floor: { f0: 0.08, gloss: 0.78, floor: true }, e_floor: { f0: 0.05, gloss: 0.62, floor: true }, h_floorc: { f0: 0.06, gloss: 0.62, floor: true, soft: 0.15 }, brushed: { f0: 0.2, gloss: 0.5, rough: 3.6, metal: 1 }
};
const GLOSSY = { studio: 0, dino: 0, c1a_mint: 0, c_board1: 1.2, c_board2: 1.2, c_board3: 1.2, c_board4: 1.2, c1a_board: 1.2, c1l_board: 1.2, c2a_b1: 1.2, c2a_b2: 1.2, c2r_wb: 1.2, c1r_wb: 1.2, x2_wboard: 1.2, white1: 1.2, gblk: 0.6, gblkh: 0.6, wb_a: 1.0, wb_b: 1.0 };   // pictures behind glass or film, and whiteboards: lamps show in them
const BENT = new Set(["cpass", "mwalk"]);   // corridors with corners: one box cannot place their reflections, so keep those soft
const FLOORS = [0, 1.5, 3, 4.2, 7.81, 11.2, 11.41, 11.71, 14.58, 15.01, 15.31, 17.94, 18.41, 18.61, 19.26];   // heights where polished floors lie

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
  let doors = [];
  const solids = [];
  const shared = {
    raw: { value: 0 }, lamp: { value: 1 }, expo: { value: opts.exposure || 1.2 }, mirror: { value: null }, mirrorOn: { value: 0 }, planeY: { value: 0 },
    near: { value: null }, nearAt: { value: new THREE.Vector3() }, nearOn: { value: 0 },
    pane: { value: null }, paneAt: { value: new THREE.Vector4() }, paneOn: { value: 0 }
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
    const image = kind === "img" ? pat[parts[1]] : pat[kind], shine = SHINE[kind] || (kind === "img" && parts[1] in GLOSSY ? { f0: 0.045, gloss: 0.6, rough: GLOSSY[parts[1]], metal: 0 } : null), defines = {};
    const uniforms = {
      map: { value: null }, light: { value: null }, gain: { value: 1 }, glow: { value: 1 }, opacity: { value: 1 },
      f0: { value: 0 }, gloss: { value: 0 }, env: { value: null }, boxLo: { value: new THREE.Vector3() },
      boxHi: { value: new THREE.Vector3() }, probe: { value: new THREE.Vector3() },
      raw: shared.raw, lamp: shared.lamp, expo: shared.expo, mirror: shared.mirror, mirrorOn: shared.mirrorOn, planeY: shared.planeY,
      near: shared.near, nearAt: shared.nearAt, nearOn: shared.nearOn, pane: shared.pane, paneAt: shared.paneAt, paneOn: shared.paneOn
    };
    if (image) {
      defines.MAP = 1;
      uniforms.map.value = textures[image.file];
      if (!image.colored && !image.image) uniforms.gain.value = 1 / ((image.mean[0] + image.mean[1] + image.mean[2]) / 3);
    }
    const lit = !(kind === "emit" || kind === "glass" || kind === "milk" || kind === "clear" || kind === "mir" || (image && image.glow));
    if (lit) { defines.LIT = 1; uniforms.light.value = zone.light; }
    if (kind === "emit") uniforms.glow.value = Math.max(1, Math.min(4, +parts[1] || 1));
    if (image && image.glow) uniforms.glow.value = 1.25;
    if (kind === "mir") uniforms.glow.value = 0.3;             // a real mirror: nearly all it shows is what stands in front of it
    if (kind === "glass") { uniforms.glow.value = 0.07; defines.PANE = 1; }
    if (kind === "milk") { defines.PANE = 1; defines.MILK = 1; }      // frosted film with a lit room behind it
    if (kind === "clear") uniforms.opacity.value = +parts[1] || 0.2;
    if (shine) {
      defines.SHINY = 1;
      defines.ROUGH = (shine.rough || 0).toFixed(1);
      defines.METAL = (shine.metal || 0).toFixed(1);
      if (kind === "glass" || kind === "clear" || kind === "milk" || kind === "mir") defines.PLANAR = 1;
      if (shine.floor) { defines.FLOOR = 1; defines.SOFT = (shine.soft || 1).toFixed(2); } else zone.shiny.push(uniforms);
      uniforms.f0.value = shine.f0; uniforms.gloss.value = shine.gloss;
      if (kind === "glass" && BENT.has(zone.id)) { defines.ROUGH = "3.4"; uniforms.f0.value = 0.06; uniforms.gloss.value = 0.5; }
    }
    const m = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms, defines, transparent: kind === "clear" });
    if (kind === "clear") m.depthWrite = false;
    m.name = name;
    return m;
  }

  // Rooms upstairs cannot be seen from the ground floor, so they are not drawn there.
  function showRooms(all) {
    const x = px(), y = py(); clock += 1;
    for (const z of Object.values(zones)) {
      let on = !z.up || feet > z.up;
      if (on && z.see) { const b = z.see; on = x > b[0] && x < b[3] && y > b[1] && y < b[4] && feet > b[2] && feet < b[5]; }
      on = on || all === true || all === z;
      if (on !== z.on) { z.on = on; for (const n of z.nodes) n.visible = on; }
      if (on) for (const t of z.tex) used.set(t, clock);
    }
  }
  // Graphics memory: pictures of places that cannot be seen from here leave it, the longest unseen first. three.js sends them again when needed.
  const used = new Map(), ROOM = (phone ? 300 : 800) * 1e6;
  let clock = 0;
  const weight = (t) => (t.image ? t.image.width * t.image.height * 5.34 : 0);
  function tidy() {
    let sum = 0;
    for (const t of used.keys()) sum += weight(t);
    if (sum < ROOM) return sum;
    for (const [t, at] of [...used].sort((a, b) => a[1] - b[1])) {
      if (sum < ROOM || at >= clock) break;
      t.dispose(); used.delete(t); sum -= weight(t);
    }
    return sum;
  }

  // Reflections in glass and metal: one cube picture per zone, taken once from a point inside it.
  function capture(zone) {
    if (!zone.shiny.length || !zone.cube) return;
    const hx = camera.position.x, hz = camera.position.z, hf = feet;       // look with the eyes of someone standing there
    camera.position.x = zone.cube[2][0]; camera.position.z = -zone.cube[2][1]; feet = zone.cube[0][2] + 0.1;
    showRooms(zone);
    camera.position.x = hx; camera.position.z = hz; feet = hf;
    const target = new THREE.WebGLCubeRenderTarget(phone || zone.see ? 256 : 512, { type: THREE.HalfFloatType, stencilBuffer: true, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    const cube = new THREE.CubeCamera(0.05, 80, target);
    const [lo, hi, p] = zone.cube;
    cube.position.set(p[0], p[2], -p[1]);
    shared.mirrorOn.value = 0; shared.paneOn.value = 0;
    shared.raw.value = 1;
    cube.update(renderer, scene);
    shared.raw.value = 0;
    const old = zone.env; zone.env = target;                    // the first picture is replaced once the neighbours are there
    for (const u of zone.shiny) {
      u.env.value = target.texture;
      u.boxLo.value.set(lo[0], lo[2], -hi[1]); u.boxHi.value.set(hi[0], hi[2], -lo[1]);
      u.probe.value.copy(cube.position);
    }
    if (old) old.dispose();
    tidy();
  }

  // Flat panes standing upright along the walls, sorted by the plane they lie in, each with points spread over it.
  const planes = new Map();
  function findPanes(zone, node) {
    const P = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()], e1 = new THREE.Vector3(), n = new THREE.Vector3();
    node.traverse((o) => {
      if (!o.isMesh || !o.material.defines || !o.material.defines.PLANAR) return;
      const pos = o.geometry.attributes.position, ix = o.geometry.index, count = ix ? ix.count : pos.count, seen = new Set();
      for (let i = 0; i < count; i += 3) {
        for (let k = 0; k < 3; k++) P[k].fromBufferAttribute(pos, ix ? ix.getX(i + k) : i + k).applyMatrix4(o.matrixWorld);
        n.subVectors(P[1], P[0]).cross(e1.subVectors(P[2], P[0]));
        const len = n.length();
        if (len < 0.04) continue;
        n.divideScalar(len);
        const ax = Math.abs(n.x) > 0.999 ? "x" : Math.abs(n.z) > 0.999 ? "z" : null;
        if (!ax) continue;
        const u = ax === "x" ? "z" : "x", s = Math.sign(n[ax]), at = P[0][ax] * s;
        const u0 = Math.min(P[0][u], P[1][u], P[2][u]), u1 = Math.max(P[0][u], P[1][u], P[2][u]), y0 = Math.min(P[0].y, P[1].y, P[2].y), y1 = Math.max(P[0].y, P[1].y, P[2].y);
        if (u1 - u0 < 0.12 || y1 - y0 < 0.12) continue;
        const box = [ax, s, at, u0, u1, y0, y1].map((v) => (typeof v === "number" ? v.toFixed(2) : v)).join();
        if (seen.has(box)) continue;                            // the other half of the same rectangle
        seen.add(box);
        const key = ax + s + "," + Math.round(at / 0.04);
        let pl = planes.get(key);
        if (!pl) planes.set(key, pl = { ax, s, at, mir: false, n: new THREE.Vector3(ax === "x" ? s : 0, 0, ax === "z" ? s : 0), dots: [] });
        if (o.material.name.startsWith("mir")) pl.mir = true;
        const nu = Math.max(1, Math.round((u1 - u0) / 0.7)), ny = Math.max(1, Math.round((y1 - y0) / 0.7)), dA = (u1 - u0) * (y1 - y0) / nu / ny;
        for (let a = 0; a < nu; a++) for (let b = 0; b < ny; b++) {
          const q = new THREE.Vector3(); q[ax] = at * s; q[u] = u0 + (u1 - u0) * (a + 0.5) / nu; q.y = y0 + (y1 - y0) * (b + 0.5) / ny;
          pl.dots.push({ q, dA, zone });
        }
      }
    });
  }

  // The buildings share one space. Each data file says where its own origin lies; the nearest zones load first.
  const SETS = opts.sets || ["school", "main", "lab", "lab1"];
  const gap = (z) => {                                          // metres from the walker to the zone's box
    const [lo, hi] = z.cube, x = px(), y = py();
    return Math.hypot(Math.max(lo[0] - x, 0, x - hi[0]), Math.max(lo[1] - y, 0, y - hi[1]), 3 * Math.max(lo[2] - feet - 1, 0, feet - hi[2]));
  };
  async function load() {
    const pat = get(base + "tex/patterns.json"), queue = [];
    let start = opts.start;
    const files = await Promise.all(SETS.map((n) => get(base + n + "/school.json")));
    files.forEach((data, k) => {
      const [ox, oy, oz] = data.off || [0, 0, 0], at = (p) => [p[0] + ox, p[1] + oy, p[2] + oz];
      for (const b of data.solid) solids.push({ x0: b[0] + ox, y0: b[1] + oy, z0: b[2] + oz, x1: b[3] + ox, y1: b[4] + oy, z1: b[5] + oz });
      makeDoors(data.doors.map((d) => Object.assign({}, d, { c: at(d.c) })));
      for (const z of data.zones) queue.push({ id: z.id, dir: base + SETS[k] + "/", off: [ox, oy, oz], cube: z.cube.map(at), up: z.up, see: z.see ? [...at(z.see.slice(0, 3)), ...at(z.see.slice(3))] : null });
      for (const b of data.est || []) guess.push([...at(b.slice(0, 3)), ...at(b.slice(3, 6)), b[6]]);
      if (!start) start = [...at(data.start), data.start[3]];
    });
    buckets();
    camera.position.set(start[0], EYE, -start[1]); feet = start[2]; yaw = THREE.MathUtils.degToRad(start[3] || 0);
    pending = queue.length;
    let done = 0;
    const total = queue.length, pats = await pat;
    const pictures = {};                                        // a pattern is fetched when the first zone needs it
    const picture = (p) => pictures[p.file] || (pictures[p.file] = loadTex(base + "tex/" + p.file, true, !p.image).then((t) => { textures[p.file] = t; }));
    while (queue.length) {
      queue.sort((a, b) => gap(a) - gap(b));
      if (phone && done && gap(queue[0]) > 25) {                  // phones: only what is close, the rest when the walker gets there
        progress.style.display = "none"; pending = 0;
        await new Promise((ok) => setTimeout(ok, 500));
        if (!alive) return;
        continue;
      }
      progress.style.display = ""; pending = queue.length;
      const z = queue.shift();
      const [gltf, light] = await Promise.all([
        again(() => new Promise((ok, no) => glb.load(z.dir + z.id + ".glb", ok, undefined, no))),
        loadTex(z.dir + z.id + "_lm.jpg", true, false)]);
      if (!alive) return;
      light.anisotropy = 2;
      const zone = zones[z.id] = { id: z.id, light, shiny: [], cube: z.cube, up: z.up, see: z.see, nodes: [], on: true, tex: new Set([light]), env: null };
      const cache = {}, need = new Set();
      gltf.scene.traverse((o) => { if (o.isMesh) need.add(o.material.name); });
      await Promise.all([...need].map((name) => { const q = name.replace(/[.]\d{3}$/, "").split("|"), p = q[0] === "img" ? pats[q[1]] : pats[q[0]]; return p ? picture(p) : null; }));
      if (!alive) return;
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        const name = o.material.name;
        o.material.dispose();
        o.material = cache[name] || (cache[name] = material(name, zone, pats));
        if (o.material.uniforms.map.value) zone.tex.add(o.material.uniforms.map.value);
        if (o.material.defines.SHINY && !o.geometry.attributes.normal) o.geometry.computeVertexNormals();
        o.frustumCulled = true;
      });
      for (const node of gltf.scene.children.slice()) {
        node.position.x += z.off[0]; node.position.y += z.off[2]; node.position.z -= z.off[1];
        world.add(node);
        zone.nodes.push(node);
        node.updateMatrixWorld(true);
        const leaf = leafByNode[node.name];
        if (leaf) leaf.nodes.push(node); else findPanes(zone, node);
      }
      capture(zone);
      done += 1; pending = queue.length;
      progress.textContent = "불러오는 중 " + Math.round(100 * done / total) + "%";
      if (done === 1) {
        loaded = true;
        canvas.classList.add("ready");
        if (opts.onReady) opts.onReady();
      }
    }
    progress.remove();
    for (const z of Object.values(zones)) {                     // again, now that neighbouring zones are there, one per frame
      capture(z);
      if (!opts.steady) await new Promise((ok) => setTimeout(ok, 30));
      if (!alive) return;
    }
  }
  load().catch((err) => { console.error("school failed to load", err); progress.textContent = "불러오지 못했습니다. 새로고침해 주세요."; host.appendChild(progress); });

  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    progress.textContent = "그래픽 메모리가 부족해 화면이 멈췄습니다. 다른 탭을 닫고 새로고침해 주세요.";
    host.appendChild(progress);
  });

  // -- doors: the modelled leaves, turning on their hinges
  const leafByNode = {};
  function makeDoors(list) {
    doors = doors.concat(list.map((d) => {
      const along = d.along === "x", half = d.w / 2, t = Math.max(d.t, 0.05) / 2;
      const box = along ? { x0: d.c[0] - half, x1: d.c[0] + half, y0: d.c[1] - t, y1: d.c[1] + t }
        : { x0: d.c[0] - t, x1: d.c[0] + t, y0: d.c[1] - half, y1: d.c[1] + half };
      box.z0 = d.c[2]; box.z1 = d.c[2] + d.h;
      const door = { id: d.id, c: d.c, w: d.w, along, locked: d.locked, empty: !!d.empty, box, open: false, angle: 0, target: 0, shut: !d.locked, leaves: [] };
      for (const l of d.leaves) {
        const a = THREE.MathUtils.degToRad(l.rz);
        const leaf = { nodes: [], nx: -Math.sin(a), ny: Math.cos(a) };      // where the free edge goes for a positive turn
        leaf.sign = along ? Math.sign(leaf.ny) : Math.sign(leaf.nx);
        leafByNode[l.node] = leaf;
        door.leaves.push(leaf);
      }
      return door;
    }));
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
      const ahead = dist > 0.02 ? (dx * fx + dy * fy) / dist : 1, score = dist + (ahead < 0 ? 0.8 : 0);   // between two doors, the one being looked at
      if (score >= bestD || (dist > 0.5 && ahead < 0.45)) continue;
      best = d; bestD = score;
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
  const KEY = window.matchMedia("(pointer: coarse)").matches ? "" : "E · ";      // no keyboard on a phone
  // Rooms nobody filmed: only their size comes from the floor plan, so say so while the walker is inside.
  const guess = [], note = document.createElement("div");
  note.className = "hint guess"; const NOTE = "추정 · 영상에 안 찍혀 크기만 맞춘 곳"; note.style.display = "none"; host.appendChild(note);
  let guessing = null;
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
    const text = !near ? "" : near.empty ? "안은 아직 없음" : near.locked ? "잠긴 문" : KEY + (near.open ? "문 닫기" : "문 열기");
    if (text !== promptText) { promptText = text; prompt.textContent = text; prompt.style.display = text ? "" : "none"; prompt.disabled = !!(near && near.locked); }
    const at = guess.find((b) => px() > b[0] && px() < b[3] && py() > b[1] && py() < b[4] && feet > b[2] - 0.1 && feet < b[5] + 0.3);
    const g = at ? at[6] || NOTE : null;
    if (g !== guessing) { guessing = g; note.textContent = g || ""; note.style.display = g ? "" : "none"; }
    prompt.style.translate = shake ? Math.sin(shake * 60) * 5 + "px 0" : "";
  }

  // -- collision: everything solid is an upright box
  // sorted into 4 m squares, so only the few nearby are looked at
  const SQ = 4, grid = new Map(), none = [];
  function buckets() {
    grid.clear();
    for (const b of solids) for (let i = Math.floor((b.x0 - 0.5) / SQ); i <= Math.floor((b.x1 + 0.5) / SQ); i++) for (let j = Math.floor((b.y0 - 0.5) / SQ); j <= Math.floor((b.y1 + 0.5) / SQ); j++) {
      const k = i * 4096 + j;
      if (grid.has(k)) grid.get(k).push(b); else grid.set(k, [b]);
    }
  }
  const around = (x, y) => grid.get(Math.floor(x / SQ) * 4096 + Math.floor(y / SQ)) || none;
  function hits(x, y, r, lo, hi) {
    for (const b of around(x, y)) if (b.z1 > lo && b.z0 < hi && overlaps(b, x, y, r)) return true;
    for (const d of doors) if (d.shut && d.box.z1 > lo && d.box.z0 < hi && overlaps(d.box, x, y, r)) return true;
    return false;
  }
  function groundAt(x, y, from) {
    let g = -Infinity;
    for (const b of around(x, y)) if (b.z1 <= from + 1e-4 && b.z1 > g && overlaps(b, x, y, 0.1)) g = b.z1;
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
    if (e.type === "keydown" && e.target.closest && e.target.closest("button, dialog")) return;      // a focused button keeps its own Space and arrows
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
  const target = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, stencilBuffer: true, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const under = camera.clone();
  const size = new THREE.Vector2(), plane = new THREE.Plane(), clip = new THREE.Vector4(), corner = new THREE.Vector4();
  const nothing = new THREE.Texture();
  const LAMP = opts.lamp || 16;                                 // a ceiling lamp against the walls it lights, as measured in the videos
  let mirrorWanted = opts.mirror !== false;
  const e3 = new THREE.Vector3();
  // The walker's own view, with the near plane laid onto the mirror, so only what stands in front of the mirror is drawn in it.
  function lookBehind(pl) {
    under.matrixAutoUpdate = false; under.matrixWorldAutoUpdate = false;
    under.matrixWorld.copy(camera.matrixWorld); under.matrixWorldInverse.copy(camera.matrixWorldInverse);
    under.projectionMatrix.copy(camera.projectionMatrix);
    pl.applyMatrix4(under.matrixWorldInverse);
    clip.set(pl.normal.x, pl.normal.y, pl.normal.z, pl.constant);
    const p = under.projectionMatrix.elements;
    corner.set((Math.sign(clip.x) + p[8]) / p[0], (Math.sign(clip.y) + p[9]) / p[5], -1, (1 + p[10]) / p[14]);
    clip.multiplyScalar(2 / clip.dot(corner));
    p[2] = clip.x; p[6] = clip.y; p[10] = clip.z + 1; p[14] = clip.w;
    under.projectionMatrixInverse.copy(under.projectionMatrix).invert();
  }
  // The floor smears its reflection up and down, past the foot of a wall; what is in the closed rooms behind it must not show there.
  const ROOMS = /^(crm\d|r\d|mroom|m3stu|m3clu|m3grp|m3inf)$/;
  function closedRooms() {
    const x = px(), y = py(), inside = (z) => z.cube && x > z.cube[0][0] && x < z.cube[1][0] && y > z.cube[0][1] && y < z.cube[1][1] && feet > z.cube[0][2] - 0.6 && feet < z.cube[1][2] - 0.6;
    const all = Object.values(zones);
    if (!all.some((z) => !ROOMS.test(z.id) && inside(z))) return [];
    for (const d of doors) if ((d.open || d.angle) && Math.abs(d.c[2] - feet) < 1 && Math.hypot(d.c[0] - x, d.c[1] - y) < 14) return [];
    return all.filter((z) => ROOMS.test(z.id) && z.on);
  }
  function drawMirror() {
    let h = null;
    for (const z of FLOORS) if (feet > z - 0.12) h = z;
    shared.mirrorOn.value = 0;
    if (!mirrorWanted || h === null || !loaded) return;
    renderer.getDrawingBufferSize(size);
    const k = phone ? 0.35 : 0.5, w = Math.max(2, Math.round(size.x * k)), hh = Math.max(2, Math.round(size.y * k));
    if (target.width !== w || target.height !== hh) target.setSize(w, hh);
    camera.updateMatrixWorld();
    lookBehind(plane.set(e3.set(0, -1, 0), h - 0.004));
    world.scale.y = -1; world.position.y = 2 * h; world.updateMatrixWorld(true);
    shared.mirror.value = nothing;
    renderer.setRenderTarget(target);
    shared.raw.value = 1; shared.lamp.value = LAMP;
    const away = closedRooms();
    for (const z of away) for (const n of z.nodes) n.visible = false;
    renderer.render(scene, under);
    for (const z of away) for (const n of z.nodes) n.visible = true;
    shared.raw.value = 0; shared.lamp.value = 1;
    renderer.setRenderTarget(null);
    world.scale.y = 1; world.position.y = 0; world.updateMatrixWorld(true);
    shared.mirror.value = target.texture; shared.planeY.value = h; shared.mirrorOn.value = 1;
  }
  // The window that fills most of the view gets a true mirror picture; every other pane makes do with the cube pictures.
  const glassy = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, stencilBuffer: true, samples: 4 });
  let paneWanted = opts.pane !== false, pane = null, nextPane = null, paneTick = 0, paneK = 0;
  const vp = new THREE.Matrix4(), dot4 = new THREE.Vector4();
  function blocked(q, stop) {                                   // is something solid between the eye and this spot?
    const ox = px(), oy = py(), oz = camera.position.y, dx = q.x - ox, dy = -q.z - oy, dz = q.y - oz;
    for (const b of solids) {
      let t0 = 0.02, t1 = stop;
      for (const [o, d, lo, hi] of [[ox, dx, b.x0, b.x1], [oy, dy, b.y0, b.y1], [oz, dz, b.z0, b.z1]]) {
        if (Math.abs(d) < 1e-6) { if (o < lo || o > hi) t1 = -1; } else { const a = (lo - o) / d, c = (hi - o) / d; t0 = Math.max(t0, Math.min(a, c)); t1 = Math.min(t1, Math.max(a, c)); }
        if (t0 >= t1) break;
      }
      if (t0 < t1) return true;
    }
    return false;
  }
  function choosePane() {
    vp.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    const c = camera.position, list = [];
    for (const pl of planes.values()) {
      const h = c[pl.ax] * pl.s - pl.at;
      if (h < 0.03 || h > 14 || (phone && !pl.mir)) continue;
      let w = 0; const inView = [];
      for (const d of pl.dots) {
        if (!d.zone.on) continue;
        const d2 = d.q.distanceToSquared(c);
        if (d2 > 225) continue;
        dot4.set(d.q.x, d.q.y, d.q.z, 1).applyMatrix4(vp);
        if (dot4.w < 0 || Math.abs(dot4.x) > dot4.w || Math.abs(dot4.y) > dot4.w) continue;
        const cos = h / Math.sqrt(d2), part = d.dA * cos / Math.max(d2, 0.1) * (pl.mir ? 3 : 0.15 + 0.85 * Math.pow(1 - cos, 3));
        w += part; inView.push(d.q);
      }
      if (w > 0.004) list.push({ pl, w: w * (pl === pane ? 1.4 : 1), h, inView });
    }
    list.sort((a, b) => b.w - a.w);
    let best = null, bestW = 0;
    for (const o of list.slice(0, 4)) {
      if (o.w <= bestW) break;
      const step = Math.max(1, Math.floor(o.inView.length / 7)); let free = 0, n = 0;
      for (let i = step >> 1; i < o.inView.length; i += step) { n++; if (!blocked(o.inView[i], Math.max(0, 1 - 0.3 / o.h))) free++; }
      const w = o.w * free / Math.max(1, n);
      if (w > bestW) { bestW = w; best = o.pl; }
    }
    return bestW > 0.004 ? best : null;
  }
  function drawPane(all) {
    shared.paneOn.value = 0;
    if (!paneWanted || !loaded) return;
    camera.updateMatrixWorld();
    if (all) { pane = nextPane = choosePane(); paneK = 1; }
    else {
      if (++paneTick % 6 === 0) nextPane = choosePane();
      if (nextPane !== pane) { paneK -= 0.12; if (paneK <= 0) { pane = nextPane; paneK = 0; } } else if (pane) paneK = Math.min(1, paneK + 0.12);
    }
    if (!pane || paneK <= 0) return;
    renderer.getDrawingBufferSize(size);
    const kq = pane.mir ? (phone ? 0.6 : 1) : 0.6, w = Math.max(2, Math.round(size.x * kq)), hh = Math.max(2, Math.round(size.y * kq)), ax = pane.ax, at = pane.at * pane.s;
    if (glassy.width !== w || glassy.height !== hh) glassy.setSize(w, hh);
    lookBehind(plane.set(e3.copy(pane.n).negate(), pane.at - 0.003));
    world.scale[ax] = -1; world.position[ax] = 2 * at; world.updateMatrixWorld(true);
    const on = shared.mirrorOn.value;
    shared.pane.value = nothing; shared.mirrorOn.value = 0; shared.raw.value = 1; shared.lamp.value = pane.mir ? 1 : LAMP / 4;
    renderer.setRenderTarget(glassy);
    renderer.render(scene, under);
    renderer.setRenderTarget(null);
    shared.raw.value = 0; shared.lamp.value = 1; shared.mirrorOn.value = on;
    world.scale[ax] = 1; world.position[ax] = 0; world.updateMatrixWorld(true);
    shared.pane.value = glassy.texture; shared.paneAt.value.set(pane.n.x, 0, pane.n.z, pane.at); shared.paneOn.value = paneK;
  }
  // Windows and metal close by reflect what stands around the walker. Two cube pictures take turns: while one is shown,
  // the other is drawn anew from where the walker is now, one side per frame, and only after walking a little.
  // (a stencil makes the depth 24 bits deep, so that a board and its backing 2 mm behind stay apart)
  const EYES = [0, 1].map(() => {
    const t = new THREE.WebGLCubeRenderTarget(512, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, stencilBuffer: true });
    return { target: t, cube: new THREE.CubeCamera(0.12, 60, t), at: new THREE.Vector3(1e9, 0, 0) };
  });
  let nearWanted = opts.near !== false && !phone, shownEye = 0, side = 6, stale = false;
  function drawNear(all) {
    if (!nearWanted || !loaded) { shared.nearOn.value = 0; return; }
    const e = EYES[1 - shownEye];
    if (side > 5) {
      if (!stale && EYES[shownEye].at.distanceTo(camera.position) < 0.7) return;
      stale = false; side = 0;
      e.at.copy(camera.position); e.cube.position.copy(e.at); e.cube.updateMatrixWorld(true);
      if (e.cube.coordinateSystem === null) { e.cube.coordinateSystem = renderer.coordinateSystem; e.cube.updateCoordinateSystem(); e.cube.updateMatrixWorld(true); }
    }
    const on = shared.nearOn.value;
    shared.nearOn.value = 0; shared.mirrorOn.value = 0; shared.paneOn.value = 0; shared.raw.value = 1; shared.lamp.value = LAMP / 4;
    do {
      e.target.texture.generateMipmaps = side === 5;             // smaller copies once all six sides are there
      renderer.setRenderTarget(e.target, side);
      renderer.render(scene, e.cube.children[side]);
      side++;
    } while (all && side < 6);
    renderer.setRenderTarget(null);
    e.target.texture.generateMipmaps = true;
    shared.raw.value = 0; shared.lamp.value = 1; shared.nearOn.value = on;
    if (side > 5) { shownEye = 1 - shownEye; shared.near.value = e.target.texture; shared.nearAt.value.copy(e.at); shared.nearOn.value = 1; }
  }
  // Slow machine: give up the walker's own reflections, then the floor mirror, then some resolution.
  let slow = 0, frames = 0, ratio = renderer.getPixelRatio();
  function watch(dt) {
    if (pending > 0 || ++frames < 60) return;
    slow = dt > 0.034 ? slow + 1 : Math.max(0, slow - 0.5);
    if (slow < 45) return;
    slow = 0; frames = 0;
    if (ratio > 1) { ratio = 1; renderer.setPixelRatio(1); loop.resize(); }
    else if (paneWanted) paneWanted = false;
    else if (nearWanted) nearWanted = false;
    else if (mirrorWanted) mirrorWanted = false;
    else if (ratio > 0.7) { ratio = 0.7; renderer.setPixelRatio(ratio); loop.resize(); }
  }
  function draw(all) { showRooms(null); drawNear(all === true); shared.paneOn.value = 0; drawMirror(); drawPane(all === true); renderer.render(scene, camera); if (clock % 20 === 0) tidy(); }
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
      for (const z of Object.values(zones)) if (z.env) z.env.dispose();
      target.dispose(); glassy.dispose();
      for (const e of EYES) e.target.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      for (const n of [canvas, stick, hop, prompt, note, progress]) n.remove();
    }
  };
}

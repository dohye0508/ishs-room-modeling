// Real-time 3D views: an orbiting object viewer and a first-person walk through the lobby.
// Blender exports glTF with +Y up, so Blender (x, y, z) is three (x, z, -y).
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const loader = new GLTFLoader();

export function makeRenderer(host, label) {
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" }); } catch (err) {
    const note = document.createElement("p");                 // 3D turned off in this browser: say so instead of showing a blank stage
    note.className = "hint load";
    note.textContent = "이 브라우저는 3D 화면이 꺼져 있습니다. 크롬이나 엣지에서 열어 주세요.";
    host.appendChild(note);
    throw err;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", label);
  host.appendChild(canvas);
  return renderer;
}

function roomEnvironment(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
  return texture;
}

function disposeScene(root) {
  root.traverse((o) => {
    if (o.geometry) o.geometry.dispose();
    const mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    for (const m of mats) {
      for (const key in m) if (m[key] && m[key].isTexture) m[key].dispose();
      m.dispose();
    }
  });
}

// Keeps the drawing buffer matched to the host box and runs `frame(dt)` only while the canvas is on screen.
export function runLoop(host, renderer, camera, frame) {
  let raf = 0, last = 0, alive = true, paused = false, onScreen = true;
  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  const ro = new ResizeObserver(resize);
  ro.observe(host);
  const io = new IntersectionObserver((entries) => { onScreen = entries[0].isIntersecting; kick(); });
  io.observe(host);
  function tick(now) {
    raf = 0;
    if (!alive || paused || !onScreen || document.hidden) return;
    const dt = Math.min(0.05, (now - last) / 1000 || 0.016);
    last = now;
    frame(dt);
    raf = requestAnimationFrame(tick);
  }
  function kick() { if (!raf && alive && !paused) { last = performance.now(); raf = requestAnimationFrame(tick); } }
  document.addEventListener("visibilitychange", kick);
  resize();
  kick();
  return {
    resize,
    pause() { paused = true; cancelAnimationFrame(raf); raf = 0; },
    resume() { paused = false; resize(); kick(); },
    stop() {
      alive = false;
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      document.removeEventListener("visibilitychange", kick);
    }
  };
}

// ---- object: orbit, zoom -----------------------------------------------------------------------------
// kind: "wall" (open back, so the orbit stays in front), "ceil" (seen from below) or anything else.
export function createObjectView(host, url, kind, onReady) {
  const renderer = makeRenderer(host, "드래그해서 돌려 보기");
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.15;
  const canvas = renderer.domElement;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x8d9195);
  const env = roomEnvironment(renderer);
  scene.environment = env;
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  scene.add(key, new THREE.AmbientLight(0xffffff, 0.25));
  const camera = new THREE.PerspectiveCamera(32, 4 / 3, 0.01, 100);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.enablePan = false;
  controls.rotateSpeed = 0.9;
  controls.zoomSpeed = 0.9;
  let model = null, alive = true;

  loader.load(url, (gltf) => {
    if (!alive) { disposeScene(gltf.scene); return; }
    model = gltf.scene;
    scene.add(model);
    const box = new THREE.Box3().setFromObject(model);
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.01);
    const narrow = Math.max(1, 1 / Math.max(host.clientWidth / Math.max(host.clientHeight, 1), 0.4));   // tall pane: step back
    const dist = radius / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.08 * Math.min(narrow, 1.7);
    const dir = new THREE.Vector3(-0.55, kind === "ceil" ? -0.5 : kind === "wall" ? 0.25 : 0.42, 1).normalize();
    camera.position.copy(center).addScaledVector(dir, dist);
    camera.near = dist / 100;
    camera.far = dist * 20;
    camera.updateProjectionMatrix();
    controls.target.copy(center);
    controls.minDistance = radius * 0.7;
    controls.maxDistance = dist * 2.2;
    controls.minPolarAngle = 0.12;
    controls.maxPolarAngle = Math.PI - 0.12;
    if (kind === "wall") { controls.minAzimuthAngle = -1.4; controls.maxAzimuthAngle = 1.4; }
    key.position.copy(center).add(new THREE.Vector3(-1.2, kind === "ceil" ? -1.4 : 1.8, 2).multiplyScalar(radius * 3));
    key.target.position.copy(center);
    scene.add(key.target);
    controls.update();
    canvas.classList.add("ready");
    if (onReady) onReady();
  }, undefined, (err) => { console.warn("model failed to load", url, err); });

  canvas.addEventListener("pointerdown", () => canvas.classList.add("grabbing"));
  const up = () => canvas.classList.remove("grabbing");
  window.addEventListener("pointerup", up);

  const loop = runLoop(host, renderer, camera, () => { controls.update(); renderer.render(scene, camera); });

  return {
    camera, controls,
    // Arrow keys: a small turn, like a drag.
    nudge(dx, dy) {
      const offset = camera.position.clone().sub(controls.target);
      const s = new THREE.Spherical().setFromVector3(offset);
      s.theta = THREE.MathUtils.clamp(s.theta + dx * 0.16, controls.minAzimuthAngle, controls.maxAzimuthAngle);
      s.phi = THREE.MathUtils.clamp(s.phi + dy * 0.12, controls.minPolarAngle, controls.maxPolarAngle);
      camera.position.copy(controls.target).add(offset.setFromSpherical(s));
    },
    destroy() {
      alive = false;
      loop.stop();
      window.removeEventListener("pointerup", up);
      controls.dispose();
      if (model) disposeScene(model);
      env.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
    }
  };
}

// ---- lobby: first-person walk ------------------------------------------------------------------------
const EYE = 1.55, WALK = 1.6, RUN = 3.2, REACH = 0.35;
const RAY_HEIGHTS = [0.4, 0.9, 1.45];   // above the feet; the lowest clears a stair riser
const STEP_UP = 0.24;

export function createLobbyWalk(host, url, options) {
  const opts = typeof options === "function" ? { onReady: options } : (options || {});
  const onReady = opts.onReady;
  const start = opts.start || [7.6, 4.6, 0];     // Blender x, y and heading in degrees (0 looks along +Y)
  const renderer = makeRenderer(host, (opts.label || "로비") + " 걸어 보기");
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const canvas = renderer.domElement;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xbfd3e6);
  const env = roomEnvironment(renderer);
  scene.environment = env;
  scene.add(new THREE.HemisphereLight(0xffffff, 0xd6d1c8, 1.15));
  // Sunlight comes in through the glass wall from the courtyard (Blender -X / +Y side).
  const sun = new THREE.DirectionalLight(0xfff1dc, 2.0);
  sun.position.set(-9, 7, -10);
  sun.target.position.set(7, 0, -5.5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.03;
  scene.add(sun, sun.target);

  const camera = new THREE.PerspectiveCamera(72, 4 / 3, 0.05, 120);
  camera.rotation.order = "YXZ";
  let feet = start[3] || 0;               // height of the floor under the walker
  camera.position.set(start[0], feet + EYE, -start[1]);
  let yaw = THREE.MathUtils.degToRad(start[2] || 0), pitch = 0;   // yaw 0 looks along three -Z (Blender +Y)
  const down = new THREE.Vector3(0, -1, 0), up = new THREE.Vector3(0, 1, 0);
  const GRAVITY = 13, JUMP = 3.9;            // about 0.58 m high
  let vy = 0, grounded = true;
  const solids = [];
  const bounds = new THREE.Box3();
  const ray = new THREE.Raycaster();
  const origin = new THREE.Vector3(), dirv = new THREE.Vector3();
  let model = null, alive = true, loaded = false, moved = false, baked = false, partsLoaded = 0;

  // One model, or a building made of several: [{ url, rot (deg about the vertical), t: [x, y, z] in Blender metres }]
  // If the graphics context dies (usually out of memory), say so instead of leaving a blank frame.
  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    const note = document.createElement("p");
    note.className = "hint";
    note.style.cssText = "left:50%;top:50%;bottom:auto;transform:translate(-50%,-50%)";
    note.textContent = "그래픽 메모리가 부족해 화면이 멈췄습니다. 다른 탭을 닫고 새로고침해 주세요.";
    host.appendChild(note);
  });
  const parts = Array.isArray(url) ? url : [{ url, rot: 0, t: [0, 0, 0] }];
  model = new THREE.Group();
  scene.add(model);
  let pending = parts.length;
  function adopt(root) {
    root.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      const clear = mats.some((m) => m.transparent || m.opacity < 1);
      const glow = mats.some((m) => m.emissive && (m.emissive.r + m.emissive.g + m.emissive.b) > 0.05);
      o.castShadow = !clear && !glow;
      o.receiveShadow = !glow;
      for (const m of mats) { m.envMapIntensity = 0.35; if (clear) m.depthWrite = false; }
      // Surfaces baked in Blender already carry lighting, shadows and tone: draw them as they are.
      if (mats.length === 1 && mats[0].map && /^lit_/.test(mats[0].name || "")) {
        const map = mats[0].map;
        map.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
        o.material = new THREE.MeshBasicMaterial({ map, toneMapped: false });
        mats[0].dispose();
        o.castShadow = o.receiveShadow = false;
        baked = true;
      }
      solids.push(o);
    });
    if (baked) {
      renderer.toneMapping = THREE.NoToneMapping;
      renderer.shadowMap.enabled = false;
      sun.castShadow = false;
      sun.intensity = 0.6;
      scene.background = new THREE.Color(0xcfe0ee);
    }
    model.add(root);
    root.updateMatrixWorld(true);
    bounds.setFromObject(model);
  }
  function ready() {
    if (loaded) return;
    // Fit the shadow frustum to the model.
    const c = bounds.getCenter(new THREE.Vector3()), r = bounds.getSize(new THREE.Vector3()).length() / 2;
    sun.target.position.set(c.x, 0, c.z);
    sun.position.set(c.x - 0.75 * r, 0.6 * r, c.z - 0.55 * r);
    const sc = sun.shadow.camera;
    sc.left = sc.bottom = -r; sc.right = sc.top = r; sc.near = 0.1; sc.far = r * 3;
    sc.updateProjectionMatrix();
    loaded = true;
    canvas.classList.add("ready");
    if (onReady) onReady();
  }
  // Plain boxes that close gaps between parts (stair shaft floor, cap and lintels).
  for (const e of (opts.extras || [])) {
    const w = e.hi[0] - e.lo[0], d = e.hi[1] - e.lo[1], h = e.hi[2] - e.lo[2];
    const box = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: e.color || "#e9ebe8", toneMapped: false }));
    box.position.set(e.lo[0] + w / 2, e.lo[2] + h / 2, -(e.lo[1] + d / 2));
    model.add(box);
    solids.push(box);
  }
  // Doors: leaves hinged at the jamb. They are solid while shut, swing away from the walker on approach
  // and close again behind. { c: [x, y, z] centre of the sill, w, h, along: "x" | "y", kind }
  const DOOR_COLOR = { wood: "#a9783c", dark: "#4a3a30", padded: "#27314f", glass: "#6f8fa8" };
  const leaves = [];
  for (const d of (opts.doors || [])) {
    const n = d.w > 1.45 ? 2 : 1, jamb = 0.07, lw = (d.w - 2 * jamb) / n, lh = d.h - jamb;
    const ax = d.along === "x" ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, -1);
    const centre = new THREE.Vector3(d.c[0], d.c[2], -d.c[1]);
    for (let k = 0; k < n; k++) {
      const dir = k === 0 ? 1 : -1;                                   // this leaf runs along dir * ax from its hinge
      const a = ax.clone().multiplyScalar(dir);
      const pivot = new THREE.Group();
      pivot.position.copy(centre).addScaledVector(ax, (k === 0 ? -1 : 1) * (d.w / 2 - jamb));
      const base = Math.atan2(-a.z, a.x);
      pivot.rotation.y = base;
      const glass = d.kind === "glass";
      const leaf = new THREE.Mesh(new THREE.BoxGeometry(lw + 0.004, lh, 0.045),
        new THREE.MeshBasicMaterial({ color: DOOR_COLOR[d.kind] || DOOR_COLOR.wood, toneMapped: false, transparent: glass, opacity: glass ? 0.45 : 1 }));
      leaf.position.set(lw / 2, lh / 2 + 0.01, 0);
      pivot.add(leaf);
      const trim = new THREE.MeshBasicMaterial({ color: d.kind === "padded" ? "#c9a24a" : "#c9cbcc", toneMapped: false });
      for (const side of [-1, 1]) {
        const pull = new THREE.Mesh(new THREE.BoxGeometry(0.03, d.kind === "padded" ? 0.7 : 0.16, 0.03), trim);
        pull.position.set(lw - 0.12, 1.05, side * 0.045);
        pivot.add(pull);
      }
      if (d.kind === "padded") {
        const kick = new THREE.Mesh(new THREE.BoxGeometry(lw - 0.01, 0.12, 0.05), trim);
        kick.position.set(lw / 2, 0.07, 0);
        pivot.add(kick);
      }
      model.add(pivot);
      solids.push(leaf);
      leaves.push({ pivot, leaf, base, angle: 0, target: 0, solid: true, centre, sill: d.c[2],
                    out: new THREE.Vector3(a.z, 0, -a.x) });        // where the free edge goes for a positive swing
    }
  }
  // The door the walker could use now: close by, on this floor and roughly ahead.
  function nearDoor() {
    let best = null, bestD = 2.3;
    const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    for (const L of leaves) {
      const dx = L.centre.x - camera.position.x, dz = L.centre.z - camera.position.z, dist = Math.hypot(dx, dz);
      if (Math.abs(feet - L.sill) > 1.0 || dist >= bestD) continue;
      if (dist > 0.9 && (dx * fx + dz * fz) / dist < 0.25) continue;
      best = L; bestD = dist;
    }
    return best;
  }
  function useDoor() {
    const near = nearDoor();
    if (!near) return false;
    const open = near.target === 0;
    for (const L of leaves) {
      if (L.centre !== near.centre) continue;                        // both leaves of a double door share the centre
      if (open) {
        const dx = camera.position.x - L.centre.x, dz = camera.position.z - L.centre.z;
        L.target = (dx * L.out.x + dz * L.out.z > 0 ? -1 : 1) * 1.48;  // swing away from the walker
        if (L.solid) { L.solid = false; const i = solids.indexOf(L.leaf); if (i >= 0) solids.splice(i, 1); }
      } else L.target = 0;
    }
    return true;
  }
  const prompt = document.createElement("button");
  prompt.type = "button";
  prompt.className = "hint";
  prompt.style.cssText = "left:50%;bottom:18%;transform:translateX(-50%);cursor:pointer;display:none;opacity:1";
  prompt.addEventListener("click", () => { useDoor(); canvas.focus({ preventScroll: true }); });
  host.appendChild(prompt);
  let promptText = "";
  function updateDoors(dt) {
    for (const L of leaves) {
      if (L.angle !== L.target) {
        const step = 2.6 * dt, diff = L.target - L.angle;
        L.angle = Math.abs(diff) <= step ? L.target : L.angle + Math.sign(diff) * step;
        L.pivot.rotation.y = L.base + L.angle;
        if (L.angle === 0 && !L.solid) { L.solid = true; solids.push(L.leaf); }
      }
    }
    const near = leaves.length ? nearDoor() : null;
    const text = near ? (near.target === 0 ? "E · 문 열기" : "E · 문 닫기") : "";
    if (text !== promptText) { promptText = text; prompt.textContent = text; prompt.style.display = text ? "" : "none"; }
  }

  parts.forEach((part, i) => {
    loader.load(part.url, (gltf) => {
      if (!alive) { disposeScene(gltf.scene); return; }
      const t = part.t || [0, 0, 0];
      const holder = new THREE.Group();
      holder.position.set(t[0], t[2], -t[1]);
      holder.rotation.y = THREE.MathUtils.degToRad(part.rot || 0);
      if (part.s) holder.scale.set(part.s[0], part.s[2], part.s[1]);   // Blender x, y, z
      holder.add(gltf.scene);
      adopt(holder);
      pending -= 1;
      if (i === 0 || pending === 0) ready();      // the first part holds the starting point
    }, undefined, (err) => { pending -= 1; console.warn("model failed to load", part.url, err); });
  });

  // -- look
  function look(dx, dy, scale) {
    yaw -= dx * scale;
    pitch = THREE.MathUtils.clamp(pitch - dy * scale, -1.25, 1.25);
  }
  const locked = () => document.pointerLockElement === canvas;
  let drag = null;
  canvas.addEventListener("pointerdown", (e) => {
    canvas.focus({ preventScroll: true });
    if (locked()) { useDoor(); return; }          // a click while looking around uses the door ahead
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, travel: 0, mouse: e.pointerType === "mouse" };
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (locked()) { look(e.movementX, e.movementY, 0.0022); return; }
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    drag.travel += Math.abs(dx) + Math.abs(dy);
    drag.x = e.clientX; drag.y = e.clientY;
    look(-dx, -dy, 0.0042);             // dragging pulls the view along with the finger
  });
  function endDrag(e) {
    if (!drag || e.pointerId !== drag.id) return;
    const click = drag.mouse && drag.travel < 5;
    drag = null;
    if (click && canvas.requestPointerLock) {
      try { const p = canvas.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch (err) { /* drag look still works */ }
    }
  }
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);

  // -- move
  const keys = new Set();
  const MOVE_KEYS = ["KeyW", "KeyA", "KeyS", "KeyD", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "ShiftLeft", "ShiftRight", "Space", "KeyE"];
  let active = true;
  function onKey(e) {
    if (!active || e.altKey || e.ctrlKey || e.metaKey || MOVE_KEYS.indexOf(e.code) < 0) return;
    if (e.code === "KeyE") { if (e.type === "keydown" && !e.repeat) useDoor(); return; }
    if (e.type === "keydown") { keys.add(e.code); if (e.code.indexOf("Arrow") === 0 || e.code === "Space") e.preventDefault(); }
    else keys.delete(e.code);
  }
  const clearKeys = () => keys.clear();
  window.addEventListener("keydown", onKey);
  window.addEventListener("keyup", onKey);
  window.addEventListener("blur", clearKeys);

  // Touch joystick (left thumb moves, the rest of the canvas looks).
  const stick = document.createElement("div");
  stick.className = "stick";
  const knob = document.createElement("i");
  stick.appendChild(knob);
  host.appendChild(stick);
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

  // True when something solid is within reach along a horizontal direction.
  function blocked(dx, dz, reach) {
    dirv.set(dx, 0, dz).normalize();
    ray.far = reach;
    for (const h of RAY_HEIGHTS) {
      origin.set(camera.position.x, feet + h, camera.position.z);
      ray.set(origin, dirv);
      if (ray.intersectObjects(solids, false).length) return true;
    }
    return false;
  }
  function advance(dt, input) {
    const turn = (input.left ? 1 : 0) - (input.right ? 1 : 0);
    yaw += turn * 1.9 * dt;
    let f = input.forward, s = input.strafe;
    const mag = Math.hypot(f, s);
    if (mag > 1) { f /= mag; s /= mag; }
    if (mag > 0.01 && loaded) {
      const speed = (input.run ? RUN : WALK) * dt;
      const sin = Math.sin(yaw), cos = Math.cos(yaw);
      const dx = (-sin * f + cos * s) * speed, dz = (-cos * f - sin * s) * speed;
      // Each axis is tested on its own, so walking into a wall at an angle slides along it.
      if (dx && !blocked(Math.sign(dx), 0, REACH + Math.abs(dx))) camera.position.x += dx;
      if (dz && !blocked(0, Math.sign(dz), REACH + Math.abs(dz))) camera.position.z += dz;
      camera.position.x = THREE.MathUtils.clamp(camera.position.x, bounds.min.x + REACH, bounds.max.x - REACH);
      camera.position.z = THREE.MathUtils.clamp(camera.position.z, bounds.min.z + REACH, bounds.max.z - REACH);
      if (!moved) { moved = true; host.classList.add("moved"); }
    }
    if (loaded) {
      origin.set(camera.position.x, feet + STEP_UP, camera.position.z);
      ray.set(origin, down);
      ray.far = 8;
      const hit = ray.intersectObjects(solids, false)[0];
      const ground = hit ? hit.point.y : feet;
      if (grounded) {
        if (input.jump) { vy = JUMP; grounded = false; }
        else if (ground < feet - 0.45) { vy = 0; grounded = false; }         // stepped off an edge: fall
        else feet += (ground - feet) * Math.min(1, dt * 14);                 // stairs: a riser at a time
      }
      if (!grounded) {
        vy -= GRAVITY * dt;
        let next = feet + vy * dt;
        if (vy > 0) {                                                        // head against the ceiling
          origin.set(camera.position.x, feet + EYE, camera.position.z);
          ray.set(origin, up);
          ray.far = 0.2 + vy * dt;
          if (ray.intersectObjects(solids, false).length) { vy = 0; next = feet; }
        } else if (next <= ground) { next = ground; vy = 0; grounded = true; }
        feet = next;
      }
    }
    camera.position.y = feet + EYE;
    camera.rotation.set(pitch, yaw, 0);
  }
  function currentInput() {
    return {
      forward: (keys.has("KeyW") || keys.has("ArrowUp") ? 1 : 0) - (keys.has("KeyS") || keys.has("ArrowDown") ? 1 : 0) - joy.y,
      strafe: (keys.has("KeyD") ? 1 : 0) - (keys.has("KeyA") ? 1 : 0) + joy.x,
      left: keys.has("ArrowLeft"), right: keys.has("ArrowRight"),
      run: keys.has("ShiftLeft") || keys.has("ShiftRight"), jump: keys.has("Space")
    };
  }

  const loop = runLoop(host, renderer, camera, (dt) => { advance(dt, currentInput()); updateDoors(dt); renderer.render(scene, camera); });

  return {
    camera,
    pos() { return [+camera.position.x.toFixed(3), +camera.position.y.toFixed(3), +camera.position.z.toFixed(3)]; },
    heading() { return [+yaw.toFixed(3), +pitch.toFixed(3)]; },
    loaded() { return loaded; },
    pending() { return pending; },
    // Deterministic stepping for checks: walk with the given input for `seconds`.
    simulate(input, seconds) {
      const base = { forward: 0, strafe: 0, left: false, right: false, run: false, jump: false };
      for (let t = 0; t < seconds; t += 1 / 60) { advance(1 / 60, Object.assign(base, input)); updateDoors(1 / 60); }
      renderer.render(scene, camera);
      return this.pos();
    },
    feet() { return +feet.toFixed(3); },
    useDoor,
    leafBox(i) { const b = new THREE.Box3().setFromObject(leaves[i].leaf); return [b.min.toArray().map((v) => +v.toFixed(2)), b.max.toArray().map((v) => +v.toFixed(2)), solids.indexOf(leaves[i].leaf) >= 0, leaves[i].solid]; },
    doors() { return leaves.map((L) => +L.angle.toFixed(2)); },
    // Checks: put the walker somewhere (Blender x, y, floor height, heading in degrees) ...
    place(x, y, z, deg) { camera.position.x = x; camera.position.z = -y; feet = z; vy = 0; grounded = true; yaw = THREE.MathUtils.degToRad(deg || 0); pitch = 0; advance(0, { forward: 0, strafe: 0 }); renderer.render(scene, camera); },
    // ... and walk towards a point the way a person would: face it, hold forward, open a door in the way.
    walkTo(x, y, seconds) {
      const inp = { forward: 1, strafe: 0, left: false, right: false, run: false, jump: false };
      let stuck = 0;
      for (let t = 0; t < (seconds || 20); t += 1 / 60) {
        const dx = x - camera.position.x, dz = -y - camera.position.z, d = Math.hypot(dx, dz);
        if (d < 0.12) return true;
        yaw = Math.atan2(-dx, -dz);
        const px = camera.position.x, pz = camera.position.z;
        advance(1 / 60, inp); updateDoors(1 / 60);
        if (Math.hypot(camera.position.x - px, camera.position.z - pz) < 0.004) {
          stuck += 1;
          if (stuck === 5) { const n = nearDoor(); if (n && n.target === 0) useDoor(); }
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
      if (model) disposeScene(model);
      env.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
      stick.remove();
    }
  };
}

// What every 3D view needs: a renderer on the page and a drawing loop.
// Blender exports glTF with +Y up, so Blender (x, y, z) is three (x, z, -y).
import * as THREE from "three";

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

// Keeps the drawing buffer matched to the host box and runs `frame(dt)` only while the canvas is on screen.
export function runLoop(host, renderer, camera, frame) {
  const base = camera.fov;
  let raf = 0, last = 0, alive = true, paused = false, onScreen = true;
  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = Math.max(base, 2 * THREE.MathUtils.radToDeg(Math.atan(0.445 / camera.aspect)));      // an upright phone still sees 48 degrees across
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

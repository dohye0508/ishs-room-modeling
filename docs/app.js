// Page behaviour: object grid and detail, lobby stage, tabs. The 3D itself lives in view3d.js.
import { createObjectView, createLobbyWalk } from "./view3d.js";

const DATA = window.VIEWER_DATA || { objects: [], lobby: {} };
const NAMES = window.VIEWER_CATALOG || {};
const objects = DATA.objects || [];
const lobby = DATA.lobby || {};

const $ = (id) => document.getElementById(id);
function el(tag, props) {
  const node = document.createElement(tag);
  Object.assign(node, props || {});
  return node;
}
const nameOf = (o) => NAMES[o.num] || o.id.replace(/^\d+_/, "").replace(/_/g, " ");
const mod = (a, n) => ((a % n) + n) % n;

// ---- objects ---------------------------------------------------------------------------------------
const grid = $("grid"), detail = $("detail");
let current = -1, opener = null, view = null;

objects.forEach((o, i) => {
  const card = el("button", { type: "button", className: "card" });
  card.appendChild(el("img", { src: o.hero, alt: "", loading: "lazy" }));
  card.appendChild(el("span", { textContent: nameOf(o) }));
  card.addEventListener("click", () => { opener = card; openDetail(i); });
  grid.appendChild(card);
});

function dropView() {
  if (view) view.destroy();
  view = null;
  $("model").textContent = "";
}
function openDetail(i) {
  current = mod(i, objects.length);
  const o = objects[current];
  $("detail-name").textContent = nameOf(o);
  dropView();
  const host = $("model");
  host.appendChild(el("img", { src: o.hero, alt: nameOf(o) }));   // shown until the model has loaded
  if (o.glb) view = createObjectView(host, o.glb, o.kind);
  $("ref-pane").hidden = !o.ref;
  document.querySelector(".detail-body").classList.toggle("solo", !o.ref);
  if (o.ref) $("ref").src = o.ref;
  detail.hidden = false;
  document.body.classList.add("locked");
  (host.querySelector("canvas") || $("close")).focus({ preventScroll: true });
}
function closeDetail() {
  if (detail.hidden) return;
  detail.hidden = true;
  document.body.classList.remove("locked");
  dropView();
  current = -1;
  if (opener) opener.focus({ preventScroll: true });
}
$("prev").addEventListener("click", () => openDetail(current - 1));
$("next").addEventListener("click", () => openDetail(current + 1));
$("close").addEventListener("click", closeDetail);

// ---- lobby -----------------------------------------------------------------------------------------
// One stage. The walk-through is created once and kept (the model is large); pictures swap in over it.
const stage = $("stage"), strip = $("strip");
stage.className = "stage frame";
const walkLayer = el("div", { className: "layer" });
const pictureLayer = el("div", { className: "layer", hidden: true });
const picture = el("img", { alt: "로비 장면" });
pictureLayer.appendChild(picture);
stage.append(walkLayer, pictureLayer);
let walk = null, lobbyIndex = -1;

const lobbyItems = [];
if (lobby.glb) lobbyItems.push({ kind: "walk", label: "걸어 보기", thumb: lobby.poster });
(lobby.renders || []).forEach((r) => lobbyItems.push({ kind: "img", src: r.src }));
if (lobby.photo) lobbyItems.push({ kind: "img", src: lobby.photo, label: "원본" });

lobbyItems.forEach((item, i) => {
  const b = el("button", { type: "button", className: "thumb" });
  b.setAttribute("aria-pressed", "false");
  const src = item.kind === "walk" ? item.thumb : item.src;
  if (src) b.appendChild(el("img", { src, alt: item.label || "장면 " + i, loading: "lazy" }));
  if (item.label) b.appendChild(el("b", { textContent: item.label }));
  b.addEventListener("click", () => showLobby(i));
  strip.appendChild(b);
});

function startWalk() {
  if (walk) { walk.setActive(true); return; }
  if (lobby.poster) walkLayer.appendChild(el("img", { src: lobby.poster, alt: "" }));
  walk = createLobbyWalk(walkLayer, lobby.glb);
  walkLayer.appendChild(el("p", { className: "hint", textContent: "WASD 이동 · 마우스 시선" }));
  window.__viewer = Object.assign(window.__viewer || {}, {
    pos: () => walk.pos(), heading: () => walk.heading(), loaded: () => walk.loaded(),
    simulate: (input, seconds) => walk.simulate(input, seconds)
  });
}
function showLobby(i) {
  if (!lobbyItems.length) return;
  lobbyIndex = mod(i, lobbyItems.length);
  const item = lobbyItems[lobbyIndex];
  const walking = item.kind === "walk";
  walkLayer.hidden = !walking;
  pictureLayer.hidden = walking;
  if (walking) startWalk();
  else { if (walk) walk.setActive(false); picture.src = item.src; }
  Array.prototype.forEach.call(strip.children, (b, k) => b.setAttribute("aria-pressed", k === lobbyIndex ? "true" : "false"));
}

// ---- tabs and keys -----------------------------------------------------------------------------------
let tab = "";
function route() {
  const want = location.hash === "#lobby" ? "lobby" : "objects";
  if (want === tab) return;
  tab = want;
  closeDetail();
  $("objects").hidden = tab !== "objects";
  $("lobby").hidden = tab !== "lobby";
  document.querySelectorAll(".tabs a").forEach((a) => {
    if (a.dataset.tab === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (tab === "lobby") showLobby(lobbyIndex < 0 ? 0 : lobbyIndex);
  else if (walk) walk.setActive(false);
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);
route();

const ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
document.addEventListener("keydown", (e) => {
  if (e.altKey || e.ctrlKey || e.metaKey || detail.hidden) return;
  if (e.key === "Escape") { closeDetail(); return; }
  if (e.key === "PageDown" || e.key === "]") { e.preventDefault(); openDetail(current + 1); return; }
  if (e.key === "PageUp" || e.key === "[") { e.preventDefault(); openDetail(current - 1); return; }
  const arrow = ARROWS[e.key];
  if (arrow && view) { e.preventDefault(); view.nudge(arrow[0], arrow[1]); }
});

window.__viewer = Object.assign(window.__viewer || {}, {
  objectCamera: () => (view ? view.camera.position.toArray().map((v) => +v.toFixed(3)) : null),
  open: (i) => openDetail(i), close: closeDetail
});

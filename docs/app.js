// Page behaviour: object grid and detail, walkable spaces, tabs. The 3D itself lives in view3d.js.
import { createObjectView, createLobbyWalk } from "./view3d.js";
import { createSchoolWalk } from "./school.js";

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

// ---- spaces ----------------------------------------------------------------------------------------
// One stage. The joined building comes first: its places (lobby, auditorium, ...) are spots in one walk, so choosing
// one only moves the walker. The other spaces are separate models; only one is loaded at a time.
const SPACES = [];
((window.VIEWER_BUILDING || {}).spots || []).forEach((sp) => SPACES.push(Object.assign({ school: true }, sp)));
(window.VIEWER_SPACES || []).forEach((sp) => SPACES.push(sp));

const stage = $("stage"), strip = $("strip"), chips = $("spaces");
stage.className = "stage frame";
const walkLayer = el("div", { className: "layer" });
const pictureLayer = el("div", { className: "layer", hidden: true });
const picture = el("img", { alt: "장면" });
pictureLayer.appendChild(picture);
stage.append(walkLayer, pictureLayer);
let walk = null, spaceIndex = -1, itemIndex = 0, items = [];

chips.hidden = SPACES.length < 2;
SPACES.forEach((sp, i) => {
  const b = el("button", { type: "button", className: "chip", textContent: sp.name });
  b.setAttribute("aria-pressed", "false");
  b.addEventListener("click", () => { location.hash = "#lobby/" + sp.id; });
  const name = sp.group || "";
  let row = Array.prototype.find.call(chips.children, (r) => r.dataset.name === name);
  if (!row) { row = el("div", { className: "place" }); row.dataset.name = name; if (name) row.appendChild(el("b", { textContent: name })); chips.appendChild(row); }
  row.appendChild(b);
});
const chipButtons = SPACES.map((sp, i) => chips.querySelectorAll(".chip")[i]);

function dropWalk() {
  if (walk) walk.destroy();
  walk = null;
  walkLayer.textContent = "";
}
function startWalk() {
  const sp = SPACES[spaceIndex];
  if (walk) { walk.setActive(true); return; }
  if (sp.poster) walkLayer.appendChild(el("img", { src: sp.poster, alt: "" }));
  walk = sp.school ? createSchoolWalk(walkLayer, "assets/", { start: sp.at }) : createLobbyWalk(walkLayer, sp.glb, { start: sp.start, label: sp.name });
  walkLayer.appendChild(el("p", { className: "hint", textContent: sp.school ? "WASD 이동 · Shift 달리기 · Space 점프 · E 문 열기 · 화면을 누르고 끌어 둘러보기" : "WASD 이동 · Space 점프 · 화면을 끌어 둘러보기" }));
  window.__viewer = Object.assign(window.__viewer || {}, {
    walk: () => walk, pos: () => walk.pos(), heading: () => walk.heading(), loaded: () => walk.loaded(), feet: () => walk.feet(),
    simulate: (input, seconds) => walk.simulate(input, seconds)
  });
}
function showItem(i) {
  if (!items.length) return;
  itemIndex = mod(i, items.length);
  const item = items[itemIndex];
  const walking = item.kind === "walk";
  walkLayer.hidden = !walking;
  pictureLayer.hidden = walking;
  if (walking) startWalk();
  else { if (walk) walk.setActive(false); picture.src = item.src; }
  Array.prototype.forEach.call(strip.children, (b, k) => b.setAttribute("aria-pressed", k === itemIndex ? "true" : "false"));
}
function showSpace(i) {
  if (!SPACES.length) return;
  i = mod(i, SPACES.length);
  if (i === spaceIndex) { showItem(itemIndex); return; }
  const sp = SPACES[i], here = spaceIndex >= 0 && SPACES[spaceIndex].school && sp.school;   // still inside the building
  if (here && walk) walk.place(...sp.at); else dropWalk();
  spaceIndex = i;
  items = [];
  if (sp.glb || sp.school) items.push({ kind: "walk", label: "걸어 보기", thumb: sp.poster });
  (sp.renders || []).forEach((r) => items.push({ kind: "img", src: r.src }));
  if (sp.photo) items.push({ kind: "img", src: sp.photo, label: "원본" });
  strip.textContent = "";
  items.forEach((item, k) => {
    const b = el("button", { type: "button", className: "thumb" });
    b.setAttribute("aria-pressed", "false");
    const src = item.kind === "walk" ? item.thumb : item.src;
    if (src) b.appendChild(el("img", { src, alt: item.label || "장면 " + k, loading: "lazy" }));
    if (item.label) b.appendChild(el("b", { textContent: item.label }));
    b.addEventListener("click", () => showItem(k));
    strip.appendChild(b);
  });
  strip.hidden = items.length < 2;
  chipButtons.forEach((b, k) => b.setAttribute("aria-pressed", k === i ? "true" : "false"));
  const cb = chipButtons[i], row = cb.parentNode, a = cb.getBoundingClientRect(), r = row.getBoundingClientRect();
  row.scrollLeft += a.left + a.width / 2 - r.left - r.width / 2;      // 버튼 줄만 움직인다(화면 전체가 밀리지 않게)
  showItem(0);
}

// ---- tabs and keys -----------------------------------------------------------------------------------
let tab = "", plan = null, planning = false;
function route() {
  const parts = location.hash.replace(/^#/, "").split("/");
  const want = parts[0] === "lobby" || (parts[0] === "plan" && $("plan")) ? parts[0] : "objects";
  if (want !== tab) {
    tab = want;
    closeDetail();
    $("objects").hidden = tab !== "objects";
    $("lobby").hidden = tab !== "lobby";
    if ($("plan")) $("plan").hidden = tab !== "plan";
    document.querySelectorAll(".tabs a").forEach((a) => {
      if (a.dataset.tab === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    window.scrollTo(0, 0);
  }
  if (tab !== "lobby" && walk) walk.setActive(false);
  if (plan) plan.setActive(tab === "plan");
  else if (tab === "plan" && !planning) {
    planning = true;
    import("./plan.js").then((m) => m.mountPlan($("plan"), "assets/school/struct.json")).then((p) => { plan = p; plan.setActive(tab === "plan"); })
      .catch((err) => { console.error("plan failed to load", err); $("plan").textContent = "불러오지 못했습니다. 새로고침해 주세요."; });
  }
  if (tab === "lobby") {
    const k = SPACES.findIndex((sp) => sp.id === parts[1]);
    showSpace(k >= 0 ? k : Math.max(spaceIndex, 0));
  }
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

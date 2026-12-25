// The page: one full-screen walk through the joined building, and a panel for jumping to a place.
import { createSchoolWalk } from "./school.js";

const SPOTS = window.VIEWER_BUILDING.spots;
const GROUPS = [...new Set(SPOTS.map((s) => s.group))];
const $ = (id) => document.getElementById(id);
const el = (tag, props) => Object.assign(document.createElement(tag), props);
const stage = $("stage"), places = $("places"), cards = $("cards"), buildings = $("buildings");

// ---- the walk ----------------------------------------------------------------------------------------
// Links look like #club3. Older ones (#lobby/club3) still work.
const linked = () => SPOTS.find((s) => s.id === location.hash.split(/[#/]/).pop());
const first = linked() || SPOTS[0];
const cover = el("img", { className: "cover", src: first.poster, alt: "" });
stage.append(cover);
const walk = createSchoolWalk(stage, "assets/", { start: first.at });
stage.append(el("p", { className: "keys", innerHTML: "<kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> 이동 <kbd>Shift</kbd> 달리기 <kbd>Space</kbd> 점프 <kbd>E</kbd> 문 <i>끌어서 둘러보기</i>" }));
const canvas = stage.querySelector("canvas");

function go(spot) {
  walk.place(...spot.at);
  history.replaceState(null, "", "#" + spot.id);
}
window.addEventListener("hashchange", () => { const s = linked(); if (s) go(s); });

// ---- the panel ---------------------------------------------------------------------------------------
// The place the walker stands at, if any: same floor and a few steps away.
function nearest() {
  const [x, y, z] = walk.pos();
  const far = (s) => Math.hypot(s.at[0] - x, s.at[1] - y, 4 * (s.at[2] - z));
  const spot = SPOTS.reduce((a, b) => (far(b) < far(a) ? b : a));
  return { spot, here: far(spot) < 4 };
}
function show(group, here) {
  for (const b of buildings.children) b.setAttribute("aria-pressed", String(b.textContent === group));
  cards.replaceChildren(...SPOTS.filter((s) => s.group === group).map((s) => {
    const card = el("button", { type: "button", className: "card" });
    card.append(el("img", { src: s.poster, alt: "", loading: "lazy" }), el("span", { textContent: s.name }));
    if (s === here) card.setAttribute("aria-current", "location");
    card.addEventListener("click", () => { go(s); places.close(); });
    return card;
  }));
  cards.scrollTop = 0;
}
let current = null;
for (const g of GROUPS) {
  const b = el("button", { type: "button", textContent: g });
  b.addEventListener("click", () => show(g, current));
  buildings.append(b);
}
$("open").addEventListener("click", () => {
  const { spot, here } = nearest();
  current = here ? spot : null;
  show(spot.group, current);
  places.showModal();
  const card = cards.querySelector("[aria-current]");
  if (card) { card.scrollIntoView({ block: "center" }); card.focus({ preventScroll: true }); }
});
$("close").addEventListener("click", () => places.close());
places.addEventListener("click", (e) => { if (e.target === places) places.close(); });      // outside the panel
places.addEventListener("close", () => canvas.focus({ preventScroll: true }));              // keys walk again

window.__viewer = { walk: () => walk, pos: () => walk.pos(), heading: () => walk.heading(), loaded: () => walk.loaded(), feet: () => walk.feet(),
  simulate: (input, seconds) => walk.simulate(input, seconds) };

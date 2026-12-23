(function () {
  "use strict";

  var DATA = window.VIEWER_DATA || { objects: [], lobby: {} };
  var NAMES = window.VIEWER_CATALOG || {};
  var objects = DATA.objects || [];
  var lobby = DATA.lobby || {};
  var calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function $(id) { return document.getElementById(id); }
  function el(tag, props) {
    var node = document.createElement(tag);
    for (var k in props || {}) node[k] = props[k];
    return node;
  }
  function nameOf(o) { return NAMES[o.num] || o.id.replace(/^\d+_/, "").replace(/_/g, " "); }
  function mod(a, n) { return ((a % n) + n) % n; }
  function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }

  // ---- turntable ---------------------------------------------------------------------------------
  // spin = { sheets: [one per elevation, lowest first], az, el, loop, cw, ch, cols }
  // The view position is fractional; neighbouring frames are cross-faded so motion reads as continuous.
  function createSpinner(host, spin, poster) {
    var canvas = el("canvas");
    var ctx = canvas.getContext("2d");
    var off = el("canvas");
    var offCtx = off.getContext("2d");
    canvas.width = off.width = spin.cw;
    canvas.height = off.height = spin.ch;
    canvas.tabIndex = 0;
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", "드래그해서 돌려 보기");
    if (poster) host.appendChild(el("img", { src: poster, alt: "" }));
    host.appendChild(canvas);

    var n = spin.az, levels = spin.el;
    var az = spin.loop ? 0 : (n - 1) / 2;
    var lv = Math.floor((levels - 1) / 2);
    var vAz = 0, vLv = 0;
    var dragging = false, ready = false, alive = true, raf = 0, last = 0;
    var px = 0, py = 0, pt = 0;

    var sheets = spin.sheets.map(function (src) { var im = new Image(); im.src = src; return im; });
    var pending = sheets.length;
    sheets.forEach(function (im) {
      var done = function () {
        if (--pending > 0 || !alive) return;
        ready = true;
        draw();
        canvas.classList.add("ready");
        if (!calm) { vAz = spin.loop ? 7 : 5; wake(); }
      };
      if (im.complete && im.naturalWidth) done(); else { im.onload = done; im.onerror = done; }
    });

    function cell(c, level, index, alpha) {
      var im = sheets[level];
      if (!im || !im.naturalWidth) return;
      c.globalAlpha = alpha;
      c.drawImage(im, (index % spin.cols) * spin.cw, Math.floor(index / spin.cols) * spin.ch, spin.cw, spin.ch,
        0, 0, spin.cw, spin.ch);
    }
    function row(c, level) {
      var a0 = Math.floor(az), f = az - a0, a1 = a0 + 1;
      if (spin.loop) { a0 = mod(a0, n); a1 = mod(a1, n); } else { a0 = clamp(a0, 0, n - 1); a1 = clamp(a1, 0, n - 1); }
      cell(c, level, a0, 1);
      if (f > 0.004 && a1 !== a0) cell(c, level, a1, f);
      c.globalAlpha = 1;
    }
    function draw() {
      if (!ready) return;
      var l0 = clamp(Math.floor(lv), 0, levels - 1), g = lv - l0;
      row(ctx, l0);
      if (g > 0.004 && l0 + 1 < levels) {
        row(offCtx, l0 + 1);
        ctx.globalAlpha = g;
        ctx.drawImage(off, 0, 0);
        ctx.globalAlpha = 1;
      }
    }
    function limit() {
      if (spin.loop) az = mod(az, n);
      else if (az < 0 || az > n - 1) { az = clamp(az, 0, n - 1); vAz = 0; }
      if (lv < 0 || lv > levels - 1) { lv = clamp(lv, 0, levels - 1); vLv = 0; }
    }
    function step(now) {
      raf = 0;
      if (!alive) return;
      var dt = Math.min(0.05, (now - last) / 1000 || 0.016);
      last = now;
      var moving = dragging;
      if (!dragging) {
        az += vAz * dt;
        lv += vLv * dt;
        vAz *= Math.exp(-3.2 * dt);
        vLv *= Math.exp(-5 * dt);
        // Coming to rest: ease onto the nearest rendered frame so the picture ends sharp, not half-blended.
        if (Math.abs(vAz) < 1.2) { var ta = Math.round(az); az += (ta - az) * (1 - Math.exp(-7 * dt)); }
        if (Math.abs(vLv) < 0.6) { var tl = clamp(Math.round(lv), 0, levels - 1); lv += (tl - lv) * (1 - Math.exp(-7 * dt)); }
        moving = Math.abs(vAz) > 0.02 || Math.abs(vLv) > 0.02 ||
          Math.abs(az - Math.round(az)) > 0.003 || Math.abs(lv - Math.round(lv)) > 0.003;
        if (!moving) { az = Math.round(az); lv = Math.round(lv); vAz = vLv = 0; }
      }
      limit();
      draw();
      if (moving) wake();
    }
    function wake() { if (!raf && alive) { last = performance.now(); raf = requestAnimationFrame(step); } }

    canvas.addEventListener("pointerdown", function (e) {
      if (!ready) return;
      dragging = true; vAz = vLv = 0;
      px = e.clientX; py = e.clientY; pt = performance.now();
      canvas.setPointerCapture(e.pointerId);
      canvas.classList.add("grabbing");
      wake();
    });
    canvas.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      var rect = canvas.getBoundingClientRect();
      var now = performance.now(), dt = Math.max(0.004, (now - pt) / 1000);
      // Dragging right turns the subject to the right; dragging down tips it to show its top.
      var dAz = -(e.clientX - px) / rect.width * (spin.loop ? n * 0.55 : (n - 1) * 0.8);
      var dLv = levels > 1 ? (e.clientY - py) / rect.height * (levels - 1) * 1.8 : 0;
      az += dAz; lv += dLv;
      vAz = vAz * 0.6 + (dAz / dt) * 0.4;
      vLv = vLv * 0.6 + (dLv / dt) * 0.4;
      px = e.clientX; py = e.clientY; pt = now;
      limit();
    });
    function release() {
      if (!dragging) return;
      dragging = false;
      canvas.classList.remove("grabbing");
      if (performance.now() - pt > 120) vAz = vLv = 0;
      vAz = clamp(vAz, -n * 1.5, n * 1.5);
      vLv = clamp(vLv, -6, 6);
      wake();
    }
    canvas.addEventListener("pointerup", release);
    canvas.addEventListener("pointercancel", release);

    return {
      nudge: function (dAz, dLv) { if (!ready) return; vAz += dAz * 5.5; vLv += dLv * 4.5; wake(); },
      destroy: function () { alive = false; cancelAnimationFrame(raf); host.textContent = ""; }
    };
  }

  var active = null; // the spinner arrow keys act on

  // ---- objects ------------------------------------------------------------------------------------
  var grid = $("grid"), detail = $("detail"), current = -1, opener = null;

  objects.forEach(function (o, i) {
    var card = el("button", { type: "button", className: "card" });
    card.appendChild(el("img", { src: o.hero, alt: "", loading: "lazy" }));
    card.appendChild(el("span", { textContent: nameOf(o) }));
    card.addEventListener("click", function () { opener = card; openDetail(i); });
    grid.appendChild(card);
  });

  function openDetail(i) {
    current = mod(i, objects.length);
    var o = objects[current];
    $("detail-name").textContent = nameOf(o);
    if (active) active.destroy();
    active = null;
    var host = $("model");
    host.textContent = "";
    if (o.spin) active = createSpinner(host, o.spin, o.hero);
    else host.appendChild(el("img", { src: o.hero, alt: nameOf(o) }));
    $("ref-pane").hidden = !o.ref;
    document.querySelector(".detail-body").classList.toggle("solo", !o.ref);
    if (o.ref) $("ref").src = o.ref;
    detail.hidden = false;
    document.body.classList.add("locked");
    var canvas = host.querySelector("canvas");
    (canvas || $("close")).focus({ preventScroll: true });
  }
  function closeDetail() {
    if (detail.hidden) return;
    detail.hidden = true;
    document.body.classList.remove("locked");
    if (active) active.destroy();
    active = null;
    current = -1;
    if (opener) opener.focus({ preventScroll: true });
  }
  $("prev").addEventListener("click", function () { openDetail(current - 1); });
  $("next").addEventListener("click", function () { openDetail(current + 1); });
  $("close").addEventListener("click", closeDetail);

  // ---- lobby --------------------------------------------------------------------------------------
  var stage = $("stage"), strip = $("strip"), lobbySpinner = null, lobbyItems = [], lobbyIndex = -1;
  stage.className = "stage frame";

  if (lobby.spin) lobbyItems.push({ kind: "spin", label: "360°" });
  (lobby.renders || []).forEach(function (r) { lobbyItems.push({ kind: "img", src: r.src }); });
  if (lobby.photo) lobbyItems.push({ kind: "img", src: lobby.photo, label: "원본" });

  lobbyItems.forEach(function (item, i) {
    var b = el("button", { type: "button", className: "thumb" });
    b.setAttribute("aria-pressed", "false");
    if (item.kind === "spin") {
      b.style.backgroundImage = "url(" + lobby.spin.sheets[0] + ")";
      b.style.backgroundSize = lobby.spin.cols * 100 + "% auto";
      b.style.backgroundPosition = "0 0";
      b.setAttribute("aria-label", "둘러보기");
    } else {
      b.appendChild(el("img", { src: item.src, alt: item.label || "장면 " + i, loading: "lazy" }));
    }
    if (item.label) b.appendChild(el("b", { textContent: item.label }));
    b.addEventListener("click", function () { showLobby(i); });
    strip.appendChild(b);
  });

  function showLobby(i) {
    if (!lobbyItems.length) return;
    lobbyIndex = mod(i, lobbyItems.length);
    var item = lobbyItems[lobbyIndex];
    if (lobbySpinner) lobbySpinner.destroy();
    lobbySpinner = null;
    stage.textContent = "";
    if (item.kind === "spin") lobbySpinner = createSpinner(stage, lobby.spin, null);
    else stage.appendChild(el("img", { src: item.src, alt: item.label || "로비 장면" }));
    Array.prototype.forEach.call(strip.children, function (b, k) {
      b.setAttribute("aria-pressed", k === lobbyIndex ? "true" : "false");
    });
  }

  // ---- tabs and keys --------------------------------------------------------------------------------
  var tab = "";
  function route() {
    var want = location.hash === "#lobby" ? "lobby" : "objects";
    if (want === tab) return;
    tab = want;
    closeDetail();
    $("objects").hidden = tab !== "objects";
    $("lobby").hidden = tab !== "lobby";
    Array.prototype.forEach.call(document.querySelectorAll(".tabs a"), function (a) {
      if (a.dataset.tab === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    if (tab === "lobby") { if (lobbyIndex < 0) showLobby(0); }
    else if (lobbySpinner) { lobbySpinner.destroy(); lobbySpinner = null; lobbyIndex = -1; }
    window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", route);
  route();

  var ARROWS = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  document.addEventListener("keydown", function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    var spinner = !detail.hidden ? active : (tab === "lobby" ? lobbySpinner : null);
    if (!detail.hidden) {
      if (e.key === "Escape") { closeDetail(); return; }
      if (e.key === "PageDown" || e.key === "]") { e.preventDefault(); openDetail(current + 1); return; }
      if (e.key === "PageUp" || e.key === "[") { e.preventDefault(); openDetail(current - 1); return; }
    }
    var arrow = ARROWS[e.key];
    if (!arrow) return;
    if (spinner) { e.preventDefault(); spinner.nudge(arrow[0], arrow[1]); }
    else if (tab === "lobby" && arrow[0]) { e.preventDefault(); showLobby(lobbyIndex - arrow[0]); }
  });
})();

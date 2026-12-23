// 확인용 뷰어. 데이터는 catalog.js(이름·치수)와 data.js(렌더 목록)에서 온다. 외부 요청 없음.
(function () {
  "use strict";

  var DATA = window.VIEWER_DATA || { objects: [], room: [], lobby: { renders: [] } };
  var CATALOG = window.VIEWER_CATALOG || {};
  var SCENE_NAMES = window.VIEWER_SCENE_NAMES || {};
  var TABS = ["objects", "room", "lobby"];
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function info(obj) {
    var num = obj.id.slice(0, 2);
    var entry = CATALOG[num] || {};
    return { num: num, name: entry.name || obj.id.slice(3).replace(/_/g, " "), dims: entry.dims || null };
  }

  // 1 m 미만은 cm, 그 이상은 m 로 적는다. 폭 × 깊이 × 높이.
  function dimsText(dims) {
    if (!dims) return "";
    var small = Math.max.apply(null, dims) < 1;
    var parts = dims.map(function (v) {
      var n = small ? v * 100 : v;
      return String(Math.round(n * 100) / 100);
    });
    return parts.join(" × ") + (small ? " cm" : " m") + " (폭 × 깊이 × 높이)";
  }

  // ---------------------------------------------------------------- 회전 뷰
  // 스프라이트 시트 한 장의 배경 위치를 바꿔 프레임을 넘긴다.
  function createSpin(stage, slider, status, hint) {
    var state = { frames: 0, cols: 1, rows: 1, loop: true, frame: 0 };
    var drag = null;

    function show() {
      if (state.frames > 1) {
        var col = state.frame % state.cols;
        var row = Math.floor(state.frame / state.cols);
        var x = state.cols > 1 ? (col / (state.cols - 1)) * 100 : 0;
        var y = state.rows > 1 ? (row / (state.rows - 1)) * 100 : 0;
        stage.style.backgroundPosition = x + "% " + y + "%";
        slider.value = String(state.frame);
        status.textContent = hint + " · " + (state.frame + 1) + " / " + state.frames;
      }
    }

    function set(frame) {
      if (state.frames < 2) return;
      if (state.loop) frame = ((frame % state.frames) + state.frames) % state.frames;
      else frame = Math.max(0, Math.min(state.frames - 1, frame));
      state.frame = frame;
      show();
    }

    function load(spec) {
      state.frames = spec.spin && spec.frames > 1 ? spec.frames : 0;
      state.cols = spec.cols || 1;
      state.rows = spec.rows || 1;
      state.loop = spec.loop !== false;
      state.frame = 0;
      if (state.frames) {
        stage.classList.add("spin");
        stage.style.backgroundImage = "url('" + spec.spin + "')";
        stage.style.backgroundSize = state.cols * 100 + "% " + state.rows * 100 + "%";
        stage.tabIndex = 0;
        slider.hidden = false;
        slider.max = String(state.frames - 1);
        show();
      } else {
        stage.classList.remove("spin");
        stage.style.backgroundImage = spec.hero ? "url('" + spec.hero + "')" : "none";
        stage.style.backgroundSize = "contain";
        stage.style.backgroundPosition = "center";
        stage.removeAttribute("tabindex");
        slider.hidden = true;
        status.textContent = spec.hero ? "회전 렌더가 아직 없어 대표 렌더 한 장을 보여 줍니다." : "";
      }
    }

    stage.addEventListener("pointerdown", function (e) {
      if (state.frames < 2) return;
      drag = { x: e.clientX, frame: state.frame };
      stage.classList.add("dragging");
      try { stage.setPointerCapture(e.pointerId); } catch (err) { /* 캡처 없이도 동작한다 */ }
    });
    stage.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var step = Math.max(14, stage.clientWidth / (state.frames * 1.4));
      set(drag.frame - Math.round((e.clientX - drag.x) / step));
    });
    ["pointerup", "pointercancel", "lostpointercapture"].forEach(function (name) {
      stage.addEventListener(name, function () {
        drag = null;
        stage.classList.remove("dragging");
      });
    });
    slider.addEventListener("input", function () { set(Number(slider.value)); });

    return {
      load: load,
      step: function (d) { set(state.frame + d); },
      canSpin: function () { return state.frames > 1; }
    };
  }

  // ---------------------------------------------------------------- 오브젝트
  var grid = $("grid");
  var detail = $("detail");
  var objects = DATA.objects || [];
  var current = -1;
  var objectSpin = createSpin($("detail-spin"), $("detail-slider"), $("detail-status"), "드래그하거나 ← → 키로 회전");

  function openObject(index, scroll) {
    if (!objects.length) return;
    current = ((index % objects.length) + objects.length) % objects.length;
    var obj = objects[current];
    var meta = info(obj);
    $("detail-name").textContent = meta.num + " " + meta.name;
    $("detail-dims").textContent = dimsText(meta.dims);
    $("detail-count").textContent = current + 1 + " / " + objects.length;
    objectSpin.load(obj);
    var ref = $("detail-ref");
    if (obj.ref) {
      ref.src = obj.ref;
      ref.alt = meta.name + " 원본 사진";
      ref.hidden = false;
      $("detail-ref-note").textContent = meta.num === "08" ? "안내판 사진은 이름이 보이지 않게 윗부분만 실었습니다." : "";
    } else {
      ref.hidden = true;
      ref.removeAttribute("src");
      $("detail-ref-note").textContent = "이 오브젝트의 원본 사진은 싣지 않았습니다.";
    }
    Array.prototype.forEach.call(grid.children, function (card, i) {
      if (i === current) card.setAttribute("aria-current", "true");
      else card.removeAttribute("aria-current");
    });
    detail.hidden = false;
    if (scroll) detail.scrollIntoView({ block: "start", behavior: "auto" });
  }

  function closeObject() {
    detail.hidden = true;
    var card = grid.children[current];
    Array.prototype.forEach.call(grid.children, function (c) { c.removeAttribute("aria-current"); });
    current = -1;
    if (card) card.focus();
  }

  objects.forEach(function (obj, i) {
    var meta = info(obj);
    var card = el("button", "card");
    card.type = "button";
    var img = el("img");
    img.src = obj.hero;
    img.alt = meta.name + " 렌더";
    img.loading = "lazy";
    var text = el("span", "card-text");
    var name = el("span", "card-name");
    name.appendChild(el("span", "card-num", meta.num));
    name.appendChild(document.createTextNode(meta.name));
    text.appendChild(name);
    text.appendChild(el("span", "dims", dimsText(meta.dims).replace(" (폭 × 깊이 × 높이)", "")));
    card.appendChild(img);
    card.appendChild(text);
    card.addEventListener("click", function () { openObject(i, true); });
    grid.appendChild(card);
  });

  var spun = objects.filter(function (o) { return o.frames > 1; }).length;
  $("objects-summary").textContent = objects.length
    ? "오브젝트 " + objects.length + "종. 카드를 누르면 모델을 돌려 보며 원본 사진과 비교할 수 있습니다." +
      (spun && spun < objects.length ? " 회전 렌더는 " + spun + "종에 있습니다." : "")
    : "오브젝트 렌더가 아직 없습니다.";

  $("detail-close").addEventListener("click", closeObject);
  $("detail-prev").addEventListener("click", function () { openObject(current - 1, false); });
  $("detail-next").addEventListener("click", function () { openObject(current + 1, false); });

  // ---------------------------------------------------------------- 장면 갤러리
  function createGallery(root, items) {
    var index = 0;
    if (!items || !items.length) {
      root.appendChild(el("p", "empty", "장면 렌더가 아직 없습니다."));
      return { step: function () {} };
    }
    var main = el("div", "gallery-main");
    var big = el("img");
    main.appendChild(big);
    var bar = el("div", "gallery-bar");
    var caption = el("span", "gallery-caption");
    var stepper = el("div", "stepper");
    var prev = el("button", "ghost", "이전");
    var count = el("span", "count");
    var next = el("button", "ghost", "다음");
    prev.type = next.type = "button";
    stepper.appendChild(prev);
    stepper.appendChild(count);
    stepper.appendChild(next);
    bar.appendChild(caption);
    bar.appendChild(stepper);
    var thumbs = el("div", "thumbs");

    function label(item) { return SCENE_NAMES[item.name] || item.name.replace(/^Cam_/, "").replace(/_/g, " "); }

    function show(i, reveal) {
      index = ((i % items.length) + items.length) % items.length;
      big.src = items[index].src;
      big.alt = label(items[index]) + " 렌더";
      caption.textContent = label(items[index]);
      count.textContent = index + 1 + " / " + items.length;
      Array.prototype.forEach.call(thumbs.children, function (t, k) {
        if (k === index) {
          t.setAttribute("aria-current", "true");
          if (reveal) t.scrollIntoView({ block: "nearest", inline: "nearest" });
        } else t.removeAttribute("aria-current");
      });
    }

    items.forEach(function (item, i) {
      var t = el("button");
      t.type = "button";
      t.title = label(item);
      var img = el("img");
      img.src = item.src;
      img.alt = label(item);
      img.loading = "lazy";
      t.appendChild(img);
      t.addEventListener("click", function () { show(i, false); });
      thumbs.appendChild(t);
    });
    prev.addEventListener("click", function () { show(index - 1, true); });
    next.addEventListener("click", function () { show(index + 1, true); });
    root.appendChild(main);
    root.appendChild(bar);
    root.appendChild(thumbs);
    show(0, false);
    return { step: function (d) { show(index + d, true); } };
  }

  var roomGallery = createGallery($("room-gallery"), DATA.room);
  var lobby = DATA.lobby || {};
  var lobbyGallery = createGallery($("lobby-gallery"), lobby.renders);
  var lobbySpin = createSpin($("lobby-spin"), $("lobby-slider"), $("lobby-status"), "드래그해서 둘러보기");
  if (lobby.photo) {
    $("lobby-photo-img").src = lobby.photo;
    $("lobby-photo").hidden = false;
  }
  if (lobby.spin && lobby.spin.frames > 1) {
    lobbySpin.load({ spin: lobby.spin.src, frames: lobby.spin.frames, cols: lobby.spin.cols, rows: lobby.spin.rows, loop: lobby.spin.loop });
    $("lobby-look").hidden = false;
  }

  // ---------------------------------------------------------------- 탭
  var active = "objects";
  function showTab(name, fromHash) {
    if (TABS.indexOf(name) < 0) name = "objects";
    active = name;
    TABS.forEach(function (t) {
      $("panel-" + t).hidden = t !== name;
      $("tab-" + t).setAttribute("aria-selected", String(t === name));
    });
    if (!fromHash) {
      try { location.hash = name; } catch (err) { /* 해시를 못 써도 탭은 바뀐다 */ }
    }
  }
  TABS.forEach(function (t) {
    $("tab-" + t).addEventListener("click", function () { showTab(t, false); });
  });
  window.addEventListener("hashchange", function () { showTab(location.hash.slice(1), true); });
  showTab(location.hash.slice(1), true);

  // ---------------------------------------------------------------- 키보드
  document.addEventListener("keydown", function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    var tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    var dir = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (active === "objects" && current >= 0) {
      if (e.key === "Escape") { closeObject(); return; }
      if (!dir) return;
      e.preventDefault();
      // Shift 를 누르거나 돌릴 프레임이 없으면 앞뒤 오브젝트로 넘어간다.
      if (e.shiftKey || !objectSpin.canSpin()) openObject(current + dir, false);
      else objectSpin.step(dir);
    } else if (dir && active === "room") {
      e.preventDefault();
      roomGallery.step(dir);
    } else if (dir && active === "lobby") {
      e.preventDefault();
      if (document.activeElement === $("lobby-spin")) lobbySpin.step(dir);
      else lobbyGallery.step(dir);
    }
  });

  if (DATA.generated) $("generated").textContent = " · " + DATA.generated + " 갱신";
})();

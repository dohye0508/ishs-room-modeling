// Walk checks for the joined building. Points are Blender metres; the last number is the floor height expected there.
const UP = [[-7, -1.3, 0], [-15, -1.3, 0], [-15, 0.5, 0], [-15, 4.6, 1.5], [-9.8, 4.6, 3], [-9.8, 0.6, 4.2], [-9.8, -1.3, 4.2]];
const ROUTES = [
  { part: 1, name: "로비 → 1층 복도 → 계단 → 2층 복도 끝", pts: [[4, -3.5, 0], [1, -1.3, 0], ...UP, [31, -1.3, 4.2]] },
  { part: 1, name: "2층 복도 끝 → 계단 → 로비 → 강당 무대 앞", pts: [[31, -1.3, 4.2], ...UP.slice().reverse(), [1, -1.3, 0], [9, 2.6, 0], [10.4, 1.7, 0], [12.4, 1.7, 0], [12.8, 2.1, 0], [30, 2.1, -1.2]] },
  { part: 2, name: "강당 문 1", pts: [[9.6, 4.1, 0], [12.4, 4.1, 0]] },
  { part: 2, name: "강당 문 2", pts: [[9.6, 1.7, 0], [12.4, 1.7, 0]] },
  { part: 2, name: "강당 문 3 (안에서 밖으로)", pts: [[12.4, -4.3, 0], [9.6, -4.3, 0]] },
  { part: 2, name: "강당 문 4 (안에서 밖으로)", pts: [[12.4, -6.7, 0], [9.6, -6.7, 0]] },
  { part: 2, name: "로비 → 유리방", pts: [[2.5, -3.5, 0], [3.95, -5, 0], [3.95, -6.5, 0], [3.65, -7.2, 0], [3.65, -9.2, 0], [2.2, -9.4, 0]] },
  { part: 2, name: "로비 → 붙박이 의자 자리 → 안내대 방 옆문 → 안쪽", pts: [[9.3, -5.5, 0], [9.3, -9.0, 0], [9.3, -7.0, 0], [8.1, -7.3, 0], [6.9, -7.4, 0], [6.35, -7.7, 0]] },
  { part: 2, name: "강당 → 무대 위", pts: [[29.8, -7.6, -1.2], [33.7, -7.6, -0.6], [33.7, -2, -0.6]] },
  { part: 2, name: "1층 옆 통로", pts: [[-7, -1.3, 0], [-4.4, -1.3, 0], [-4.4, -5.8, 0]] },
  { part: 5, name: "2층 복도 → 교실 1 앞문 → 뒷문 → 복도", pts: [[9.85, -1.3, 4.2], [9.85, -3.8, 4.2], [15.6, -3.8, 4.2], [15.6, -1.3, 4.2]] },
  { part: 5, name: "2층 복도 → 교실 2 앞문 → 뒷문 → 복도", pts: [[17.16, -1.3, 4.2], [17.16, -3.8, 4.2], [23.4, -3.8, 4.2], [23.4, -1.3, 4.2]] },
  { part: 5, name: "2층 복도 → 교실 3 앞문 → 뒷문 → 복도", pts: [[25, -1.3, 4.2], [25, -3.8, 4.2], [31.4, -3.8, 4.2], [31.4, -1.3, 4.2]] },
  { part: 5, name: "교실 1 앞문 → 교탁 옆 칠판 앞", pts: [[9.85, -1.3, 4.2], [9.85, -3.5, 4.2], [9.9, -7.6, 4.2]] },
  { part: 5, name: "2층 복도 → 자습실 끝까지 → 다른 문 → 복도", pts: [[17.16, -1.3, 4.2], [17.16, 1.2, 4.2], [31.4, 1.2, 4.2], [31.4, -1.3, 4.2]] },
  { part: 5, name: "자습실 책상 사이로 창가까지", pts: [[17.16, -1.3, 4.2], [17.16, 1.2, 4.2], [16.95, 8.6, 4.2]] }
];
window.runSchoolTests = (w, res, part) => {
  const line = (ok, text) => res.push((ok ? "OK    " : "FAIL  ") + text);
  const want = (p) => !part || part === "0" || +part === p;
  if (want(3)) {
    // every door that opens: shut = blocked, E = opens, walk through, E again = shut
    for (const q of w.doors()) if (q.open) { q.open = false; q.target = 0; }      // 앞 시험이 열어 둔 문을 모두 닫고 시작
    w.simulate({}, 1.2, true);
    for (const d of w.doors().filter((d) => d.c[0] >= -28)) {              // 본관·창의동 문은 main_routes.js 의 10·11·18·19번이 본다
      const a = d.along ? [d.c[0], d.c[1] - 1.1, 0] : [d.c[0] - 1.1, d.c[1], -90], z = d.c[2];
      const front = d.locked && d.along && d.c[1] < -1.3 ? [d.c[0], d.c[1] + 1.1, 180] : a;
      w.place(front[0], front[1], z, front[2]); w.simulate({ forward: 1 }, 1.5, true);
      const p = w.pos(), gone = Math.hypot(p[0] - front[0], p[1] - front[1]);
      if (d.locked) { const used = w.useDoor(); if (gone > 1.05 || used) line(false, "잠긴 문 " + d.id + " | 이동 " + gone.toFixed(2) + ", 열림 " + used); continue; }
      const used = w.useDoor(); w.simulate({}, 1, true); w.simulate({ forward: 1 }, 1, true);
      const q = w.pos(), through = Math.hypot(q[0] - front[0], q[1] - front[1]);
      w.place(front[0], front[1], z, front[2]); w.useDoor(); w.simulate({}, 1, true); w.simulate({ forward: 1 }, 1.5, true);
      const r = w.pos(), again = Math.hypot(r[0] - front[0], r[1] - front[1]);
      line(gone < 1.05 && used && through > 1.6 && again < 1.05, "문 " + d.id + " | 닫힘 " + gone.toFixed(2) + " m에서 막힘, 열고 " + through.toFixed(2) + " m 통과, 다시 닫으면 " + again.toFixed(2) + " m에서 막힘");
    }
    line(true, "잠긴 문 " + w.doors().filter((d) => d.locked).length + "개 확인");
    for (const [x, y, z, name] of [[4, -3, 0, "로비"], [0, -1.3, 4.2, "2층 복도"]]) {
      w.place(x, y, z, 0); w.simulate({}, 0.2, true);
      let top = z;
      for (let k = 0; k < 60; k++) { w.simulate({ jump: k < 2 }, 1 / 61, true); top = Math.max(top, w.feet()); }
      line(top - z > 0.4 && Math.abs(w.feet() - z) < 0.02, "점프 (" + name + ") | " + (top - z).toFixed(2) + " m 뛰고 " + w.feet() + " 에 착지");
    }
  }
  for (const r of ROUTES.filter((x) => want(x.part))) {
    w.place(r.pts[0][0], r.pts[0][1], r.pts[0][2], 0);
    let ok = true, i = 1, note = "";
    for (; i < r.pts.length && ok; i++) {
      ok = w.walkTo(r.pts[i][0], r.pts[i][1], 40);
      if (!ok) { note = i + "/" + (r.pts.length - 1) + " 지점에서 막힘 " + w.pos(); break; }
      w.simulate({}, 0.3, true);
      if (r.pts[i][2] !== undefined && Math.abs(w.feet() - r.pts[i][2]) > 0.05) { ok = false; note = "높이 " + w.feet() + " (예상 " + r.pts[i][2] + ") " + w.pos(); }
    }
    line(ok, r.name + " | 끝 " + w.pos() + (note ? " | " + note : ""));
  }
  if (want(4)) {
    // wander at random with doors, jumps and running: never fall out, never end up inside a wall
    let seed = 7, bad = 0, first = "", far = [9, 9, 9, -9, -9, -9];
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (const s of [[4, -3, 0], [-10, -1.3, 0], [-15, 4.6, 1.5], [0, -1.3, 4.2], [28, -1.3, 4.2], [20, 2.5, -0.5], [2, -8, 0], [12, -3.6, 4.2], [30, 1.2, 4.2]]) {
      w.place(s[0], s[1], s[2], rnd() * 360);
      for (let t = 0; t < 500; t++) {
        const h = rnd();
        w.simulate({ forward: h < 0.9 ? 1 : -1, strafe: rnd() < 0.2 ? 1 : 0, left: rnd() < 0.25, right: rnd() < 0.25, run: rnd() < 0.5, jump: rnd() < 0.15 }, 0.4, true);
        if (rnd() < 0.2) w.useDoor();
        const p = w.pos();
        for (let k = 0; k < 3; k++) { far[k] = Math.min(far[k], p[k]); far[k + 3] = Math.max(far[k + 3], p[k]); }
        if (p[2] < -1.7 || p[0] < -16.2 || p[0] > 35.5 || p[1] < -11.3 || p[1] > 9.2) { bad++; if (!first) first = "출발 " + s + " → " + p; w.place(s[0], s[1], s[2], 0); }
      }
    }
    line(!bad, "아무렇게나 30분 돌아다니기 | 밖으로 샘 " + bad + "번 " + first + " | 다닌 범위 " + far.map((v) => v.toFixed(1)).join(", "));
  }
};

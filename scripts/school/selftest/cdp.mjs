// 진짜 브라우저를 휴대폰이나 컴퓨터 크기로 열어 찍는다: node selftest/cdp.mjs <출력폴더> <이름|주소|가로x세로[m]|기다릴 ms|열고 나서 실행할 JS(선택)> ...
import { spawn, spawnSync } from "node:child_process"; import { mkdtempSync, writeFileSync, mkdirSync, readFileSync, existsSync, rmSync } from "node:fs"; import { tmpdir } from "node:os"; import { join } from "node:path";
const [out, ...jobs] = process.argv.slice(2), dir = mkdtempSync(join(tmpdir(), "cdp_")); mkdirSync(out, { recursive: true });
const edge = spawn("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", ["--headless=new", "--use-angle=" + (process.env.ANGLE || "d3d11"), "--ignore-gpu-blocklist", "--no-first-run", "--disable-extensions", "--disable-sync", "--disable-background-networking", "--remote-debugging-port=0", "--user-data-dir=" + dir, "about:blank"], { stdio: "ignore" });
const wait = (ms) => new Promise((r) => setTimeout(r, ms)); let port;
for (let i = 0; i < 100 && !port; i++) { await wait(100); const f = join(dir, "DevToolsActivePort"); if (existsSync(f)) port = readFileSync(f, "utf8").split("\n")[0].trim(); }
setTimeout(() => { console.log('LIMIT 시간 초과'); spawnSync('taskkill', ['/PID', String(edge.pid), '/T', '/F']); setTimeout(() => { try { rmSync(dir, { recursive: true, force: true }); } catch {} process.exit(1); }, 800); }, 1000 * (+process.env.LIMIT || 600)).unref();
let ws, send, ev, errs = [], t;
for (const j of jobs) {
  const [name, url, size, ms, ...rest] = j.split("|"), js = rest.length ? rest.join("|") : undefined;
  if (url === "=") {                                              // 같은 화면을 이어서 (다시 불러오지 않는다)
    const r = await ev(js); await wait(+ms || 300); if (r !== undefined && r !== null) console.log(name, "JS", typeof r === "string" ? r : JSON.stringify(r));
    const s = await send("Page.captureScreenshot", { format: "jpeg", quality: 88 }); writeFileSync(join(out, name + ".jpg"), Buffer.from(s.data, "base64")); continue;
  }
  const mob = size.endsWith("m"), [w, h] = size.replace("m", "").split("x").map(Number);
  if (ws) { ws.close(); await fetch(`http://127.0.0.1:${port}/json/close/${t.id}`); }
  t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json(); ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((r) => { ws.onopen = r; });
  let id = 0; const wait4 = new Map(); errs = []; ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait4.get(m.id)(m.result || m.error); wait4.delete(m.id); } else if (m.method === "Runtime.exceptionThrown") errs.push(m.params.exceptionDetails.exception?.description?.slice(0, 300)); else if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") errs.push(m.params.args.map((a) => a.value || a.description).join(" ").slice(0, 300)); };
  send = (method, params = {}) => new Promise((r) => { wait4.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  ev = async (x) => { const r = await send("Runtime.evaluate", { expression: x, awaitPromise: true, returnByValue: true }); return r.result?.value ?? r.exceptionDetails?.exception?.description; };
  await send("Runtime.enable"); await send("Page.enable"); await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: mob ? 2 : 1, mobile: mob }); if (mob) await send("Emulation.setTouchEmulationEnabled", { enabled: true });
  await send("Page.navigate", { url }); const t0 = Date.now(); while (Date.now() - t0 < +ms) { await wait(250); if (await ev("document.title === 'DONE' || !!(window.__ready && window.__ready())")) break; }
  if (js) { const r = await ev(js); if (r !== undefined) console.log(name, "JS", typeof r === "string" ? r : JSON.stringify(r)); await wait(600); }
  const s = await send("Page.captureScreenshot", { format: "jpeg", quality: 85 }); if (s.data) writeFileSync(join(out, name + ".jpg"), Buffer.from(s.data, "base64")); console.log(name, ((Date.now() - t0) / 1000).toFixed(1) + "s", errs.length ? "ERR " + errs.slice(0, 4).join(" || ") : "ok");
}
try { const v = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(), b = new WebSocket(v.webSocketDebuggerUrl); await new Promise((r) => { b.onopen = r; }); b.send('{"id":1,"method":"Browser.close"}'); } catch {}
await wait(900); edge.kill(); for (let i = 0; i < 8; i++) { try { rmSync(dir, { recursive: true, force: true }); break; } catch { await wait(300); } }   // 임시 브라우저 폴더를 남기지 않는다
process.exit(0);

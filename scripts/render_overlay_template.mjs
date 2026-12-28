// Headless Microsoft Edge CDP renderer for ultra-crisp 1920x1080 transparent
// kinetic typography & bilingual lyric overlays (0 MB extra installs!).
// Uses Node 24 built-in WebSocket. Launches its own isolated temp profile on
// an ephemeral port and shuts it down cleanly on exit.

import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const WORK = "g:\\ai-vedio\\amv-subtitles-b";
const OUT_LYRICS = path.join(WORK, "lyrics_png");
const OUT_SEQ = path.join(WORK, "seq_png");
fs.mkdirSync(OUT_LYRICS, { recursive: true });
fs.mkdirSync(OUT_SEQ, { recursive: true });

export const LYRICS = [
  { id: "l01", start: 14.50, end: 17.30, en: "The world around me is lost in misery", zh: "周遭的世界早已坠入绝望", hl: ["misery"], color: "#FF3B5C" },
  { id: "l02", start: 17.30, end: 20.15, en: "The only good I've got in my life is you", zh: "我生命中唯一的光，是你", hl: ["you"], color: "#FF4D6D" },
  { id: "l03", start: 20.15, end: 22.85, en: "No meaning, no other reason", zh: "别无意义，亦无他由", hl: [], color: "#FF3B5C" },
  { id: "l04", start: 22.85, end: 25.75, en: "When everything feels wrong I feel right with you", zh: "万事皆错，唯有与你同行才对", hl: ["you"], color: "#FF4D6D" },
  { id: "l05", start: 25.75, end: 28.60, en: "So badly, desperately, obsessed", zh: "如此渴望，不顾一切，近乎执念", hl: ["desperately,", "obsessed"], color: "#C77DFF" },
  { id: "l06", start: 28.60, end: 31.15, en: "You're better than my today", zh: "你远比我的今天更加耀眼", hl: ["better"], color: "#C77DFF" },
  { id: "l07", start: 31.15, end: 34.30, en: "Can I have this moment forever", zh: "能否将这一刻永久留存", hl: ["forever"], color: "#C77DFF" },
  { id: "l08", start: 36.45, end: 40.15, en: "Take me to the beginning", zh: "带我回到最初的地方", hl: ["beginning"], color: "#FF3B5C" },
  { id: "l09", start: 40.22, end: 43.25, en: "You are what I believe", zh: "你，就是我的信仰", hl: ["what", "I", "believe"], color: "#FF3B5C" },
  { id: "l10", start: 43.25, end: 45.65, en: "I'll live and die for you", zh: "我愿为你而生，为你而死", hl: ["live", "die"], color: "#FF3B5C" },
  { id: "l11", start: 45.65, end: 48.05, en: "This is all that I need", zh: "这就是我所需要的一切", hl: ["all"], color: "#FF4D6D" },
  { id: "l12", start: 48.05, end: 51.55, en: "When nothing is real, you are my truth", zh: "纵使万物虚妄，你亦是我的真实", hl: ["truth"], color: "#FF3B5C" },
  { id: "l13", start: 51.55, end: 54.55, en: "In the darkest you shine", zh: "在至暗之中，唯有你熠熠生辉", hl: ["shine"], color: "#C77DFF" },
  { id: "l14", start: 54.55, end: 57.60, en: "Can you keep me safe tonight", zh: "今夜能否护我安然无恙", hl: ["safe"], color: "#C77DFF" },
  { id: "l15", start: 57.60, end: 60.20, en: "Down on my knees", zh: "我愿跪伏于地", hl: ["knees"], color: "#FF4D6D" },
  { id: "l16", start: 60.20, end: 64.10, en: "You are what I believe", zh: "你，就是我的信仰", hl: ["what", "I", "believe"], color: "#FF3B5C" },
];

fs.writeFileSync(path.join(WORK, "lyrics.json"), JSON.stringify(LYRICS, null, 2), "utf8");

function buildLyricHtml(item) {
  const words = item.en.split(" ").map((w) => {
    const isHl = item.hl.includes(w);
    if (isHl) {
      return `<span class="hl" style="color:${item.color};text-shadow:0 0 18px ${item.color}AA,0 2px 6px rgba(0,0,0,0.9);">${w}</span>`;
    }
    return `<span>${w}</span>`;
  }).join(" ");
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body { width: 1920px; height: 138px; background: transparent; overflow: hidden; display: flex; flex-direction: column; align-items: center; justify-content: center; }
    .wrap { display: flex; flex-direction: column; align-items: center; gap: 7px; }
    .row { display: flex; align-items: center; gap: 18px; }
    .tick { width: 22px; height: 1px; background: linear-gradient(90deg, transparent, ${item.color}); }
    .tick.r { background: linear-gradient(90deg, ${item.color}, transparent); }
    .en {
      font-family: "Bahnschrift", "Segoe UI", "Arial", sans-serif;
      font-weight: 700;
      font-size: 32px;
      letter-spacing: 0.09em;
      text-transform: uppercase;
      color: #F6F7FA;
      text-shadow: 0 2px 10px rgba(0,0,0,0.85), 0 0 1px rgba(255,255,255,0.25);
    }
    .hl { font-weight: 800; }
    .zh {
      font-family: "Microsoft YaHei", "DengXian", sans-serif;
      font-weight: 400;
      font-size: 22px;
      letter-spacing: 0.18em;
      color: #CDD3DF;
      text-shadow: 0 2px 6px rgba(0,0,0,0.95);
    }
  </style></head><body>
    <div class="wrap">
      <div class="row">
        <div class="tick"></div>
        <div class="en">${words}</div>
        <div class="tick r"></div>
      </div>
      <div class="zh">${item.zh}</div>
    </div>
  </body></html>`;
}

// One master dynamic HTML page for all animated overlays (1920x1080)
const DYNAMIC_HTML = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: 1920px; height: 1080px; background: transparent; overflow: hidden; position: relative; }
  .scene { position: absolute; inset: 0; display: none; }

  /* Scene 1: Illya screaming "バーサーカー!!" (0:00.85 - 0:04.48) */
  #illya .vignette {
    position: absolute; inset: 138px 0 138px 0;
    background: radial-gradient(ellipse at 32% 50%, rgba(0,0,0,0) 28%, rgba(90, 0, 18, 0.42) 78%, rgba(12, 0, 4, 0.80) 100%);
  }
  #illya .box {
    position: absolute; right: 82px; top: 458px; text-align: right;
    transform-origin: right center;
  }
  #illya .jp {
    font-family: "Yu Gothic", "Meiryo", "Microsoft YaHei", sans-serif;
    font-weight: 900; font-size: 94px; line-height: 1.0;
    letter-spacing: 0.04em;
    color: #FFFFFF;
    -webkit-text-stroke: 2.5px #E6193C;
    text-shadow:
      0 0 26px rgba(255, 25, 65, 0.95),
      0 0 58px rgba(200, 0, 40, 0.72),
      5px 6px 0 rgba(40, 0, 10, 0.85);
    transform: skewX(-7deg);
    white-space: nowrap;
  }
  #illya .slash {
    position: absolute; left: 0; right: 0; height: 2px;
    background: linear-gradient(90deg, transparent 15%, rgba(255,60,95,0.85) 55%, rgba(255,255,255,0.95) 85%, transparent);
    box-shadow: 0 0 16px rgba(255,40,80,0.9);
  }

  /* Scene 2: Archer "知れたこと" (0:34.32 - 0:36.48) - pure borderless cinema Japanese text */
  #archer .vignette {
    position: absolute; inset: 138px 0 138px 0;
    background: radial-gradient(ellipse at 42% 48%, rgba(0,0,0,0) 32%, rgba(5, 14, 24, 0.55) 85%, rgba(0, 0, 0, 0.82) 100%);
  }
  #archer .scan {
    position: absolute; inset: 138px 0 138px 0;
    background: repeating-linear-gradient(
      0deg,
      rgba(255,255,255,0.03) 0px,
      rgba(255,255,255,0.03) 1px,
      transparent 1px,
      transparent 5px
    );
  }
  #archer .card {
    position: absolute; right: 118px; top: 472px; text-align: right;
    transform-origin: right center;
  }
  #archer .jp {
    font-family: "Yu Gothic", "Meiryo", sans-serif;
    font-weight: 900; font-size: 86px; line-height: 1.0;
    letter-spacing: 0.16em; color: #F8FAFC;
    text-shadow:
      0 0 26px rgba(180, 215, 255, 0.55),
      0 0 54px rgba(120, 175, 255, 0.25),
      0 4px 18px rgba(0, 0, 0, 0.92);
    white-space: nowrap;
  }

  /* Scene 3: Drop Impact Title "WHAT I BELIEVE" (0:40.22 - 0:41.28) */
  #drop .center {
    position: absolute; inset: 138px 0 138px 0;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
  }
  #drop .title {
    font-family: "Bahnschrift", "Impact", sans-serif;
    font-weight: 700; font-size: 118px;
    color: rgba(255,255,255,0.96);
    text-shadow: 0 0 36px rgba(255,35,85,0.85), 0 0 80px rgba(160,50,255,0.65), 0 8px 28px rgba(0,0,0,0.7);
    white-space: nowrap;
  }
  #drop .blade {
    height: 3px;
    background: linear-gradient(90deg, transparent, #FF2E55 25%, #FFFFFF 50%, #C77DFF 75%, transparent);
    box-shadow: 0 0 24px #FF2E55, 0 0 42px #FFFFFF;
    margin-top: 8px;
  }

  /* Scene 4: Outro Title Card (1:06.64 - 1:09.85) */
  #outro .center {
    position: absolute; inset: 138px 0 138px 0;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    background: radial-gradient(ellipse at center, rgba(10,6,8,0.28), rgba(0,0,0,0.58) 78%);
  }
  #outro .title {
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-weight: 700; font-size: 86px;
    color: #F8FAFC;
    text-shadow: 0 0 30px rgba(255,140,80,0.55), 0 6px 26px rgba(0,0,0,0.9);
    white-space: nowrap;
  }
  #outro .sep {
    height: 2px;
    background: linear-gradient(90deg, transparent, rgba(255,180,120,0.9), transparent);
    margin: 22px 0 18px 0;
  }
  #outro .sub {
    font-family: "Bahnschrift", "Segoe UI", sans-serif;
    font-weight: 600; font-size: 21px; letter-spacing: 0.42em;
    color: #E2CBB8;
    text-shadow: 0 2px 12px rgba(0,0,0,0.95);
  }
</style></head><body>
  <div id="illya" class="scene">
    <div class="vignette" id="i_vig"></div>
    <div class="slash" id="i_sl" style="top: 562px;"></div>
    <div class="box" id="i_box">
      <div class="jp" id="i_jp">バーサーカー!!</div>
    </div>
  </div>

  <div id="archer" class="scene">
    <div class="vignette" id="a_vig"></div>
    <div class="scan" id="a_scan"></div>
    <div class="card" id="a_card">
      <div class="jp" id="a_jp">知れたこと</div>
    </div>
  </div>

  <div id="drop" class="scene">
    <div class="center">
      <div class="title" id="d_title">WHAT I BELIEVE</div>
      <div class="blade" id="d_blade"></div>
    </div>
  </div>

  <div id="outro" class="scene">
    <div class="center" id="o_wrap">
      <div class="title" id="o_title">WHAT I BELIEVE</div>
      <div class="sep" id="o_sep"></div>
      <div class="sub" id="o_sub">FATE/STAY NIGHT [HF] &nbsp;×&nbsp; AKAME GA KILL</div>
    </div>
  </div>

  <script>
    const clamp = (v, a=0, b=1) => Math.max(a, Math.min(b, v));
    const easeOut = (x) => 1 - Math.pow(1 - clamp(x), 3);
    const easeOutBack = (x) => {
      const c = 1.70158, u = clamp(x) - 1;
      return 1 + (c + 1) * Math.pow(u, 3) + c * Math.pow(u, 2);
    };

    window.setFrame = function(name, u, tSec) {
      document.querySelectorAll('.scene').forEach(el => el.style.display = 'none');
      const s = document.getElementById(name);
      if (!s) return;
      s.style.display = 'block';

      if (name === 'illya') {
        const pIn = easeOutBack(u / 0.14);
        const pOut = clamp((1 - u) / 0.10);
        const burst = u > 0.88 ? (u - 0.88) / 0.12 : 0;
        const shakeAmp = (1 - burst * 0.4) * (u > 0.18 ? 6.5 : 10) * Math.min(1, u / 0.08);
        const sx = Math.sin(tSec * 97) * shakeAmp;
        const sy = Math.cos(tSec * 121) * shakeAmp * 0.7;
        const sc = (0.72 + 0.28 * pIn) + burst * 0.34;
        const vigPulse = 0.75 + 0.25 * Math.sin(tSec * 16);
        document.getElementById('i_vig').style.opacity = String(clamp(u / 0.15) * pOut * vigPulse);
        const box = document.getElementById('i_box');
        box.style.opacity = String(clamp(u / 0.08) * pOut);
        box.style.transform = 'translate(' + sx.toFixed(1) + 'px,' + sy.toFixed(1) + 'px) scale(' + sc.toFixed(3) + ')';
        box.style.filter = burst > 0 ? 'blur(' + (burst * 14).toFixed(1) + 'px)' : 'none';
        const sl = document.getElementById('i_sl');
        sl.style.opacity = String(u < 0.25 ? (1 - u / 0.25) * 0.95 : 0);
        sl.style.transform = 'translateY(' + (Math.sin(tSec * 80) * 6).toFixed(1) + 'px)';
      }

      if (name === 'archer') {
        const pIn = easeOut(u / 0.24);
        const pOut = clamp((1 - u) / 0.16);
        const tx = (1 - pIn) * 48 - (1 - pOut) * 20;
        const ls = 0.42 - 0.24 * pIn;
        document.getElementById('a_vig').style.opacity = String(clamp(u / 0.16) * pOut);
        document.getElementById('a_scan').style.opacity = String(clamp(u / 0.2) * pOut);
        const card = document.getElementById('a_card');
        card.style.opacity = String(clamp(u / 0.14) * pOut);
        card.style.transform = 'translateX(' + tx.toFixed(1) + 'px)';
        card.style.filter = pOut < 1 ? 'blur(' + ((1 - pOut) * 6).toFixed(1) + 'px)' : 'none';
        document.getElementById('a_jp').style.letterSpacing = ls.toFixed(3) + 'em';
      }

      if (name === 'drop') {
        const pIn = easeOut(u / 0.22);
        const pOut = clamp((1 - u) / 0.34);
        const ls = 0.44 - 0.26 * pIn;
        const sc = 1.24 - 0.24 * pIn + (1 - pOut) * 0.08;
        const dt = document.getElementById('d_title');
        dt.style.opacity = String(clamp(u / 0.08) * pOut * 0.95);
        dt.style.letterSpacing = ls.toFixed(3) + 'em';
        dt.style.transform = 'scale(' + sc.toFixed(3) + ')';
        const bl = document.getElementById('d_blade');
        bl.style.width = (1280 * easeOut(u / 0.28)).toFixed(0) + 'px';
        bl.style.opacity = String(pOut);
      }

      if (name === 'outro') {
        const pIn = easeOut(u / 0.30);
        const pOut = clamp((1 - u) / 0.22);
        const wrap = document.getElementById('o_wrap');
        wrap.style.opacity = String(pIn * pOut);
        document.getElementById('o_title').style.letterSpacing = (0.48 - 0.14 * pIn).toFixed(3) + 'em';
        document.getElementById('o_sep').style.width = (560 * pIn).toFixed(0) + 'px';
        document.getElementById('o_sub').style.opacity = String(clamp((u - 0.15) / 0.28));
      }
    };
  </script>
</body></html>`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitPort(port, timeoutMs = 10000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/list`);
      if (res.ok) return await res.json();
    } catch {}
    await sleep(150);
  }
  throw new Error("Edge CDP did not start in time");
}

class CDP {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.id = 0;
    this.pending = new Map();
    this.ready = new Promise((res, rej) => {
      this.ws.addEventListener("open", res);
      this.ws.addEventListener("error", rej);
    });
    this.ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { res, rej } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
      }
    });
  }
  async send(method, params = {}) {
    await this.ready;
    const id = ++this.id;
    return new Promise((res, rej) => {
      this.pending.set(id, { res, rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() {
    try { this.ws.close(); } catch {}
  }
}

async function main() {
  const port = 9347;
  const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), "edge_amv_sub_"));
  // Disable proxies for localhost CDP
  delete process.env.HTTP_PROXY;
  delete process.env.HTTPS_PROXY;
  delete process.env.ALL_PROXY;
  delete process.env.http_proxy;
  delete process.env.https_proxy;

  const proc = spawn(EDGE, [
    `--remote-debugging-port=${port}`,
    `--user-data-dir=${profileDir}`,
    "--headless=new",
    "--disable-gpu",
    "--no-first-run",
    "--no-default-browser-check",
    "--hide-scrollbars",
    "--window-size=1920,1080",
    "about:blank",
  ], { stdio: "ignore" });

  let cdp;
  try {
    const targets = await waitPort(port);
    const page = targets.find((t) => t.type === "page") || targets[0];
    cdp = new CDP(page.webSocketDebuggerUrl);
    await cdp.send("Page.enable");
    await cdp.send("Runtime.enable");
    await cdp.send("Emulation.setDefaultBackgroundColorOverride", {
      color: { r: 0, g: 0, b: 0, a: 0 },
    });

    // 1) Render 16 crisp bilingual lyric strips (1920x138, bottom letterbox bar)
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 1920, height: 138, deviceScaleFactor: 1, mobile: false,
    });
    for (const item of LYRICS) {
      const htmlPath = path.join(OUT_LYRICS, `${item.id}.html`);
      fs.writeFileSync(htmlPath, buildLyricHtml(item), "utf8");
      await cdp.send("Page.navigate", { url: "file:///" + htmlPath.replace(/\\/g, "/") });
      await sleep(90);
      await cdp.send("Runtime.evaluate", { expression: "document.fonts.ready" });
      const shot = await cdp.send("Page.captureScreenshot", {
        format: "png",
        clip: { x: 0, y: 0, width: 1920, height: 138, scale: 1 },
      });
      fs.writeFileSync(path.join(OUT_LYRICS, `${item.id}.png`), Buffer.from(shot.data, "base64"));
      fs.unlinkSync(htmlPath);
    }
    console.log(`LYRICS_RENDERED ${LYRICS.length}`);

    // 2) Render dynamic kinetic sequences (1920x1080 transparent RGBA PNG sequences)
    const dynHtml = path.join(WORK, "dynamic.html");
    fs.writeFileSync(dynHtml, DYNAMIC_HTML, "utf8");
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false,
    });
    await cdp.send("Page.navigate", { url: "file:///" + dynHtml.replace(/\\/g, "/") });
    await sleep(220);
    await cdp.send("Runtime.evaluate", { expression: "document.fonts.ready" });

    const FPS = 30;
    const sequences = [
      { name: "illya", start: 1.05, end: 4.48 },   // Illya screams "バーサーカー!!"
      { name: "archer", start: 34.32, end: 36.48 }, // Archer "知れたこと"
      { name: "drop", start: 40.22, end: 41.32 },   // Main drop impact title
      { name: "outro", start: 66.64, end: 69.85 },  // Closing poster title
    ];

    const manifest = [];
    for (const seq of sequences) {
      const sDir = path.join(OUT_SEQ, seq.name);
      fs.mkdirSync(sDir, { recursive: true });
      const frames = Math.round((seq.end - seq.start) * FPS);
      for (let i = 0; i < frames; i++) {
        const u = i / Math.max(1, frames - 1);
        const tSec = seq.start + i / FPS;
        await cdp.send("Runtime.evaluate", {
          expression: `window.setFrame(${JSON.stringify(seq.name)}, ${u.toFixed(5)}, ${tSec.toFixed(4)})`,
        });
        const shot = await cdp.send("Page.captureScreenshot", {
          format: "png",
          clip: { x: 0, y: 0, width: 1920, height: 1080, scale: 1 },
        });
        const fn = `f_${String(i).padStart(4, "0")}.png`;
        fs.writeFileSync(path.join(sDir, fn), Buffer.from(shot.data, "base64"));
      }
      manifest.push({ ...seq, frames, dir: sDir });
      console.log(`SEQ_RENDERED ${seq.name} (${frames} frames)`);
    }
    fs.writeFileSync(path.join(WORK, "seq_manifest.json"), JSON.stringify(manifest, null, 2), "utf8");
  } finally {
    if (cdp) cdp.close();
    try { proc.kill("SIGKILL"); } catch {}
    await sleep(300);
    try { fs.rmSync(profileDir, { recursive: true, force: true }); } catch {}
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});

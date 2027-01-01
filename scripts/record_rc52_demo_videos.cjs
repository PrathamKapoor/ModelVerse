/**
 * Record real ModelVerse 1.0 RC5.2 walkthrough video featuring the 6-station Decision Factory
 * and permanent custom domain https://modelverse.prathkap.in/
 */
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const SUB = path.join(ROOT, "submission");
const TMP = path.join(ROOT, ".dissentra", "demo-record-rc52");
const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".webp": "image/webp",
  ".mp4": "video/mp4",
  ".webm": "video/webm",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".json": "application/json",
};

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const clean = (req.url || "/").split("?")[0];
      const rel = clean === "/" ? "index.html" : clean.replace(/^\/+/, "");
      const file = path.join(DOCS, rel);
      if (!file.startsWith(DOCS) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        res.writeHead(404);
        res.end();
        return;
      }
      res.writeHead(200, { "Content-Type": MIME[path.extname(file).toLowerCase()] || "application/octet-stream" });
      fs.createReadStream(file).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, url: `http://127.0.0.1:${server.address().port}` }));
  });
}

async function setBanner(page, text) {
  await page.evaluate((msg) => {
    let el = document.getElementById("mv-rec-caption");
    if (!el) {
      el = document.createElement("div");
      el.id = "mv-rec-caption";
      Object.assign(el.style, {
        position: "fixed", left: "50%", bottom: "16px", transform: "translateX(-50%)",
        background: "rgba(36,33,46,0.94)", color: "#F5F5F5", padding: "9px 18px",
        borderRadius: "999px", border: "1.5px solid #B8A2F0", fontFamily: "Inter, sans-serif",
        fontSize: "14px", fontWeight: "600", zIndex: "9999", maxWidth: "90vw", textAlign: "center",
      });
      document.body.appendChild(el);
    }
    el.textContent = msg;
  }, text);
}

async function main() {
  fs.rmSync(TMP, { recursive: true, force: true });
  fs.mkdirSync(TMP, { recursive: true });
  const { server, url } = await startServer();
  const browser = await chromium.launch({ headless: true });
  let webmPath;
  try {
    const ctx = await browser.newContext({
      viewport: { width: 1280, height: 720 },
      recordVideo: { dir: TMP, size: { width: 1280, height: 720 } },
    });
    const page = await ctx.newPage();
    await page.goto(url, { waitUntil: "networkidle" });
    await page.getByRole("heading", { name: /Why did this approval reopen/i }).waitFor();

    await setBanner(page, "modelverse.prathkap.in · RC5.2: Decisions that stay accountable when evidence changes.");
    await page.waitForTimeout(4500);

    // Walk ALL 6 sculptural toy Decision Factory chapters!
    await page.locator("#factory").scrollIntoViewIfNeeded();
    for (const [id, msg, ms] of [
      ["ingest", "Station 01 · Ingest: S1–S3 porcelain plates enter with hard limits.", 2100],
      ["trace", "Station 02 · Trace: S1 + S2 collapse into 1× OmniScale Q3 origin.", 2300],
      ["compare", "Station 03 · Compare: Aster & Cinder fail limits; Bram clears both.", 2300],
      ["deliberate", "Station 04 · Deliberate: 3 mascot seats across 2 model families.", 2500],
      ["review", "Station 05 · Review: Historic v1 approval docked (Irys rev 67).", 2300],
      ["reopen", "Station 06 · Reopen: S4 (192 < 200) splits v2 Blocked · HTTP 409.", 3000],
    ]) {
      await page.locator(`#factory-tab-${id}`).click();
      await setBanner(page, msg);
      await page.waitForTimeout(ms);
    }

    await page.locator("#evidence").scrollIntoViewIfNeeded();
    await setBanner(page, "Evidence Origin Graph: 4 sources → 3 independent roots, SHA-256 inspector.");
    await page.waitForTimeout(2600);

    await page.locator("#threshold-moment").scrollIntoViewIfNeeded();
    await setBanner(page, "Shared v1/v2 state · Threshold Ruler: 212 → 192 vs 200 floor (−20 delta).");
    await page.waitForTimeout(2800);

    await page.locator("#replay").scrollIntoViewIfNeeded();
    await page.locator("#replay-council").click();
    await setBanner(page, "Evidence Studio: v2 Blocked + 3-column semantic Council table.");
    await page.waitForTimeout(2800);

    await page.locator("#archive").scrollIntoViewIfNeeded();
    await setBanner(page, "Irys Blackboard 1.1.0 lineage: rev 67 preserved, stale approval HTTP 409.");
    await page.waitForTimeout(3200);

    await page.locator("#setup").scrollIntoViewIfNeeded();
    await setBanner(page, "modelverse.prathkap.in · 132/132 pytest · 96/96 matrix · 0/8 backend drift.");
    await page.waitForTimeout(3200);

    const vid = page.video();
    await ctx.close();
    webmPath = await vid.path();
  } finally {
    await browser.close();
    server.close();
  }

  const demoOut = path.join(SUB, "ModelVerse-RC5.2-Demo-90s.mp4");
  const fbOut = path.join(SUB, "ModelVerse-RC5.2-Fallback-30s.mp4");
  const thumbOut = path.join(SUB, "ModelVerse-RC5.2-Thumbnail.png");

  for (const args of [
    ["-y", "-i", webmPath, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-movflags", "+faststart", demoOut],
    ["-y", "-i", demoOut, "-t", "28", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "25", "-preset", "medium", "-movflags", "+faststart", fbOut],
    ["-y", "-ss", "12", "-i", demoOut, "-frames:v", "1", "-q:v", "2", thumbOut],
  ]) {
    const r = spawnSync("ffmpeg", args, { stdio: "inherit" });
    if (r.status !== 0) process.exit(r.status || 1);
  }
  const probe = spawnSync("ffprobe", ["-v", "error", "-show_entries", "format=duration,size", "-of", "json", demoOut], { encoding: "utf8" });
  console.log("RC52_DEMO_ENCODED:", probe.stdout.trim());
}

main().catch((e) => { console.error(e); process.exit(1); });

/**
 * Record real ModelVerse 1.0 RC5.1 walkthrough video from the ACTUAL built showcase UI
 * using Playwright video capture + FFmpeg H.264 encoding (silent, zero fake mockups).
 */
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const SUB = path.join(ROOT, "submission");
const TMP = path.join(ROOT, ".dissentra", "demo-record-rc51");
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
        background: "rgba(23,23,23,0.92)", color: "#F5F5F5", padding: "9px 18px",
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

    // 1. Hero
    await setBanner(page, "ModelVerse RC5.1 (1/6) · Decisions that stay accountable when evidence changes.");
    await page.waitForTimeout(4800);

    // 2. Decision Factory
    await page.locator("#factory").scrollIntoViewIfNeeded();
    await setBanner(page, "2/6 · Decision Factory: isolated council openings -> origin dedup -> reopen.");
    await page.getByRole("tab", { name: /Challenge/i }).click();
    await page.waitForTimeout(2400);
    await page.getByRole("tab", { name: /Remember \/ reopen/i }).click();
    await page.waitForTimeout(2400);

    // 3. Evidence Origin Graph
    await page.locator("#evidence").scrollIntoViewIfNeeded();
    await setBanner(page, "3/6 · Evidence Origin Graph: S1 + S2 merge into 1 OmniScale root; S4 conflicts.");
    await page.waitForTimeout(2400);
    await page.locator("#evidence .eog-chip:has-text('S4')").click();
    await page.waitForTimeout(2200);
    await page.locator("#evidence button:has-text('List')").click();
    await page.waitForTimeout(1600);
    await page.locator("#evidence button:has-text('Graph')").click();
    await page.waitForTimeout(800);

    // 4. Calibrated Threshold Ruler
    await page.locator("#threshold-moment").scrollIntoViewIfNeeded();
    await setBanner(page, "4/6 · Threshold Ruler: Bram v1 (212) -> S4 conflict (192) vs 200 floor.");
    await page.locator("#threshold-moment button:has-text('v1 · 212')").click();
    await page.waitForTimeout(2200);
    await page.locator("#threshold-moment button:has-text('Add S4')").click();
    await page.waitForTimeout(3000);

    // 5. Replay Workbench (v2 + 3-col Council Debate Table)
    await page.locator("#replay").scrollIntoViewIfNeeded();
    await page.getByRole("button", { name: /Inspect v2/i }).click();
    await setBanner(page, "5/6 · Replay Workbench: v2 Blocked + 3-column semantic Council table.");
    await page.waitForTimeout(2400);
    await page.locator("#replay-council").click();
    await page.waitForTimeout(3200);

    // 6. Dark Irys Archive Lineage
    await page.locator("#archive").scrollIntoViewIfNeeded();
    await setBanner(page, "6/6 · Irys Blackboard 1.1.0 lineage: rev 67 preserved, stale approval HTTP 409.");
    await page.waitForTimeout(4200);

    await page.locator("#setup").scrollIntoViewIfNeeded();
    await setBanner(page, "modelverse-rc51.vercel.app · 132/132 pytest · 96/96 matrix · CI 3/3 green.");
    await page.waitForTimeout(3500);

    const vid = page.video();
    await ctx.close();
    webmPath = await vid.path();
  } finally {
    await browser.close();
    server.close();
  }

  const demoOut = path.join(SUB, "ModelVerse-RC5.1-Demo-90s.mp4");
  const fbOut = path.join(SUB, "ModelVerse-RC5.1-Fallback-30s.mp4");
  const thumbOut = path.join(SUB, "ModelVerse-RC5.1-Thumbnail.png");

  const r1 = spawnSync("ffmpeg", [
    "-y", "-i", webmPath, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
    "-crf", "23", "-preset", "medium", "-movflags", "+faststart", demoOut,
  ], { stdio: "inherit" });
  if (r1.status !== 0) process.exit(r1.status || 1);

  const r2 = spawnSync("ffmpeg", [
    "-y", "-i", demoOut, "-t", "28", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
    "-crf", "25", "-preset", "medium", "-movflags", "+faststart", fbOut,
  ], { stdio: "inherit" });
  if (r2.status !== 0) process.exit(r2.status || 1);

  const r3 = spawnSync("ffmpeg", [
    "-y", "-ss", "2", "-i", demoOut, "-frames:v", "1", "-q:v", "2", thumbOut,
  ], { stdio: "inherit" });
  if (r3.status !== 0) process.exit(r3.status || 1);

  const probe = spawnSync("ffprobe", [
    "-v", "error", "-show_entries", "format=duration,size", "-of", "json", demoOut,
  ], { encoding: "utf8" });
  console.log("DEMO_ENCODED:", probe.stdout.trim());
  console.log("FALLBACK_BYTES:", fs.statSync(fbOut).size, "THUMB_BYTES:", fs.statSync(thumbOut).size);
}

main().catch((e) => { console.error(e); process.exit(1); });

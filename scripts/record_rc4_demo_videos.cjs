/**
 * Record real ModelVerse 1.0 RC4 walkthrough video from the ACTUAL built showcase UI
 * using Playwright video capture + FFmpeg H.264 encoding (zero fake mockups, zero copyrighted audio).
 */
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const SUB = path.join(ROOT, "submission");
const TMP = path.join(ROOT, ".dissentra", "demo-record");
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
        position: "fixed", left: "50%", bottom: "18px", transform: "translateX(-50%)",
        background: "rgba(23,23,23,0.92)", color: "#F5F5F5", padding: "10px 20px",
        borderRadius: "999px", border: "1.5px solid #B8A2F0", fontFamily: "Inter, sans-serif",
        fontSize: "15px", fontWeight: "600", zIndex: "9999", maxWidth: "90vw", textAlign: "center",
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
  try {
    const ctx = await browser.newContext({
      viewport: { width: 1280, height: 720 },
      recordVideo: { dir: TMP, size: { width: 1280, height: 720 } },
    });
    const page = await ctx.newPage();
    await page.goto(url, { waitUntil: "networkidle" });
    await page.getByRole("heading", { name: /Why did this approval reopen/i }).waitFor();

    // 0-10s: Hero hook + live Blender Clip A
    await setBanner(page, "1/6 · Recorded synthetic case: Bram passed at 212 jobs/hr (200 min) — then S4 measured 192.");
    await page.waitForTimeout(5500);

    // 10-20s: Story Stage B-E
    await page.locator(".story-band").scrollIntoViewIfNeeded();
    await setBanner(page, "2/6 · Unfolding Decision Factory: independent council views → shared origin → reopen.");
    await page.getByRole("tab", { name: /Challenge/i }).click();
    await page.waitForTimeout(2600);
    await page.getByRole("tab", { name: /Remember \/ reopen/i }).click();
    await page.waitForTimeout(3200);

    // 20-30s: Two reports. One origin.
    await page.locator(".evidence-band").scrollIntoViewIfNeeded();
    await setBanner(page, "3/6 · Two Aster reports (224 jobs/hr) share one bulletin; lab S3 measured 178.");
    await page.waitForTimeout(4200);

    // 30-42s: Replay v1 Approved + Constraints + Export
    await page.locator("#replay").scrollIntoViewIfNeeded();
    await setBanner(page, "4/6 · Version 1 Approved (Bram $1,120 / 212 jobs/hr) with Irys Blackboard rev 67.");
    await page.waitForTimeout(4200);

    // 42-52s: Switch to v2 Blocked + inspect Claims + open native SourceDrawer
    await page.getByRole("button", { name: /Inspect v2/i }).click();
    await page.getByRole("heading", { name: /Version 2.*Blocked/i }).waitFor();
    await setBanner(page, "5/6 · Version 2 Blocked on S4 (192 jobs/hr). Prior v1 approval stays intact (HTTP 409 on stale).");
    await page.waitForTimeout(3500);
    await page.getByRole("tab", { name: /^Claims$/i }).click();
    await page.waitForTimeout(1600);
    await page.locator(".claim-card summary").first().click();
    await page.waitForTimeout(900);
    await page.locator(".source-chip").first().click();
    await page.getByRole("dialog").waitFor();
    await page.waitForTimeout(2600);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(900);

    // 52-60s: Council + Setup / honest limits
    await page.getByRole("tab", { name: /^Council$/i }).click();
    await page.waitForTimeout(1800);
    await page.locator("#setup").scrollIntoViewIfNeeded();
    await setBanner(page, "6/6 · Read-only public replay (zero keys). Run full council & Compare documents locally on :8765.");
    await page.waitForTimeout(3600);

    const videoPath = await page.video().path();
    await ctx.close();

    // Encode full walkthrough MP4 (real captured UI, silent H.264)
    const demoOut = path.join(SUB, "ModelVerse-RC4-Demo-90s.mp4");
    const fallbackOut = path.join(SUB, "ModelVerse-RC4-Fallback-30s.mp4");
    const thumbOut = path.join(SUB, "ModelVerse-RC4-Thumbnail.png");

    let res = spawnSync("ffmpeg", [
      "-y", "-i", videoPath, "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "22",
      "-pix_fmt", "yuv420p", "-movflags", "+faststart", demoOut,
    ], { stdio: "inherit" });
    if (res.status !== 0) throw new Error("ffmpeg demo encode failed");

    // Extract 30s fallback (tight key reversal)
    res = spawnSync("ffmpeg", [
      "-y", "-i", demoOut, "-t", "30", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "23",
      "-pix_fmt", "yuv420p", "-movflags", "+faststart", fallbackOut,
    ], { stdio: "inherit" });
    if (res.status !== 0) throw new Error("ffmpeg fallback encode failed");

    // Extract hero thumbnail
    res = spawnSync("ffmpeg", [
      "-y", "-ss", "2", "-i", demoOut, "-frames:v", "1", "-update", "1", thumbOut,
    ], { stdio: "inherit" });
    if (res.status !== 0) throw new Error("ffmpeg thumbnail failed");

    const dur = spawnSync("ffprobe", [
      "-v", "error", "-show_entries", "format=duration,size", "-of", "json", demoOut,
    ], { encoding: "utf8" });
    console.log("DEMO_RECORDED:", dur.stdout.trim());
  } finally {
    await browser.close();
    server.close();
    fs.rmSync(TMP, { recursive: true, force: true });
  }
}

main().catch((err) => { console.error(err); process.exit(1); });

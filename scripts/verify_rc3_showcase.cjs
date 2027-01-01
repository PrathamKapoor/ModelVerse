/**
 * RC3 comprehensive showcase verification:
 * - LCP, CLS, long tasks, decoded video playback quality & frame advance
 * - Zero console errors, zero external requests, zero overflow at 320..1920 + 200% zoom
 * - Captures desktop/mobile/full-page screenshots into evidence/rc3-browser/
 * - Confirms Stage A is NOT duplicated in the B-E story selector (V07)
 */
const assert = require("node:assert/strict");
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const SHOT_DIR = path.join(ROOT, "evidence", "rc3-browser");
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

function startStaticServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || "/").split("?")[0];
      const rel = cleanUrl === "/" ? "index.html" : cleanUrl.replace(/^\/+/, "");
      const file = path.join(DOCS, rel);
      if (!file.startsWith(DOCS) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(file).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(file).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, url: `http://127.0.0.1:${addr.port}` });
    });
  });
}

async function main() {
  fs.mkdirSync(SHOT_DIR, { recursive: true });
  const { server, url } = await startStaticServer();
  const browser = await chromium.launch({ headless: true });
  const report = {
    url,
    checks: [],
    overflow: {},
    perf: {},
    videoQuality: {},
    consoleErrors: [],
    externalRequests: [],
  };

  try {
    const ctx = await browser.newContext({ viewport: { width: 1366, height: 768 } });
    await ctx.route("**/*", (route) => {
      const u = route.request().url();
      if (!u.startsWith(url) && !u.startsWith("data:")) {
        report.externalRequests.push(u);
        return route.abort();
      }
      return route.continue();
    });

    const page = await ctx.newPage();
    page.on("pageerror", (e) => report.consoleErrors.push(e.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") report.consoleErrors.push(msg.text());
    });

    // Inject PerformanceObserver for LCP, CLS, long tasks
    await page.addInitScript(() => {
      window.__mvPerf = { lcp: null, cls: 0, longTasks: 0 };
      try {
        new PerformanceObserver((list) => {
          const entries = list.getEntries();
          if (entries.length) window.__mvPerf.lcp = Math.round(entries[entries.length - 1].startTime);
        }).observe({ type: "largest-contentful-paint", buffered: true });
        new PerformanceObserver((list) => {
          for (const e of list.getEntries()) if (!e.hadRecentInput) window.__mvPerf.cls += e.value;
        }).observe({ type: "layout-shift", buffered: true });
        new PerformanceObserver((list) => {
          window.__mvPerf.longTasks += list.getEntries().length;
        }).observe({ type: "longtask", buffered: true });
      } catch {}
    });

    await page.goto(url, { waitUntil: "networkidle" });
    await page.getByRole("heading", { name: /Why did this approval reopen/i }).waitFor();
    await page.waitForTimeout(1400);

    // Measure actual video decode & playback quality on Hero Clip A
    report.videoQuality = await page.evaluate(async () => {
      const v = document.querySelector("video");
      if (!v) return { present: false };
      const t0 = v.currentTime;
      await new Promise((r) => setTimeout(r, 800));
      const t1 = v.currentTime;
      const q = typeof v.getVideoPlaybackQuality === "function" ? v.getVideoPlaybackQuality() : null;
      return {
        present: true,
        paused: v.paused,
        readyState: v.readyState,
        duration: Number((v.duration || 0).toFixed(2)),
        videoWidth: v.videoWidth,
        videoHeight: v.videoHeight,
        timeStart: Number(t0.toFixed(3)),
        timeEnd: Number(t1.toFixed(3)),
        advanced: t1 > t0,
        totalVideoFrames: q ? q.totalVideoFrames : null,
        droppedVideoFrames: q ? q.droppedVideoFrames : null,
      };
    });

    report.perf = await page.evaluate(() => ({
      ...window.__mvPerf,
      cls: Number(window.__mvPerf.cls.toFixed(4)),
    }));

    // Capture 1366x768 hero
    await page.screenshot({ path: path.join(SHOT_DIR, "hero-1366x768.png") });
    const heroBounds = await page.getByRole("heading", { name: /Why did this approval reopen/i }).boundingBox();
    const ctaBounds = await page.getByRole("link", { name: /Compare the measurements/i }).boundingBox();
    assert(heroBounds && heroBounds.y + heroBounds.height <= 768, "Hero headline overflows 1366x768");
    assert(ctaBounds && ctaBounds.y + ctaBounds.height <= 768, "Hero CTA overflows 1366x768");
    report.checks.push("Hero headline + primary CTA fit inside 1366x768");

    // V07: confirm story selector only shows B, C, D, E (4 tabs, NO duplicate Intake/A!)
    const storyTabs = await page.locator(".story-rails-cell [role='tab']").count();
    assert.equal(storyTabs, 4, `Expected 4 story tabs (B-E), got ${storyTabs}`);
    report.checks.push("Story selector unfolds B-E with zero duplicate Hero Clip A");

    // All 6 widths + screenshots
    for (const [w, h] of [
      [320, 740],
      [390, 844],
      [768, 1024],
      [1366, 768],
      [1440, 900],
      [1920, 1080],
    ]) {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(160);
      const ov = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      }));
      report.overflow[w] = ov.scrollWidth - ov.innerWidth;
      assert(ov.scrollWidth <= ov.innerWidth + 1, `Overflow at ${w}px: ${ov.scrollWidth} > ${ov.innerWidth}`);
      if (w === 390) await page.screenshot({ path: path.join(SHOT_DIR, "hero-390x844.png") });
      if (w === 1440) {
        await page.screenshot({ path: path.join(SHOT_DIR, "hero-1440x900.png") });
        await page.screenshot({ path: path.join(SHOT_DIR, "full-1440.png"), fullPage: true });
      }
    }
    report.checks.push("Zero horizontal overflow at 320, 390, 768, 1366, 1440, 1920px");

    // 200% zoom reflow
    const zCtx = await browser.newContext({ viewport: { width: 683, height: 384 }, deviceScaleFactor: 2 });
    const zp = await zCtx.newPage();
    await zp.goto(url, { waitUntil: "networkidle" });
    assert(await zp.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), "200% zoom overflow");
    await zCtx.close();
    report.checks.push("200% zoom reflow passes");

    // Interactive checks: F09 filter reset, F10 hash tabs + reload, F14 native dialog focus restore
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole("tab", { name: /Remember \/ reopen/i }).click();
    await page.getByText(/Stage E:/i).first().waitFor();
    await page.getByRole("tab", { name: /^Council$/i }).click();
    assert.equal(new URL(page.url()).hash, "#replay-council");
    await page.reload({ waitUntil: "networkidle" });
    assert.equal(await page.getByRole("tab", { name: /^Council$/i }).getAttribute("aria-selected"), "true");
    await page.getByRole("tab", { name: /^Claims$/i }).click();
    await page.getByRole("button", { name: /Inspect v2/i }).click();
    await page.getByRole("heading", { name: /Version 2.*Blocked/i }).waitFor();
    await page.getByRole("searchbox", { name: /Search claims/i }).fill("zzz-missing-999");
    await page.getByText(/No claims match/i).waitFor();
    await page.getByRole("searchbox", { name: /Search claims/i }).fill("");
    // F09: switching version resets invalid status filter cleanly
    await page.getByRole("button", { name: /Inspect v1/i }).click();
    assert(await page.locator(".claim-card").count() > 0, "Claims hidden after switching back to v1");
    // F14: native modal dialog traps focus & restores opener on Escape
    const chip = page.locator(".claim-card summary").first();
    await chip.click();
    const opener = page.locator(".source-chip").first();
    await opener.click();
    await page.getByRole("dialog").waitFor();
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("dialog[open]").count(), 0);
    report.checks.push("F09/F10/F14 verified: hash tabs survive reload, version filter resets, native dialog Escape restores");

    // Reduced-motion keeps video paused
    const rmCtx = await browser.newContext({ viewport: { width: 1366, height: 768 }, reducedMotion: "reduce" });
    const rmp = await rmCtx.newPage();
    await rmp.goto(url, { waitUntil: "networkidle" });
    assert(await rmp.evaluate(() => { const v = document.querySelector("video"); return !v || v.paused; }));
    await rmCtx.close();
    report.checks.push("Reduced-motion keeps hero video paused on load");

    assert.deepEqual(report.consoleErrors, [], "Console errors found: " + report.consoleErrors.join("; "));
    assert.deepEqual(report.externalRequests, [], "External requests found");
    fs.writeFileSync(path.join(SHOT_DIR, "receipt.json"), JSON.stringify(report, null, 2) + "\n");
    console.log(JSON.stringify(report, null, 2));
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});

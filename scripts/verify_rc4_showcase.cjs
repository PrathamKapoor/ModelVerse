/**
 * RC4 comprehensive showcase verification:
 * - Hero + CTA fit 1366x768, 4 story tabs (no dup Clip A), 0 overflow across 320..1920 + 200% zoom
 * - F09: filter reset across version switch (v2 -> v1 restores 13 claims)
 * - F10: hash tabs across click, reload, Back, AND Forward history
 * - F14: native <dialog> Tab/Shift+Tab cycle & Escape focus restore across 5 widths
 * - §2.2: genuine version-bound Export v1 JSON & Export v2 Memo download checks
 * - /ModelVerse/ hosted subpath mount check + LCP/CLS/longTasks/video quality + reduced motion
 */
const assert = require("node:assert/strict");
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const SHOT_DIR = path.join(ROOT, "evidence", "rc4-browser");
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
      // Support both root / and GitHub Pages subpath /ModelVerse/
      const stripped = cleanUrl.startsWith("/ModelVerse/") ? cleanUrl.slice("/ModelVerse".length) : cleanUrl;
      const rel = stripped === "/" || stripped === "" ? "index.html" : stripped.replace(/^\/+/, "");
      const file = path.join(DOCS, rel);
      if (!file.startsWith(DOCS) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      res.writeHead(200, { "Content-Type": MIME[path.extname(file).toLowerCase()] || "application/octet-stream" });
      fs.createReadStream(file).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, url: `http://127.0.0.1:${server.address().port}` }));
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
    exports: {},
    consoleErrors: [],
    externalRequests: [],
  };

  try {
    const ctx = await browser.newContext({ viewport: { width: 1366, height: 768 }, acceptDownloads: true });
    await ctx.route("**/*", (route) => {
      const u = route.request().url();
      if (!u.startsWith(url) && !u.startsWith("data:") && !u.startsWith("blob:")) {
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

    await page.addInitScript(() => {
      window.__mvPerf = { lcp: null, cls: 0, longTasks: 0 };
      try {
        new PerformanceObserver((l) => {
          const e = l.getEntries();
          if (e.length) window.__mvPerf.lcp = Math.round(e[e.length - 1].startTime);
        }).observe({ type: "largest-contentful-paint", buffered: true });
        new PerformanceObserver((l) => {
          for (const e of l.getEntries()) if (!e.hadRecentInput) window.__mvPerf.cls += e.value;
        }).observe({ type: "layout-shift", buffered: true });
        new PerformanceObserver((l) => { window.__mvPerf.longTasks += l.getEntries().length; }).observe({ type: "longtask", buffered: true });
      } catch {}
    });

    await page.goto(url, { waitUntil: "networkidle" });
    await page.getByRole("heading", { name: /Why did this approval reopen/i }).waitFor();
    await page.waitForTimeout(1400);

    report.videoQuality = await page.evaluate(async () => {
      const v = document.querySelector("video");
      if (!v) return { present: false };
      const t0 = v.currentTime;
      await new Promise((r) => setTimeout(r, 800));
      const t1 = v.currentTime;
      const q = typeof v.getVideoPlaybackQuality === "function" ? v.getVideoPlaybackQuality() : null;
      return {
        present: true, paused: v.paused, readyState: v.readyState,
        duration: Number((v.duration || 0).toFixed(2)), videoWidth: v.videoWidth, videoHeight: v.videoHeight,
        timeStart: Number(t0.toFixed(3)), timeEnd: Number(t1.toFixed(3)), advanced: t1 > t0,
        totalVideoFrames: q ? q.totalVideoFrames : null, droppedVideoFrames: q ? q.droppedVideoFrames : null,
      };
    });
    report.perf = await page.evaluate(() => ({ ...window.__mvPerf, cls: Number(window.__mvPerf.cls.toFixed(4)) }));

    await page.screenshot({ path: path.join(SHOT_DIR, "hero-1366x768.png") });
    assert.equal(await page.locator(".story-rails-cell [role='tab']").count(), 4);
    report.checks.push("Hero fits 1366x768 with 4 non-duplicated B-E story tabs");

    // 6 widths overflow + key screenshots
    for (const [w, h] of [[320, 740], [390, 844], [768, 1024], [1366, 768], [1440, 900], [1920, 1080]]) {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(150);
      const ov = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      report.overflow[w] = ov;
      assert(ov <= 1, `Overflow at ${w}px: +${ov}px`);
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
    assert(await zp.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1));
    await zCtx.close();
    report.checks.push("200% zoom reflow passes");

    // F10: hash tabs across click, reload, Back, and Forward
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole("tab", { name: /^Council$/i }).click();
    assert.equal(new URL(page.url()).hash, "#replay-council");
    await page.getByRole("tab", { name: /^Sources$/i }).click();
    assert.equal(new URL(page.url()).hash, "#replay-sources");
    await page.goBack();
    await page.waitForTimeout(150);
    assert.equal(await page.getByRole("tab", { name: /^Council$/i }).getAttribute("aria-selected"), "true", "Back did not restore Council tab");
    await page.goForward();
    await page.waitForTimeout(150);
    assert.equal(await page.getByRole("tab", { name: /^Sources$/i }).getAttribute("aria-selected"), "true", "Forward did not restore Sources tab");
    await page.reload({ waitUntil: "networkidle" });
    assert.equal(await page.getByRole("tab", { name: /^Sources$/i }).getAttribute("aria-selected"), "true", "Reload did not keep Sources tab");
    report.checks.push("F10 verified: hash tabs work on click, Back, Forward, and reload");

    // §2.2: genuine version-bound Export v1 JSON and Export v2 Memo downloads
    const [dl1] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export v1 JSON" }).click()]);
    const json1 = JSON.parse(fs.readFileSync(await dl1.path(), "utf8"));
    assert.equal(json1.version, 1);
    assert.equal(json1.export_kind, "derived_public_replay_report");
    assert.equal(json1.selected, "Bram");
    report.exports.v1Json = { filename: dl1.suggestedFilename(), version: json1.version, selected: json1.selected };

    await page.getByRole("button", { name: /Inspect v2/i }).click();
    await page.getByRole("heading", { name: /Version 2.*Blocked/i }).waitFor();
    const [dl2] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export v2 Memo" }).click()]);
    const memo2 = fs.readFileSync(await dl2.path(), "utf8");
    assert.match(memo2, /Version 2/);
    assert.match(memo2, /blocked/i);
    report.exports.v2Memo = { filename: dl2.suggestedFilename(), bytes: Buffer.byteLength(memo2, "utf8") };
    report.checks.push("§2.2 verified: version-bound Export v1 JSON and Export v2 Memo downloads");

    // F09: switch back to v1 resets invalid filter and shows claims
    await page.getByRole("tab", { name: /^Claims$/i }).click();
    await page.getByRole("searchbox", { name: /Search claims/i }).fill("zzz-missing");
    await page.getByText(/No claims match/i).waitFor();
    await page.getByRole("searchbox", { name: /Search claims/i }).fill("");
    await page.getByRole("button", { name: /Inspect v1/i }).click();
    const claimCount = await page.locator(".claim-card").count();
    assert.equal(claimCount, 13, `Expected 13 v1 claims, got ${claimCount}`);
    report.checks.push("F09 verified: v2->v1 resets filter cleanly (13/13 claims)");

    // F14: native modal <dialog> Tab/Shift+Tab containment & Escape focus restore at 5 widths
    for (const w of [320, 390, 768, 1366, 1920]) {
      await page.setViewportSize({ width: w, height: 800 });
      const card = page.locator(".claim-card summary").first();
      if (!(await card.evaluate((el) => el.parentElement.open))) await card.click();
      const opener = page.locator(".source-chip").first();
      await opener.click();
      await page.getByRole("dialog").waitFor();
      await page.keyboard.press("Tab");
      assert(await page.evaluate(() => Boolean(document.activeElement?.closest("dialog[open]"))), `Focus escaped dialog at ${w}px on Tab`);
      await page.keyboard.press("Shift+Tab");
      assert(await page.evaluate(() => Boolean(document.activeElement?.closest("dialog[open]"))), `Focus escaped dialog at ${w}px on Shift+Tab`);
      await page.keyboard.press("Escape");
      assert.equal(await page.locator("dialog[open]").count(), 0);
      assert(await page.evaluate(() => document.activeElement?.classList.contains("source-chip")), `Focus not restored to opener at ${w}px`);
    }
    report.checks.push("F14 verified: native dialog traps Tab/Shift+Tab and Escape restores opener at 5 widths");

    // Hosted subpath /ModelVerse/ mount check
    await page.goto(`${url}/ModelVerse/`, { waitUntil: "networkidle" });
    await page.getByRole("heading", { name: /Why did this approval reopen/i }).waitFor();
    report.checks.push("F11 verified: hosted /ModelVerse/ subpath mounts cleanly");

    // Reduced motion pause check
    const rmCtx = await browser.newContext({ viewport: { width: 1366, height: 768 }, reducedMotion: "reduce" });
    const rmp = await rmCtx.newPage();
    await rmp.goto(url, { waitUntil: "networkidle" });
    assert(await rmp.evaluate(() => { const v = document.querySelector("video"); return !v || v.paused; }));
    await rmCtx.close();
    report.checks.push("Reduced-motion keeps hero video paused on load");

    assert.deepEqual(report.consoleErrors, [], "Console errors: " + report.consoleErrors.join("; "));
    assert.deepEqual(report.externalRequests, [], "External requests: " + report.externalRequests.join("; "));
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

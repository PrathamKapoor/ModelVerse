/* Comprehensive RC5.1 Chromium Verification (6 widths + 200% zoom + WAI-ARIA + SVGs + Screenshots) */
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const SHOTS = path.join(ROOT, "evidence", "rc51-screenshots");
fs.mkdirSync(SHOTS, { recursive: true });

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".webp": "image/webp",
  ".png": "image/png",
  ".mp4": "video/mp4",
  ".webm": "video/webm",
  ".woff2": "font/woff2",
  ".json": "application/json",
};

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const reqPath = (req.url || "/").split("?")[0];
      const rel = reqPath === "/" ? "index.html" : reqPath.replace(/^\/+/, "");
      const filePath = path.join(DOCS, rel);
      if (!filePath.startsWith(DOCS) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      resolve({ server, url: `http://127.0.0.1:${server.address().port}/` });
    });
  });
}

(async () => {
  const { server, url } = await startServer();
  const browser = await chromium.launch({ headless: true });
  const results = { checks: {}, viewports: {}, consoleErrors: [], externalRequests: [] };
  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    page.on("pageerror", (e) => results.consoleErrors.push(`pageerror: ${e.message}`));
    page.on("console", (m) => { if (m.type() === "error") results.consoleErrors.push(m.text()); });
    page.on("request", (req) => {
      const u = req.url();
      if (!u.startsWith("http://127.0.0.1") && !u.startsWith("data:") && !u.startsWith("blob:")) {
        results.externalRequests.push(u);
      }
    });

    await page.goto(url, { waitUntil: "networkidle" });
    await page.waitForTimeout(600);

    // Performance metrics
    const perf = await page.evaluate(() => {
      const nav = performance.getEntriesByType("navigation")[0];
      const paint = performance.getEntriesByType("paint");
      return {
        dclMs: Math.round(nav?.domContentLoadedEventEnd || 0),
        loadMs: Math.round(nav?.loadEventEnd || 0),
        fcpMs: Math.round(paint.find((p) => p.name === "first-contentful-paint")?.startTime || 0),
      };
    });
    results.perf = perf;

    // Hero + Full-page screenshot
    await page.screenshot({ path: path.join(SHOTS, "rc51-hero-1440.png") });
    await page.screenshot({ path: path.join(SHOTS, "rc51-full-1440.png"), fullPage: true });

    // Decision Factory section + WAI-ARIA Arrow/Home/End roving tabIndex
    await page.locator("#factory").scrollIntoViewIfNeeded();
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SHOTS, "rc51-factory-1440.png") });
    const firstStoryTab = page.locator("#factory [role='tab']").first();
    await firstStoryTab.focus();
    await page.keyboard.press("ArrowDown");
    const afterDown = await page.locator("#factory [role='tab']").nth(1).getAttribute("aria-selected");
    await page.keyboard.press("End");
    const afterEnd = await page.locator("#factory [role='tab']").last().getAttribute("aria-selected");
    await page.keyboard.press("Home");
    const afterHome = await page.locator("#factory [role='tab']").first().getAttribute("aria-selected");
    results.checks.storyTablistAria = afterDown === "true" && afterEnd === "true" && afterHome === "true";

    // Evidence Origin Graph interactive toggle + screenshot
    await page.locator("#evidence").scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.screenshot({ path: path.join(SHOTS, "rc51-origin-graph-1440.png") });
    await page.locator("#evidence button:has-text('List')").click();
    const listTableVisible = await page.locator("#evidence table").isVisible();
    await page.locator("#evidence button:has-text('Graph')").click();
    await page.locator("#evidence .eog-chip:has-text('S3')").click();
    const s3Shown = await page.locator(".origin-inspector").innerText();
    results.checks.originGraph = listTableVisible && s3Shown.includes("S3");

    // Threshold Ruler live transition 192 <-> 212
    await page.locator("#threshold-moment").scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.screenshot({ path: path.join(SHOTS, "rc51-ruler-1440.png") });
    await page.locator("#threshold-moment button:has-text('v1 · 212')").click();
    const v1Text = await page.locator(".ruler-num").innerText();
    await page.locator("#threshold-moment button:has-text('Add S4')").click();
    const v2Text = await page.locator(".ruler-num").innerText();
    results.checks.thresholdRuler = v1Text.trim() === "212" && v2Text.trim() === "192";

    // Replay tabs WAI-ARIA + 3-col Council Debate Table
    await page.locator("#replay").scrollIntoViewIfNeeded();
    await page.locator("#replay-constraints").focus();
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowRight");
    const councilSelected = await page.locator("#replay-council").getAttribute("aria-selected");
    const councilCols = await page.locator(".council-debate-table thead th").count();
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(SHOTS, "rc51-council-1440.png") });
    results.checks.replayTablistAndCouncil = councilSelected === "true" && councilCols === 3;

    // Dark Archive Lineage panel screenshot
    await page.locator("#archive").scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.screenshot({ path: path.join(SHOTS, "rc51-archive-1440.png") });
    results.checks.archiveLineageSvg = await page.locator(".archive-lineage-svg").isVisible();

    // Check 6 viewports for zero horizontal overflow
    for (const [w, h] of [[320, 640], [390, 844], [768, 1024], [1024, 768], [1440, 900], [1920, 1080]]) {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(150);
      const ov = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
      results.viewports[`${w}x${h}`] = { noOverflow: ov };
      if (w === 390) {
        await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
        await page.waitForTimeout(200);
        await page.screenshot({ path: path.join(SHOTS, "rc51-mobile-390.png") });
      }
    }

    // Check 200% zoom simulation (720px CSS viewport representing 1440 @ 200%!)
    await page.setViewportSize({ width: 720, height: 450 });
    await page.waitForTimeout(150);
    results.checks.zoom200NoOverflow = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);

    // Check reduced motion context
    const rmCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
    const rmPage = await rmCtx.newPage();
    await rmPage.goto(url, { waitUntil: "networkidle" });
    results.checks.reducedMotionLoads = await rmPage.locator("#hero-title").isVisible();
    await rmCtx.close();

    // Touch target check (>=44px on story/replay/origin buttons)
    await page.setViewportSize({ width: 1440, height: 900 });
    const minHeights = await page.evaluate(() => {
      const sels = [".seg-btn", ".eog-chip", ".btn-sm", ".story-step-btn"];
      const out = {};
      for (const s of sels) {
        const els = Array.from(document.querySelectorAll(s));
        out[s] = els.length ? Math.round(Math.min(...els.map((e) => e.getBoundingClientRect().height))) : 0;
      }
      return out;
    });
    results.checks.minButtonHeights = minHeights;
    await ctx.close();
  } finally {
    await browser.close();
    server.close();
  }

  console.log(JSON.stringify(results, null, 2));
  const ok =
    results.consoleErrors.length === 0 &&
    results.externalRequests.length === 0 &&
    results.checks.storyTablistAria &&
    results.checks.originGraph &&
    results.checks.thresholdRuler &&
    results.checks.replayTablistAndCouncil &&
    results.checks.archiveLineageSvg &&
    results.checks.zoom200NoOverflow &&
    Object.values(results.viewports).every((v) => v.noOverflow);
  if (!ok) process.exit(1);
})();

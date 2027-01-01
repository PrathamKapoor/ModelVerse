/* RC5.2 Full 7-Viewport Chromium QA + 6-Chapter Factory Screenshots + Shared State Verification */
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const SHOTS = path.join(ROOT, "evidence", "rc52-browser");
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
      res.writeHead(200, { "Content-Type": MIME[path.extname(filePath).toLowerCase()] || "application/octet-stream" });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, url: `http://127.0.0.1:${server.address().port}/` }));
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
    await page.waitForTimeout(500);

    results.perf = await page.evaluate(() => {
      const nav = performance.getEntriesByType("navigation")[0];
      const paint = performance.getEntriesByType("paint");
      return {
        dclMs: Math.round(nav?.domContentLoadedEventEnd || 0),
        loadMs: Math.round(nav?.loadEventEnd || 0),
        fcpMs: Math.round(paint.find((p) => p.name === "first-contentful-paint")?.startTime || 0),
      };
    });

    // Frozen hero + bridge capture
    await page.screenshot({ path: path.join(SHOTS, "rc52-hero-bridge-1440.png") });
    await page.screenshot({ path: path.join(SHOTS, "rc52-full-1440.png"), fullPage: true });

    // Capture ALL 6 distinct Decision Factory chapters & verify shared v1/v2 state!
    await page.locator("#factory").scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    const chapterIds = ["ingest", "trace", "compare", "deliberate", "review", "reopen"];
    for (let i = 0; i < chapterIds.length; i++) {
      await page.locator(`#factory-tab-${chapterIds[i]}`).click();
      await page.waitForTimeout(180);
      await page.screenshot({ path: path.join(SHOTS, `rc52-ch${i}-${chapterIds[i]}.png`) });
    }

    // Chapter 6 (Reopen) MUST sync shared state to v2 across ThresholdRuler & ProofBridge!
    const rulerAtReopen = (await page.locator(".ruler-num").innerText()).trim();
    const bridgeAtReopen = await page.locator(".proof-bridge").innerText();
    await page.locator("#threshold-moment button:has-text('v1 · 212')").click();
    await page.waitForTimeout(150);
    const rulerBackV1 = (await page.locator(".ruler-num").innerText()).trim();
    results.checks.sharedVersionState =
      rulerAtReopen === "192" && bridgeAtReopen.includes("v2 Blocked") && rulerBackV1 === "212";

    // Keyboard roving tabIndex on factory rail (click ingest first to reset state cleanly)
    await page.locator("#factory-tab-ingest").click();
    await page.waitForTimeout(100);
    await page.locator("#factory-tab-ingest").focus();
    await page.keyboard.press("ArrowDown");
    await page.waitForTimeout(120);
    const afterDown = await page.locator("#factory-tab-trace").getAttribute("aria-selected");
    await page.keyboard.press("End");
    await page.waitForTimeout(120);
    const afterEnd = await page.locator("#factory-tab-reopen").getAttribute("aria-selected");
    results.checks.factoryAria = afterDown === "true" && afterEnd === "true";

    // Check optional 3D study clip toggle
    await page.locator("#factory button:has-text('3D study')").click();
    results.checks.clipStudyToggle = await page.locator(".fac-clip-overlay").isVisible();
    await page.locator("#factory button:has-text('Close 3D')").click();

    // Check custom domain copy present in page
    results.checks.customDomainInFooter = (await page.locator("footer").innerText()).includes("modelverse.prathkap.in");

    // 7 viewports zero horizontal overflow
    for (const [w, h] of [[320, 640], [390, 844], [768, 1024], [1024, 768], [1366, 768], [1440, 900], [1920, 1080]]) {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(120);
      results.viewports[`${w}x${h}`] = {
        noOverflow: await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
      };
      if (w === 390) {
        await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
        await page.waitForTimeout(150);
        await page.screenshot({ path: path.join(SHOTS, "rc52-mobile-390.png") });
      }
    }

    // 200% zoom simulation (720px CSS viewport)
    await page.setViewportSize({ width: 720, height: 450 });
    await page.waitForTimeout(120);
    results.checks.zoom200NoOverflow = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);

    await ctx.close();
  } finally {
    await browser.close();
    server.close();
  }

  console.log(JSON.stringify(results, null, 2));
  const ok =
    results.consoleErrors.length === 0 &&
    results.externalRequests.length === 0 &&
    results.checks.sharedVersionState &&
    results.checks.factoryAria &&
    results.checks.clipStudyToggle &&
    results.checks.customDomainInFooter &&
    results.checks.zoom200NoOverflow &&
    Object.values(results.viewports).every((v) => v.noOverflow);
  if (!ok) process.exit(1);
})();

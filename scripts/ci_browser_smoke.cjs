const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const {mkdtemp, rm} = require("node:fs/promises");
const {tmpdir} = require("node:os");
const {join, resolve} = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

const root = resolve(__dirname, "..");
const python = process.env.MODELVERSE_CI_PYTHON || "python";
const service = `
import sys
from threading import Thread
import uvicorn

server = uvicorn.Server(uvicorn.Config(
    "dissentra.api:app", host="127.0.0.1", port=0, use_colors=False,
    access_log=False, proxy_headers=False,
))

def watch_parent():
    sys.stdin.buffer.read(1)
    server.should_exit = True

Thread(target=watch_parent, daemon=True).start()
server.run()
`;

function startServer(state) {
  const environment = Object.fromEntries(Object.entries(process.env).filter(
    ([name]) => !/(?:KEY|TOKEN|CREDENTIAL|SECRET|PASSWORD)/i.test(name)
  ));
  Object.assign(environment, {
    MODELVERSE_DATA_DIR: state,
    DISSENTRA_DATA_DIR: state,
    MODELVERSE_DISCOVERY: "false",
    MODELVERSE_ENABLE_METERED: "false",
    DISSENTRA_ENABLE_METERED: "false",
  });
  return spawn(python, ["-c", service], {
    cwd: root, env: environment, windowsHide: true, stdio: ["pipe", "ignore", "pipe"],
  });
}

async function stopServer(server) {
  if (server.exitCode !== null || server.signalCode !== null || !server.pid) return;
  const exited = once(server, "exit");
  server.stdin.on("error", () => {});
  server.stdin.end();
  const fallback = setTimeout(() => server.kill(), 5000);
  try {
    await exited;
  } finally {
    clearTimeout(fallback);
  }
}

function waitForOrigin(process) {
  let log = "";
  return new Promise((resolveOrigin, reject) => {
    const timeout = setTimeout(() => reject(new Error("Server startup timed out.\n" + log)), 25_000);
    process.on("error", (error) => {
      clearTimeout(timeout);
      reject(error);
    });
    process.on("exit", (code) => {
      clearTimeout(timeout);
      reject(new Error("Server exited before startup check. Code " + code + "\n" + log));
    });
    process.stderr.setEncoding("utf8");
    process.stderr.on("data", (chunk) => {
      log = (log + chunk).slice(-6000);
      const listening = log.match(/Uvicorn running on (http:\/\/127\.0\.0\.1:\d+)/);
      if (listening) {
        clearTimeout(timeout);
        resolveOrigin(listening[1]);
      }
    });
  });
}

async function smoke(origin, browser) {
  const context = await browser.newContext({viewport: {width: 1440, height: 900}});
  const external = [];
  const errors = [];
  await context.route("**/*", async (route) => {
    if (new URL(route.request().url()).origin !== origin) {
      external.push(route.request().url());
      await route.abort();
      return;
    }
    await route.continue();
  });
  try {
    const page = await context.newPage();
    page.on("pageerror", (error) => errors.push(error.message));
    const landing = await page.goto(origin);
    assert.equal(landing.status(), 200);
    assert.match(await page.title(), /ModelVerse/i);
    await page.getByRole("link", {name: "Open recorded demo", exact: true}).click();
    await page.waitForURL(/#\/replay\/evidence$/);
    await page.getByRole("heading", {name: /three-vendor procurement/i}).first().waitFor();
    await page.getByText(/recorded|read-only/i).first().waitFor();
    assert.equal(await page.getByRole("button", {name: /record review|cancel run|resume run/i}).count(), 0);

    const decision = await context.request.get(origin + "/v1/replay");
    assert.equal(decision.status(), 200);
    const original = await decision.json();
    assert.equal(original.replay, true);
    assert.equal(original.decision.selected, "Bram");
    const revised = await context.request.get(origin + "/v1/replay?version=2");
    const child = await revised.json();
    assert.equal(child.replay, true);
    assert.equal(child.version, 2);
    assert.equal(child.decision.verdict, "blocked");
    const report = await context.request.get(origin + "/v1/replay/export?format=json");
    assert.equal(report.status(), 200);
    assert.match(report.headers()["content-disposition"] || "", /attachment/);
    assert.equal((await report.json()).replay, true);
    assert.deepEqual(await (await context.request.get(origin + "/v1/runs")).json(), {runs: []});

    for (const width of [360, 1440]) {
      await page.setViewportSize({width, height: 900});
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        "Replay overflows at " + width + "px.");
    }
    assert.deepEqual(external, [], "Browser fetched an external resource.");
    assert.deepEqual(errors, []);
    console.log("Offline browser smoke passed at 360px and 1440px with captured revision and real export.");
  } finally {
    await context.close();
  }
}

async function main() {
  const state = await mkdtemp(join(tmpdir(), "modelverse-ci-"));
  const server = startServer(state);
  let browser;
  try {
    const origin = await waitForOrigin(server);
    browser = await chromium.launch({headless: true});
    await smoke(origin, browser);
    const staticContext = await browser.newContext({offline: true, viewport: {width: 360, height: 900}});
    try {
      const page = await staticContext.newPage();
      await page.goto(pathToFileURL(join(root, "submission/replay/index.html")).href);
      await page.getByRole("heading", {name: /Why did this approval reopen/i}).waitFor();
      await page.getByRole("heading", {name: /procurement test/i}).waitFor();
      await page.getByRole("button", {name: /Inspect v2/i}).click();
      await page.getByRole("heading", {name: /Version 2.*Blocked/i}).waitFor();
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    } finally {
      await staticContext.close();
    }
  } finally {
    if (browser) await browser.close();
    await stopServer(server);
    await rm(state, {recursive: true, force: true, maxRetries: 4, retryDelay: 100});
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

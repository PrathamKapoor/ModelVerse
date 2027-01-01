const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const {chromium} = require("playwright");

const base = process.env.MODELVERSE_URL || "http://127.0.0.1:8765";
const output = process.env.MODELVERSE_BROWSER_EVIDENCE || "evidence/modelverse-browser";
const checks = [];
const pageErrors = [];
const liveWrites = [];

function fixturePdf() {
  const stream = "BT /F1 12 Tf 20 90 Td (ModelVerse browser PDF fixture) Tj ET";
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 130] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
    "<< /Length " + stream.length + " >>\nstream\n" + stream + "\nendstream",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  let pdf = "%PDF-1.4\n";
  const offsets = [];
  for (const [index, object] of objects.entries()) {
    offsets.push(pdf.length);
    pdf += (index + 1) + " 0 obj\n" + object + "\nendobj\n";
  }
  const startXref = pdf.length;
  pdf += "xref\n0 " + (objects.length + 1) + "\n0000000000 65535 f \n";
  for (const offset of offsets) pdf += String(offset).padStart(10, "0") + " 00000 n \n";
  pdf += "trailer\n<< /Size " + (objects.length + 1) + " /Root 1 0 R >>\nstartxref\n" + startXref + "\n%%EOF\n";
  return Buffer.from(pdf);
}

async function main() {
  await fs.mkdir(output, {recursive: true});
  const browser = await chromium.launch({headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 980}, acceptDownloads: true});
    const head = (name) => page.getByRole("heading", {name, exact: true}).first();
    const link = (name) => page.getByRole("link", {name, exact: true}).first();
    const shot = (file) => page.screenshot({path: path.join(output, file + ".png")});
    page.on("pageerror", (error) => pageErrors.push(error.message));
    page.on("request", (request) => {
      if (request.method() !== "GET" && /\/v1\/(?:runs(?:\/|$)|connections(?:\/|$))/.test(request.url())) {
        liveWrites.push(new URL(request.url()).pathname);
      }
    });

    await page.goto(base);
    await head("Intelligence through disagreement").waitFor();
    await page.locator(".sample-primary").getByText("178", {exact: true}).waitFor();
    assert.match(await page.title(), /ModelVerse/);
    await shot("landing-desktop");
    for (const width of [320, 360, 390, 768, 1440]) {
      await page.setViewportSize({width, height: 925});
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Landing overflow at " + width);
    }
    await page.setViewportSize({width: 360, height: 900});
    await shot("landing-mobile");
    const skip = link("Skip to content");
    await skip.focus();
    await page.keyboard.press("Enter");
    assert.equal(await page.evaluate(() => document.activeElement.id), "main");
    await page.getByRole("button", {name: "Menu", exact: true}).focus();
    await page.keyboard.press("Enter");
    assert.equal(await page.getByRole("button", {name: "Menu", exact: true}).getAttribute("aria-expanded"), "true");
    await page.keyboard.press("Escape");
    assert.equal(await page.getByRole("button", {name: "Menu", exact: true}).getAttribute("aria-expanded"), "false");
    checks.push("Landing uses recorded values, keyboard skip works, and 320–1440px layouts fit");

    await link("Open recorded demo").click();
    await head("Claim matrix").waitFor();
    await head("Measurement disputes").waitFor();
    assert(await page.getByText(/2 sources share one recorded origin/).count());
    await page.getByRole("searchbox", {name: "Search claims"}).fill("absent test claim zyxw");
    await page.getByText("No claims match this filter.").waitFor();
    await page.getByRole("searchbox", {name: "Search claims"}).fill("");
    assert(await page.getByText("Recorded demo.", {exact: true}).count());
    await shot("replay-evidence-mobile");
    await page.setViewportSize({width: 1440, height: 980});
    await shot("replay-evidence");
    await head("Measurement disputes").evaluate((heading) => heading.scrollIntoView({block: "center"}));
    await shot("measurement-dispute");
    checks.push("Archived claims are searchable and recorded shared origin and dispute are visible");

    await link("Decision").click();
    await head("Decision dossier").waitFor();
    await head("Bram").waitFor();
    await head("Human review").waitFor();
    assert.equal(await page.getByRole("button", {name: "Record review"}).count(), 0);
    assert.equal(await page.getByText("Create a new version", {exact: true}).count(), 0);
    assert(await page.getByText("approve", {exact: true}).count(), "Original human approval missing");
    const [download] = await Promise.all([page.waitForEvent("download"), link("JSON").click()]);
    assert.match(download.suggestedFilename(), /modelverse/);
    const file = await download.path();
    const record = JSON.parse(await fs.readFile(file, "utf8"));
    assert.equal(record.replay, true);
    assert.equal(record.version, 1);
    const [irysDownload] = await Promise.all([page.waitForEvent("download"), link("Download Blackboard report").click()]);
    assert((await fs.stat(await irysDownload.path())).size > 0);
    await shot("replay-decision");
    checks.push("Original approval and recorded Blackboard export are visible without live decision controls");

    await link("Reopened recorded decision").click();
    await page.getByText("Proposal version 2", {exact: true}).waitFor();
    assert(await page.getByText(/1 reopened decision/).count(), "Missing captured reopening receipt");
    assert.equal(await page.getByRole("button", {name: "Record review"}).count(), 0);
    await shot("replay-reopened");
    await page.reload();
    await page.getByText("Proposal version 2", {exact: true}).waitFor();
    await link("Original recorded decision").click();
    await head("Bram").waitFor();
    checks.push("Archived revision shows Blackboard reopening, survives reload, and links back to the original");

    await page.goto(base + "/#/new/demo");
    await head("New investigation").waitFor();
    assert.equal(await page.getByLabel("I consent to remote inference for this dossier").isChecked(), false);
    if (process.env.MODELVERSE_BROWSER_INGESTION === "1") {
      await page.getByText("Extract text from a PDF", {exact: true}).click();
      await page.getByLabel("PDF document", {exact: true}).setInputFiles({name: "browser.pdf", mimeType: "application/pdf", buffer: fixturePdf()});
      const source = page.locator(".source-form").filter({has: page.getByText("browser", {exact: true})});
      await source.locator("summary").first().waitFor();
      await source.locator("summary").first().click();
      const text = source.getByRole("textbox", {name: "Source text"});
      assert.match(await text.inputValue(), /ModelVerse browser PDF fixture/);
      assert(await text.getAttribute("readonly") !== null);
      await page.getByText("Retrieve vetted web documents", {exact: true}).click();
      const webPicker = page.getByRole("combobox", {name: "Vetted document", exact: true});
      await webPicker.locator("option").nth(1).waitFor({state: "attached"});
      await webPicker.selectOption("https://www.rfc-editor.org/rfc/rfc2119.txt");
      const retrieve = page.getByRole("button", {name: "Retrieve source", exact: true});
      assert(await retrieve.isDisabled());
      checks.push("Real PDF upload preserved extracted text; vetted web options require consent");
      if (process.env.MODELVERSE_BROWSER_VETTED_LIVE === "1") {
        await page.getByLabel("I authorize retrieval of the selected URL", {exact: true}).check();
        const responsePromise = page.waitForResponse((response) =>
          response.url().endsWith("/v1/sources/web") && response.request().method() === "POST");
        await retrieve.click();
        const response = await responsePromise;
        assert.equal(response.status(), 200);
        const payload = await response.json();
        const retrieved = payload.source || payload;
        assert.equal(retrieved.access, "full");
        assert.match(retrieved.text, /MUST|REQUIRED/);
        await page.locator(".source-form").filter({hasText: "RFC 2119"}).waitFor();
        checks.push("Consent-bound allowlisted RFC retrieval adds actual source text");
      }
    }
    await shot("research-studio");

    assert.deepEqual(pageErrors, []);
    assert.deepEqual(liveWrites, []);
    checks.push("No uncaught browser errors and no model execution or run mutation issued");
    const report = {kind: "Playwright real loopback API", passed: checks.length, checks, base, browser: browser.version()};
    await fs.writeFile(path.join(output, "receipt.json"), JSON.stringify(report, null, 2) + "\n");
    console.log(JSON.stringify(report));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

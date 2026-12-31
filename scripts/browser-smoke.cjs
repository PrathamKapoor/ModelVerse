const assert = require("node:assert/strict");
const {mkdir, readFile} = require("node:fs/promises");
const {join} = require("node:path");
const {chromium} = require("playwright");

const baseUrl = process.env.DISSENTRA_URL || "http://127.0.0.1:8765";
const runId = process.argv[2];
const screenshots = process.env.DISSENTRA_BROWSER_SCREENSHOTS;
const requireFullRun = process.env.DISSENTRA_ASSERT_FULL === "1";

async function fixtureActions(browser) {
  const context = await browser.newContext();
  try {
    const page = await context.newPage();
    const origin = new URL(baseUrl).origin;
    const originRoute = origin + "/v1/runs/browser-fixture";
    const first = {
      id: "browser-fixture", title: "Controlled browser fixture", objective: "Review a controlled advisory result.",
      version: 1, mode: "verified", status: "running", phase: "review", artifacts: {}, events: [],
      irys: {status: "pending"}, sources: [], request: {max_calls: 12},
    };
    let cancellation = false;
    let resume = false;
    let recoveryAmended = false;
    let reviewed = false;
    let revised = false;
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await context.route(originRoute + "**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path.endsWith("/cancel")) {
        cancellation = true;
        first.status = "cancelled";
      } else if (path.endsWith("/resume")) {
        const amendment = route.request().postDataJSON();
        if (amendment.max_calls === 16 && amendment.extend_seconds === 45) {
          recoveryAmended = true;
          first.status = "awaiting_review";
          first.phase = "decision";
          const dispute = {
            candidate: "Fixture candidate", metric: "capacity", primary: [{source: "S1", locator: "L1", value: "100"}],
            reports: [{source: "S2", locator: "L1", value: "125"}], status: "scope_unresolved",
            reason: "Measurement conditions are unresolved.",
          };
          first.artifacts.verification = {measurement_disputes: [dispute]};
          first.decision = {
            recommendation: "Confirm the fixture decision.", verdict: "qualified", version: 1,
            unresolved_positions: [{seat: "seat-1", position: "Conditional choice pending verification."}],
          };
          first.irys.parent_reconciliation = {status: "reopened", reopened_decisions: 1};
        } else {
          resume = true;
          first.status = "partial";
        }
      } else if (path.endsWith("/review")) {
        const review = route.request().postDataJSON();
        reviewed = review.version === 1 && review.decision === "approve" && review.reason === "Accept controlled fixture";
        first.status = "completed";
        first.review = review;
      } else if (path.endsWith("/revise")) {
        const input = route.request().postDataJSON();
        revised = input.version === 1 && input.consent && input.additional_sources?.length === 1;
        await route.fulfill({status: 202, json: {...first, id: "browser-fixture-next", version: 2, parent_id: first.id}});
        return;
      } else if (path.endsWith("/browser-fixture-next")) {
        await route.fulfill({json: {...first, id: "browser-fixture-next", version: 2, parent_id: first.id}});
        return;
      }
      await route.fulfill({json: first});
    });
    await page.goto(origin + "/#/run/" + first.id + "/overview");
    await page.getByRole("button", {name: "Cancel run", exact: true}).click();
    await page.getByRole("button", {name: "Resume run", exact: true}).click();
    await page.getByText("Adjust recovery limits", {exact: true}).click();
    await page.getByLabel("Maximum total attempts", {exact: true}).fill("16");
    await page.getByLabel("Extra seconds", {exact: true}).fill("45");
    await page.getByRole("button", {name: "Resume with adjusted limits", exact: true}).click();
    await page.getByText("Awaiting human review", {exact: true}).first().waitFor();
    await page.getByRole("link", {name: "Evidence", exact: true}).click();
    await page.getByRole("heading", {name: "Measurement disputes", exact: true}).waitFor();
    await page.getByText("Measurement conditions are unresolved.", {exact: true}).waitFor();
    await page.getByText(/Parent board.*1 reopened decision/).waitFor();
    await page.getByRole("link", {name: "Decision", exact: true}).click();
    await page.getByRole("heading", {name: "Unresolved positions", exact: true}).waitFor();
    await page.getByText("Conditional choice pending verification.", {exact: true}).waitFor();
    await page.getByText("Confirm the fixture decision.", {exact: true}).waitFor();
    await page.getByLabel("Reason", {exact: true}).fill("Accept controlled fixture");
    await page.getByRole("button", {name: "Record review", exact: true}).click();
    await page.getByText("Accept controlled fixture", {exact: true}).waitFor();
    await page.getByText("Create a new version", {exact: true}).click();
    await page.getByLabel("Additional source text", {exact: true}).fill("New evidence for this version.");
    await page.getByLabel("I consent to remote inference for the revised dossier", {exact: true}).check();
    await page.getByRole("button", {name: "Start revised investigation", exact: true}).click();
    await page.getByRole("link", {name: "Previous version", exact: true}).waitFor();
    assert.deepEqual({cancellation, resume, recoveryAmended, reviewed, revised, errors},
      {cancellation: true, resume: true, recoveryAmended: true, reviewed: true, revised: true, errors: []});
    return ["cancel request", "resume request", "bounded recovery amendment", "measurement dispute and lineage reconciliation disclosures",
      "unresolved position separation", "version-bound approval", "consent-bound revision and prior-version link"];
  } finally {
    await context.close();
  }
}

async function main() {
  const browser = await chromium.launch({headless: true});
  try {
    const context = await browser.newContext({viewport: {width: 1440, height: 900}});
    const page = await context.newPage();
    const checks = [];
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    if (screenshots) await mkdir(screenshots, {recursive: true});

    async function screenshot(name) {
      if (screenshots) await page.screenshot({path: join(screenshots, name + ".png")});
    }

    async function ready(heading) {
      await page.getByRole("heading", {name: heading, exact: true}).first().waitFor();
    }

    await page.goto(baseUrl);
    await ready("Intelligence through disagreement");
    await screenshot("workspace-desktop");
    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({width, height: 840});
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        "Workspace overflows at " + width + "px");
    }
    const skip = page.getByRole("link", {name: "Skip to content"});
    await skip.focus();
    await page.keyboard.press("Enter");
    assert.equal(await page.evaluate(() => document.activeElement.id), "main");
    checks.push("workspace renders under deployed CSP", "desktop and mobile width checks", "keyboard skip link");

    await page.getByRole("link", {name: "Try the synthetic dossier"}).click();
    await ready("New investigation");
    const title = page.getByRole("textbox", {name: "Investigation title"});
    assert.match(await title.inputValue(), /procurement/i);
    assert.equal(await page.getByLabel("I consent to remote inference for this dossier").isChecked(), false);
    await screenshot("investigation-desktop");
    await page.getByRole("button", {name: "Start investigation"}).click();
    await page.getByRole("status").filter({hasText: "Confirm remote inference consent"}).waitFor();
    checks.push("synthetic dossier populates from real API", "explicit consent prevents model dispatch");

    await page.getByRole("button", {name: "Add source", exact: true}).click();
    const source = page.locator(".source-form").last();
    const untrusted = "<script>alert(1)</script>\nLocal fixture content";
    await source.locator('input[type="file"]').setInputFiles({
      name: "untrusted.md", mimeType: "text/markdown", buffer: Buffer.from(untrusted),
    });
    await source.getByRole("status").filter({hasText: "File loaded"}).waitFor();
    assert.equal(await source.getByRole("textbox", {name: "Source title"}).inputValue(), "untrusted");
    assert.equal(await source.getByRole("textbox", {name: "Source text"}).inputValue(), untrusted);
    await source.getByText("Preview source text", {exact: true}).click();
    await source.locator("pre").waitFor();
    assert.equal(await source.locator("pre").textContent(), untrusted);
    assert.equal(await source.locator("script").count(), 0);
    await source.getByRole("button", {name: "Remove source"}).click();
    checks.push("local text upload, safe preview and removal");

    if (process.env.DISSENTRA_BROWSER_CROSSREF === "1") {
      await page.getByText("Find publications with Crossref").click();
      await page.getByRole("searchbox", {name: "Bibliographic query"}).fill("H. T. Kung systolic architectures");
      await page.getByRole("button", {name: "Search Crossref", exact: true}).click();
      await page.getByRole("button", {name: "Add metadata", exact: true}).first().click({timeout: 18000});
      assert.equal(await page.locator(".source-form").last().locator("select").last().inputValue(), "metadata");
      checks.push("live Crossref search and attach metadata");
    }

    let state;
    if (runId) {
      const response = await context.request.get(baseUrl + "/v1/runs/" + encodeURIComponent(runId));
      assert.equal(response.status(), 200);
      state = await response.json();
      const detailLink = (tab) => page.getByRole("link", {name: tab, exact: true});
      const runPath = baseUrl + "/#/run/" + encodeURIComponent(runId);
      await page.goto(runPath + "/overview");
      await ready("Frozen brief");
      await ready("Activity");
      await ready("Model calls");
      assert.equal(await page.getByRole("list", {name: "Run checkpoints"}).count(), 1);
      checks.push("existing run checkpoint rail, event activity and model ledger");

      await detailLink("Council").click();
      await ready("Independent openings");
      await ready("Anonymous peer review");
      checks.push("council view from real stored artifacts");

      await detailLink("Evidence").click();
      await ready("Claim matrix");
      await ready("Sources and lineage");
      if (state.sources?.length) {
        const first = page.locator(".source-entry").first();
        await first.locator(":scope > summary").click();
        assert.equal(await first.evaluate((detail) => detail.open), true);
      }
      if (state.artifacts?.verification?.claims?.length) {
        await page.getByLabel("Filter claims").selectOption("contested");
        await page.getByLabel("Filter claims").selectOption("");
        checks.push("real verified claims filter");
      }
      if (state.artifacts?.verification?.measurement_disputes?.length) {
        await ready("Measurement disputes");
        await page.getByRole("heading", {name: "Measurement disputes", exact: true}).scrollIntoViewIfNeeded();
        await screenshot("measurement-disputes");
        checks.push("verified measurement dispute disclosure");
      }
      await page.evaluate(() => scrollTo(0, 0));
      await screenshot("evidence-desktop");
      checks.push("evidence desk and recorded source inspection");

      await detailLink("Decision").click();
      await ready("Decision dossier");
      if (state.decision?.rubric_mapping?.length) {
        await page.getByText("Assessment rubric", {exact: true}).click();
        await page.getByText("Novelty evidence", {exact: true}).waitFor();
        checks.push("proposal rubric and grounded basis");
      }
      if (state.decision?.selected_evidence?.length) {
        const reference = state.decision.selected_evidence[0];
        await detailLink("Source " + reference).first().click();
        const source = page.locator('[id="source-' + encodeURIComponent(reference) + '"]');
        await source.locator(":scope > summary").waitFor();
        assert(await source.evaluate((record) => record.open));
        await detailLink("Decision").click();
        await ready("Decision dossier");
        checks.push("decision evidence link opens its cited source");
      }
      const download = page.waitForEvent("download");
      await detailLink("JSON").click();
      const jsonFile = await download;
      assert.match(jsonFile.suggestedFilename(), /^dissentra-.*\.json$/);
      assert.equal(JSON.parse(await readFile(await jsonFile.path(), "utf8")).id, runId);
      for (const format of ["Markdown", "HTML"]) {
        const requested = page.waitForEvent("download");
        await detailLink(format).click();
        const artifact = await requested;
        assert.match(await readFile(await artifact.path(), "utf8"), /Dissentra|dossier|Audit record/i);
      }
      if (state.irys?.status === "synced") {
        const report = page.waitForEvent("download");
        await detailLink("Download Blackboard report").click();
        assert.match((await report).suggestedFilename(), /^dissentra-.*\.json$/);
        checks.push("Blackboard report download");
      }
      if (requireFullRun) {
        assert.equal(state.mode, "verified");
        assert.ok(state.artifacts?.verification?.claims?.length, "Expected at least one verified claim.");
        assert.ok(state.artifacts?.reviews?.length, "Expected peer review artifacts.");
        assert.ok(state.decision, "Expected a persisted decision.");
        assert.equal(state.irys?.status, "synced");
      }
      if (state.decision?.unresolved_positions?.length) {
        await ready("Unresolved positions");
        checks.push("unresolved council positions disclosed separately");
      }
      if (state.irys?.parent_reconciliation) {
        await page.getByText(/Parent board.*reopened/).waitFor();
        checks.push("parent reconciliation and reopened decision count");
      }
      await page.evaluate(() => scrollTo(0, 0));
      await screenshot("decision-desktop");
      checks.push("decision dossier and real JSON, Markdown and HTML export");

      await page.reload();
      await ready("Decision dossier");
      assert.match(page.url(), new RegExp(encodeURIComponent(runId)));
      checks.push("browser reopen preserves run and selected view");
    }

    await page.getByRole("link", {name: "Connections", exact: true}).click();
    await ready("Connections");
    await page.getByText("bb_packet", {exact: true}).first().waitFor();
    await page.getByRole("link", {name: "Evaluation", exact: true}).click();
    await ready("Benchmark results");
    const benchmark = await (await context.request.get(baseUrl + "/v1/evaluation")).json();
    if (benchmark.results?.length) {
      const table = page.getByRole("table");
      await table.waitFor();
      assert.equal(await table.locator("tbody tr").count(), benchmark.results.length);
      checks.push("comparison table displays all recorded benchmark strategies");
    }
    checks.push("live MCP tool discovery and evaluation screen");

    await page.setViewportSize({width: 390, height: 844});
    await page.getByRole("button", {name: "Menu", exact: true}).click();
    await page.getByRole("link", {name: "Investigations", exact: true}).click();
    await ready("Intelligence through disagreement");
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await screenshot("workspace-mobile");
    if (runId) {
      await page.goto(baseUrl + "/#/run/" + encodeURIComponent(runId) + "/evidence");
      await ready("Claim matrix");
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await screenshot("evidence-mobile");
    }
    checks.push("mobile menu and investigation reload", "zero browser page errors");
    assert.deepEqual(errors, []);
    const fixtureChecks = process.env.DISSENTRA_BROWSER_FIXTURE_ACTIONS === "1" ? await fixtureActions(browser) : [];
    console.log(JSON.stringify({
      status: "passed", kind: "live-api-browser", base_url: baseUrl, run_id: runId,
      run_status: state?.status, run_mode: state?.mode, run_phase: state?.phase,
      irys_status: state?.irys?.status, checks, fixture_action_checks: fixtureChecks, screenshots,
    }, null, 2));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

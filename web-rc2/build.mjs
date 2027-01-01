/**
 * Build ModelVerse 1.0 RC2 React Showcase using native esbuild (ARM64 Smart-App-Control friendly).
 * Outputs:
 *   - docs/index.html + docs/assets/* (GitHub Pages with .nojekyll, modular)
 *   - submission/replay/index.html (self-contained single-file JS/CSS + relative ./media/* for file:// offline)
 */
import * as esbuild from "esbuild";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const WEB_ROOT = path.resolve(import.meta.dirname);
const REPO_ROOT = path.resolve(WEB_ROOT, "..");
const DOCS_DIR = path.join(REPO_ROOT, "docs");
const OFFLINE_DIR = path.join(REPO_ROOT, "submission", "replay");
const MEDIA_SRC = path.join(WEB_ROOT, "public", "media");
const MARK_SVG = path.join(WEB_ROOT, "public", "mark.svg");

fs.mkdirSync(path.join(DOCS_DIR, "assets"), { recursive: true });
fs.mkdirSync(OFFLINE_DIR, { recursive: true });

const common = {
  entryPoints: [path.join(WEB_ROOT, "src", "main.tsx")],
  bundle: true,
  minify: true,
  sourcemap: false,
  target: ["es2022"],
  jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
  loader: {
    ".woff2": "file",
    ".woff": "file",
    ".svg": "dataurl",
  },
};

// 1. Modular bundle for GitHub Pages (docs/)
const outDir = path.join(DOCS_DIR, "assets");
for (const f of fs.readdirSync(outDir)) {
  fs.rmSync(path.join(outDir, f), { recursive: true, force: true });
}
await esbuild.build({
  ...common,
  format: "iife",
  outfile: path.join(outDir, "app.js"),
  assetNames: "font-[name]-[hash]",
  publicPath: "./",
});

// 2. Single-file inline bundle for submission/replay/index.html (works cleanly over file:// offline!)
const mem = await esbuild.build({
  ...common,
  format: "iife",
  write: false,
  outdir: path.join(OFFLINE_DIR, "_mem"),
  loader: { ".woff2": "dataurl", ".woff": "dataurl", ".svg": "dataurl" },
});
const inlineJs = mem.outputFiles.find((f) => f.path.endsWith(".js"))?.text ?? "";
const inlineCss = mem.outputFiles.find((f) => f.path.endsWith(".css"))?.text ?? "";

const jsBuf = fs.readFileSync(path.join(outDir, "app.js"));
const cssBuf = fs.readFileSync(path.join(outDir, "app.css"));
const jsGzip = zlib.gzipSync(jsBuf).length;
const cssGzip = zlib.gzipSync(cssBuf).length;

const markData = fs.readFileSync(MARK_SVG);
fs.writeFileSync(path.join(DOCS_DIR, "mark.svg"), markData);
fs.writeFileSync(path.join(DOCS_DIR, ".nojekyll"), "");

const pagesHtml = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#E2E2E2">
<meta name="description" content="ModelVerse transforms independent AI perspectives and evidence into accountable decisions you can inspect, challenge, and reopen.">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self' data:; img-src 'self' data:; media-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; connect-src 'none'">
<title>ModelVerse — Think Together</title>
<link rel="icon" type="image/svg+xml" href="./mark.svg">
<link rel="stylesheet" href="./assets/app.css">
</head>
<body>
<div id="root"></div>
<noscript>ModelVerse recorded replay requires JavaScript enabled to interactively filter claims and play animations.</noscript>
<script src="./assets/app.js"></script>
</body>
</html>
`;

const safeInlineJs = inlineJs.replace(/<\/script/gi, "<\\/script");
const offlineHtml = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#E2E2E2">
<meta name="description" content="ModelVerse recorded read-only investigation — offline edition.">
<title>ModelVerse — Think Together (Offline Replay)</title>
<style>${inlineCss}</style>
</head>
<body>
<div id="root"></div>
<noscript>ModelVerse recorded replay requires JavaScript enabled.</noscript>
<script>${safeInlineJs}</script>
</body>
</html>
`;

fs.writeFileSync(path.join(DOCS_DIR, "index.html"), pagesHtml, "utf8");
fs.writeFileSync(path.join(OFFLINE_DIR, "index.html"), offlineHtml, "utf8");

// Sync rendered media into both docs/media and submission/replay/media if present
if (fs.existsSync(MEDIA_SRC)) {
  for (const destRoot of [DOCS_DIR, OFFLINE_DIR]) {
    const dest = path.join(destRoot, "media");
    fs.mkdirSync(dest, { recursive: true });
    for (const file of fs.readdirSync(MEDIA_SRC)) {
      fs.copyFileSync(path.join(MEDIA_SRC, file), path.join(dest, file));
    }
  }
}

console.log(
  JSON.stringify(
    {
      docsJsBytes: jsBuf.length,
      docsJsGzip: jsGzip,
      docsCssBytes: cssBuf.length,
      docsCssGzip: cssGzip,
      jsBudgetOk: jsGzip <= 204800,
    },
    null,
    2
  )
);

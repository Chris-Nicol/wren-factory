#!/usr/bin/env node
// Reads a signed-off mock file and photographs it beside the built app.
//
//   node kit/mock-shoot.cjs extract <mock.html> <fixture.json>
//     Writes the mock's sample data to fixture.json and prints the route.
//   node kit/mock-shoot.cjs shoot <mock.html> <base-url> <out-dir>
//     For each artboard, writes out-dir/mock-<name>.png and
//     out-dir/build-<name>.png at the artboard's width, and out-dir/artboards.json.
//
// The mock file (docs/specs/{issue}-{slug}.mock.html) holds:
//   <script type="application/json" id="wren-mock">{"route": "/week", "fixture": {...}}</script>
//   one element per proposed artboard: <section data-artboard="desktop" data-width="1280">
//   An artboard may set data-route to open a different route.
//
// Needs playwright (require-able) with chromium installed.
'use strict';
const fs = require('fs');
const path = require('path');

function readMock(file) {
  const html = fs.readFileSync(file, 'utf8');
  const m = html.match(/<script[^>]*id=["']wren-mock["'][^>]*>([\s\S]*?)<\/script>/i);
  if (!m) throw new Error(`${file} has no <script id="wren-mock"> block`);
  const data = JSON.parse(m[1]);
  if (!data.route || typeof data.route !== 'string' || !data.route.startsWith('/')) {
    throw new Error(`${file}: wren-mock needs a "route" starting with /`);
  }
  if (!data.fixture || typeof data.fixture !== 'object') {
    throw new Error(`${file}: wren-mock needs a "fixture" object`);
  }
  return data;
}

async function shoot(mockFile, baseUrl, outDir) {
  const { chromium } = require('playwright');
  const mock = readMock(mockFile);
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  try {
    const mockPage = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 });
    await mockPage.goto('file://' + path.resolve(mockFile), { waitUntil: 'load' });
    await mockPage.evaluate(() => document.fonts.ready);
    const boards = await mockPage.$$eval('[data-artboard]', (els) =>
      els.map((el) => ({
        name: el.getAttribute('data-artboard'),
        width: Number(el.getAttribute('data-width')) || 0,
        route: el.getAttribute('data-route') || '',
      })));
    if (boards.length === 0) throw new Error(`${mockFile} has no [data-artboard] elements`);
    const results = [];
    for (const board of boards) {
      if (!/^[a-z0-9-]+$/.test(board.name || '')) throw new Error(`artboard name "${board.name}" must be lowercase letters, digits and dashes`);
      if (!board.width) throw new Error(`artboard ${board.name} needs data-width`);
      const route = board.route || mock.route;
      await mockPage.setViewportSize({ width: Math.max(1600, board.width + 100), height: 1000 });
      const el = await mockPage.$(`[data-artboard="${board.name}"]`);
      const mockPng = path.join(outDir, `mock-${board.name}.png`);
      await el.screenshot({ path: mockPng });

      const page = await browser.newPage({ viewport: { width: board.width, height: 900 }, deviceScaleFactor: 1 });
      await page.goto(new URL(route, baseUrl).toString(), { waitUntil: 'networkidle' });
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(500);
      const buildPng = path.join(outDir, `build-${board.name}.png`);
      await page.screenshot({ path: buildPng, fullPage: true });
      await page.close();
      results.push({ name: board.name, width: board.width, route, mock: path.basename(mockPng), build: path.basename(buildPng) });
    }
    fs.writeFileSync(path.join(outDir, 'artboards.json'), JSON.stringify(results, null, 2) + '\n');
    for (const r of results) console.log(`${r.name} (${r.width}px, ${r.route}): ${r.mock} vs ${r.build}`);
  } finally {
    await browser.close();
  }
}

async function main() {
  const [cmd, ...args] = process.argv.slice(2);
  if (cmd === 'extract' && args.length === 2) {
    const mock = readMock(args[0]);
    fs.writeFileSync(args[1], JSON.stringify(mock.fixture, null, 2) + '\n');
    console.log(mock.route);
  } else if (cmd === 'shoot' && args.length === 3) {
    await shoot(args[0], args[1], args[2]);
  } else {
    console.error('usage: mock-shoot.cjs extract <mock.html> <fixture.json> | shoot <mock.html> <base-url> <out-dir>');
    process.exit(2);
  }
}

main().catch((err) => { console.error(err.message || err); process.exit(1); });

#!/usr/bin/env node
// Runs one pre-ask review scenario against the app the reviewer is serving:
// signs the browser in with a pretend Supabase session, answers every backend
// call from the scenario's stubs, follows its steps, takes its screenshots and
// records every request the app sent.
//
//   node kit/review-shoot.cjs <scenario.json> [out-dir]
//
// Environment: URL (the served app, default http://localhost:4173) and STUB
// (the address the app was built with for Supabase, or for its own API and
// sign-in service, default http://127.0.0.1:54321). A call to the app's own
// address is answered too when a stub matches it, such as /api/plan.
// Writes out-dir (default .wren-review/shots): <name>.png and <name>-<shot>.png,
// and <name>.json with the requests, unstubbed calls, blocked calls and errors.
// Exits 3 when the app made a call to STUB that no stub answered: that scenario
// proves nothing until it is stubbed. Exits 1 when a step fails.
//
// A scenario:
//   {
//     "name": "sweep-desktop",            lowercase letters, digits and dashes
//     "route": "/sweep/2026-12-21",
//     "width": 1280, "height": 900,        default 1280 x 900
//     "now": "2026-12-21T18:00:00Z",       optional: freezes the page's clock
//     "user": { "email": "..." },          optional: merged into the pretend user
//     "stubs": [
//       { "method": "GET", "path": "/rest/v1/evening_sweeps", "query": "date=eq.2026-12-21",
//         "status": 200, "body": [ ... ], "headers": { ... } },
//       { "method": "POST", "path": "/rest/v1/inbox_items", "status": 201, "echo": true },
//       { "method": "POST", "path": "/functions/v1/*", "body": { "ok": true } }
//     ],
//     "steps": [
//       { "shot": "loaded" },
//       { "click": "role=button[name='To inbox']" },
//       { "fill": ["role=textbox[name='Note']", "Done for today"] },
//       { "press": ["role=textbox[name='Note']", "Enter"] },
//       { "waitFor": "text=Saved" }, { "wait": 500 }, { "goto": "/today" }
//     ]
//   }
// A stub's path matches the request's path exactly, or as a prefix when it
// ends in "*". Its method defaults to GET ("ANY" matches all); its query, when
// given, must appear in the request's query string. The first match answers.
// "times": 1 makes a stub answer only its first call, so a later one can differ
// (signed out, then signed in). "{{token}}" anywhere in a body becomes the
// pretend user's sign-in token, for an app that isn't on Supabase:
//   { "path": "/auth/token", "body": { "token": "{{token}}" } }
// Without a stub, /auth/v1/user and /auth/v1/token answer for the pretend user.
// A screen often makes calls the criterion doesn't care about: a last stub such
// as { "method": "ANY", "path": "/rest/v1/*", "body": [] } answers them empty.
//
// Needs playwright (require-able) with chromium installed.
'use strict';
const fs = require('fs');
const path = require('path');

const APP = process.env.URL || 'http://localhost:4173';
const STUB = (process.env.STUB || 'http://127.0.0.1:54321').replace(/\/$/, '');
const ASSET_TYPES = new Set(['font', 'stylesheet', 'image']);

function b64url(obj) {
  return Buffer.from(JSON.stringify(obj)).toString('base64').replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
}

function pretendSession(extra) {
  const now = Math.floor(Date.now() / 1000);
  const user = Object.assign({
    id: '00000000-0000-4000-8000-000000000001',
    aud: 'authenticated',
    role: 'authenticated',
    email: 'director@example.com',
    app_metadata: { provider: 'google', providers: ['google'] },
    user_metadata: {},
    created_at: '2026-01-01T00:00:00Z',
  }, extra || {});
  const exp = now + 24 * 3600;
  const token = [b64url({ alg: 'HS256', typ: 'JWT' }),
    b64url({ sub: user.id, email: user.email, role: 'authenticated', aud: 'authenticated', iat: now, exp }),
    'wren-stub'].join('.');
  return { access_token: token, token_type: 'bearer', expires_in: 24 * 3600, expires_at: exp, refresh_token: 'wren-stub', user };
}

function readScenario(file) {
  const s = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!/^[a-z0-9-]+$/.test(s.name || '')) throw new Error(`${file}: "name" must be lowercase letters, digits and dashes`);
  if (typeof s.route !== 'string' || !s.route.startsWith('/')) throw new Error(`${file}: "route" must start with /`);
  s.stubs = s.stubs || [];
  s.steps = s.steps || [];
  if (!Array.isArray(s.stubs) || !Array.isArray(s.steps)) throw new Error(`${file}: "stubs" and "steps" must be lists`);
  return s;
}

function findStub(stubs, method, url, used) {
  return stubs.find((st) => {
    const m = (st.method || 'GET').toUpperCase();
    if (m !== 'ANY' && m !== method) return false;
    const p = st.path || '';
    const pathOk = p.endsWith('*') ? url.pathname.startsWith(p.slice(0, -1)) : url.pathname === p;
    if (!pathOk) return false;
    if (st.times !== undefined && (used.get(st) || 0) >= st.times) return false;
    return !st.query || decodeURIComponent(url.search).includes(st.query);
  });
}

// Lets the page read the answer, cookies included: a browser refuses "*" on a
// call made with credentials, so the reply names the page and what it asked for.
function cors(req) {
  const h = req.headers();
  const out = { 'access-control-allow-origin': h.origin || '*', vary: 'origin' };
  if (h.origin) out['access-control-allow-credentials'] = 'true';
  if (req.method() === 'OPTIONS') {
    out['access-control-allow-headers'] = h['access-control-request-headers'] || '*';
    out['access-control-allow-methods'] = h['access-control-request-method'] || '*';
  }
  return out;
}

function parseBody(req) {
  const raw = req.postData();
  if (raw == null) return null;
  try { return JSON.parse(raw); } catch { return raw; }
}

async function run(file, outDir) {
  const { chromium } = require('playwright');
  const s = readScenario(file);
  fs.mkdirSync(outDir, { recursive: true });
  const session = pretendSession(s.user);
  const used = new Map();
  const storageKey = `sb-${new URL(STUB).hostname.split('.')[0]}-auth-token`;
  const result = { name: s.name, route: s.route, width: s.width || 1280, shots: [], requests: [], unstubbed: [], blocked: [], errors: [] };
  const appOrigin = new URL(APP).origin;

  const browser = await chromium.launch();
  let failed = null;
  try {
    const context = await browser.newContext({ viewport: { width: s.width || 1280, height: s.height || 900 }, deviceScaleFactor: 1 });
    await context.addInitScript(([key, value]) => {
      try { window.localStorage.setItem(key, value); } catch { /* storage off */ }
    }, [storageKey, JSON.stringify(session)]);
    await context.route('**/*', async (route) => {
      const req = route.request();
      const url = new URL(req.url());
      const own = url.origin === appOrigin;
      const stub = req.method() === 'OPTIONS' ? undefined : findStub(s.stubs, req.method(), url, used);
      // A page load is always the app's own, whatever a stub's path says.
      if (own && (!stub || req.isNavigationRequest())) return route.continue();
      if (own || req.url().startsWith(STUB)) {
        const entry = { method: req.method(), path: url.pathname, query: decodeURIComponent(url.search), body: parseBody(req) };
        result.requests.push(entry);
        if (req.method() === 'OPTIONS') {
          entry.status = 204; entry.stubbed = true;
          return route.fulfill({ status: 204, headers: cors(req) });
        }
        let status; let body;
        if (stub) {
          used.set(stub, (used.get(stub) || 0) + 1);
          status = stub.status || 200;
          body = stub.echo ? (Array.isArray(entry.body) ? entry.body : [entry.body]) : (stub.body === undefined ? null : stub.body);
          entry.stubbed = true;
        } else if (url.pathname === '/auth/v1/user') {
          status = 200; body = session.user; entry.stubbed = true;
        } else if (url.pathname === '/auth/v1/token') {
          status = 200; body = session; entry.stubbed = true;
        } else if (url.pathname === '/auth/v1/logout') {
          status = 204; body = null; entry.stubbed = true;
        } else {
          status = 501; body = { message: 'No stub for this call (wren review)' }; entry.stubbed = false;
          result.unstubbed.push(`${req.method()} ${url.pathname}${entry.query}`);
        }
        entry.status = status;
        const headers = Object.assign({ 'content-type': 'application/json' }, cors(req), (stub && stub.headers) || {});
        return route.fulfill({ status, headers, body: body === null || status === 204 ? '' : JSON.stringify(body).replaceAll('{{token}}', session.access_token) });
      }
      // Anything else leaves the machine only to fetch fonts, styles and images.
      if (req.method() === 'GET' && ASSET_TYPES.has(req.resourceType())) return route.continue();
      result.blocked.push(`${req.method()} ${url.origin}${url.pathname}`);
      return route.abort('blockedbyclient');
    });

    const page = await context.newPage();
    page.on('pageerror', (e) => result.errors.push(`pageerror: ${e.message}`));
    page.on('console', (m) => { if (m.type() === 'error') result.errors.push(`console: ${m.text()}`); });
    if (s.now) await page.clock.setFixedTime(new Date(s.now));

    const settle = async () => {
      await page.waitForLoadState('networkidle').catch(() => {});
      await page.evaluate(() => document.fonts.ready).catch(() => {});
      await page.waitForTimeout(300);
    };
    const shoot = async (label) => {
      const file = `${s.name}${label ? '-' + label : ''}.png`;
      await page.screenshot({ path: path.join(outDir, file), fullPage: true });
      result.shots.push(file);
    };

    await page.goto(new URL(s.route, APP).toString(), { waitUntil: 'load' });
    await settle();
    if (!s.steps.some((st) => st.shot)) await shoot('');
    for (const [i, st] of s.steps.entries()) {
      try {
        if (st.shot) {
          if (!/^[a-z0-9-]+$/.test(st.shot)) throw new Error('shot names are lowercase letters, digits and dashes');
          await shoot(st.shot);
        } else if (st.click) { await page.locator(st.click).first().click({ timeout: 10000 }); await settle(); }
        else if (st.fill) { await page.locator(st.fill[0]).first().fill(String(st.fill[1]), { timeout: 10000 }); }
        else if (st.press) { await page.locator(st.press[0]).first().press(st.press[1], { timeout: 10000 }); await settle(); }
        else if (st.waitFor) { await page.locator(st.waitFor).first().waitFor({ timeout: 10000 }); }
        else if (st.wait) { await page.waitForTimeout(Math.min(Number(st.wait) || 0, 10000)); }
        else if (st.goto) { await page.goto(new URL(st.goto, APP).toString(), { waitUntil: 'load' }); await settle(); }
        else throw new Error(`unknown step ${JSON.stringify(st)}`);
      } catch (err) {
        failed = `step ${i + 1} ${JSON.stringify(st)}: ${err.message.split('\n')[0]}`;
        await shoot(`failed-step-${i + 1}`).catch(() => {});
        break;
      }
    }
  } finally {
    await browser.close();
  }
  if (failed) result.failed = failed;
  fs.writeFileSync(path.join(outDir, `${s.name}.json`), JSON.stringify(result, null, 2) + '\n');
  console.log(`${s.name}: ${result.shots.length} shots, ${result.requests.length} backend calls, ${result.unstubbed.length} unstubbed, ${result.errors.length} errors`);
  for (const u of result.unstubbed) console.log(`  unstubbed: ${u}`);
  if (failed) { console.log(`  failed: ${failed}`); return 1; }
  return result.unstubbed.length ? 3 : 0;
}

const [file, out] = process.argv.slice(2);
if (!file) {
  console.error('usage: review-shoot.cjs <scenario.json> [out-dir]');
  process.exit(2);
}
run(file, out || '.wren-review/shots').then((code) => process.exit(code), (err) => {
  console.error(err.message || err);
  process.exit(1);
});

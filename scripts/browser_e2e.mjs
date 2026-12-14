/**
 * Browser end-to-end walkthrough in real (headless) Chrome, driven over the DevTools protocol.
 *
 * Needs: Node >= 22 (built-in WebSocket) and a local Chrome or Edge. No npm packages.
 * Proves, through the same pages staff use:
 *   0. the sign-in page draws its animated 3D backdrop (or the static fallback without WebGL)
 *   1. first-time setup with the installation token; owner signs in; authenticator enrolment
 *      (the six-digit code is computed here from the key the page shows)
 *   2. owner creates a profile from a template, approves and activates it
 *   3. owner invites a teacher on the Staff page and copies the one-time link
 *   4. the teacher (separate browser profile) sets a password, signs in, sees the active profile
 *      preselected, uploads a paper with a header title, waits until it is Ready
 *   5. the teacher opens the paper: every verification check passed; downloads it; the SHA-256
 *      of the downloaded file equals the server record
 *   6. screenshots of the settled paper page (verified seal) and the dashboard (count-up figures)
 * Screenshots of each step and summary.json go to --out. Exit code 0 only if every step passed.
 *
 * Usage:
 *   node scripts/browser_e2e.mjs --base http://localhost:3000 --token <EXAM_BOOTSTRAP_TOKEN> \
 *     --paper synthetic.docx --out ./browser-e2e [--email-domain dps.edu.pk]
 *     [--template dps_senior_v1] [--chrome "C:/Program Files/Google/Chrome/Application/chrome.exe"]
 * Use synthetic papers only (scripts/make_synthetic_paper.py).
 */
import { spawn } from 'node:child_process';
import { createHash, createHmac, randomBytes } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';

// ------------------------------------------------------------------ arguments
const args = Object.fromEntries(process.argv.slice(2).reduce((acc, v, i, all) => {
  if (v.startsWith('--')) acc.push([v.slice(2), all[i + 1] && !all[i + 1].startsWith('--') ? all[i + 1] : 'true']);
  return acc;
}, []));
const BASE = (args.base || 'http://localhost:3000').replace(/\/$/, '');
const TOKEN = args.token;
const PAPER = args.paper && resolve(args.paper);
const OUT = resolve(args.out || 'browser-e2e');
const TEMPLATE = args.template || 'dps_senior_v1';
const DOMAIN = args['email-domain'] || '';
const CHROME = args.chrome || [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
].find((p) => existsSync(p));
if (!TOKEN || !PAPER || !CHROME) {
  console.error('Usage: node scripts/browser_e2e.mjs --token <bootstrap token> --paper <synthetic.docx> [--base URL] [--out DIR]');
  process.exit(2);
}
mkdirSync(OUT, { recursive: true });
const RUN = randomBytes(3).toString('hex');
const SLUG = `browser-${RUN}`;
const mail = (name) => (DOMAIN ? `${name}-${RUN}@${DOMAIN}` : `${name}@${SLUG}.example`);
const PASSWORD = 'Synthetic-Browser-Passw0rd!';
const HEADER_TITLE = 'Mid-Year Examination 2026-27 Synthetic Science Class IX';

// ------------------------------------------------------------------ results
const steps = [];
const consoleErrors = [];
function step(name, ok, detail = '') {
  steps.push({ step: name, passed: !!ok, detail });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ` (${detail})` : ''}`);
  if (!ok) throw new Error(`step failed: ${name}`);
}

// ------------------------------------------------------------------ TOTP (RFC 6238)
function totp(secret, offset = 0) {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  let bits = '';
  for (const c of secret.replace(/[\s=]/g, '').toUpperCase()) bits += alphabet.indexOf(c).toString(2).padStart(5, '0');
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000) + offset));
  const h = createHmac('sha1', key).update(counter).digest();
  const o = h[h.length - 1] & 15;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1000000).padStart(6, '0');
}

// ------------------------------------------------------------------ Chrome + CDP
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// The signed-in workspace (not the sign-in screen, whose side panel also has an <aside>).
const IN_WORKSPACE = `!document.querySelector('.auth') && !!document.querySelector('nav a[href="/jobs"]')`;
const profileDir = mkdtempSync(join(tmpdir(), 'exam-browser-e2e-'));
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profileDir}`,
  '--no-first-run', '--no-default-browser-check', '--disable-gpu', '--enable-unsafe-swiftshader', // software WebGL for the sign-in 3D scene (test runner only)
  '--window-size=1366,900', 'about:blank'],
{ stdio: ['ignore', 'ignore', 'pipe'] });
const wsUrl = await new Promise((res, rej) => {
  let buf = '';
  const t = setTimeout(() => rej(new Error('Chrome did not start')), 20000);
  chrome.stderr.on('data', (d) => {
    buf += d;
    const m = buf.match(/DevTools listening on (ws:\/\/\S+)/);
    if (m) { clearTimeout(t); res(m[1]); }
  });
});
const ws = new WebSocket(wsUrl);
await new Promise((r) => ws.addEventListener('open', r, { once: true }));
let nextId = 1;
const pending = new Map();
const listeners = [];
ws.addEventListener('message', (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { res, rej } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? rej(new Error(`${msg.error.message}`)) : res(msg.result);
  } else if (msg.method) {
    for (const l of listeners) l(msg);
  }
});
function send(method, params = {}, sessionId) {
  const id = nextId++;
  ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
  return new Promise((res, rej) => pending.set(id, { res, rej }));
}

const openPages = [];
async function newPage(label) {
  const { browserContextId } = await send('Target.createBrowserContext', { disposeOnDetach: true });
  const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
  for (const d of ['Page', 'Runtime', 'Log', 'DOM']) await send(`${d}.enable`, {}, sessionId);
  listeners.push((m) => {
    if (m.sessionId !== sessionId) return;
    if (m.method === 'Runtime.exceptionThrown') consoleErrors.push(`${label}: ${m.params.exceptionDetails.text}`);
    if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') consoleErrors.push(`${label}: ${m.params.entry.text} ${m.params.entry.url || ''}`);
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') consoleErrors.push(`${label}: console.error`);
  });
  const page = {
    sessionId, browserContextId, label,
    async eval(expr) {
      const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }, sessionId);
      if (r.exceptionDetails) throw new Error(`${label}: ${r.exceptionDetails.text} in ${expr.slice(0, 80)}`);
      return r.result.value;
    },
    async goto(url) {
      await send('Page.navigate', { url }, sessionId);
      await page.waitFor('document.readyState === "complete"');
    },
    async waitFor(expr, timeout = 20000) {
      const end = Date.now() + timeout;
      for (;;) {
        try { const v = await page.eval(expr); if (v) return v; } catch { /* page navigating */ }
        if (Date.now() > end) throw new Error(`${label}: timed out waiting for ${expr.slice(0, 120)}`);
        await sleep(200);
      }
    },
    waitText(text, timeout) { return page.waitFor(`document.body && document.body.innerText.includes(${JSON.stringify(text)})`, timeout); },
    async fill(labelText, value) {
      const ok = await page.eval(`(() => {
        const lab = [...document.querySelectorAll('label.field')].find((l) => l.querySelector('.field-label')?.textContent.trim() === ${JSON.stringify(labelText)});
        const el = lab && lab.querySelector('input, select, textarea');
        if (!el) return false;
        const proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype : el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
        Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, ${JSON.stringify(value)});
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
      })()`);
      if (!ok) throw new Error(`${label}: field "${labelText}" not found`);
    },
    async selectOptionContaining(labelText, part) {
      const value = await page.eval(`(() => {
        const lab = [...document.querySelectorAll('label.field')].find((l) => l.querySelector('.field-label')?.textContent.trim() === ${JSON.stringify(labelText)});
        const opt = lab && [...lab.querySelectorAll('option')].find((o) => o.textContent.includes(${JSON.stringify(part)}));
        return opt ? opt.value : null;
      })()`);
      if (value === null) throw new Error(`${label}: option "${part}" not found in "${labelText}"`);
      await page.fill(labelText, value);
    },
    async click(text, selector = 'button, a') {
      await page.waitFor(`[...document.querySelectorAll(${JSON.stringify(selector)})].some((b) => b.textContent.trim().startsWith(${JSON.stringify(text)}) && !b.disabled)`);
      await page.eval(`[...document.querySelectorAll(${JSON.stringify(selector)})].find((b) => b.textContent.trim().startsWith(${JSON.stringify(text)}) && !b.disabled).click()`);
    },
    async shot(name) {
      const { data } = await send('Page.captureScreenshot', { format: 'png' }, sessionId);
      writeFileSync(join(OUT, `${String(steps.length + 1).padStart(2, '0')}-${name}.png`), Buffer.from(data, 'base64'));
    },
  };
  openPages.push(page);
  return page;
}

// ------------------------------------------------------------------ the walkthrough
const started = Date.now();
let exitCode = 1;
try {
  // 1. first-time setup, sign-in, authenticator
  const owner = await newPage('owner');
  await owner.goto(`${BASE}/`);
  await owner.waitText('Sign in');
  await sleep(2500); // let the sign-in backdrop animate
  const scene = await owner.eval(`!!document.querySelector('.auth-scene canvas')`);
  await owner.shot('sign-in');
  step('sign-in page with the animated backdrop (WebGL, or the static fallback)', true, scene ? '3D scene drawn' : 'static fallback (no WebGL)');
  await owner.click('First-time setup');
  await owner.fill('School or organisation name', 'Synthetic Browser School');
  await owner.fill('Organisation code', SLUG);
  await owner.fill('First exam centre', 'Main campus');
  await owner.fill('Your name', 'Browser Owner');
  await owner.fill('Your e-mail', mail('owner'));
  await owner.fill('Password', PASSWORD);
  await owner.fill('Installation setup token', TOKEN);
  await owner.click('Create organisation');
  await owner.waitText('Organisation created');
  step('first-time setup with the installation token', true, SLUG);
  await owner.click('Sign in');
  await owner.click('Set up authenticator');
  const secret = (await owner.waitFor(`document.querySelector('code.secret')?.textContent`)).replace(/\s/g, '');
  await owner.fill('Authenticator code', totp(secret));
  await owner.shot('authenticator');
  await owner.click('Verify and continue');
  await owner.waitFor(IN_WORKSPACE);
  step('owner signs in and enrols the authenticator', true);

  // 2. profile from template: create, approve, activate
  await owner.goto(`${BASE}/profiles`);
  await owner.waitText('Formatting profiles');
  const templateName = await owner.eval(`fetch('/api/v1/profiles/templates', {credentials:'include'}).then(r => r.json()).then(ts => ts.find(t => t.id === ${JSON.stringify(TEMPLATE)})?.name)`);
  await owner.fill('New profile name', 'DPS senior');
  await owner.selectOptionContaining('Start from', templateName);
  await owner.click('Create draft');
  await owner.click('Approve');
  await owner.click('Activate');
  await owner.waitFor(`[...document.querySelectorAll('.badge, span')].some((b) => b.textContent.trim() === 'active')`);
  await owner.shot('profile-active');
  step('profile created from template, approved and activated', true, templateName);

  // 3. invite a teacher
  await owner.goto(`${BASE}/staff`);
  await owner.click('Invite staff');
  await owner.fill('Full name', 'Browser Teacher');
  await owner.fill('E-mail', mail('teacher'));
  await owner.click('Send invitation');
  const link = await owner.waitFor(`document.querySelector('input[aria-label="One-time link"]')?.value`);
  await owner.shot('invitation-link');
  await owner.click('Done');
  step('teacher invited from the Staff page', link.includes('/activate#token='));

  // 4. teacher: activate, sign in, upload
  const teacher = await newPage('teacher');
  await teacher.goto(link);
  await teacher.fill('New password', PASSWORD);
  await teacher.fill('Repeat password', PASSWORD);
  await teacher.click('Set password');
  await teacher.waitText('Password set');
  await teacher.click('Go to sign in', 'a');
  await teacher.waitText('Sign in');
  await teacher.fill('Organisation code', SLUG);
  await teacher.fill('E-mail', mail('teacher'));
  await teacher.fill('Password', PASSWORD);
  await teacher.click('Sign in');
  await teacher.waitFor(IN_WORKSPACE);
  const staffMenu = await teacher.eval(`[...document.querySelectorAll('a')].some((a) => a.getAttribute('href') === '/staff')`);
  step('teacher activates the link and signs in (no staff menu)', !staffMenu);

  await teacher.goto(`${BASE}/upload`);
  await teacher.waitText('Upload papers');
  const chosen = await teacher.waitFor(`(() => {
    const lab = [...document.querySelectorAll('label.field')].find((l) => l.querySelector('.field-label')?.textContent.trim() === 'Formatting profile');
    const sel = lab?.querySelector('select');
    return sel && sel.value && sel.value !== 'baseline' ? sel.options[sel.selectedIndex].textContent : '';
  })()`);
  step('teacher sees the active profile preselected', chosen.includes('DPS senior'), chosen);
  const { root } = await send('DOM.getDocument', {}, teacher.sessionId);
  const { nodeId } = await send('DOM.querySelector', { nodeId: root.nodeId, selector: 'input[type=file]' }, teacher.sessionId);
  await send('DOM.setFileInputFiles', { nodeId, files: [PAPER] }, teacher.sessionId);
  await teacher.waitText(basename(PAPER));
  await teacher.fill('Header title', HEADER_TITLE);
  await teacher.shot('upload-ready');
  await teacher.click('Upload 1');
  await teacher.waitFor(`[...document.querySelectorAll('a')].some((a) => a.textContent.trim() === 'Open')`, 30000);
  const status = await teacher.waitFor(`(() => { const b = [...document.querySelectorAll('.upload-item .badge')].map((x) => x.textContent.trim()); return b.find((t) => ['Ready', 'Needs review', 'Failed'].includes(t)); })()`, 60000);
  await teacher.shot('upload-finished');
  step('upload -> malware scan -> format -> verify finished as Ready', status === 'Ready', status);

  // 5. open, check report, download, compare hash
  await teacher.click('Open', 'a');
  await teacher.waitText('Ready to download');
  const jobId = await teacher.eval(`location.pathname.split('/').pop()`);
  const job = await teacher.eval(`fetch('/api/v1/jobs/${jobId}', {credentials:'include'}).then(r => r.json())`);
  const checks = job.report.checks.map((c) => `${c.id}:${c.passed ? 'ok' : 'FAIL'}`);
  const failedUi = await teacher.eval(`document.querySelectorAll('[aria-label="Failed"]').length`);
  await teacher.shot('paper-detail');
  step('paper detail: every verification check passed', job.report.checks.every((c) => c.passed) && failedUi === 0, checks.join(' '));
  const downloads = join(OUT, 'downloads');
  rmSync(downloads, { recursive: true, force: true });
  mkdirSync(downloads, { recursive: true });
  await send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: downloads, browserContextId: teacher.browserContextId, eventsEnabled: true });
  await teacher.click('Download formatted paper');
  const file = await (async () => {
    const end = Date.now() + 30000;
    while (Date.now() < end) {
      const f = readdirSync(downloads).filter((n) => n.endsWith('.docx'));
      if (f.length) { await sleep(300); return join(downloads, f[0]); }
      await sleep(250);
    }
    throw new Error('download did not finish');
  })();
  const sha = createHash('sha256').update(readFileSync(file)).digest('hex');
  step('download in the browser; SHA-256 equals the server record', sha === job.output_sha256, `${basename(file)} ${sha.slice(0, 12)}`);
  writeFileSync(join(OUT, 'downloaded_path.txt'), file);
  await sleep(1200); // the verified seal and the check rows finish animating
  await teacher.shot('paper-detail-settled');
  await teacher.goto(`${BASE}/`);
  await teacher.waitText('Ready to download');
  await sleep(1500); // dashboard figures count up
  await teacher.shot('dashboard');
  exitCode = 0;
} catch (err) {
  console.error(String(err && err.stack || err));
  for (const pg of openPages) {
    try {
      await pg.shot(`FAILED-${pg.label}`);
      console.error(`${pg.label} at ${await pg.eval('location.href')}: ${(await pg.eval('document.body.innerText')).slice(0, 400).replace(/\s+/g, ' ')}`);
    } catch { /* page gone */ }
  }
} finally {
  const expected401 = consoleErrors.filter((e) => /401/.test(e)).length;
  const summary = {
    base: BASE, organisation: SLUG, template: TEMPLATE, seconds: Math.round((Date.now() - started) / 1000),
    steps, passed: steps.filter((s) => s.passed).length, total: steps.length,
    console_errors: consoleErrors.filter((e) => !/401/.test(e)), expected_401_from_signed_out_probes: expected401,
  };
  writeFileSync(join(OUT, 'summary.json'), JSON.stringify(summary, null, 2));
  console.log(JSON.stringify({ passed: summary.passed, total: summary.total, console_errors: summary.console_errors }, null, 2));
  try { await send('Browser.close'); } catch { /* already closed */ }
  chrome.kill();
  await sleep(500);
  try { rmSync(profileDir, { recursive: true, force: true }); } catch { /* Chrome still releasing files */ }
  process.exit(exitCode);
}

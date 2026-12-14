// Static contract tests for the React frontend (run with `npm test`, Node's built-in runner).
// They pin safety-relevant behaviour in source: real API routes only, CSRF + cookies,
// fail-closed download, no demo records, confirmed vs pending rules, session expiry.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = process.cwd();
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
const src = () => {
  const out = [];
  const walk = (d) => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const f = path.join(d, e.name); e.isDirectory() ? walk(f) : /\.tsx?$/.test(e.name) && out.push(fs.readFileSync(f, 'utf8')); } };
  walk(path.join(root, 'src'));
  return out.join('\n');
};

test('Vite entrypoint and router exist', () => {
  assert.match(read('src/main.tsx'), /BrowserRouter/);
  assert.match(read('index.html'), /noindex/);
});

test('all workspace routes are present', () => {
  const app = read('src/App.tsx');
  for (const r of ['"/"', '"/upload"', '"/jobs"', '"/jobs/:id"', '"/staff"', '"/profiles"', '"/standard"', '"/audit"', '"/settings"', "'/activate'"]) assert.ok(app.includes(r), `Missing route ${r}`);
});

test('frontend calls only API routes implemented by the backend', () => {
  const all = src();
  const backend = fs.readdirSync(path.join(root, '../apps/api/app/api/routes')).filter((f) => f.endsWith('.py')).map((f) => fs.readFileSync(path.join(root, '../apps/api/app/api/routes', f), 'utf8')).join('\n');
  const used = new Set([...all.matchAll(/['`](\/api\/v1\/[a-z/_-]+)/g)].map((m) => m[1].replace(/\/$/, '')));
  assert.ok(used.size >= 15, 'expected the UI to use the full API surface');
  for (const route of used) {
    const parts = route.split('/').filter(Boolean);
    const last = parts[parts.length - 1];
    assert.ok(backend.includes(`"/${last}`) || backend.includes(`/${last}"`) || backend.includes(`prefix="${route}"`) || last === 'v1',
      `UI calls ${route} but no backend route mentions /${last}`);
  }
});

test('API client sends cookies and CSRF and reports expired sessions', () => {
  const api = read('src/lib/api.ts');
  assert.match(api, /credentials: 'include'/);
  assert.match(api, /X-CSRF-Token/);
  assert.match(api, /exam:session-expired/);
});

test('download is fail-closed until complete, ready and hashed', () => {
  const d = read('src/pages/JobDetail.tsx');
  assert.match(d, /job\.status!=='complete'\|\|job\.report\?\.status!=='ready'\|\|!job\.output_sha256/);
  assert.match(read('src/lib/api.ts'), /window\.setTimeout\(\(\) => URL\.revokeObjectURL\(url\), 60_000\)/);
});

test('dashboard figures come from the summary API, no demo records', () => {
  const all = src();
  assert.match(read('src/pages/Dashboard.tsx'), /\/api\/v1\/jobs\/summary/);
  for (const fake of ['DEMO-001', 'Biology_Midterm_Grade10.docx', 'English_Paper_Term1.docx', 'Mathematics_Grade8.docx']) assert.ok(!all.includes(fake));
  assert.ok(!all.includes('alert('), 'no blocking alert() dialogs');
});

test('confirmed and pending formatting rules are clearly separated', () => {
  const p = read('src/pages/Profiles.tsx');
  assert.match(p, /Confirmed baseline: Calibri, 12 pt/);
  assert.match(p, /All other formatting rules remain unapproved/);
  assert.match(p, /Needs confirmation/);
});

test('activation token stays in the URL fragment', () => {
  assert.match(read('src/pages/Auth.tsx'), /window\.location\.hash/);
});

test('school identity, access-restricted state and privacy of frontend config', () => {
  const app = read('src/App.tsx'), auth = read('src/pages/Auth.tsx');
  assert.match(auth, /Dawood Public School/);
  assert.match(read('src/components/ui.tsx'), /dawood-emblem-scan\.png/);
  assert.match(app, /Access restricted/);
  assert.match(read('src/styles.css'), /auth-assurance/);
  assert.doesNotMatch(read('.env.example'), /API_KEY|SECRET|PASSWORD|DATABASE_URL/);
  assert.ok(fs.existsSync(path.join(root, 'public/dawood-emblem-scan.png')));
});

test('release approval: decision posts to the release API and a rejection needs a reason', () => {
  const d = read('src/pages/JobDetail.tsx');
  assert.match(d, /\/release`, \{ decision, note/);
  assert.match(d, /decision === 'reject' && !note\.trim\(\)/);
  assert.match(d, /Do not paste exam text here/);
  assert.match(read('src/pages/Releases.tsx'), /release=\$\{tab\}/);
});

test('notifications, sessions and theme use the real API and no personal data in storage', () => {
  assert.match(read('src/components/Topbar.tsx'), /\/api\/v1\/notifications\/read/);
  const acct = read('src/pages/Account.tsx');
  assert.match(acct, /\/api\/v1\/auth\/sessions/);
  assert.match(acct, /\/api\/v1\/auth\/me/);
  const session = read('src/lib/session.tsx');
  assert.match(session, /localStorage\.setItem\('exam-theme'/);
  for (const f of ['src/lib/session.tsx', 'src/components/Topbar.tsx', 'src/pages/Account.tsx']) {
    assert.doesNotMatch(read(f), /localStorage\.setItem\('[^']*(token|password|session)/i);
  }
});

test('bulk upload sends CSRF header with progress and caps file count and size', () => {
  const api = read('src/lib/api.ts');
  assert.match(api, /xhr\.setRequestHeader\('X-CSRF-Token', csrf\)/);
  assert.match(api, /xhr\.withCredentials = true/);
  const up = read('src/pages/Upload.tsx');
  assert.match(up, /const MAX_FILES = 20/);
  assert.match(up, /const MAX_MB = 20/);
});

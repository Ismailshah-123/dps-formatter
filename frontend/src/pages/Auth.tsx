/**
 * Signed-out screens:
 *  - AuthScreen: sign in (organisation code, e-mail, password, authenticator code when the
 *    server asks for it) and one-time organisation setup when /auth/bootstrap/status allows it.
 *  - MfaEnrolment: mandatory authenticator enrolment for owners/administrators.
 *  - ActivatePage: redeem an invitation / password-reset link (#token=… in the URL fragment,
 *    so the token never reaches server logs or Referer headers) and choose a password.
 * The side panel shows a decorative 3D scene (PaperScene, three.js, loaded only on wide screens)
 * and the text and form fade in (Framer Motion); both respect "reduce motion".
 */
import { Suspense, lazy, useEffect, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { CheckCircle2, KeyRound, ShieldCheck } from 'lucide-react';
import { ApiError, api, post } from '../lib/api';
import type { Me } from '../lib/api';
import { BrandEmblem, Field } from '../components/ui';
import { Reveal } from '../components/motion';

const PaperScene = lazy(() => import('../components/PaperScene'));
const wideScreen = () => typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(min-width: 961px)').matches;

const message = (e: unknown) => (e instanceof ApiError ? e.message : 'Something went wrong. Please try again.');

function AuthFrame({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="auth">
      <aside className="auth-side" aria-hidden="true">
        {wideScreen() && <Suspense fallback={null}><PaperScene /></Suspense>}
        <div className="row" style={{ gap: 12 }}>
          <BrandEmblem size={44} />
          <div><b style={{ color: '#fff', display: 'block' }}>Dawood Public School</b><small style={{ color: '#8f9cc0' }}>Exam Centre Formatter</small></div>
        </div>
        <Reveal y={20}>
          <h1>Exam papers formatted to standard, without touching a word.</h1>
          <p>Upload Word papers, apply the centre's approved layout rules, and download only after an independent check confirms the exam text is unchanged.</p>
          <div className="auth-points">
            <div><CheckCircle2 size={18} /> Approved formatting rules, applied the same way every time</div>
            <div><CheckCircle2 size={18} /> Independent verification before any download</div>
            <div><CheckCircle2 size={18} /> Malware scanning, encryption and a tamper-evident audit log</div>
          </div>
        </Reveal>
        <div className="auth-foot">Private staff workspace · exam content is never altered</div>
      </aside>
      <main className="auth-main">
        <Reveal className="auth-card" delay={0.08}>
          <div className="row only-mobile-flex" style={{ gap: 10 }}>
            <BrandEmblem size={40} />
            <div><b style={{ display: 'block' }}>Dawood Public School</b><small className="muted">Exam Centre Formatter</small></div>
          </div>
          <div><h2>{title}</h2><p className="muted" style={{ marginTop: 6 }}>{subtitle}</p></div>
          {children}
          <p className="auth-assurance"><ShieldCheck size={13} aria-hidden style={{ verticalAlign: '-2px' }} /> Protected by encryption, MFA for administrators and an audit log.</p>
        </Reveal>
      </main>
    </div>
  );
}

export function AuthScreen({ onSignedIn }: { onSignedIn: (me: Me) => void }) {
  const [mode, setMode] = useState<'login' | 'setup'>('login');
  const [setup, setSetup] = useState<{ setup_available: boolean; token_required: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [needCode, setNeedCode] = useState(false);
  const [f, setF] = useState({
    organization_slug: localStorage.getItem('exam_org') || '', email: '', password: '', totp_code: '',
    organization_name: '', centre_name: '', owner_name: '', bootstrap_token: '',
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((p) => ({ ...p, [k]: e.target.value }));

  useEffect(() => {
    api<{ setup_available: boolean; token_required: boolean }>('/api/v1/auth/bootstrap/status')
      .then(setSetup).catch(() => setSetup(null));
  }, []);

  async function signIn(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const body: Record<string, string> = { organization_slug: f.organization_slug.trim().toLowerCase(), email: f.email, password: f.password };
      if (needCode && f.totp_code) body.totp_code = f.totp_code;
      await post('/api/v1/auth/login', body);
      localStorage.setItem('exam_org', body.organization_slug);
      onSignedIn(await api<Me>('/api/v1/auth/me'));
    } catch (err) {
      if (err instanceof ApiError && (err.code === 'MFA_CODE_REQUIRED' || err.code === 'INVALID_MFA_CODE')) {
        setNeedCode(true);
        if (err.code === 'INVALID_MFA_CODE') setError(err.message);
      } else setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  async function createOrganisation(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const body: Record<string, string> = {
        organization_name: f.organization_name, organization_slug: f.organization_slug.trim().toLowerCase(),
        centre_name: f.centre_name, owner_name: f.owner_name, owner_email: f.email, password: f.password,
      };
      if (setup?.token_required) body.bootstrap_token = f.bootstrap_token;
      await post('/api/v1/auth/bootstrap', body);
      setInfo('Organisation created. Sign in to set up your authenticator app.');
      setMode('login');
      setSetup({ setup_available: false, token_required: false });
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  if (mode === 'setup') {
    return (
      <AuthFrame title="Set up your organisation" subtitle="One-time installation step. You will become the owner account.">
        <form onSubmit={createOrganisation} className="form">
          <Field label="School or organisation name"><input required minLength={2} value={f.organization_name} onChange={set('organization_name')} /></Field>
          <Field label="Organisation code" hint="Lowercase letters, numbers and hyphens. Staff type this to sign in.">
            <input required pattern="[a-z0-9][a-z0-9\-]{1,61}[a-z0-9]" value={f.organization_slug} onChange={set('organization_slug')} />
          </Field>
          <Field label="First exam centre"><input required minLength={2} value={f.centre_name} onChange={set('centre_name')} placeholder="Main campus" /></Field>
          <Field label="Your name"><input required minLength={2} value={f.owner_name} onChange={set('owner_name')} autoComplete="name" /></Field>
          <Field label="Your e-mail"><input required type="email" value={f.email} onChange={set('email')} autoComplete="email" /></Field>
          <Field label="Password" hint="At least 12 characters."><input required type="password" minLength={12} value={f.password} onChange={set('password')} autoComplete="new-password" /></Field>
          {setup?.token_required && (
            <Field label="Installation setup token" hint="Provided by whoever installed the server."><input required value={f.bootstrap_token} onChange={set('bootstrap_token')} autoComplete="off" /></Field>
          )}
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          <button className="btn btn-primary btn-block btn-lg" disabled={busy}>{busy ? 'Creating…' : 'Create organisation'}</button>
          <button type="button" className="btn btn-link" onClick={() => { setMode('login'); setError(''); }}>Back to sign in</button>
        </form>
      </AuthFrame>
    );
  }
  return (
    <AuthFrame title="Sign in" subtitle="Use the account your administrator created for you.">
      <form onSubmit={signIn} className="form">
        <Field label="Organisation code"><input required value={f.organization_slug} onChange={set('organization_slug')} autoComplete="organization" /></Field>
        <Field label="E-mail"><input required type="email" value={f.email} onChange={set('email')} autoComplete="username" /></Field>
        <Field label="Password"><input required type="password" value={f.password} onChange={set('password')} autoComplete="current-password" /></Field>
        {needCode && (
          <Field label="Authenticator code" hint="Six digits from your authenticator app.">
            <input required inputMode="numeric" pattern="\d{6}" maxLength={6} value={f.totp_code} onChange={set('totp_code')} autoComplete="one-time-code" autoFocus />
          </Field>
        )}
        {info && <div className="alert alert-success">{info}</div>}
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <button className="btn btn-primary btn-block btn-lg" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        <p className="muted small">Forgot your password? Ask an administrator for a reset link.</p>
        {setup?.setup_available && (
          <button type="button" className="btn btn-link" onClick={() => { setMode('setup'); setError(''); setInfo(''); }}>First-time setup: create the organisation</button>
        )}
      </form>
    </AuthFrame>
  );
}

export function MfaEnrolment({ me, onDone, onSignOut }: { me: Me; onDone: (me: Me) => void; onSignOut: () => void }) {
  const [setup, setSetup] = useState<{ secret: string; provisioning_uri: string } | null>(null);
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function start() {
    setBusy(true);
    setError('');
    try {
      setSetup(await post('/api/v1/auth/mfa/setup'));
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  async function verify(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await post('/api/v1/auth/mfa/verify', { code });
      onDone(await api<Me>('/api/v1/auth/me'));
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  async function signOut() {
    try { await post('/api/v1/auth/logout'); } finally { onSignOut(); }
  }
  return (
    <AuthFrame title="Protect your administrator account" subtitle={`${me.display_name}, owners and administrators must use an authenticator app (Google Authenticator, Microsoft Authenticator or similar).`}>
      {!setup ? (
        <div className="form">
          <button className="btn btn-primary btn-block btn-lg" onClick={start} disabled={busy}><KeyRound size={16} /> {busy ? 'Preparing…' : 'Set up authenticator'}</button>
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          <button className="btn btn-link" onClick={signOut}>Sign out</button>
        </div>
      ) : (
        <form className="form" onSubmit={verify}>
          <ol className="steps">
            <li>In your authenticator app choose <b>Add account → Enter a setup key</b>.</li>
            <li>Enter this key (time-based):<code className="secret">{setup.secret.match(/.{1,4}/g)?.join(' ')}</code></li>
            <li>Type the six-digit code the app shows.</li>
          </ol>
          <Field label="Authenticator code">
            <input required inputMode="numeric" pattern="\d{6}" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} autoComplete="one-time-code" autoFocus />
          </Field>
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          <button className="btn btn-primary btn-block btn-lg" disabled={busy}>{busy ? 'Verifying…' : 'Verify and continue'}</button>
        </form>
      )}
    </AuthFrame>
  );
}

export function ActivatePage() {
  const token = new URLSearchParams(window.location.hash.replace(/^#/, '')).get('token') || '';
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [done, setDone] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (password !== confirm) return setError('The two passwords do not match.');
    setBusy(true);
    setError('');
    try {
      const r = await post<{ organization_slug: string }>('/api/v1/auth/activate', { token, password });
      localStorage.setItem('exam_org', r.organization_slug);
      window.history.replaceState(null, '', '/activate');
      setDone(r.organization_slug);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  if (done) {
    return (
      <AuthFrame title="Password set" subtitle={`Sign in with organisation code “${done}” and your e-mail.`}>
        <a className="btn btn-primary btn-block btn-lg" href="/">Go to sign in</a>
      </AuthFrame>
    );
  }
  return (
    <AuthFrame title="Choose your password" subtitle="This link works once. Use at least 12 characters.">
      {!token ? (
        <div className="alert alert-error">This link is incomplete. Ask your administrator for a new one.</div>
      ) : (
        <form className="form" onSubmit={submit}>
          <Field label="New password"><input required type="password" minLength={12} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" /></Field>
          <Field label="Repeat password"><input required type="password" minLength={12} value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" /></Field>
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          <button className="btn btn-primary btn-block btn-lg" disabled={busy}>{busy ? 'Saving…' : 'Set password'}</button>
        </form>
      )}
    </AuthFrame>
  );
}

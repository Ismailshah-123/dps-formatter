/**
 * My account (every signed-in user): profile (display name), e-mail notification preference
 * (PATCH /api/v1/auth/me), password change (POST /api/v1/auth/password, signs out other
 * sessions), authenticator status, and active sessions with per-device sign-out
 * (GET/DELETE /api/v1/auth/sessions). E-mail address and roles are changed by administrators.
 */
import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Laptop, LogOut, ShieldCheck, Smartphone } from 'lucide-react';
import { ApiError, api, del, patch, post } from '../lib/api';
import type { SessionInfo } from '../lib/api';
import { ROLE_LABELS, formatDate, relative } from '../lib/format';
import { useSession } from '../lib/session';
import { Avatar, Badge, Card, Field, PageHeader, Skeleton, Toggle } from '../components/ui';

export function AccountPage() {
  const { me, notify, refreshMe } = useSession();
  const fail = (e: unknown) => notify('error', e instanceof ApiError ? e.message : 'Could not save.');
  return (
    <>
      <PageHeader title="My account" desc="Your profile, sign-in security and notifications." />
      <div className="layout-2">
        <div>
          <ProfileCard onSaved={() => { notify('success', 'Profile saved.'); refreshMe(); }} onError={fail} />
          <PasswordCard onDone={() => notify('success', 'Password changed. Your other sessions were signed out.')} onError={fail} />
          <SessionsCard onError={fail} />
        </div>
        <div>
          <Card>
            <div className="profile-head">
              <Avatar name={me.display_name} size="lg" />
              <div><b style={{ fontSize: 16 }}>{me.display_name}</b><div className="muted small">{me.email}</div></div>
            </div>
            <div className="chips mt">{me.roles.map((r) => <span className="chip" key={r}>{ROLE_LABELS[r]}</span>)}</div>
            <dl className="details mt" style={{ gridTemplateColumns: '110px minmax(0,1fr)' }}>
              <dt>Last sign-in</dt><dd>{me.last_login_at ? formatDate(me.last_login_at) : '—'}</dd>
              <dt>Authenticator</dt><dd>{me.mfa_enabled ? <Badge tone="success">On</Badge> : <Badge tone="neutral">Not set up</Badge>}</dd>
            </dl>
          </Card>
          <Card>
            <div className="alert alert-info"><ShieldCheck size={16} /><span>Owners and administrators must use an authenticator app. Ask an owner to reset it if you lose your phone.</span></div>
          </Card>
        </div>
      </div>
    </>
  );
}

function ProfileCard({ onSaved, onError }: { onSaved: () => void; onError: (e: unknown) => void }) {
  const { me } = useSession();
  const [name, setName] = useState(me.display_name);
  const [mail, setMail] = useState(me.email_notifications ?? true);
  const [busy, setBusy] = useState(false);
  async function save(next?: { email_notifications: boolean }) {
    setBusy(true);
    try {
      await patch('/api/v1/auth/me', next ?? { display_name: name.trim() });
      onSaved();
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card title="Profile">
      <form className="form" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        <div className="grid-2">
          <Field label="Display name"><input required minLength={1} maxLength={200} value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" /></Field>
          <Field label="E-mail" hint="Ask an administrator to change it."><input disabled value={me.email} /></Field>
        </div>
        <div className="form-actions"><button className="btn btn-primary" disabled={busy || !name.trim() || name.trim() === me.display_name}>Save profile</button></div>
      </form>
      <div className="setting-row mt">
        <div className="setting-copy"><b>E-mail notifications</b><p>Get an e-mail when your paper is ready, needs review, or a release decision is made. Sent only if the school has configured e-mail. Messages never contain exam text.</p></div>
        <Toggle label="E-mail notifications" checked={mail} disabled={busy} onChange={(v) => { setMail(v); void save({ email_notifications: v }); }} />
      </div>
    </Card>
  );
}

function PasswordCard({ onDone, onError }: { onDone: () => void; onError: (e: unknown) => void }) {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const mismatch = confirm.length > 0 && confirm !== next;
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (mismatch) return;
    setBusy(true);
    try {
      await post('/api/v1/auth/password', { current_password: current, new_password: next });
      setCurrent(''); setNext(''); setConfirm('');
      onDone();
    } catch (err) {
      onError(err);
    } finally {
      setBusy(false);
    }
  }
  const strength = next.length >= 16 ? 'Strong' : next.length >= 12 ? 'Good' : next ? 'Too short' : '';
  return (
    <Card title="Password" desc="At least 12 characters. A short sentence is easy to remember and hard to guess.">
      <form className="form" onSubmit={submit}>
        <Field label="Current password"><input type="password" required value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" /></Field>
        <div className="grid-2">
          <Field label="New password" hint={strength && <span className={strength === 'Too short' ? 'text-danger' : 'text-success'}>{strength}</span>}>
            <input type="password" required minLength={12} value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" />
          </Field>
          <Field label="Confirm new password" hint={mismatch ? <span className="text-danger">Passwords do not match</span> : undefined}>
            <input type="password" required value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" />
          </Field>
        </div>
        <div className="form-actions"><button className="btn btn-primary" disabled={busy || mismatch || next.length < 12}>Change password</button></div>
      </form>
    </Card>
  );
}

function SessionsCard({ onError }: { onError: (e: unknown) => void }) {
  const { notify } = useSession();
  const [rows, setRows] = useState<SessionInfo[] | null>(null);
  const load = useCallback(() => { api<SessionInfo[]>('/api/v1/auth/sessions').then(setRows).catch(() => setRows([])); }, []);
  useEffect(load, [load]);
  async function revoke(id: string) {
    try {
      await del(`/api/v1/auth/sessions/${id}`);
      notify('success', 'That device was signed out.');
      load();
    } catch (e) {
      onError(e);
    }
  }
  return (
    <Card title="Active sessions" desc="Devices signed in to your account. Sign out any you do not recognise, then change your password.">
      {!rows ? <Skeleton height={60} /> : rows.map((s) => {
        const mobile = /mobile|android|iphone|ipad/i.test(s.user_agent);
        const Icon = mobile ? Smartphone : Laptop;
        return (
          <div className="session-row" key={s.id}>
            <span className="s-icon"><Icon size={18} aria-hidden /></span>
            <div className="grow">
              <b className="block" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={s.user_agent}>{describeAgent(s.user_agent)}</b>
              <small className="subtle">Signed in {relative(s.created_at)}{s.last_seen_at ? ` · active ${relative(s.last_seen_at)}` : ''}</small>
            </div>
            {s.current ? <Badge tone="success">This device</Badge>
              : <button className="btn btn-ghost btn-sm" onClick={() => revoke(s.id)}><LogOut size={14} /> Sign out</button>}
          </div>
        );
      })}
    </Card>
  );
}

function describeAgent(ua: string): string {
  if (!ua || ua === 'Unknown device') return 'Unknown device';
  const browser = /Edg\//.test(ua) ? 'Edge' : /Chrome\//.test(ua) ? 'Chrome' : /Firefox\//.test(ua) ? 'Firefox' : /Safari\//.test(ua) ? 'Safari' : 'Browser';
  const os = /Windows/.test(ua) ? 'Windows' : /Android/.test(ua) ? 'Android' : /iPhone|iPad/.test(ua) ? 'iOS' : /Mac OS/.test(ua) ? 'macOS' : /Linux/.test(ua) ? 'Linux' : '';
  return os ? `${browser} on ${os}` : browser;
}

/**
 * Staff & roles (owners/administrators): searchable staff directory with role/centre chips,
 * status and last sign-in; invite dialog (role + centre); per-person menu to change role,
 * issue a one-time link (invitation resend / password reset), sign out everywhere, reset a
 * lost authenticator (owners) and disable/enable. When the server has SMTP configured the
 * link is e-mailed (`email_sent`); the link is also shown once so it can be shared privately.
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Copy, KeyRound, LogOut, Mail, MoreHorizontal, Search, ShieldOff, UserCheck, UserCog, UserPlus, UserX, Users } from 'lucide-react';
import { ApiError, api, patch, post } from '../lib/api';
import type { Centre, Organization, Role, StaffUser } from '../lib/api';
import { CENTRE_ROLES, ROLE_LABELS, relative } from '../lib/format';
import { useSession } from '../lib/session';
import { Avatar, Badge, Card, Dialog, Empty, ErrorState, Field, PageHeader, Popover, TableSkeleton } from '../components/ui';

const ROLE_HELP: Record<Role, string> = {
  org_owner: 'Everything, including organisation settings and other owners.',
  org_admin: 'Staff, centres, profiles, audit log and all papers.',
  centre_manager: 'All papers of their centre.',
  formatter: 'Uploads and their own papers.',
  teacher: 'Uploads and their own papers.',
  approver: 'Reviews and releases papers of their centre.',
  auditor: 'Read-only: paper metadata and audit log. Cannot download.',
};

export function StaffPage() {
  const { me, can, notify } = useSession();
  const [params, setParams] = useSearchParams();
  const [users, setUsers] = useState<StaffUser[] | null>(null);
  const [centres, setCentres] = useState<Centre[]>([]);
  const [error, setError] = useState('');
  const [showInvite, setShowInvite] = useState(params.get('invite') === '1');
  const [link, setLink] = useState<{ name: string; url: string; emailed: boolean } | null>(null);
  const [editing, setEditing] = useState<StaffUser | null>(null);
  const [q, setQ] = useState('');
  const [filter, setFilter] = useState<'all' | 'active' | 'invited' | 'disabled'>('all');

  const load = useCallback(() => {
    Promise.all([api<StaffUser[]>('/api/v1/users'), api<Centre[]>('/api/v1/centres')])
      .then(([u, c]) => { setUsers(u); setCentres(c); setError(''); })
      .catch(() => setError('Could not load staff.'));
  }, []);
  useEffect(load, [load]);
  useEffect(() => { if (params.get('invite')) setParams({}, { replace: true }); }, [params, setParams]);

  const centreName = (id: string | null) => (id ? centres.find((c) => c.id === id)?.name || 'Unknown centre' : '');
  const roleOptions: Role[] = can.owner
    ? ['org_owner', 'org_admin', 'centre_manager', 'formatter', 'approver', 'teacher', 'auditor']
    : ['org_admin', 'centre_manager', 'formatter', 'approver', 'teacher', 'auditor'];
  const shown = useMemo(() => (users || []).filter((u) =>
    (filter === 'all' || u.status === filter) &&
    (!q || `${u.display_name} ${u.email}`.toLowerCase().includes(q.toLowerCase()))), [users, filter, q]);
  const counts = useMemo(() => ({
    all: users?.length || 0, active: users?.filter((u) => u.status === 'active').length || 0,
    invited: users?.filter((u) => u.status === 'invited').length || 0, disabled: users?.filter((u) => u.status === 'disabled').length || 0,
  }), [users]);

  async function act(fn: () => Promise<unknown>, ok: string) {
    try {
      await fn();
      notify('success', ok);
      load();
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Action failed.');
    }
  }
  async function accessLink(u: StaffUser) {
    try {
      const r = await post<{ activation_url: string; email_sent?: boolean }>(`/api/v1/users/${u.id}/access-link`);
      setLink({ name: u.display_name, url: r.activation_url, emailed: !!r.email_sent });
      load();
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Could not create a link.');
    }
  }

  return (
    <>
      <PageHeader title="Staff & roles" desc="Who can sign in, what they can do, and which centre they work for."
        action={<button className="btn btn-primary" onClick={() => setShowInvite(true)}><UserPlus size={16} /> Invite staff</button>} />
      <Card flush>
        <div className="tabs" role="tablist">
          {(['all', 'active', 'invited', 'disabled'] as const).map((f) => (
            <button key={f} role="tab" aria-selected={filter === f} className={`tab ${filter === f ? 'active' : ''}`} onClick={() => setFilter(f)}>
              {f[0].toUpperCase() + f.slice(1)} <span className="count">{counts[f]}</span>
            </button>
          ))}
        </div>
        <div className="toolbar">
          <div className="input-icon"><Search size={16} /><input type="search" placeholder="Search by name or e-mail" aria-label="Search staff" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        </div>
        {error ? <div style={{ padding: 16 }}><ErrorState message={error} onRetry={load} /></div> : !users ? <TableSkeleton rows={4} /> : shown.length === 0 ? (
          <Empty icon={Users} title={q || filter !== 'all' ? 'Nobody matches' : 'No staff yet'}>Invite colleagues so they can upload and download papers.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table responsive">
              <thead><tr><th>Name</th><th>Role</th><th>Status</th><th>Last sign-in</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {shown.map((u) => (
                  <tr key={u.id}>
                    <td className="primary-cell"><div className="cell-title"><Avatar name={u.display_name} /><div><b>{u.display_name}{u.id === me.user_id && <span className="subtle"> (you)</span>}</b><small>{u.email}</small></div></div></td>
                    <td data-label="Role"><div className="chips">{u.assignments.map((a, i) => (
                      <span key={i} className="chip" title={ROLE_HELP[a.role]}>{ROLE_LABELS[a.role]}{a.centre_id ? ` · ${centreName(a.centre_id)}` : ''}</span>
                    ))}</div></td>
                    <td data-label="Status">
                      <span className="row wrap" style={{ gap: 6 }}>
                        <Badge tone={u.status === 'active' ? 'success' : u.status === 'invited' ? 'info' : 'neutral'}>{u.status === 'active' ? 'Active' : u.status === 'invited' ? 'Invited' : 'Disabled'}</Badge>
                        {u.mfa_enabled && <Badge tone="neutral" plain>MFA</Badge>}
                      </span>
                    </td>
                    <td data-label="Last sign-in">{u.last_login_at ? relative(u.last_login_at) : u.status === 'invited' ? 'Not activated' : 'Never'}</td>
                    <td className="actions">
                      {u.id !== me.user_id && (
                        <Popover label={`Manage ${u.display_name}`} trigger={(_o, toggle) => <button className="icon-btn" aria-label={`Manage ${u.display_name}`} onClick={toggle}><MoreHorizontal size={18} /></button>}>
                          {(close) => (
                            <>
                              <button className="menu-item" onClick={() => { close(); setEditing(u); }}><UserCog size={16} /> Change role</button>
                              {u.status !== 'disabled' && <button className="menu-item" onClick={() => { close(); void accessLink(u); }}><KeyRound size={16} /> {u.status === 'invited' ? 'Resend invitation' : 'Password reset link'}</button>}
                              {u.status === 'active' && <button className="menu-item" onClick={() => { close(); void act(() => post(`/api/v1/users/${u.id}/revoke-sessions`), 'Signed out everywhere.'); }}><LogOut size={16} /> Sign out everywhere</button>}
                              {can.owner && u.mfa_enabled && <button className="menu-item" onClick={() => { close(); void act(() => post(`/api/v1/users/${u.id}/reset-mfa`), 'Authenticator reset.'); }}><ShieldOff size={16} /> Reset authenticator</button>}
                              <div className="menu-sep" />
                              {u.status === 'disabled'
                                ? <button className="menu-item" onClick={() => { close(); void act(() => patch(`/api/v1/users/${u.id}`, { status: 'active' }), 'Account enabled.'); }}><UserCheck size={16} /> Enable account</button>
                                : u.status === 'active' && <button className="menu-item danger" onClick={() => { close(); void act(() => patch(`/api/v1/users/${u.id}`, { status: 'disabled' }), 'Account disabled and signed out.'); }}><UserX size={16} /> Disable account</button>}
                            </>
                          )}
                        </Popover>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {showInvite && (
        <InviteDialog centres={centres} roles={roleOptions} onClose={() => setShowInvite(false)}
          onInvited={(u) => { setShowInvite(false); setLink({ name: u.display_name, url: u.activation_url || '', emailed: !!u.email_sent }); load(); }} />
      )}
      {editing && (
        <RoleDialog user={editing} centres={centres} roles={roleOptions} onClose={() => setEditing(null)}
          onSave={(assignments) => act(() => patch(`/api/v1/users/${editing.id}`, { assignments }), 'Role updated; they must sign in again.').then(() => setEditing(null))} />
      )}
      {link && <LinkDialog {...link} onClose={() => setLink(null)} />}
    </>
  );
}

function LinkDialog({ name, url, emailed, onClose }: { name: string; url: string; emailed: boolean; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <Dialog onClose={onClose} title={`One-time link for ${name}`}
      desc={emailed ? 'We e-mailed this link. You can also copy it and share it privately.' : 'E-mail is not configured, so share this link privately (school e-mail or WhatsApp). It will not be shown again.'}
      footer={<button className="btn btn-primary" onClick={onClose}>Done</button>}>
      <div className="dialog-body">
        {emailed && <div className="alert alert-success"><Mail size={16} /><span>Invitation e-mail sent.</span></div>}
        <div className="copy-row">
          <input readOnly value={url} aria-label="One-time link" onFocus={(e) => e.target.select()} />
          <button className="btn btn-ghost" onClick={() => navigator.clipboard.writeText(url).then(() => setCopied(true))}><Copy size={15} /> {copied ? 'Copied' : 'Copy'}</button>
        </div>
        <p className="muted small">The link works once and expires in 72 hours. Anyone with it can set this person's password, so do not post it in a group.</p>
      </div>
    </Dialog>
  );
}

function AssignmentFields({ role, centre, setRole, setCentre, centres, roles }: {
  role: Role; centre: string; setRole: (r: Role) => void; setCentre: (c: string) => void; centres: Centre[]; roles: Role[];
}) {
  return (
    <>
      <Field label="Role" hint={ROLE_HELP[role]}>
        <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
          {roles.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
        </select>
      </Field>
      {CENTRE_ROLES.includes(role) && (
        <Field label="Centre">
          <select required value={centre} onChange={(e) => setCentre(e.target.value)}>
            <option value="">Choose…</option>
            {centres.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </Field>
      )}
    </>
  );
}

function InviteDialog({ centres, roles, onClose, onInvited }: { centres: Centre[]; roles: Role[]; onClose: () => void; onInvited: (u: StaffUser) => void }) {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<Role>('teacher');
  const [centre, setCentre] = useState(centres.length === 1 ? centres[0].id : '');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [domains, setDomains] = useState<string[]>([]);
  useEffect(() => { api<Organization>('/api/v1/organization').then((o) => setDomains(o.email_domains ?? [])).catch(() => setDomains([])); }, []);
  const domainHint = domains.length ? `School addresses only: ${domains.map((d) => '@' + d).join(', ')}` : undefined;
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const assignments = [{ role, centre_id: CENTRE_ROLES.includes(role) ? centre : null }];
      onInvited(await post<StaffUser>('/api/v1/users', { email, display_name: name, assignments }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not invite.');
      setBusy(false);
    }
  }
  return (
    <Dialog onClose={onClose} title="Invite a staff member" desc="They receive a one-time link to choose their password.">
      <form onSubmit={submit}>
        <div className="dialog-body">
          <Field label="Full name"><input required minLength={2} value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" /></Field>
          <Field label="E-mail" hint={domainHint}><input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="off" /></Field>
          <AssignmentFields role={role} centre={centre} setRole={setRole} setCentre={setCentre} centres={centres} roles={roles} />
          {error && <div className="alert alert-error" role="alert">{error}</div>}
        </div>
        <footer>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? 'Inviting…' : 'Send invitation'}</button>
        </footer>
      </form>
    </Dialog>
  );
}

function RoleDialog({ user, centres, roles, onSave, onClose }: {
  user: StaffUser; centres: Centre[]; roles: Role[]; onSave: (a: { role: Role; centre_id: string | null }[]) => void; onClose: () => void;
}) {
  const first = user.assignments[0];
  const [role, setRole] = useState<Role>(first?.role || 'teacher');
  const [centre, setCentre] = useState(first?.centre_id || '');
  return (
    <Dialog onClose={onClose} title={`Change role for ${user.display_name}`} desc="They are signed out and must sign in again for the change to apply.">
      <form onSubmit={(e) => { e.preventDefault(); onSave([{ role, centre_id: CENTRE_ROLES.includes(role) ? centre : null }]); }}>
        <div className="dialog-body">
          <AssignmentFields role={role} centre={centre} setRole={setRole} setCentre={setCentre} centres={centres} roles={roles} />
        </div>
        <footer>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary">Save role</button>
        </footer>
      </form>
    </Dialog>
  );
}

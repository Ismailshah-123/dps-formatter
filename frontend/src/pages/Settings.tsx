/**
 * Organisation settings:
 *  - Owners: organisation name, retention window and release approval
 *    (PATCH /api/v1/organization). Others see the values read-only.
 *  - Owners/administrators: exam centres (GET/POST /api/v1/centres, PATCH /api/v1/centres/{id}).
 *  - Everyone: security and privacy posture (AI off, e-mail delivery status).
 * Personal settings (password, sessions, notifications) live on /account.
 */
import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Building2, Mail, Pencil, Plus, ShieldCheck } from 'lucide-react';
import { ApiError, api, patch, post } from '../lib/api';
import type { Centre, Organization } from '../lib/api';
import { useSession } from '../lib/session';
import { Badge, Card, Dialog, Empty, Field, PageHeader, Skeleton, Toggle } from '../components/ui';

export function SettingsPage() {
  const { can, notify, refresh } = useSession();
  const [org, setOrg] = useState<Organization | null>(null);
  const [centres, setCentres] = useState<Centre[] | null>(null);

  const load = useCallback(() => {
    api<Organization>('/api/v1/organization').then(setOrg).catch(() => setOrg(null));
    api<Centre[]>('/api/v1/centres').then(setCentres).catch(() => setCentres([]));
  }, []);
  useEffect(load, [load]);

  const fail = (e: unknown) => notify('error', e instanceof ApiError ? e.message : 'Could not save.');
  async function save(body: Partial<Organization>, ok: string) {
    try {
      setOrg(await patch<Organization>('/api/v1/organization', body));
      notify('success', ok);
      refresh();
    } catch (e) {
      fail(e);
    }
  }
  return (
    <>
      <PageHeader title="Organisation settings" desc={<>How your school uses the formatter. Personal settings are in <Link to="/account">My account</Link>.</>} />
      <div className="layout-2">
        <div>
          {!org ? <Card><Skeleton height={160} /></Card> : (
            <>
              <GeneralCard org={org} editable={can.owner} onSave={save} />
              <Card title="Workflow" desc="Controls what happens after a paper is verified.">
                <div className="setting-row">
                  <div className="setting-copy">
                    <b>Require release approval</b>
                    <p>Verified papers wait until an approver of the same centre, or an administrator, releases them. Nobody can release their own upload. Turn this on only if at least two people can release papers.</p>
                  </div>
                  <Toggle label="Require release approval" checked={org.require_release_approval} disabled={!can.owner}
                    onChange={(v) => save({ require_release_approval: v }, v ? 'Release approval is on for new papers.' : 'Release approval is off. New papers are downloadable once verified.')} />
                </div>
                <div className="setting-row">
                  <div className="setting-copy">
                    <b>Keep papers for {org.retention_hours} hours</b>
                    <p>Originals and formatted outputs are deleted automatically after this period ({Math.round(org.retention_hours / 24 * 10) / 10} days).</p>
                  </div>
                  <Badge tone="neutral" plain>{org.retention_hours} h</Badge>
                </div>
              </Card>
            </>
          )}
          {can.manageCentres && <CentresCard centres={centres} onChanged={load} onError={fail} />}
        </div>
        <div>
          <Card title="Security & privacy">
            <ul className="list">
              <li className="list-row"><ShieldCheck size={18} className="text-success" /><span className="list-main"><b>AI assistance off</b><small>Exam text is never sent to an AI service.</small></span></li>
              <li className="list-row"><ShieldCheck size={18} className="text-success" /><span className="list-main"><b>Malware scanning on</b><small>Every upload is scanned before it is stored.</small></span></li>
              <li className="list-row"><ShieldCheck size={18} className="text-success" /><span className="list-main"><b>Encrypted storage</b><small>Papers are encrypted at rest and checked on every download.</small></span></li>
              <li className="list-row"><Mail size={18} className={org?.email_enabled ? 'text-success' : 'subtle'} /><span className="list-main"><b>E-mail {org?.email_enabled ? 'on' : 'off'}</b><small>{org?.email_enabled ? 'Invitations and notifications are e-mailed.' : 'The server operator can enable it (SMTP settings). Until then, share invitation links by hand.'}</small></span></li>
            </ul>
          </Card>
          {org && <Card title="Sign-in details"><p className="muted small">Staff sign in with the organisation code</p><p className="mt"><span className="hash" style={{ fontSize: 15 }}>{org.slug}</span></p></Card>}
        </div>
      </div>
    </>
  );
}

function GeneralCard({ org, editable, onSave }: { org: Organization; editable: boolean; onSave: (b: Partial<Organization>, ok: string) => Promise<void> }) {
  const [name, setName] = useState(org.name);
  const [hours, setHours] = useState(org.retention_hours);
  const dirty = name.trim() !== org.name || hours !== org.retention_hours;
  return (
    <Card title="General">
      <form className="form" onSubmit={(e) => { e.preventDefault(); void onSave({ name: name.trim(), retention_hours: hours }, 'Organisation settings saved.'); }}>
        <div className="grid-2">
          <Field label="Organisation name"><input disabled={!editable} required minLength={2} value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Organisation code" hint="Staff type this when signing in. It cannot be changed."><input disabled value={org.slug} /></Field>
          <Field label="Keep papers for (hours)" hint="1 to 720 hours (30 days).">
            <input disabled={!editable} type="number" min={1} max={720} required value={hours} onChange={(e) => setHours(Number(e.target.value))} />
          </Field>
        </div>
        {editable ? <div className="form-actions"><button className="btn btn-primary" disabled={!dirty}>Save changes</button></div>
          : <p className="muted small">Only an organisation owner can change these settings.</p>}
      </form>
    </Card>
  );
}

function CentresCard({ centres, onChanged, onError }: { centres: Centre[] | null; onChanged: () => void; onError: (e: unknown) => void }) {
  const { notify } = useSession();
  const [dialog, setDialog] = useState<{ id?: string; name: string } | null>(null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!dialog) return;
    try {
      if (dialog.id) await patch(`/api/v1/centres/${dialog.id}`, { name: dialog.name.trim() });
      else await post('/api/v1/centres', { name: dialog.name.trim() });
      notify('success', dialog.id ? 'Centre renamed.' : 'Centre added.');
      setDialog(null);
      onChanged();
    } catch (err) {
      onError(err);
    }
  }
  return (
    <Card title="Exam centres" desc="Papers and centre-based roles belong to a centre."
      action={<button className="btn btn-ghost btn-sm" onClick={() => setDialog({ name: '' })}><Plus size={14} /> Add centre</button>}>
      {!centres ? <Skeleton height={60} /> : centres.length === 0 ? <Empty icon={Building2} title="No centres yet" /> : (
        <ul className="list">
          {centres.map((c) => (
            <li key={c.id} className="list-row">
              <span className="file-icon"><Building2 size={16} aria-hidden /></span>
              <span className="list-main"><b>{c.name}</b></span>
              <button className="btn btn-quiet btn-sm" onClick={() => setDialog({ id: c.id, name: c.name })}><Pencil size={14} /> Rename</button>
            </li>
          ))}
        </ul>
      )}
      {dialog && (
        <Dialog onClose={() => setDialog(null)} title={dialog.id ? 'Rename centre' : 'Add a centre'}>
          <form onSubmit={submit}>
            <div className="dialog-body">
              <Field label="Centre name"><input required minLength={2} maxLength={200} value={dialog.name} onChange={(e) => setDialog({ ...dialog, name: e.target.value })} /></Field>
            </div>
            <footer>
              <button type="button" className="btn btn-ghost" onClick={() => setDialog(null)}>Cancel</button>
              <button className="btn btn-primary">{dialog.id ? 'Save' : 'Add centre'}</button>
            </footer>
          </form>
        </Dialog>
      )}
    </Card>
  );
}

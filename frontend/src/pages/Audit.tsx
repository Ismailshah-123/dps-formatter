/**
 * Audit log (owners, administrators, auditors): newest-first events from
 * GET /api/v1/audit/events with "load older" keyset paging and an action filter, plus a
 * one-click tamper check (GET /api/v1/audit/verify) that recomputes the hash chain.
 */
import { useCallback, useEffect, useState } from 'react';
import { ApiError, api } from '../lib/api';
import type { AuditEvent, AuditPage } from '../lib/api';
import { formatDate, relative } from '../lib/format';
import { useSession } from '../lib/session';
import { ScrollText, ShieldCheck } from 'lucide-react';
import { Badge, Card, Empty, ErrorState, PageHeader, TableSkeleton } from '../components/ui';
import type { Tone } from '../lib/format';

const FILTERS = [
  { value: '', label: 'All events' }, { value: 'auth.', label: 'Sign-ins' }, { value: 'job.', label: 'Papers' },
  { value: 'user.', label: 'Staff changes' }, { value: 'profile.', label: 'Profiles' },
  { value: 'centre.', label: 'Centres' }, { value: 'organization.', label: 'Organisation' },
];

export function AuditPage() {
  const { notify } = useSession();
  const [items, setItems] = useState<AuditEvent[] | null>(null);
  const [next, setNext] = useState<number | null>(null);
  const [filter, setFilter] = useState('');
  const [error, setError] = useState('');
  const [chain, setChain] = useState<{ intact: boolean; event_count: number } | null>(null);

  const load = useCallback((before?: number) => {
    const qs = new URLSearchParams({ limit: '50' });
    if (filter) qs.set('action', filter);
    if (before) qs.set('before_id', String(before));
    api<AuditPage>(`/api/v1/audit/events?${qs}`)
      .then((p) => { setItems((old) => (before && old ? [...old, ...p.items] : p.items)); setNext(p.next_before_id); setError(''); })
      .catch(() => setError('Could not load the audit log.'));
  }, [filter]);
  useEffect(() => { setItems(null); load(); }, [load]);

  async function verify() {
    try {
      setChain(await api('/api/v1/audit/verify'));
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Verification failed.');
    }
  }

  return (
    <>
      <PageHeader title="Audit log" desc="Every sign-in, upload, download and administrative change. Entries are hash-chained and cannot be edited."
        action={<button className="btn btn-ghost" onClick={verify}><ShieldCheck size={16} /> Check integrity</button>} />
      {chain && (
        <div className={`alert ${chain.intact ? 'alert-success' : 'alert-error'}`} role="status" style={{ marginBottom: 16 }}>
          <ShieldCheck size={16} />
          <span>{chain.intact ? `Integrity verified: all ${chain.event_count} entries chain correctly.` : 'Integrity check FAILED: the audit chain is broken. Contact your system administrator.'}</span>
        </div>
      )}
      <Card flush>
        <div className="tabs" role="tablist">
          {FILTERS.map((f) => (
            <button key={f.value} role="tab" aria-selected={filter === f.value} className={`tab ${filter === f.value ? 'active' : ''}`} onClick={() => setFilter(f.value)}>{f.label}</button>
          ))}
        </div>
        {error ? <div style={{ padding: 16 }}><ErrorState message={error} onRetry={() => load()} /></div> : !items ? <TableSkeleton /> : items.length === 0 ? (
          <Empty icon={ScrollText} title="No events of this type yet" />
        ) : (
          <>
            <div className="table-wrap">
              <table className="table responsive">
                <thead><tr><th>When</th><th>Event</th><th>By</th><th>Details</th></tr></thead>
                <tbody>
                  {items.map((e) => (
                    <tr key={e.id}>
                      <td data-label="When" title={formatDate(e.created_at)} style={{ whiteSpace: 'nowrap' }}>{relative(e.created_at)}</td>
                      <td data-label="Event"><span className="row" style={{ gap: 8 }}><Badge tone={tone(e.action)}>{label(e.action)}</Badge></span><small className="subtle mono block">{e.action}</small></td>
                      <td data-label="By">{e.actor}</td>
                      <td data-label="Details" className="mono small">{summarise(e)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {next && <div className="pagination"><span className="muted">Showing {items.length} newest events</span><button className="btn btn-ghost btn-sm" onClick={() => load(next)}>Load older</button></div>}
          </>
        )}
      </Card>
    </>
  );
}

const LABELS: Record<string, string> = {
  'auth.login': 'Signed in', 'auth.logout': 'Signed out', 'auth.session_revoked': 'Session signed out', 'auth.mfa.enrollment_started': 'MFA setup started',
  'auth.mfa.enabled': 'MFA enabled', 'job.uploaded': 'Paper uploaded', 'job.state_changed': 'Paper status changed', 'job.processing_completed': 'Paper formatted',
  'job.output_downloaded': 'Paper downloaded', 'job.deleted': 'Paper deleted', 'job.expired': 'Paper expired', 'job.release_approved': 'Paper released',
  'job.release_rejected': 'Paper not released', 'user.invited': 'Staff invited', 'user.activated': 'Account activated', 'user.updated': 'Staff changed',
  'user.password_changed': 'Password changed', 'user.access_link_issued': 'Access link issued', 'user.profile_updated': 'Profile updated',
  'organization.updated': 'Settings changed', 'centre.created': 'Centre added', 'centre.renamed': 'Centre renamed',
};
const label = (a: string) => LABELS[a] || a.split('.').slice(-1)[0].replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
function tone(a: string): Tone {
  if (/rejected|deleted|failed|revoked|disabled/.test(a)) return 'danger';
  if (/release_approved|completed|activated|enabled/.test(a)) return 'success';
  if (a.startsWith('auth.')) return 'neutral';
  if (a.startsWith('user.') || a.startsWith('organization.') || a.startsWith('centre.')) return 'warning';
  return 'info';
}

function summarise(e: AuditEvent): string {
  const meta = Object.entries(e.metadata || {})
    .filter(([k]) => !['sha256', 'source_sha256', 'output_sha256', 'profile_hash', 'content_hash'].includes(k))
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : String(v)}`);
  return [e.target_type ? `${e.target_type} ${String(e.target_id || '').slice(0, 8)}` : '', ...meta].filter(Boolean).join(' · ');
}

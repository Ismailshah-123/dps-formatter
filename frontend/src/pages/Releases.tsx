/**
 * Release queue (approvers, administrators): verified papers waiting for a release decision
 * that the caller may decide (GET /api/v1/jobs?release=mine excludes their own uploads), plus
 * recently rejected papers. Each paper opens its detail page where the decision is taken.
 * Only shown as an active workflow when the organisation requires release approval.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, FileText, Settings } from 'lucide-react';
import { api } from '../lib/api';
import type { JobPage, Organization } from '../lib/api';
import { relative } from '../lib/format';
import { useSession } from '../lib/session';
import { Card, Empty, ErrorState, PageHeader, Pagination, StatusBadge, TableSkeleton } from '../components/ui';

export function ReleasesPage() {
  const { can, bump } = useSession();
  const [tab, setTab] = useState<'mine' | 'rejected' | 'approved'>('mine');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<JobPage | null>(null);
  const [org, setOrg] = useState<Organization | null>(null);
  const [error, setError] = useState('');
  const load = useCallback(() => {
    setData(null);
    api<JobPage>(`/api/v1/jobs?release=${tab}&page=${page}&page_size=20&sort=created_at&order=asc`).then(setData).catch(() => setError('Could not load the release queue.'));
  }, [tab, page]);
  useEffect(load, [load, bump]);
  useEffect(() => { api<Organization>('/api/v1/organization').then(setOrg).catch(() => setOrg(null)); }, []);

  return (
    <>
      <PageHeader title="Release queue" desc="Verified papers wait here until someone other than the uploader releases them for download. Oldest first." />
      {org && !org.require_release_approval && (
        <div className="alert alert-info" style={{ marginBottom: 16 }}>
          <Settings size={16} /><span>Release approval is currently <b>off</b>, so new papers are downloadable as soon as they are verified.
            {can.owner && <> Turn it on in <Link to="/settings">Organisation settings</Link>.</>}</span>
        </div>
      )}
      <Card flush>
        <div className="tabs" role="tablist">
          {([['mine', 'Waiting for me'], ['rejected', 'Not released'], ['approved', 'Released']] as const).map(([v, l]) => (
            <button key={v} role="tab" aria-selected={tab === v} className={`tab ${tab === v ? 'active' : ''}`} onClick={() => { setTab(v); setPage(1); }}>{l}</button>
          ))}
        </div>
        {error ? <div style={{ padding: 16 }}><ErrorState message={error} onRetry={load} /></div> : !data ? <TableSkeleton rows={3} /> : data.items.length === 0 ? (
          <Empty icon={BadgeCheck} title={tab === 'mine' ? 'Nothing is waiting for you' : 'No papers here yet'}>
            {tab === 'mine' ? 'When a verified paper needs your release decision it appears here and in your notifications.' : 'Decisions you and your colleagues take are listed here.'}
          </Empty>
        ) : (
          <>
            <div className="table-wrap">
              <table className="table responsive">
                <thead><tr><th>Paper</th><th>Status</th><th>Centre</th><th>Uploaded by</th><th>Uploaded</th><th><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>
                  {data.items.map((j) => (
                    <tr key={j.job_id}>
                      <td className="primary-cell"><div className="cell-title"><span className="file-icon"><FileText size={16} /></span><div><Link to={`/jobs/${j.job_id}`}><b>{j.label}</b></Link>{j.release_note && <small>Note: {j.release_note}</small>}</div></div></td>
                      <td data-label="Status"><StatusBadge status={j.status} release={j.release_status} /></td>
                      <td data-label="Centre">{j.centre_name || '—'}</td>
                      <td data-label="Uploaded by">{j.uploaded_by || '—'}</td>
                      <td data-label="Uploaded">{relative(j.created_at)}</td>
                      <td className="actions"><Link className={`btn btn-sm ${j.can_release ? 'btn-primary' : 'btn-ghost'}`} to={`/jobs/${j.job_id}`}>{j.can_release ? 'Review and decide' : 'Open'}</Link></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} />
          </>
        )}
      </Card>
    </>
  );
}

/**
 * Papers: server-paginated GET /api/v1/jobs with status tabs (All / In progress / Ready /
 * Needs attention / Awaiting release), centre filter, debounced name search and sortable
 * columns. Rows open the paper; ready papers can be downloaded inline. Refreshes every 4 s
 * while any listed paper is still processing. Filters live in the URL so views can be shared.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowDown, ArrowUp, Download, FileText, Search, UploadCloud } from 'lucide-react';
import { ApiError, api, downloadFile } from '../lib/api';
import type { Centre, JobPage } from '../lib/api';
import { formatDate, isProcessing, relative } from '../lib/format';
import { useSession } from '../lib/session';
import { Card, Empty, ErrorState, PageHeader, Pagination, StatusBadge, TableSkeleton } from '../components/ui';

const TABS = [
  { value: '', label: 'All' }, { value: 'processing', label: 'In progress' },
  { value: 'ready', label: 'Ready' }, { value: 'attention', label: 'Needs attention' },
  { value: 'pending', label: 'Awaiting release' },
];

export function JobsPage() {
  const { can, notify, bump } = useSession();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [data, setData] = useState<JobPage | null>(null);
  const [centres, setCentres] = useState<Centre[]>([]);
  const [error, setError] = useState('');
  const [search, setSearch] = useState(params.get('q') || '');
  const page = Number(params.get('page') || 1);
  const group = params.get('group') || '';
  const centre = params.get('centre') || '';
  const q = params.get('q') || '';
  const sort = params.get('sort') || 'created_at';
  const order = params.get('order') || 'desc';

  const update = useCallback((patch: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) (v ? next.set(k, v) : next.delete(k));
    if (!('page' in patch)) next.delete('page');
    setParams(next, { replace: true });
  }, [params, setParams]);

  const load = useCallback(() => {
    const qs = new URLSearchParams({ page: String(page), page_size: '20', sort, order });
    if (group === 'pending') qs.set('release', 'pending'); else if (group) qs.set('group', group);
    if (centre) qs.set('centre_id', centre);
    if (q) qs.set('q', q);
    api<JobPage>(`/api/v1/jobs?${qs}`).then((d) => { setData(d); setError(''); }).catch(() => setError('Could not load papers.'));
  }, [page, group, centre, q, sort, order]);
  useEffect(load, [load, bump]);
  useEffect(() => { api<Centre[]>('/api/v1/centres').then(setCentres).catch(() => setCentres([])); }, []);
  useEffect(() => {
    if (!data?.items.some((j) => isProcessing(j.status))) return;
    const t = window.setInterval(load, 4000);
    return () => window.clearInterval(t);
  }, [data, load]);
  useEffect(() => {
    const t = window.setTimeout(() => { if (search !== q) update({ q: search.trim() }); }, 300);
    return () => window.clearTimeout(t);
  }, [search, q, update]);

  function sortBy(col: string) {
    update({ sort: col, order: sort === col && order === 'desc' ? 'asc' : 'desc' });
  }
  const SortIcon = ({ col }: { col: string }) => (sort === col ? (order === 'asc' ? <ArrowUp size={12} /> : <ArrowDown size={12} />) : null);
  async function download(id: string, label: string) {
    try {
      await downloadFile(`/api/v1/jobs/${id}/download`, label);
      notify('success', 'Download started. Open the file in Word and check it before printing.');
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Download failed.');
    }
  }

  return (
    <>
      <PageHeader title="Papers" desc="Every paper you can see, newest first. Papers are deleted automatically when the retention period ends."
        action={can.upload && <Link className="btn btn-primary" to="/upload"><UploadCloud size={16} /> Upload papers</Link>} />
      <Card flush>
        <div className="tabs" role="tablist">
          {TABS.filter((t) => t.value !== 'pending' || can.release).map((t) => (
            <button key={t.value} role="tab" aria-selected={group === t.value} className={`tab ${group === t.value ? 'active' : ''}`} onClick={() => update({ group: t.value })}>{t.label}</button>
          ))}
        </div>
        <div className="toolbar">
          <div className="input-icon"><Search size={16} /><input type="search" placeholder="Search by paper name" aria-label="Search by paper name" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
          {centres.length > 1 && (
            <select aria-label="Centre" value={centre} onChange={(e) => update({ centre: e.target.value })}>
              <option value="">All centres</option>
              {centres.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          )}
        </div>
        {error ? <div style={{ padding: 16 }}><ErrorState message={error} onRetry={load} /></div> : !data ? <TableSkeleton /> : data.items.length === 0 ? (
          <Empty icon={FileText} title={q || group || centre ? 'No papers match these filters' : 'No papers yet'}
            action={q || group || centre ? <button className="btn btn-ghost" onClick={() => { setSearch(''); setParams({}, { replace: true }); }}>Clear filters</button>
              : can.upload ? <Link className="btn btn-primary" to="/upload">Upload papers</Link> : undefined}>
            {q || group || centre ? 'Try a different search or tab.' : 'Uploaded papers appear here with their status.'}
          </Empty>
        ) : (
          <>
            <div className="table-wrap">
              <table className="table responsive">
                <thead><tr>
                  <th><button onClick={() => sortBy('label')}>Paper <SortIcon col="label" /></button></th>
                  <th><button onClick={() => sortBy('status')}>Status <SortIcon col="status" /></button></th>
                  <th>Centre</th><th>Uploaded by</th>
                  <th><button onClick={() => sortBy('created_at')}>Uploaded <SortIcon col="created_at" /></button></th>
                  <th><span className="sr-only">Actions</span></th>
                </tr></thead>
                <tbody>
                  {data.items.map((j) => (
                    <tr key={j.job_id} className="clickable" onClick={() => navigate(`/jobs/${j.job_id}`)}>
                      <td className="primary-cell"><div className="cell-title"><span className="file-icon"><FileText size={16} aria-hidden /></span>
                        <div><Link to={`/jobs/${j.job_id}`} onClick={(e) => e.stopPropagation()}><b title={j.label}>{j.label}</b></Link></div></div></td>
                      <td data-label="Status"><StatusBadge status={j.status} release={j.release_status} /></td>
                      <td data-label="Centre">{j.centre_name || '—'}</td>
                      <td data-label="Uploaded by">{j.uploaded_by || '—'}</td>
                      <td data-label="Uploaded" title={formatDate(j.created_at)}>{relative(j.created_at)}</td>
                      <td className="actions" onClick={(e) => e.stopPropagation()}>
                        {can.download && j.downloadable
                          ? <button className="btn btn-ghost btn-sm" onClick={() => download(j.job_id, j.label)}><Download size={14} /> Download</button>
                          : j.can_release ? <Link className="btn btn-ghost btn-sm" to={`/jobs/${j.job_id}`}>Review</Link> : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pages={data.pages} total={data.total} onPage={(p) => update({ page: String(p) })} />
          </>
        )}
      </Card>
    </>
  );
}

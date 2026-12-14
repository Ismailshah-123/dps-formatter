/**
 * Dashboard: real counts from GET /api/v1/jobs/summary (last 30 days, scoped to what the
 * signed-in user may see), a 14-day upload trend, status breakdown, recent papers and, for
 * releasers, the release queue. No figure is shown unless the API returned it.
 * Figures count up (anime.js CountUp) and cards and rows enter in a short cascade (Framer Motion).
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowRight, BadgeCheck, CheckCircle2, FileText, Loader2, UploadCloud } from 'lucide-react';
import { api } from '../lib/api';
import type { JobPage, JobSummary } from '../lib/api';
import { relative } from '../lib/format';
import { useSession } from '../lib/session';
import { Card, Empty, ErrorState, Skeleton, StatCard, StatusBadge, TableSkeleton } from '../components/ui';
import { Stagger, StaggerItem } from '../components/motion';
import { CountUp } from '../components/effects';

const SCOPE_TEXT = { organisation: 'across the organisation', centre: 'in your centres and your own uploads', own: 'that you uploaded' };

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
}

export function Dashboard() {
  const { me, can, bump } = useSession();
  const [summary, setSummary] = useState<JobSummary | null>(null);
  const [recent, setRecent] = useState<JobPage | null>(null);
  const [queue, setQueue] = useState<JobPage | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    if (!can.viewJobs) return;
    setError('');
    Promise.all([
      api<JobSummary>('/api/v1/jobs/summary?days=30'),
      api<JobPage>('/api/v1/jobs?page_size=6'),
      can.release ? api<JobPage>('/api/v1/jobs?release=mine&page_size=5') : Promise.resolve(null),
    ]).then(([s, r, q]) => { setSummary(s); setRecent(r); setQueue(q); })
      .catch(() => setError('Could not load your papers.'));
  }, [can.viewJobs, can.release]);
  useEffect(load, [load, bump]);
  useEffect(() => {
    if (!summary || summary.processing === 0) return;
    const t = window.setInterval(load, 4000);
    return () => window.clearInterval(t);
  }, [summary, load]);

  const first = me.display_name.split(' ')[0];
  return (
    <>
      <div className="welcome">
        <div>
          <h1>{greeting()}, {first}</h1>
          <p>{summary ? `Here is what happened ${SCOPE_TEXT[summary.scope]} in the last 30 days.` : 'Your examination papers at a glance.'}</p>
        </div>
        {can.upload && <Link className="btn btn-primary btn-lg" to="/upload"><UploadCloud size={18} /> Upload papers</Link>}
      </div>
      {!can.viewJobs ? (
        <Card><Empty icon={FileText} title="Nothing to show for your role">Your role does not include papers. Use the menu to reach the areas you manage.</Empty></Card>
      ) : error ? <ErrorState message={error} onRetry={load} /> : (
        <>
          <Stagger className="stats">
            <StaggerItem><StatCard label="Ready to download" icon={CheckCircle2} tone="success" to="/jobs?group=ready" value={summary ? <CountUp value={summary.ready} /> : <Skeleton width={40} height={28} />} foot="Verified, content unchanged" /></StaggerItem>
            <StaggerItem><StatCard label="In progress" icon={Loader2} tone="info" to="/jobs?group=processing" value={summary ? <CountUp value={summary.processing} /> : <Skeleton width={40} height={28} />} foot="Scanning, formatting, verifying" /></StaggerItem>
            <StaggerItem><StatCard label="Needs attention" icon={AlertTriangle} tone={summary?.needs_attention ? 'warning' : 'neutral'} to="/jobs?group=attention" value={summary ? <CountUp value={summary.needs_attention} /> : <Skeleton width={40} height={28} />} foot="Review or failed" /></StaggerItem>
            <StaggerItem>{can.release
              ? <StatCard label="Awaiting release" icon={BadgeCheck} tone={summary?.pending_release ? 'warning' : 'neutral'} to="/releases" value={summary ? <CountUp value={summary.pending_release} /> : <Skeleton width={40} height={28} />} foot="Waiting for a release decision" />
              : <StatCard label="Total papers" icon={FileText} tone="neutral" to="/jobs" value={summary ? <CountUp value={summary.total} /> : <Skeleton width={40} height={28} />} foot="Last 30 days" />}</StaggerItem>
          </Stagger>
          <div className="layout-2">
            <div>
              <Card title="Uploads in the last 14 days" desc="Papers uploaded per day">
                {summary ? <TrendChart data={summary.trend} /> : <Skeleton height={150} />}
              </Card>
              <Card flush title="Recent papers" action={<Link className="btn btn-quiet btn-sm" to="/jobs">View all <ArrowRight size={14} /></Link>}>
                {!recent ? <TableSkeleton rows={4} /> : recent.items.length === 0 ? (
                  <Empty icon={UploadCloud} title="No papers yet" action={can.upload ? <Link className="btn btn-primary" to="/upload">Upload your first paper</Link> : undefined}>
                    Upload a Word (.docx) paper. It is scanned, formatted with the approved rules and independently verified before download.
                  </Empty>
                ) : (
                  <Stagger list className="list" style={{ padding: '0 20px 6px' }}>
                    {recent.items.map((j) => (
                      <StaggerItem list key={j.job_id}>
                        <Link to={`/jobs/${j.job_id}`} className="list-row">
                          <span className="file-icon"><FileText size={17} aria-hidden /></span>
                          <span className="list-main"><b>{j.label}</b><small>{j.centre_name || 'No centre'} · {j.uploaded_by || 'Unknown'} · {relative(j.created_at)}</small></span>
                          <StatusBadge status={j.status} release={j.release_status} />
                        </Link>
                      </StaggerItem>
                    ))}
                  </Stagger>
                )}
              </Card>
            </div>
            <div>
              {summary && <StatusBreakdown summary={summary} />}
              {can.release && queue && (
                <Card title="Release queue" desc="Verified papers waiting for your decision" action={<Link className="btn btn-quiet btn-sm" to="/releases">Open</Link>}>
                  {queue.items.length === 0 ? <p className="muted small">Nothing is waiting for you.</p> : (
                    <ul className="list">
                      {queue.items.map((j) => (
                        <li key={j.job_id}><Link to={`/jobs/${j.job_id}`} className="list-row">
                          <span className="list-main"><b>{j.label}</b><small>{j.uploaded_by} · {relative(j.created_at)}</small></span>
                          <ArrowRight size={15} aria-hidden />
                        </Link></li>
                      ))}
                    </ul>
                  )}
                </Card>
              )}
              <Card title="How it works">
                <ol className="timeline">
                  {['Upload a Word paper', 'Malware scan and encrypted storage', 'Approved formatting rules applied', 'Independent check that no text changed', can.release ? 'Release, then download' : 'Download and check in Word'].map((t, i) => (
                    <li key={t}><span className="t-dot">{i + 1}</span><span>{t}</span></li>
                  ))}
                </ol>
              </Card>
            </div>
          </div>
        </>
      )}
    </>
  );
}

function TrendChart({ data }: { data: { date: string; count: number }[] }) {
  const max = Math.max(1, ...data.map((d) => d.count));
  const total = data.reduce((a, d) => a + d.count, 0);
  return (
    <>
      <div className="row-between"><span className="muted small">{total} paper{total === 1 ? '' : 's'} in 14 days</span></div>
      <div className="chart" role="img" aria-label={`Uploads per day over 14 days, ${total} in total`}>
        {data.map((d) => {
          const day = new Date(`${d.date}T00:00:00`);
          const label = day.toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
          return (
            <div key={d.date} className={`bar ${d.count ? '' : 'zero'}`} data-tip={`${label}: ${d.count}`}>
              <span style={{ height: `${Math.max(2, (d.count / max) * 100)}%` }} />
              <small>{day.toLocaleDateString(undefined, { day: 'numeric' })}</small>
            </div>
          );
        })}
      </div>
    </>
  );
}

function StatusBreakdown({ summary }: { summary: JobSummary }) {
  const parts = [
    { label: 'Ready', value: summary.ready, colour: 'var(--success)' },
    { label: 'In progress', value: summary.processing, colour: 'var(--brand-500)' },
    { label: 'Needs attention', value: summary.needs_attention, colour: 'var(--warning)' },
    { label: 'Other (expired)', value: Math.max(0, summary.total - summary.ready - summary.processing - summary.needs_attention), colour: 'var(--border-strong)' },
  ];
  const total = Math.max(1, summary.total);
  return (
    <Card title="Status breakdown" desc={`${summary.total} paper${summary.total === 1 ? '' : 's'} in the last 30 days`}>
      <div className="meter" aria-hidden>{parts.map((p) => <span key={p.label} style={{ width: `${(p.value / total) * 100}%`, background: p.colour }} />)}</div>
      <div className="legend">{parts.map((p) => <div key={p.label}><i style={{ background: p.colour }} />{p.label}<b>{p.value}</b></div>)}</div>
    </Card>
  );
}

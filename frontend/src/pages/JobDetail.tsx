/**
 * One paper: progress stepper (Uploaded → Scanned → Formatted → Verified → Released/Ready),
 * status banner with the main action, release decision (approve / reject with a short note)
 * when the caller may release it, verification report (checks + findings from the server's
 * fixed catalogue), file integrity and retention details.
 * Download is fail-closed: the button exists only when the server says `downloadable`; the
 * server re-verifies status, release and the SHA-256 again on every download.
 * A verified, ready paper shows an animated seal, and the checks appear one after another
 * (anime.js; skipped when the OS asks to reduce motion).
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle, BadgeCheck, Check, CheckCircle2, Clock, Download, FileCheck2, Loader2, RotateCcw, ShieldCheck,
  Trash2, Upload, XCircle,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { ApiError, api, del, downloadFile, post } from '../lib/api';
import type { Job } from '../lib/api';
import { REASONS, bytes, formatDate, isProcessing, relative, shortHash } from '../lib/format';
import { useSession } from '../lib/session';
import { Badge, Card, ConfirmButton, Dialog, ErrorState, Field, PageHeader, Skeleton } from '../components/ui';
import { VerifiedSeal, useCascade } from '../components/effects';

export function JobDetailPage() {
  const { id = '' } = useParams();
  const { can, notify, bump, refresh } = useSession();
  const navigate = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState('');
  const [decide, setDecide] = useState<'approve' | 'reject' | null>(null);

  const load = useCallback(() => {
    api<Job>(`/api/v1/jobs/${encodeURIComponent(id)}`).then((j) => { setJob(j); setError(''); })
      .catch((e) => setError(e instanceof ApiError && e.status === 404 ? 'This paper does not exist or you do not have access to it.' : 'Could not load this paper.'));
  }, [id]);
  useEffect(load, [load, bump]);
  useEffect(() => {
    if (!job || !isProcessing(job.status)) return;
    const t = window.setInterval(load, 2500);
    return () => window.clearInterval(t);
  }, [job, load]);
  const checksRef = useRef<HTMLUListElement>(null);
  useCascade(checksRef, 'li', `${job?.job_id}:${job?.report?.status}:${job?.report?.checks?.length ?? 0}`);

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!job) return <div className="stack"><Skeleton width="40%" height={28} /><Skeleton height={120} /><Skeleton height={240} /></div>;
  const report = job.report;

  async function download() {
    try {
      await downloadFile(`/api/v1/jobs/${job!.job_id}/download`, job!.label);
      notify('success', 'Download started. Open the file in Word and check it before printing.');
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Download failed.');
    }
  }
  async function retry() {
    try {
      await post(`/api/v1/jobs/${job!.job_id}/retry`);
      notify('success', 'The paper was queued again.');
      load();
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Retry failed.');
    }
  }
  async function remove() {
    try {
      await del(`/api/v1/jobs/${job!.job_id}`);
      notify('success', 'The stored original and output were deleted.');
      refresh();
      navigate('/jobs');
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Delete failed.');
    }
  }

  // Defence in depth: the server decides `downloadable` (status, release, hash) and re-checks on
  // every request; the client additionally refuses unless complete, ready and hashed.
  const canDownload = can.download && job.downloadable && !(job.status!=='complete'||job.report?.status!=='ready'||!job.output_sha256);
  const banner = bannerFor(job);
  const BIcon = banner.icon;
  return (
    <>
      <PageHeader crumbs={[{ to: '/jobs', label: 'Papers' }, { label: job.label }]} title={job.label}
        desc={<>{job.centre_name || 'No centre'} · uploaded {relative(job.created_at)}{job.uploaded_by ? ` by ${job.uploaded_by}` : ''}</>}
        action={<>
          {can.retry && job.status === 'failed' && <button className="btn btn-ghost" onClick={retry}><RotateCcw size={15} /> Retry</button>}
          {job.can_delete && !isProcessing(job.status) && <ConfirmButton className="btn btn-danger-ghost" icon={<Trash2 size={15} />} label="Delete" confirmLabel="Confirm delete" onConfirm={remove} />}
        </>} />

      <Card><Stepper job={job} /></Card>

      <div className="status-banner" role="status">
        {job.status === 'complete' && report?.status === 'ready'
          ? <span className="sb-icon sb-seal"><VerifiedSeal size={40} /></span>
          : <span className={`sb-icon tone-bg-${banner.tone}`}><BIcon size={20} className={isProcessing(job.status) ? 'spin' : undefined} aria-hidden /></span>}
        <div><h2>{banner.title}</h2><p>{banner.text}</p>{job.release_note && <p><b>Release note:</b> {job.release_note}</p>}</div>
        <div className="sb-actions">
          {job.can_release && <>
            <button className="btn btn-success" onClick={() => setDecide('approve')}><Check size={16} /> Release</button>
            {job.release_status !== 'rejected' && <button className="btn btn-danger-ghost" onClick={() => setDecide('reject')}>Do not release</button>}
          </>}
          {canDownload && <button className="btn btn-primary" onClick={download}><Download size={16} /> {job.can_release ? 'Download to review' : 'Download formatted paper'}</button>}
        </div>
      </div>

      <div className="layout-2">
        <div>
          {report && report.checks ? (
            <Card title="Verification report" desc="Independent checks run after formatting. They compare the output with the original."
              action={<Badge tone={report.status === 'ready' ? 'success' : 'warning'}>{report.passed_check_count} of {report.check_count} passed</Badge>}>
              <ul className="checks" ref={checksRef}>
                {report.checks.map((c) => (
                  <li key={c.id} className={c.passed ? 'pass' : 'fail'}>
                    {c.passed ? <CheckCircle2 size={17} aria-label="Passed" /> : <XCircle size={17} aria-label="Failed" />}
                    <span><code>{c.id}</code>{c.title}</span>
                  </li>
                ))}
              </ul>
              {report.findings && report.findings.length > 0 && (
                <div className="mt">
                  <h3>Things to know about this paper</h3>
                  <ul className="findings">
                    {report.findings.map((f) => (
                      <li key={f.code}>
                        <Badge tone={f.severity === 'review' ? 'warning' : f.severity === 'warning' ? 'info' : 'neutral'}>{f.severity === 'review' ? 'Review' : f.severity === 'warning' ? 'Note' : 'Info'}</Badge>
                        <span>{f.explanation}{f.count ? ` (${f.count})` : ''}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {report.layout_changes && Object.values(report.layout_changes).some((v) => v > 0) && (
                <div className="mt">
                  <h3>Layout changes made</h3>
                  <ul className="findings">
                    {Object.entries(report.layout_changes).filter(([, v]) => v > 0).map(([k, v]) => (
                      <li key={k}><Badge tone="neutral">{v}</Badge><span>{LAYOUT_LABELS[k] || k}</span></li>
                    ))}
                  </ul>
                </div>
              )}
              <p className="muted small mt">Automated checks are a safety net, not a guarantee. Open the output in Microsoft Word and inspect it before printing.</p>
            </Card>
          ) : (
            <Card title="Verification report">
              <p className="muted">{isProcessing(job.status) ? 'The report appears when formatting and verification finish.' : 'No verification report is available for this paper.'}</p>
            </Card>
          )}
        </div>
        <div>
          <Card title="Details">
            <dl className="details" style={{ gridTemplateColumns: '130px minmax(0,1fr)' }}>
              <dt>Uploaded</dt><dd>{formatDate(job.created_at)}</dd>
              <dt>Uploaded by</dt><dd>{job.uploaded_by || '—'}</dd>
              <dt>Centre</dt><dd>{job.centre_name || '—'}</dd>
              {job.header_title && <><dt>Header title</dt><dd>{job.header_title}</dd></>}
              {report?.size_bytes !== undefined && <><dt>Original size</dt><dd>{bytes(report.size_bytes)}</dd></>}
              {report?.scanner_status && <><dt>Malware scan</dt><dd>{report.scanner_status === 'clean' ? 'Clean' : report.scanner_status}</dd></>}
              {report?.block_count !== undefined && <><dt>Paragraphs</dt><dd>{report.block_count}</dd></>}
              {report?.engine_version && <><dt>Engine</dt><dd>v{report.engine_version}</dd></>}
              {job.released_at && <><dt>{job.release_status === 'approved' ? 'Released' : 'Decided'}</dt><dd>{formatDate(job.released_at)}</dd></>}
              <dt>Auto-delete</dt><dd>{job.expires_at ? `${relative(job.expires_at)}` : '—'}</dd>
            </dl>
          </Card>
          <Card title="File integrity" desc="SHA-256 fingerprints. The output is re-checked on every download.">
            <dl className="details" style={{ gridTemplateColumns: '80px minmax(0,1fr)' }}>
              <dt>Original</dt><dd><span className="hash" title={job.source_sha256 || ''}>{shortHash(job.source_sha256)}</span></dd>
              <dt>Output</dt><dd><span className="hash" title={job.output_sha256 || ''}>{shortHash(job.output_sha256)}</span></dd>
            </dl>
          </Card>
        </div>
      </div>
      {decide && <ReleaseDialog job={job} decision={decide} onClose={() => setDecide(null)} onDone={(j) => { setJob(j); setDecide(null); refresh(); load(); }} />}
    </>
  );
}

function ReleaseDialog({ job, decision, onClose, onDone }: { job: Job; decision: 'approve' | 'reject'; onClose: () => void; onDone: (j: Job) => void }) {
  const { notify } = useSession();
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit() {
    setBusy(true);
    try {
      const j = await post<Job>(`/api/v1/jobs/${job.job_id}/release`, { decision, note: note.trim() || null });
      notify('success', decision === 'approve' ? 'Released. The uploader was notified and can download it now.' : 'Marked as not released. The uploader was notified.');
      onDone(j);
    } catch (e) {
      notify('error', e instanceof ApiError ? e.message : 'Could not save the decision.');
      setBusy(false);
    }
  }
  return (
    <Dialog onClose={onClose} title={decision === 'approve' ? 'Release this paper?' : 'Do not release this paper?'}
      desc={decision === 'approve' ? 'Staff who can see this paper will be able to download it. Make sure you have opened and checked it in Word.' : 'The uploader cannot download it. Explain what needs to change; they can upload a corrected file.'}
      footer={<>
        <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button className={`btn ${decision === 'approve' ? 'btn-success' : 'btn-danger'}`} disabled={busy || (decision === 'reject' && !note.trim())} onClick={submit}>
          {busy ? <Loader2 size={15} className="spin" /> : decision === 'approve' ? <Check size={15} /> : null}
          {decision === 'approve' ? 'Release paper' : 'Do not release'}
        </button>
      </>}>
      <div className="dialog-body">
        <Field label={decision === 'approve' ? 'Note (optional)' : 'Reason'} hint="Visible to the uploader. Do not paste exam text here. Up to 300 characters.">
          <textarea maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} placeholder={decision === 'approve' ? 'For example: approved for printing' : 'For example: wrong session code on page 1'} />
        </Field>
      </div>
    </Dialog>
  );
}

type StepState = 'done' | 'current' | 'todo' | 'bad' | 'warn';
function Stepper({ job }: { job: Job }) {
  const s = job.status;
  const order = ['uploaded', 'scanning', 'inspecting', 'analyzing', 'formatting', 'validating', 'complete'];
  const idx = order.indexOf(s);
  const at = (i: number): StepState => (idx < 0 ? 'done' : idx > i ? 'done' : idx === i ? 'current' : 'todo');
  const steps: { label: string; icon: LucideIcon; state: StepState }[] = [
    { label: 'Uploaded', icon: Upload, state: 'done' },
    { label: 'Scanned', icon: ShieldCheck, state: s === 'uploaded' ? 'current' : 'done' },
    { label: 'Formatted', icon: FileCheck2, state: s === 'failed' ? 'bad' : idx >= 0 ? at(4) : 'done' },
    { label: 'Verified', icon: CheckCircle2, state: s === 'needs_manual_review' ? 'warn' : s === 'failed' ? 'todo' : idx >= 0 ? (idx >= 6 ? 'done' : idx === 5 ? 'current' : 'todo') : s === 'complete' ? 'done' : 'todo' },
  ];
  if (job.release_status) {
    steps.push({ label: job.release_status === 'approved' ? 'Released' : job.release_status === 'rejected' ? 'Not released' : 'Awaiting release',
      icon: BadgeCheck, state: job.release_status === 'approved' ? 'done' : job.release_status === 'rejected' ? 'bad' : 'current' });
  } else {
    steps.push({ label: 'Ready', icon: Download, state: s === 'complete' ? 'done' : 'todo' });
  }
  if (s === 'expired') steps.forEach((st) => { if (st.state !== 'done') st.state = 'todo'; });
  return (
    <div className="stepper" style={{ ['--steps' as string]: steps.length }} aria-label="Progress">
      {steps.map((st) => {
        const Icon = st.state === 'done' ? Check : st.state === 'bad' ? XCircle : st.state === 'warn' ? AlertTriangle : st.state === 'current' ? Clock : st.icon;
        return (
          <div key={st.label} className={`step ${st.state}`}>
            <span className="step-dot"><Icon size={15} aria-hidden /></span>
            <span className="label">{st.label}</span>
          </div>
        );
      })}
    </div>
  );
}

function bannerFor(job: Job): { title: string; text: string; tone: string; icon: LucideIcon } {
  const r = job.report;
  if (isProcessing(job.status)) {
    return { title: job.status === 'uploaded' ? 'Waiting for the formatter' : 'Formatting and verifying', icon: Loader2, tone: 'info',
      text: r?.status === 'queued_for_retry' ? 'Queued again; waiting for the formatter.' : 'This usually takes a few seconds. The page updates by itself.' };
  }
  switch (job.status) {
    case 'complete':
      if (job.release_status === 'pending') {
        return { title: job.can_release ? 'Waiting for your release decision' : 'Verified, waiting for release', icon: BadgeCheck, tone: 'warning',
          text: job.can_release ? 'Download it, check it in Word, then release it or explain why not.' : 'An approver or administrator must release it before it can be downloaded. You will be notified.' };
      }
      if (job.release_status === 'rejected') {
        return { title: 'Not released', icon: XCircle, tone: 'danger', text: 'A reviewer decided this paper should not be released. Upload a corrected file if needed.' };
      }
      return { title: 'Ready to download', icon: CheckCircle2, tone: 'success', text: 'Formatted with the approved rules. Automated checks confirmed the exam text is unchanged.' };
    case 'needs_manual_review':
      return { title: 'Needs a person to look at it', icon: AlertTriangle, tone: 'warning', text: 'Formatting finished, but a check did not pass. No download is offered. See the report below.' };
    case 'failed':
      return { title: 'Could not be processed', icon: XCircle, tone: 'danger', text: REASONS[r?.reason_code || ''] || 'Processing failed. No output was produced.' };
    case 'expired':
      return { title: 'Expired', icon: Clock, tone: 'neutral', text: 'The stored files were removed under the retention policy.' };
    default:
      return { title: 'Status', icon: Clock, tone: 'neutral', text: job.status };
  }
}

/** Plain-language names for the engine's layout change counters (report.layout_changes). */
const LAYOUT_LABELS: Record<string, string> = {
  'page.sections_set': 'Sections set to the profile page size and margins',
  'header.added': 'Standard header added (title + Page N of M)',
  'header.parts_removed': 'Old headers and footers removed',
  'header.sections': 'Sections using the standard header',
  'header.lastpage_bookmark': 'Last-page marker added for the page total',
  'header.first_page_header_removed': 'Separate first-page header removed',
  'header.even_odd_removed': 'Separate odd/even headers turned off',
  'header.section_restart_removed': 'Page-number restarts removed so numbering runs on',
  'cleanup.highlight_removed': 'Highlights removed',
  'cleanup.run_shading_removed': 'Text shading removed',
  'cleanup.colour_removed': 'Coloured text set back to black',
  'math.runs_sized': 'Equation parts set to 12 pt (maths font kept)',
  'marks.aligned_right': 'Marks moved to the right margin',
  'keep.question_lines': 'Question lines kept on the same page as their answer space',
  'cleanup.line_rule_auto': 'Line spacing rule written out (prevents clipped pictures)',
};

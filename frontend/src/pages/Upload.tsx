/**
 * Bulk upload: drag-and-drop up to 20 .docx papers, choose the centre (when the user has more
 * than one) and optionally an ACTIVE formatting profile. Files upload two at a time with real
 * progress bars (XHR upload events), then each row follows its job live (GET /api/v1/jobs/{id}
 * every 2.5 s) until it is ready, needs review or failed. Validation and malware scanning happen
 * on the server; the client-side checks only save a round trip.
 * When the chosen profile has a confirmed header rule, staff type the header title (shared
 * default + per-file edit); it is sent as `header_title` and printed before "Page N of M".
 * Profiles come from GET /api/v1/profiles/active, which every uploader (teachers included)
 * may read. With one active profile it is preselected; with several, staff must choose one
 * (or the font-only baseline explicitly) before uploading.
 * When files are added the drop-zone icon gives a short bounce (anime.js nudge).
 */
import { useEffect, useRef, useState } from 'react';
import type { DragEvent } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, FileText, Info, Loader2, Trash2, UploadCloud, XCircle } from 'lucide-react';
import { ApiError, api, uploadWithProgress } from '../lib/api';
import type { ActiveProfile, Centre, Job } from '../lib/api';
import { bytes, isProcessing } from '../lib/format';
import { useSession } from '../lib/session';
import { Card, Field, PageHeader, StatusBadge } from '../components/ui';
import { nudge } from '../components/effects';

type Row = {
  key: string; file: File; state: 'ready' | 'uploading' | 'processing' | 'done' | 'error';
  progress: number; jobId?: string; job?: Job; error?: string; title?: string;
};
const MAX_MB = 20;
const BASELINE = 'baseline';
const MAX_FILES = 20;
const PARALLEL = 2;

export function UploadPage() {
  const { notify, refresh } = useSession();
  const [centres, setCentres] = useState<Centre[]>([]);
  const [profiles, setProfiles] = useState<{ id: string; name: string; header: boolean }[]>([]);
  const [title, setTitle] = useState('');
  const [centre, setCentre] = useState('');
  const [profile, setProfile] = useState('');
  const [rows, setRows] = useState<Row[]>([]);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const icon = useRef<HTMLSpanElement>(null);
  const rowsRef = useRef<Row[]>([]);
  rowsRef.current = rows;

  useEffect(() => {
    api<Centre[]>('/api/v1/centres').then((c) => { setCentres(c); if (c.length === 1) setCentre(c[0].id); }).catch(() => setCentres([]));
    api<ActiveProfile[]>('/api/v1/profiles/active').then((ps) => {
      setProfiles(ps.map((p) => ({ id: p.id, name: `${p.name} (v${p.version})`, header: p.header })));
      if (ps.length === 1) setProfile(ps[0].id);
    }).catch(() => setProfiles([]));
  }, []);

  // Follow accepted jobs until they settle.
  useEffect(() => {
    const watching = rows.filter((r) => r.state === 'processing' && r.jobId);
    if (!watching.length) return;
    const t = window.setInterval(async () => {
      for (const r of watching) {
        try {
          const job = await api<Job>(`/api/v1/jobs/${r.jobId}`);
          const settled = !isProcessing(job.status);
          update(r.key, { job, state: settled ? 'done' : 'processing' });
          if (settled) refresh();
        } catch { /* keep polling; transient */ }
      }
    }, 2500);
    return () => window.clearInterval(t);
  }, [rows, refresh]);

  function update(key: string, patch: Partial<Row>) {
    setRows((rs) => rs.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  }

  function pick(list: FileList | null) {
    if (!list) return;
    const chosen = Array.from(list);
    const bad = chosen.filter((f) => !f.name.toLowerCase().endsWith('.docx'));
    if (bad.length) notify('error', `Only Word .docx files are accepted (${bad.map((b) => b.name).join(', ')}).`);
    const big = chosen.filter((f) => f.size > MAX_MB * 1024 * 1024);
    if (big.length) notify('error', `Files over ${MAX_MB} MB are not accepted.`);
    const fresh = chosen.filter((f) => !bad.includes(f) && !big.includes(f))
      .map((file) => ({ key: `${file.name}-${file.size}-${Math.random()}`, file, state: 'ready' as const, progress: 0 }));
    if (fresh.length) nudge(icon.current);
    setRows((rs) => {
      const kept = rs.filter((r) => r.state !== 'done' && r.state !== 'error');
      const merged = [...kept, ...fresh];
      if (merged.length > MAX_FILES) notify('info', `Up to ${MAX_FILES} files at a time; extra files were left out.`);
      return merged.slice(0, MAX_FILES);
    });
  }

  async function uploadOne(row: Row) {
    update(row.key, { state: 'uploading', progress: 0 });
    const form = new FormData();
    form.append('file', row.file);
    if (centre) form.append('centre_id', centre);
    if (profile && profile !== BASELINE) form.append('profile_version_id', profile);
    const headerTitle = (row.title ?? title).trim();
    if (usesHeader && headerTitle) form.append('header_title', headerTitle);
    try {
      const r = await uploadWithProgress<{ job_id: string }>('/api/v1/jobs/upload', form, (p) => update(row.key, { progress: p }));
      update(row.key, { state: 'processing', progress: 1, jobId: r.job_id });
      return true;
    } catch (err) {
      update(row.key, { state: 'error', error: err instanceof ApiError ? err.message : 'Upload failed' });
      return false;
    }
  }

  async function start() {
    if (centres.length > 1 && !centre) { notify('error', 'Choose the exam centre for these papers.'); return; }
    if (profiles.length > 0 && !profile) { notify('error', 'Choose the formatting profile for these papers.'); return; }
    const pending = rowsRef.current.filter((r) => r.state === 'ready');
    if (!pending.length) return;
    setBusy(true);
    let ok = 0;
    let next = 0;
    async function worker() {
      while (next < pending.length) {
        const r = pending[next++];
        if (await uploadOne(r)) ok += 1;
      }
    }
    await Promise.all(Array.from({ length: Math.min(PARALLEL, pending.length) }, worker));
    setBusy(false);
    refresh();
    notify(ok === pending.length ? 'success' : 'error', `${ok} of ${pending.length} paper${pending.length === 1 ? '' : 's'} accepted. Formatting has started.`);
  }

  const usesHeader = profiles.some((p) => p.id === profile && p.header);
  const waiting = rows.filter((r) => r.state === 'ready').length;
  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files); };
  return (
    <>
      <PageHeader title="Upload papers" desc="Word (.docx) files up to 20 MB, up to 20 at a time. Each file is scanned for malware, stored encrypted, formatted with the approved rules and independently verified." />
      <div className="layout-2">
        <div>
          <Card>
            <div className={`dropzone ${drag ? 'drag' : ''} ${rows.length ? 'compact' : ''}`}
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
              onClick={() => input.current?.click()} role="button" tabIndex={0}
              onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()}>
              <span className="dz-icon" ref={icon}><UploadCloud size={26} aria-hidden /></span>
              <b>Drop .docx papers here</b>
              <span className="muted small">or <span style={{ color: 'var(--brand-600)', fontWeight: 600 }}>browse your computer</span> · up to {MAX_FILES} files, {MAX_MB} MB each</span>
              <input ref={input} type="file" accept=".docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document" multiple hidden
                onChange={(e) => { pick(e.target.files); e.target.value = ''; }} />
            </div>
          </Card>
          {rows.length > 0 && (
            <Card flush title={`${rows.length} file${rows.length === 1 ? '' : 's'}`}
              action={<span className="row">
                {!busy && rows.some((r) => r.state === 'done' || r.state === 'error') && <button className="btn btn-quiet btn-sm" onClick={() => setRows((rs) => rs.filter((r) => r.state !== 'done' && r.state !== 'error'))}>Clear finished</button>}
                <button className="btn btn-primary btn-sm" disabled={busy || !waiting} onClick={start}>{busy ? <><Loader2 size={14} className="spin" /> Uploading…</> : `Upload ${waiting || ''} and format`}</button>
              </span>}>
              <div>
                {rows.map((r) => <UploadRow key={r.key} row={r} headerTitle={usesHeader ? (r.title ?? title) : null}
                  onTitle={(t) => update(r.key, { title: t })}
                  onRemove={() => setRows((rs) => rs.filter((x) => x.key !== r.key))} />)}
              </div>
            </Card>
          )}
        </div>
        <div>
          <Card title="Options">
            <div className="form">
              <Field label="Exam centre" hint={centres.length > 1 ? 'Which centre these papers belong to.' : undefined}>
                <select value={centre} onChange={(e) => setCentre(e.target.value)} disabled={busy}>
                  {centres.length !== 1 && <option value="">Choose a centre…</option>}
                  {centres.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </Field>
              <Field label="Formatting profile" hint="Only approved and activated profiles are listed.">
                <select value={profile} onChange={(e) => setProfile(e.target.value)} disabled={busy}>
                  {profiles.length > 1 && <option value="">Choose a profile…</option>}
                  {profiles.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                  <option value={profiles.length ? BASELINE : ''}>Baseline only: Calibri 12 pt, no page layout</option>
                </select>
              </Field>
              {usesHeader && (
                <Field label="Header title" hint="Printed before “Page N of M” on every page, for example: Mid-Year Examination 2026-27 Geography Class V. You can change it per file. Leave it empty to keep the paper's own header.">
                  <input maxLength={120} value={title} disabled={busy} placeholder="Mid-Year Examination 2026-27 Subject Class"
                    onChange={(e) => setTitle(e.target.value)} />
                </Field>
              )}
            </div>
          </Card>
          <Card>
            <div className="alert alert-info"><Info size={16} /><span>The formatter never adds, removes, rewrites or reorders exam text. A paper is offered for download only after an independent check confirms the text is unchanged.</span></div>
          </Card>
        </div>
      </div>
    </>
  );
}

function UploadRow({ row, onRemove, headerTitle, onTitle }: {
  row: Row; onRemove: () => void; headerTitle: string | null; onTitle: (t: string) => void;
}) {
  const job = row.job;
  const status = row.state === 'ready' ? <span className="muted small">Ready to upload</span>
    : row.state === 'uploading' ? <span className="muted small">Uploading {Math.round(row.progress * 100)}%</span>
    : row.state === 'error' ? <span className="text-danger small">{row.error}</span>
    : job ? <StatusBadge status={job.status} release={job.release_status} /> : <span className="muted small">Scanning and formatting…</span>;
  const icon = row.state === 'error' ? <XCircle size={18} className="text-danger" />
    : row.state === 'done' && job?.status === 'complete' ? <CheckCircle2 size={18} className="text-success" />
    : <FileText size={17} />;
  const barClass = row.state === 'error' ? 'error' : row.state === 'done' ? 'done' : row.state === 'processing' ? 'indeterminate' : '';
  return (
    <div className="upload-item">
      <span className="file-icon">{icon}</span>
      <div style={{ minWidth: 0 }}>
        <div className="row-between"><b title={row.file.name}>{row.file.name}</b><span className="subtle small">{bytes(row.file.size)}</span></div>
        {row.state !== 'ready' && <div className={`progress-bar ${barClass}`}><span style={{ width: `${row.state === 'done' || row.state === 'error' ? 100 : Math.round(row.progress * 100)}%` }} /></div>}
        {headerTitle !== null && row.state === 'ready' && (
          <input className="input-sm" style={{ marginTop: 6, width: '100%' }} maxLength={120} value={headerTitle}
            aria-label={`Header title for ${row.file.name}`} placeholder="Header title for this paper"
            onChange={(e) => onTitle(e.target.value)} />
        )}
        {headerTitle !== null && row.state !== 'ready' && headerTitle.trim() && <div className="subtle small" style={{ marginTop: 4 }}>Header: {headerTitle.trim()}</div>}
        <div className="row" style={{ marginTop: 6 }}>{status}</div>
      </div>
      <span>
        {row.jobId ? <Link className="btn btn-ghost btn-sm" to={`/jobs/${row.jobId}`}>Open</Link>
          : row.state === 'ready' && <button className="icon-btn" aria-label={`Remove ${row.file.name}`} onClick={onRemove}><Trash2 size={16} /></button>}
      </span>
    </div>
  );
}

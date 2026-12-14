/**
 * Formatting profiles and the paper standard.
 *  - ProfilesPage: list profiles and versions; owners/admins create a profile (a DRAFT copy of
 *    the confirmed baseline, or of a built-in template made from the owner's own rule books),
 *    approve a draft, and activate an approved version. No rule values are invented here:
 *    templates come from GET /api/v1/profiles/templates and each layout rule shows its source.
 *  - StandardPage: what is confirmed today vs. what still needs the school's decision.
 */
import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError, api, post } from '../lib/api';
import type { Profile, ProfileLayout, ProfileRule, ProfileTemplate } from '../lib/api';
import { useSession } from '../lib/session';
import { Badge, Empty, ErrorState, Field, Loading, PageHeader } from '../components/ui';

export function ProfilesPage() {
  const { can, notify } = useSession();
  const [items, setItems] = useState<Profile[] | null>(null);
  const [error, setError] = useState('');
  const [name, setName] = useState('');
  const [templates, setTemplates] = useState<ProfileTemplate[]>([]);
  const [template, setTemplate] = useState('');

  const load = useCallback(() => {
    api<Profile[]>('/api/v1/profiles').then((p) => { setItems(p); setError(''); }).catch(() => setError('Could not load profiles.'));
  }, []);
  useEffect(load, [load]);
  useEffect(() => { api<ProfileTemplate[]>('/api/v1/profiles/templates').then(setTemplates).catch(() => setTemplates([])); }, []);

  async function create(e: FormEvent) {
    e.preventDefault();
    try {
      await post('/api/v1/profiles', template ? { name: name.trim(), template } : { name: name.trim() });
      setName('');
      notify('success', template ? 'Draft profile created from the template. Review it, then approve and activate.' : 'Draft profile created from the confirmed baseline.');
      load();
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Could not create the profile.');
    }
  }
  async function transition(versionId: string, verb: 'approve' | 'activate') {
    try {
      await post(`/api/v1/profiles/${versionId}/${verb}`);
      notify('success', verb === 'approve' ? 'Version approved. It can no longer be edited.' : 'Version activated for new uploads.');
      load();
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Action failed.');
    }
  }

  return (
    <>
      <PageHeader title="Formatting profiles" desc="Versioned rule sets. A version must be approved and then activated before it can be chosen for an upload; approved versions never change." />
      {can.manageProfiles && (
        <form className="panel inline-form" onSubmit={create}>
          <Field label="New profile name" hint="For example: Chemistry MCQ paper"><input required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Start from" hint={templates.find((t) => t.id === template)?.description || 'Calibri 12 pt for body and table text only.'}>
            <select value={template} onChange={(e) => setTemplate(e.target.value)}>
              <option value="">Confirmed baseline</option>
              {templates.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </Field>
          <button className="btn btn-primary">Create draft</button>
        </form>
      )}
      {error ? <ErrorState message={error} onRetry={load} /> : !items ? <Loading /> : items.length === 0 ? (
        <section className="panel"><Empty title="No profiles yet">Uploads use the built-in baseline (Calibri 12 pt for body and table text) until a profile is activated.</Empty></section>
      ) : items.map((p) => (
        <section className="panel" key={p.id}>
          <h2>{p.name}</h2>
          {p.versions.map((v) => (
            <div key={v.id} className="version">
              <div className="version-head">
                <b>Version {v.version}</b>
                <Badge tone={v.status === 'active' ? 'success' : v.status === 'approved' ? 'info' : v.status === 'draft' ? 'warning' : 'neutral'}>{v.status}</Badge>
                <span className="mono muted small" title={v.content_hash}>{v.content_hash.slice(0, 12)}</span>
                {can.manageProfiles && v.status === 'draft' && <button className="btn btn-ghost btn-sm" onClick={() => transition(v.id, 'approve')}>Approve</button>}
                {can.manageProfiles && v.status === 'approved' && <button className="btn btn-primary btn-sm" onClick={() => transition(v.id, 'activate')}>Activate</button>}
              </div>
              <RuleTable rules={v.rules} />
              {v.layout && <LayoutTable layout={v.layout} />}
            </div>
          ))}
        </section>
      ))}
    </>
  );
}

function RuleTable({ rules }: { rules: ProfileRule[] }) {
  return (
    <div className="table-wrap">
      <table className="table compact">
        <thead><tr><th>Rule</th><th>Applies to</th><th>Setting</th><th>State</th></tr></thead>
        <tbody>
          {rules.map((r) => (
            <tr key={r.id}>
              <td data-label="Rule">{r.description}</td>
              <td data-label="Applies to">{r.scope.parts.join(', ')}</td>
              <td data-label="Setting">{[r.run_properties.font, r.run_properties.size_pt ? `${r.run_properties.size_pt} pt` : ''].filter(Boolean).join(', ') || '—'}</td>
              <td data-label="State">{r.enabled ? <Badge tone="success">Applied</Badge> : <Badge tone="neutral">Needs confirmation</Badge>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const tw = (n?: number | null) => (n == null ? null : `${(n / 1440).toFixed(2)} in`);

function LayoutTable({ layout }: { layout: ProfileLayout }) {
  const rows: { name: string; setting: string; on: boolean; source?: string }[] = [];
  if (layout.page) {
    const p = layout.page;
    const size = p.width && p.height ? `${tw(p.width)} × ${tw(p.height)}` : 'kept';
    const m = (['top', 'bottom', 'left', 'right'] as const).filter((k) => p[k] != null).map((k) => `${k} ${tw(p[k])}`).join(', ');
    rows.push({ name: 'Page size and margins', setting: `${size}${m ? `; ${m}` : ''}; other margins kept`, on: p.enabled, source: p.source });
  }
  if (layout.header) {
    const h = layout.header;
    rows.push({ name: 'Header and page numbers', setting: `“${h.template.replace('{title}', 'title').replace('{PAGE}', 'N').replace('{TOTAL}', 'M')}”, ${h.font} ${h.size_pt} pt, numbering from ${h.page_start}${h.remove_footers ? ', no footer' : ''}`, on: h.enabled, source: h.source });
  }
  if (layout.math) {
    rows.push({ name: 'Equations', setting: `${layout.math.size_pt} pt, maths font kept`, on: layout.math.enabled, source: layout.math.source });
  }
  if (layout.marks) {
    rows.push({ name: 'Marks', setting: 'Flush right at the margin, e.g. [2]', on: layout.marks.enabled, source: layout.marks.source });
  }
  if (layout.keep) {
    rows.push({ name: 'Page flow', setting: 'Question line kept with its first answer lines', on: layout.keep.enabled, source: layout.keep.source });
  }
  if (layout.cleanup) {
    const c = layout.cleanup;
    const parts = [c.remove_highlight && 'highlights', c.remove_run_shading && 'shading', c.black_text && 'coloured text'].filter(Boolean).join(', ');
    rows.push({ name: 'Draft cleanup', setting: `Remove ${parts}${c.line_rule_auto ? '; write line rules' : ''}`, on: c.enabled, source: c.source });
  }
  return (
    <div className="table-wrap mt">
      <table className="table compact">
        <thead><tr><th>Layout rule</th><th>Setting</th><th>Source</th><th>State</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name}>
              <td data-label="Layout rule">{r.name}</td>
              <td data-label="Setting">{r.setting}</td>
              <td data-label="Source" className="muted small">{r.source || '—'}</td>
              <td data-label="State">{r.on ? <Badge tone="success">Applied</Badge> : <Badge tone="neutral">Needs confirmation</Badge>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const PENDING = [
  'Answer lines: dotted, by marks', 'MCQ option layout', 'Question numbering and indentation',
  'Section / subject page breaks',
  'Tables and pictures wider than the page', 'Urdu / right-to-left typography',
];

export function StandardPage() {
  return (
    <>
      <PageHeader title="Paper standard" desc="What the formatter is allowed to change today. Rules are added one paper type at a time, only after the school approves them." />
      <section className="panel">
        <h2>Confirmed</h2>
        <p><Badge tone="success">Applied</Badge> Confirmed baseline: Calibri, 12 pt for body and table text.</p>
        <p><Badge tone="info">Templates</Badge> Senior IX-XI, Junior I-VIII and Large print: Legal page, Calibri, one centred header “title Page N of M” numbered from 2 (M = the last page) and placed 0.55 in from the top with one line of space above the text, no footer, equations at 12 pt with the maths font kept, marks at the right margin, each question line kept on the same page as its first answer lines (never with a picture taller than 4.5 in, so no half-empty pages), highlights and coloured text removed. Large print keeps every size the teacher chose. A template applies only after a profile is created from it, approved and activated.</p>
        <p className="muted small">Urdu/Arabic text, equations and symbol characters are left untouched and reported.</p>
      </section>
      <section className="panel">
        <h2>Next to be built</h2>
        <p><Badge tone="warning">Needs confirmation</Badge> All other formatting rules remain unapproved. The formatter does not touch them yet:</p>
        <ul className="pending">{PENDING.map((p) => <li key={p}>{p}</li>)}</ul>
      </section>
      <section className="panel">
        <h2>Never changed</h2>
        <p className="muted">Question wording, answers, options, marks, numbering text, order of content, diagrams and tables. An independent checker compares every paragraph of the output with the original and blocks the download if anything differs.</p>
      </section>
    </>
  );
}

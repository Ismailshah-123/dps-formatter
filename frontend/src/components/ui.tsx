/**
 * Shared UI primitives for the design system in styles.css: page header with breadcrumbs,
 * badges, stat cards, skeleton loaders, empty/error states, pagination, a two-step confirm
 * button, modal dialog (focus-trapped, Esc to close), popover menu, toggle switch and avatar.
 * No component library: every control is small enough to audit.
 */
import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ChevronRight, Loader2, X } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { statusInfo } from '../lib/format';
import type { Tone } from '../lib/format';

export function PageHeader({ title, desc, action, crumbs }: {
  title: ReactNode; desc?: ReactNode; action?: ReactNode; crumbs?: { to?: string; label: string }[];
}) {
  return (
    <>
      {crumbs && (
        <nav className="crumbs" aria-label="Breadcrumb">
          {crumbs.map((c, i) => (
            <span key={i} className="row" style={{ gap: 6 }}>
              {c.to ? <Link to={c.to}>{c.label}</Link> : <span>{c.label}</span>}
              {i < crumbs.length - 1 && <ChevronRight size={13} aria-hidden />}
            </span>
          ))}
        </nav>
      )}
      <header className="page-header">
        <div style={{ minWidth: 0 }}>
          <h1>{title}</h1>
          {desc && <p>{desc}</p>}
        </div>
        {action && <div className="page-actions">{action}</div>}
      </header>
    </>
  );
}

export function Badge({ tone = 'neutral', children, plain }: { tone?: Tone; children: ReactNode; plain?: boolean }) {
  return <span className={`badge badge-${tone}${plain ? ' plain' : ''}`}>{children}</span>;
}

export function StatusBadge({ status, release }: { status: string; release?: string | null }) {
  if (status === 'complete' && release === 'pending') return <Badge tone="warning">Awaiting release</Badge>;
  if (status === 'complete' && release === 'rejected') return <Badge tone="danger">Not released</Badge>;
  const s = statusInfo(status);
  return <Badge tone={s.tone}>{s.label}</Badge>;
}

export function Card({ title, desc, action, children, flush, className = '' }: {
  title?: ReactNode; desc?: ReactNode; action?: ReactNode; children: ReactNode; flush?: boolean; className?: string;
}) {
  return (
    <section className={`card ${flush ? 'flush' : ''} ${className}`}>
      {(title || action) && (
        <div className="card-head">
          <div>{title && <h2>{title}</h2>}{desc && <p>{desc}</p>}</div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function StatCard({ label, value, foot, icon: Icon, tone = 'info', to }: {
  label: string; value: ReactNode; foot?: ReactNode; icon: LucideIcon; tone?: Tone; to?: string;
}) {
  const body = (
    <>
      <div className="stat-top"><span>{label}</span><span className={`stat-icon tone-bg-${tone}`}><Icon size={17} aria-hidden /></span></div>
      <div className="stat-value">{value}</div>
      {foot && <div className="stat-foot">{foot}</div>}
    </>
  );
  return to ? <Link className="stat" to={to}>{body}</Link> : <div className="stat">{body}</div>;
}

export function Skeleton({ width = '100%', height = 14 }: { width?: number | string; height?: number }) {
  return <span className="skeleton" style={{ width, height }} aria-hidden />;
}

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div className="skeleton-row" key={i}>
          <Skeleton width={34} height={34} />
          <div className="grow stack-sm"><Skeleton width="45%" /><Skeleton width="25%" height={11} /></div>
          <Skeleton width={80} height={22} />
        </div>
      ))}
    </div>
  );
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return <div className="state" role="status"><Loader2 className="spin" size={18} aria-hidden /> {label}</div>;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="state state-error" role="alert">
      <AlertTriangle size={18} aria-hidden />
      <span className="grow">{message}</span>
      {onRetry && <button className="btn btn-ghost btn-sm" onClick={onRetry}>Try again</button>}
    </div>
  );
}

export function Empty({ title, children, icon: Icon, action }: { title: string; children?: ReactNode; icon?: LucideIcon; action?: ReactNode }) {
  return (
    <div className="empty">
      {Icon && <div className="empty-icon"><Icon size={24} aria-hidden /></div>}
      <h3>{title}</h3>
      {children && <div className="empty-copy">{children}</div>}
      {action}
    </div>
  );
}

export function Pagination({ page, pages, total, onPage }: { page: number; pages: number; total?: number; onPage: (p: number) => void }) {
  if (pages <= 1 && total === undefined) return null;
  return (
    <nav className="pagination" aria-label="Pagination">
      <span className="muted">{total !== undefined ? `${total} result${total === 1 ? '' : 's'}` : ''}{pages > 1 ? ` · page ${page} of ${pages}` : ''}</span>
      {pages > 1 && (
        <span className="row">
          <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</button>
          <button className="btn btn-ghost btn-sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</button>
        </span>
      )}
    </nav>
  );
}

/** Destructive actions need a second click within 5 seconds; no blocking browser dialogs. */
export function ConfirmButton({ label, confirmLabel, onConfirm, className = 'btn btn-danger-ghost btn-sm', disabled, icon }: {
  label: string; confirmLabel: string; onConfirm: () => void; className?: string; disabled?: boolean; icon?: ReactNode;
}) {
  const [armed, setArmed] = useState(false);
  useEffect(() => {
    if (!armed) return;
    const t = window.setTimeout(() => setArmed(false), 5000);
    return () => window.clearTimeout(t);
  }, [armed]);
  return (
    <button type="button" className={armed ? 'btn btn-danger btn-sm' : className} disabled={disabled}
      onClick={() => (armed ? (setArmed(false), onConfirm()) : setArmed(true))}>
      {!armed && icon}{armed ? confirmLabel : label}
    </button>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}

export function Toggle({ checked, onChange, label, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; disabled?: boolean }) {
  return (
    <label className="switch">
      <input type="checkbox" role="switch" aria-label={label} checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span />
    </label>
  );
}

/** Modal dialog: Esc and backdrop close it, focus moves inside and is kept there. */
export function Dialog({ title, desc, onClose, children, footer, wide, className = '' }: {
  title?: ReactNode; desc?: ReactNode; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean; className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    const first = ref.current?.querySelector<HTMLElement>('input, select, textarea, button:not([data-close])');
    (first || ref.current)?.focus();
    function key(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
      if (e.key === 'Tab' && ref.current) {
        const items = Array.from(ref.current.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]), select, textarea'));
        if (!items.length) return;
        const [a, z] = [items[0], items[items.length - 1]];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
        else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
      }
    }
    document.addEventListener('keydown', key);
    return () => { document.removeEventListener('keydown', key); prev?.focus?.(); };
  }, [onClose]);
  return (
    <div className="dialog-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div ref={ref} className={`dialog ${wide ? 'dialog-wide' : ''} ${className}`} role="dialog" aria-modal="true" tabIndex={-1}>
        {title && (
          <header>
            <div><h2>{title}</h2>{desc && <p>{desc}</p>}</div>
            <button className="icon-btn" data-close aria-label="Close" onClick={onClose}><X size={18} /></button>
          </header>
        )}
        {children}
        {footer && <footer>{footer}</footer>}
      </div>
    </div>
  );
}

/** Click-outside / Esc aware popover anchored to its trigger. */
export function Popover({ trigger, children, className = '', align = 'right', label }: {
  trigger: (open: boolean, toggle: () => void) => ReactNode; children: (close: () => void) => ReactNode; className?: string; align?: 'left' | 'right'; label?: string;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const down = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', down);
    document.addEventListener('keydown', key);
    return () => { document.removeEventListener('mousedown', down); document.removeEventListener('keydown', key); };
  }, [open]);
  return (
    <div className="popover-wrap" ref={ref}>
      {trigger(open, () => setOpen((o) => !o))}
      {open && <div className={`popover ${align === 'left' ? 'left' : ''} ${className}`} role="menu" aria-label={label}>{children(() => setOpen(false))}</div>}
    </div>
  );
}

const AVATAR_COLOURS = ['#2453e0', '#0f8a5f', '#7c3aed', '#c2410c', '#0e7490', '#be185d', '#4d7c0f', '#1e40af'];
export function Avatar({ name, size }: { name: string; size?: 'lg' }) {
  const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join('') || '?';
  let h = 0;
  for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return <span className={`avatar ${size === 'lg' ? 'avatar-lg' : ''}`} style={{ background: AVATAR_COLOURS[h % AVATAR_COLOURS.length] }} aria-hidden>{initials}</span>;
}

export function BrandEmblem({ size = 40 }: { size?: number }) {
  return <img src="/dawood-emblem-scan.png" width={size} height={size} className="emblem" alt="Dawood Public School emblem" />;
}

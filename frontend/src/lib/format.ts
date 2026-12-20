/**
 * Display helpers: job status wording/tones, role names, dates and sizes.
 * Status wording is deliberately conservative: "Ready" means automated content checks passed,
 * never "100% unchanged"; staff must still open the file in Word before printing.
 */
import type { Role } from './api';

export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

const STATUS: Record<string, { label: string; tone: Tone }> = {
  uploaded: { label: 'Queued', tone: 'info' },
  scanning: { label: 'Processing', tone: 'info' },
  inspecting: { label: 'Processing', tone: 'info' },
  analyzing: { label: 'Processing', tone: 'info' },
  awaiting_review: { label: 'Awaiting review', tone: 'warning' },
  formatting: { label: 'Formatting', tone: 'info' },
  validating: { label: 'Verifying', tone: 'info' },
  awaiting_approval: { label: 'Awaiting approval', tone: 'warning' },
  complete: { label: 'Ready', tone: 'success' },
  needs_manual_review: { label: 'Needs review', tone: 'warning' },
  failed: { label: 'Failed', tone: 'danger' },
  expired: { label: 'Expired', tone: 'neutral' },
  deleted: { label: 'Deleted', tone: 'neutral' },
};

export const statusInfo = (s: string) => STATUS[s] || { label: s, tone: 'neutral' as Tone };
export const isProcessing = (s: string) =>
  ['uploaded', 'scanning', 'inspecting', 'analyzing', 'formatting', 'validating'].includes(s);

export const ROLE_LABELS: Record<Role, string> = {
  org_owner: 'Owner', org_admin: 'Administrator', centre_manager: 'Centre manager',
  formatter: 'Formatter', approver: 'Approver', teacher: 'Teacher', auditor: 'Auditor',
};
export const CENTRE_ROLES: Role[] = ['centre_manager', 'formatter', 'approver', 'teacher'];

export const REASONS: Record<string, string> = {
  PROFILE_INVALID: 'The formatting profile could not be loaded.',
  SOURCE_INTEGRITY_FAILED: 'The stored original failed its integrity check.',
  SOURCE_MISSING: 'The stored original is missing.',
  STALE_LEASE_EXPIRED: 'Processing stopped unexpectedly. An administrator can retry it, or upload the paper again.',
  QUEUE_DELIVERY_FAILED: 'The paper could not be passed to the formatting service. An administrator can retry it, or upload the paper again.',
  MAX_ATTEMPTS_EXCEEDED: 'The maximum number of processing attempts was reached.',
  PROCESSING_FAILED: 'The document could not be processed safely.',
  OPERATOR_RETRY: 'Queued again by an administrator.',
};

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export function relative(iso: string | null | undefined): string {
  if (!iso) return '—';
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (Math.abs(mins) < 1) return 'just now';
  if (mins < 0) {
    const ahead = -mins;
    return ahead < 60 ? `in ${ahead} min` : ahead < 2880 ? `in ${Math.round(ahead / 60)} h` : `in ${Math.round(ahead / 1440)} days`;
  }
  if (mins < 60) return `${mins} min ago`;
  if (mins < 2880) return `${Math.round(mins / 60)} h ago`;
  return `${Math.round(mins / 1440)} days ago`;
}

export function bytes(n: number | undefined): string {
  if (n === undefined) return '—';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export const shortHash = (h: string | null | undefined) => (h ? `${h.slice(0, 10)}…${h.slice(-6)}` : '—');

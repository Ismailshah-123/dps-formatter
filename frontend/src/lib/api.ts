/**
 * Typed client for the Exam Centre Formatter API.
 *
 * - Same-origin by default (VITE_API_BASE_URL empty): nginx / the Vite dev proxy forward /api.
 * - Sends cookies (credentials:'include'); the opaque session cookie is HttpOnly.
 * - Adds the X-CSRF-Token header (double-submit value from the exam_csrf cookie) on every
 *   state-changing request; the server compares it with the session's stored digest.
 * - 401 on an authenticated call dispatches `exam:session-expired` so the shell can return
 *   to sign-in. Error bodies are the server's safe envelope {error:{code,message,request_id}}.
 * Types mirror the backend responses in apps/api/app/api/routes/*.py.
 */
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

export class ApiError extends Error {
  status: number;
  code?: string;
  requestId?: string;
  constructor(message: string, status: number, code?: string, requestId?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

function cookie(name: string): string {
  const row = document.cookie.split('; ').find((x) => x.startsWith(`${name}=`));
  return row ? decodeURIComponent(row.split('=').slice(1).join('=')) : '';
}

const PUBLIC_AUTH = ['/api/v1/auth/login', '/api/v1/auth/bootstrap', '/api/v1/auth/activate'];

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const method = (init.method || 'GET').toUpperCase();
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = cookie('exam_csrf');
    if (csrf) headers.set('X-CSRF-Token', csrf);
  }
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers, credentials: 'include' });
  } catch {
    throw new ApiError('Cannot reach the server. Check your connection and try again.', 0, 'NETWORK_ERROR');
  }
  if (!response.ok) {
    let payload: { error?: { code?: string; message?: string; request_id?: string } } = {};
    try {
      payload = await response.json();
    } catch {
      /* non-JSON error body: fall through to a generic message */
    }
    const e = payload.error;
    if (response.status === 401 && !PUBLIC_AUTH.some((p) => path.startsWith(p))) {
      window.dispatchEvent(new CustomEvent('exam:session-expired'));
    }
    throw new ApiError(e?.message || `Request failed (${response.status})`, response.status, e?.code, e?.request_id);
  }
  return response;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await request(path, init);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const post = <T,>(path: string, body?: unknown) =>
  api<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });
export const patch = <T,>(path: string, body: unknown) =>
  api<T>(path, { method: 'PATCH', body: JSON.stringify(body) });
export const del = <T,>(path: string) => api<T>(path, { method: 'DELETE' });

/** Multipart upload with progress events (fetch has no upload progress). Same CSRF/cookie rules. */
export function uploadWithProgress<T>(path: string, form: FormData, onProgress: (fraction: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE}${path}`);
    xhr.withCredentials = true;
    const csrf = cookie('exam_csrf');
    if (csrf) xhr.setRequestHeader('X-CSRF-Token', csrf);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onerror = () => reject(new ApiError('Cannot reach the server. Check your connection and try again.', 0, 'NETWORK_ERROR'));
    xhr.onload = () => {
      let body: { error?: { code?: string; message?: string; request_id?: string } } & Record<string, unknown> = {};
      try { body = JSON.parse(xhr.responseText || '{}'); } catch { /* non-JSON */ }
      if (xhr.status >= 200 && xhr.status < 300) return resolve(body as T);
      if (xhr.status === 401) window.dispatchEvent(new CustomEvent('exam:session-expired'));
      const e = body.error;
      reject(new ApiError(e?.message || `Upload failed (${xhr.status})`, xhr.status, e?.code, e?.request_id));
    };
    xhr.send(form);
  });
}

/** Download a verified output as a file. The server re-checks the SHA-256 on every request. */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const response = await request(path);
  const blob = await response.blob();
  const disposition = response.headers.get('content-disposition') || '';
  const star = /filename\*=UTF-8''([^;]+)/i.exec(disposition);
  const plain = /filename="([^"]+)"/i.exec(disposition);
  const name = star ? decodeURIComponent(star[1]) : plain ? plain[1] : fallbackName;
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  // Keep the object URL alive briefly so every browser can finish the file hand-off.
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

// ---------------------------------------------------------------- response types
export type Role = 'org_owner' | 'org_admin' | 'centre_manager' | 'formatter' | 'approver' | 'teacher' | 'auditor';
export type Me = {
  user_id: string; tenant_id: string; email: string; display_name: string; roles: Role[];
  centre_ids: string[]; mfa_verified: boolean; mfa_setup_required: boolean;
  mfa_enabled?: boolean; email_notifications?: boolean; last_login_at?: string | null;
};
export type Organization = {
  id: string; name: string; slug: string; status: string; ai_mode: string; retention_hours: number;
  require_release_approval: boolean; email_enabled: boolean; email_domains?: string[];
};
export type ReleaseStatus = 'pending' | 'approved' | 'rejected' | null;
export type Notification = { id: string; kind: string; title: string; job_id: string | null; created_at: string; read: boolean };
export type NotificationList = { unread: number; items: Notification[] };
export type SessionInfo = { id: string; user_agent: string; created_at: string; last_seen_at: string | null; expires_at: string; current: boolean };
export type Centre = { id: string; name: string };
export type ReportCheck = { id: string; title: string; passed: boolean };
export type ReportFinding = { code: string; severity: 'info' | 'warning' | 'review'; count: number; explanation: string };
export type JobReport = {
  status: string; intake?: string; scanner_status?: string; size_bytes?: number; package_parts?: number;
  reason_code?: string | null; checks?: ReportCheck[]; check_count?: number; passed_check_count?: number;
  findings?: ReportFinding[]; block_count?: number; engine_version?: string;
  layout_changes?: Record<string, number>;
};
export type Job = {
  job_id: string; batch_id: string | null; centre_id: string | null; centre_name: string | null;
  uploaded_by: string | null; status: string; label: string; source_sha256: string | null;
  output_sha256: string | null; downloadable: boolean; verified: boolean; report: JobReport | null;
  created_at: string; expires_at: string | null; release_status: ReleaseStatus; released_at: string | null;
  release_note: string | null; can_release: boolean; can_delete: boolean;
  header_title?: string | null;
};
export type JobPage = { items: Job[]; page: number; page_size: number; total: number; pages: number };
export type JobSummary = {
  window_days: number; since: string; total: number; by_status: Record<string, number>;
  processing: number; ready: number; needs_attention: number; pending_release: number;
  trend: { date: string; count: number }[]; scope: 'organisation' | 'centre' | 'own';
};
export type Assignment = { role: Role; centre_id: string | null };
export type StaffUser = {
  id: string; email: string; display_name: string; status: 'invited' | 'active' | 'disabled';
  mfa_enabled: boolean; assignments: Assignment[]; activation_pending: boolean;
  activation_expires_at: string | null; last_login_at: string | null; created_at: string | null;
  activation_url?: string; email_sent?: boolean;
};
export type ProfileRule = {
  id: string; description: string; status: 'confirmed' | 'tbd'; enabled: boolean;
  scope: { parts: string[]; roles?: string[] | null }; run_properties: { font?: string | null; size_pt?: number | null };
};
type Gated = { status: 'confirmed' | 'tbd'; enabled: boolean; source?: string };
export type ProfileLayout = {
  page?: (Gated & { width?: number | null; height?: number | null; top?: number | null; bottom?: number | null;
    left?: number | null; right?: number | null; header?: number | null; footer?: number | null }) | null;
  header?: (Gated & { template: string; font: string; size_pt: number; bold: boolean; page_start: number;
    remove_footers: boolean; max_chars: number }) | null;
  math?: (Gated & { size_pt: number }) | null;
  marks?: Gated | null;
  keep?: Gated | null;
  cleanup?: (Gated & { remove_highlight: boolean; remove_run_shading: boolean; black_text: boolean; line_rule_auto: boolean; complex_script?: boolean }) | null;
  answer_lines?: (Gated & { lines_by_marks: Record<string, number>; extra_lines_per_mark: number; max_lines: number; leader: string; line_pitch: number }) | null;
  mcq?: Gated | null;
  fit?: Gated | null;
};
export type ProfileVersion = {
  id: string; version: number; status: string; content_hash: string; rules: ProfileRule[];
  layout?: ProfileLayout | null;
};
export type ProfileTemplate = { id: string; name: string; description: string };
/** An ACTIVE version any uploader may choose (GET /api/v1/profiles/active). */
export type ActiveProfile = { id: string; name: string; version: number; header: boolean };
export type Profile = { id: string; name: string; centre_id: string | null; versions: ProfileVersion[] };
export type AuditEvent = {
  id: number; action: string; actor: string; target_type: string | null; target_id: string | null;
  metadata: Record<string, unknown>; created_at: string;
};
export type AuditPage = { items: AuditEvent[]; next_before_id: number | null };

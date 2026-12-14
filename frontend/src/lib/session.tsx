/**
 * Session, toast and theme context for the signed-in workspace.
 * `can` mirrors the server permission matrix (apps/api/app/auth/access.py) for DISPLAY only:
 * hiding a button is a convenience, never a security boundary. The API enforces every rule.
 * Theme: "light" | "dark" | "system", stored in localStorage (no personal data).
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { CheckCircle2, Info, XCircle } from 'lucide-react';
import type { Me, Role } from './api';

const ADMIN: Role[] = ['org_owner', 'org_admin'];

export function permissions(me: Me) {
  const has = (roles: Role[]) => me.roles.some((r) => roles.includes(r));
  return {
    upload: has(['org_owner', 'org_admin', 'centre_manager', 'formatter', 'teacher']),
    viewJobs: has(['org_owner', 'org_admin', 'centre_manager', 'formatter', 'teacher', 'approver', 'auditor']),
    download: has(['org_owner', 'org_admin', 'centre_manager', 'formatter', 'teacher', 'approver']),
    release: has([...ADMIN, 'approver']),
    retry: has(ADMIN),
    manageStaff: has(ADMIN),
    manageCentres: has(ADMIN),
    manageProfiles: has(ADMIN),
    viewProfiles: has([...ADMIN, 'centre_manager']),
    viewAudit: has([...ADMIN, 'auditor']),
    owner: has(['org_owner']),
  };
}
export type Permissions = ReturnType<typeof permissions>;

export type Theme = 'light' | 'dark' | 'system';
function applyTheme(t: Theme) {
  const dark = t === 'dark' || (t === 'system' && window.matchMedia?.('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
}
export function useTheme(): [Theme, (t: Theme) => void] {
  const [theme, setTheme] = useState<Theme>(() => (localStorage.getItem('exam-theme') as Theme) || 'system');
  useEffect(() => {
    applyTheme(theme);
    localStorage.setItem('exam-theme', theme);
    if (theme !== 'system') return;
    const mq = window.matchMedia?.('(prefers-color-scheme: dark)');
    const fn = () => applyTheme('system');
    mq?.addEventListener?.('change', fn);
    return () => mq?.removeEventListener?.('change', fn);
  }, [theme]);
  return [theme, setTheme];
}
applyTheme((localStorage.getItem('exam-theme') as Theme) || 'system');

type Notice = { id: number; kind: 'success' | 'error' | 'info'; text: string };
type Ctx = {
  me: Me; can: Permissions; notify: (kind: Notice['kind'], text: string) => void; signOut: () => void;
  refreshMe: () => void; bump: number; refresh: () => void;
};

const SessionContext = createContext<Ctx | null>(null);
const ICONS = { success: CheckCircle2, error: XCircle, info: Info };

export function SessionProvider({ me, signOut, refreshMe, children }: { me: Me; signOut: () => void; refreshMe: () => void; children: ReactNode }) {
  const [notices, setNotices] = useState<Notice[]>([]);
  const [bump, setBump] = useState(0);
  const notify = useCallback((kind: Notice['kind'], text: string) => {
    const id = Date.now() + Math.random();
    setNotices((n) => [...n.slice(-2), { id, kind, text }]);
    window.setTimeout(() => setNotices((n) => n.filter((x) => x.id !== id)), kind === 'error' ? 9000 : 5000);
  }, []);
  const refresh = useCallback(() => setBump((b) => b + 1), []);
  const value = useMemo(() => ({ me, can: permissions(me), notify, signOut, refreshMe, bump, refresh }), [me, notify, signOut, refreshMe, bump, refresh]);
  return (
    <SessionContext.Provider value={value}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {notices.map((n) => {
          const Icon = ICONS[n.kind];
          return (
            <div key={n.id} className={`toast toast-${n.kind}`}>
              <Icon size={18} aria-hidden />
              <span>{n.text}</span>
              <button className="toast-close" aria-label="Dismiss" onClick={() => setNotices((x) => x.filter((y) => y.id !== n.id))}>×</button>
            </div>
          );
        })}
      </div>
    </SessionContext.Provider>
  );
}

export function useSession(): Ctx {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error('useSession must be used inside SessionProvider');
  return ctx;
}

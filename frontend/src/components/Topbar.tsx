/**
 * Top bar widgets: command palette (Ctrl/Cmd+K or "/"; jump to pages, run actions, search
 * papers by name via GET /api/v1/jobs?q=), notification bell (GET /api/v1/notifications,
 * polled every 30 s, mark read via POST /api/v1/notifications/read), theme menu and user menu.
 * Notification titles carry paper labels only, never exam text.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { KeyboardEvent as ReactKeyboardEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertTriangle, BadgeCheck, Bell, CheckCheck, CheckCircle2, ClipboardList, FileText, LayoutDashboard, LogOut,
  Monitor, Moon, ScrollText, Settings, SlidersHorizontal, Sun, UploadCloud, UserCircle, UserPlus, Users, XCircle,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { api, post } from '../lib/api';
import type { JobPage, NotificationList } from '../lib/api';
import { ROLE_LABELS, relative } from '../lib/format';
import { useSession, useTheme } from '../lib/session';
import type { Permissions, Theme } from '../lib/session';
import { Avatar, Dialog, Popover, StatusBadge } from './ui';

type Command = { id: string; label: string; hint?: string; icon: LucideIcon; to: string; group: string; show: (c: Permissions) => boolean };
const COMMANDS: Command[] = [
  { id: 'dash', label: 'Dashboard', icon: LayoutDashboard, to: '/', group: 'Pages', show: () => true },
  { id: 'upload', label: 'Upload papers', icon: UploadCloud, to: '/upload', group: 'Actions', show: (c) => c.upload },
  { id: 'papers', label: 'All papers', icon: FileText, to: '/jobs', group: 'Pages', show: (c) => c.viewJobs },
  { id: 'attention', label: 'Papers needing attention', icon: AlertTriangle, to: '/jobs?group=attention', group: 'Pages', show: (c) => c.viewJobs },
  { id: 'release', label: 'Release queue', icon: BadgeCheck, to: '/releases', group: 'Pages', show: (c) => c.release },
  { id: 'invite', label: 'Invite a staff member', icon: UserPlus, to: '/staff?invite=1', group: 'Actions', show: (c) => c.manageStaff },
  { id: 'staff', label: 'Staff & roles', icon: Users, to: '/staff', group: 'Pages', show: (c) => c.manageStaff },
  { id: 'profiles', label: 'Formatting profiles', icon: SlidersHorizontal, to: '/profiles', group: 'Pages', show: (c) => c.viewProfiles },
  { id: 'audit', label: 'Audit log', icon: ScrollText, to: '/audit', group: 'Pages', show: (c) => c.viewAudit },
  { id: 'settings', label: 'Organisation settings', icon: Settings, to: '/settings', group: 'Pages', show: () => true },
  { id: 'account', label: 'My account', hint: 'Password, sessions, notifications', icon: UserCircle, to: '/account', group: 'Pages', show: () => true },
  { id: 'standard', label: 'Paper standard', icon: ClipboardList, to: '/standard', group: 'Pages', show: () => true },
];

export function CommandPalette({ onClose, onGo }: { onClose: () => void; onGo: (to: string) => void }) {
  const { can } = useSession();
  const [q, setQ] = useState('');
  const [papers, setPapers] = useState<JobPage['items']>([]);
  const [active, setActive] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!can.viewJobs || q.trim().length < 2) { setPapers([]); return; }
    const t = window.setTimeout(() => {
      api<JobPage>(`/api/v1/jobs?page_size=6&q=${encodeURIComponent(q.trim())}`).then((r) => setPapers(r.items)).catch(() => setPapers([]));
    }, 180);
    return () => window.clearTimeout(t);
  }, [q, can.viewJobs]);

  const commands = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return COMMANDS.filter((c) => c.show(can) && (!needle || c.label.toLowerCase().includes(needle) || c.hint?.toLowerCase().includes(needle)));
  }, [q, can]);
  const items = [
    ...papers.map((p) => ({ key: `p-${p.job_id}`, to: `/jobs/${p.job_id}`, group: 'Papers', label: p.label, icon: FileText, extra: <StatusBadge status={p.status} release={p.release_status} /> })),
    ...commands.map((c) => ({ key: c.id, to: c.to, group: c.group, label: c.label, icon: c.icon, extra: c.hint ? <small>{c.hint}</small> : null })),
  ];
  useEffect(() => setActive(0), [q, papers.length]);
  useEffect(() => { listRef.current?.querySelector('.palette-item.active')?.scrollIntoView({ block: 'nearest' }); }, [active]);

  function key(e: ReactKeyboardEvent) {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, items.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === 'Enter' && items[active]) { e.preventDefault(); onGo(items[active].to); }
  }
  let lastGroup = '';
  return (
    <Dialog onClose={onClose} className="palette">
      <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={key} placeholder="Search papers by name, or jump to a page…"
        aria-label="Search" role="combobox" aria-expanded="true" aria-controls="palette-list" />
      <div className="palette-list" id="palette-list" role="listbox" ref={listRef}>
        {items.length === 0 && <div className="state">No matches for “{q}”.</div>}
        {items.map((it, i) => {
          const head = it.group !== lastGroup ? <div className="palette-group">{it.group}</div> : null;
          lastGroup = it.group;
          const Icon = it.icon;
          return (
            <div key={it.key}>
              {head}
              <div className={`palette-item ${i === active ? 'active' : ''}`} role="option" aria-selected={i === active}
                onMouseEnter={() => setActive(i)} onClick={() => onGo(it.to)}>
                <Icon size={16} aria-hidden /><span className="grow">{it.label}</span>{it.extra}
              </div>
            </div>
          );
        })}
      </div>
      <div className="palette-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> move</span><span><kbd>Enter</kbd> open</span><span><kbd>Esc</kbd> close</span></div>
    </Dialog>
  );
}

const N_ICON: Record<string, { icon: LucideIcon; tone: string }> = {
  'job.ready': { icon: CheckCircle2, tone: 'success' },
  'job.ready_pending_release': { icon: BadgeCheck, tone: 'info' },
  'job.needs_review': { icon: AlertTriangle, tone: 'warning' },
  'job.failed': { icon: XCircle, tone: 'danger' },
  'release.pending': { icon: BadgeCheck, tone: 'warning' },
  'release.approved': { icon: CheckCircle2, tone: 'success' },
  'release.rejected': { icon: XCircle, tone: 'danger' },
};

export function NotificationBell() {
  const { bump, refresh } = useSession();
  const [data, setData] = useState<NotificationList>({ unread: 0, items: [] });
  const load = useCallback(() => { api<NotificationList>('/api/v1/notifications?limit=15').then(setData).catch(() => undefined); }, []);
  useEffect(() => {
    load();
    const t = window.setInterval(load, 30000);
    return () => window.clearInterval(t);
  }, [load, bump]);
  const prevUnread = useRef(data.unread);
  useEffect(() => {
    // A new notice usually means a paper changed state: let open pages reload their data.
    if (data.unread > prevUnread.current) refresh();
    prevUnread.current = data.unread;
  }, [data.unread, refresh]);

  async function markAll() {
    await post('/api/v1/notifications/read', { all: true }).catch(() => undefined);
    load();
  }
  async function open(id: string, read: boolean) {
    if (!read) await post('/api/v1/notifications/read', { ids: [id] }).catch(() => undefined);
    load();
  }
  return (
    <Popover label="Notifications" className="notif-panel" trigger={(_o, toggle) => (
      <button className="icon-btn" aria-label={`Notifications${data.unread ? `, ${data.unread} unread` : ''}`} onClick={toggle}>
        <Bell size={19} />{data.unread > 0 && <span className="dot">{data.unread > 9 ? '9+' : data.unread}</span>}
      </button>
    )}>
      {(close) => (
        <>
          <header>
            <b>Notifications</b>
            {data.unread > 0 && <button className="btn btn-quiet btn-sm" onClick={markAll}><CheckCheck size={15} /> Mark all read</button>}
          </header>
          <div className="notif-list">
            {data.items.length === 0 && <div className="state small">You are all caught up. Paper and release updates appear here.</div>}
            {data.items.map((n) => {
              const meta = N_ICON[n.kind] || { icon: Bell, tone: 'neutral' };
              const Icon = meta.icon;
              return (
                <Link key={n.id} to={n.job_id ? `/jobs/${n.job_id}` : '/'} className={`notif ${n.read ? '' : 'unread'}`}
                  onClick={() => { void open(n.id, n.read); close(); }}>
                  <span className={`notif-icon tone-bg-${meta.tone}`}><Icon size={16} aria-hidden /></span>
                  <span className="grow">{n.title}<small>{relative(n.created_at)}</small></span>
                </Link>
              );
            })}
          </div>
        </>
      )}
    </Popover>
  );
}

const THEMES: { id: Theme; label: string; icon: LucideIcon }[] = [
  { id: 'light', label: 'Light', icon: Sun }, { id: 'dark', label: 'Dark', icon: Moon }, { id: 'system', label: 'Match device', icon: Monitor },
];
export function ThemeMenu() {
  const [theme, setTheme] = useTheme();
  const Current = THEMES.find((t) => t.id === theme)?.icon || Monitor;
  return (
    <Popover label="Theme" trigger={(_o, toggle) => <button className="icon-btn" aria-label="Change theme" onClick={toggle}><Current size={18} /></button>}>
      {(close) => THEMES.map(({ id, label, icon: Icon }) => (
        <button key={id} className="menu-item" role="menuitemradio" aria-checked={theme === id} onClick={() => { setTheme(id); close(); }}>
          <Icon size={16} /> {label}{theme === id && <span className="grow" style={{ textAlign: 'right' }}>✓</span>}
        </button>
      ))}
    </Popover>
  );
}

export function UserMenu() {
  const { me, signOut, notify } = useSession();
  const navigate = useNavigate();
  async function logout() {
    try {
      await post('/api/v1/auth/logout');
    } catch {
      notify('info', 'Signed out locally; the server session may already have ended.');
    }
    navigate('/');
    signOut();
  }
  const roleText = me.roles.map((r) => ROLE_LABELS[r]).join(', ');
  return (
    <Popover label="Account" trigger={(_o, toggle) => (
      <button className="user-trigger" onClick={toggle} aria-label="Account menu">
        <Avatar name={me.display_name} />
        <span className="who"><b>{me.display_name}</b><small>{roleText}</small></span>
      </button>
    )}>
      {(close) => (
        <>
          <div className="menu-head"><b>{me.display_name}</b><small>{me.email}</small></div>
          <div className="menu-sep" />
          <Link className="menu-item" to="/account" onClick={close}><UserCircle size={16} /> My account</Link>
          <Link className="menu-item" to="/settings" onClick={close}><Settings size={16} /> Organisation settings</Link>
          <div className="menu-sep" />
          <button className="menu-item danger" onClick={() => { close(); void logout(); }}><LogOut size={16} /> Sign out</button>
        </>
      )}
    </Popover>
  );
}

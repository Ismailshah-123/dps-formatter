/**
 * Application shell: resolves the session (/api/v1/auth/me), shows sign-in / first-time setup /
 * account activation when signed out, forces MFA enrolment for owners and administrators, and
 * renders the role-aware workspace:
 *   sidebar (grouped navigation, organisation chip, release-queue count)
 *   top bar (command palette Ctrl/Cmd+K with paper search, notifications, theme, user menu)
 * Routes: "/" dashboard · "/upload" · "/jobs" · "/jobs/:id" · "/releases" · "/staff"
 *   · "/profiles" · "/standard" · "/audit" · "/settings" · "/account" · "/activate" (public)
 * Navigation hides areas a role cannot use; the API still enforces every permission.
 * Pages change with a short fade-and-lift (PageTransition; skipped when the OS asks to reduce motion).
 */
import { useCallback, useEffect, useState } from 'react';
import { NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import {
  BadgeCheck, ClipboardList, FileText, LayoutDashboard, Lock, Menu, ScrollText, Search, Settings, ShieldCheck,
  SlidersHorizontal, UploadCloud, Users, X,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { api } from './lib/api';
import type { JobSummary, Me, Organization } from './lib/api';
import { SessionProvider, useSession } from './lib/session';
import type { Permissions } from './lib/session';
import { BrandEmblem, Empty } from './components/ui';
import { PageTransition } from './components/motion';
import { CommandPalette, NotificationBell, ThemeMenu, UserMenu } from './components/Topbar';
import { ActivatePage, AuthScreen, MfaEnrolment } from './pages/Auth';
import { Dashboard } from './pages/Dashboard';
import { UploadPage } from './pages/Upload';
import { JobsPage } from './pages/Jobs';
import { JobDetailPage } from './pages/JobDetail';
import { ReleasesPage } from './pages/Releases';
import { StaffPage } from './pages/Staff';
import { ProfilesPage, StandardPage } from './pages/Profiles';
import { AuditPage } from './pages/Audit';
import { SettingsPage } from './pages/Settings';
import { AccountPage } from './pages/Account';

type NavItem = { to: string; label: string; icon: LucideIcon; show: (c: Permissions) => boolean; count?: 'release' };
const NAV: { title: string; items: NavItem[] }[] = [
  { title: 'Workspace', items: [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, show: () => true },
    { to: '/upload', label: 'Upload papers', icon: UploadCloud, show: (c) => c.upload },
    { to: '/jobs', label: 'Papers', icon: FileText, show: (c) => c.viewJobs },
    { to: '/releases', label: 'Release queue', icon: BadgeCheck, show: (c) => c.release, count: 'release' },
  ] },
  { title: 'Administration', items: [
    { to: '/staff', label: 'Staff & roles', icon: Users, show: (c) => c.manageStaff },
    { to: '/profiles', label: 'Formatting profiles', icon: SlidersHorizontal, show: (c) => c.viewProfiles },
    { to: '/audit', label: 'Audit log', icon: ScrollText, show: (c) => c.viewAudit },
    { to: '/settings', label: 'Organisation settings', icon: Settings, show: () => true },
  ] },
  { title: 'Help', items: [
    { to: '/standard', label: 'Paper standard', icon: ClipboardList, show: () => true },
  ] },
];

export default function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [checking, setChecking] = useState(true);
  const location = useLocation();

  const refresh = useCallback(async () => {
    try {
      setMe(await api<Me>('/api/v1/auth/me'));
    } catch {
      setMe(null);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const expired = () => setMe(null);
    window.addEventListener('exam:session-expired', expired);
    return () => window.removeEventListener('exam:session-expired', expired);
  }, [refresh]);

  const signOut = useCallback(() => setMe(null), []);
  const refreshMe = useCallback(() => { void refresh(); }, [refresh]);

  if (location.pathname === '/activate') return <ActivatePage />;
  if (checking) return <div className="center-screen"><div className="row muted"><BrandEmblem size={36} /> Loading your workspace…</div></div>;
  if (!me) return <AuthScreen onSignedIn={() => void refresh()} />;
  if (me.mfa_setup_required) return <MfaEnrolment me={me} onDone={() => void refresh()} onSignOut={signOut} />;
  return (
    <SessionProvider me={me} signOut={signOut} refreshMe={refreshMe}>
      <Workspace />
    </SessionProvider>
  );
}

function Forbidden() {
  return (
    <section className="card">
      <Empty icon={Lock} title="Access restricted">
        Your role does not include this area. Ask an organisation administrator if you need access.
      </Empty>
    </section>
  );
}

function Workspace() {
  const { can, bump } = useSession();
  const [menuOpen, setMenuOpen] = useState(false);
  const [palette, setPalette] = useState(false);
  const [org, setOrg] = useState<Organization | null>(null);
  const [pending, setPending] = useState(0);
  const location = useLocation();
  const navigate = useNavigate();
  useEffect(() => setMenuOpen(false), [location.pathname]);
  useEffect(() => { api<Organization>('/api/v1/organization').then(setOrg).catch(() => setOrg(null)); }, [bump]);
  useEffect(() => {
    if (!can.release) return;
    const load = () => api<JobSummary>('/api/v1/jobs/summary?days=365').then((s) => setPending(s.pending_release)).catch(() => undefined);
    load();
    const t = window.setInterval(load, 30000);
    return () => window.clearInterval(t);
  }, [can.release, bump, location.pathname]);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette((p) => !p); }
      else if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement).tagName)) { e.preventDefault(); setPalette(true); }
    }
    document.addEventListener('keydown', key);
    return () => document.removeEventListener('keydown', key);
  }, []);

  const guard = (allowed: boolean, el: JSX.Element) => (allowed ? el : <Forbidden />);
  return (
    <div className="shell">
      <a className="skip-link" href="#main">Skip to content</a>
      <aside className={`sidebar ${menuOpen ? 'open' : ''}`} aria-label="Main navigation">
        <div className="brand">
          <BrandEmblem size={36} />
          <div>
            <b>Exam Centre Formatter</b>
            <small>Dawood Public School</small>
          </div>
          <button className="icon-btn only-mobile" aria-label="Close menu" onClick={() => setMenuOpen(false)}><X size={18} /></button>
        </div>
        {org && (
          <div className="org-chip" title={`Organisation code: ${org.slug}`}>
            <span className="grow"><b>{org.name}</b><small>Code: {org.slug}</small></span>
          </div>
        )}
        {NAV.map((section) => {
          const items = section.items.filter((n) => n.show(can));
          if (!items.length) return null;
          return (
            <nav className="nav-section" key={section.title} aria-label={section.title}>
              <div className="nav-title">{section.title}</div>
              {items.map(({ to, label, icon: Icon, count }) => (
                <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                  <Icon size={17} aria-hidden /> <span>{label}</span>
                  {count === 'release' && pending > 0 && <span className="count" aria-label={`${pending} waiting`}>{pending}</span>}
                </NavLink>
              ))}
            </nav>
          );
        })}
        <div className="sidebar-foot">
          <div className="trust-note">
            <ShieldCheck size={15} aria-hidden />
            <span>Exam text is never changed. Downloads open only after independent verification passes.</span>
          </div>
        </div>
      </aside>
      {menuOpen && <div className="scrim" onClick={() => setMenuOpen(false)} />}
      <div className="main">
        <header className="topbar">
          <button className="icon-btn only-mobile" aria-label="Open menu" onClick={() => setMenuOpen(true)}><Menu size={20} /></button>
          <button className="search-trigger" onClick={() => setPalette(true)} aria-label="Search papers and pages">
            <Search size={16} aria-hidden /><span className="label">Search papers, pages, actions…</span><kbd>Ctrl K</kbd>
          </button>
          <div className="topbar-spacer" />
          <ThemeMenu />
          <NotificationBell />
          <UserMenu />
        </header>
        <main className="content" id="main">
          <PageTransition id={location.pathname}>
          <Routes location={location}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/upload" element={guard(can.upload, <UploadPage />)} />
            <Route path="/jobs" element={guard(can.viewJobs, <JobsPage />)} />
            <Route path="/jobs/:id" element={guard(can.viewJobs, <JobDetailPage />)} />
            <Route path="/releases" element={guard(can.release, <ReleasesPage />)} />
            <Route path="/staff" element={guard(can.manageStaff, <StaffPage />)} />
            <Route path="/profiles" element={guard(can.viewProfiles, <ProfilesPage />)} />
            <Route path="/standard" element={<StandardPage />} />
            <Route path="/audit" element={guard(can.viewAudit, <AuditPage />)} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/account" element={<AccountPage />} />
            <Route path="*" element={<section className="card"><Empty icon={Search} title="Page not found">The page you opened does not exist.</Empty></section>} />
          </Routes>
          </PageTransition>
        </main>
      </div>
      {palette && <CommandPalette onClose={() => setPalette(false)} onGo={(to) => { setPalette(false); navigate(to); }} />}
    </div>
  );
}

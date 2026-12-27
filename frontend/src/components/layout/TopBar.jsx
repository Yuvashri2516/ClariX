import React, { useEffect, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useClariX } from '../../context/ClariXContext.jsx';
import { useTheme } from '../../context/ThemeContext.jsx';
import { ROLE_LABELS } from '../../data/mockData.js';
import { MenuIcon, SearchIcon, BellIcon, SunIcon, MoonIcon } from '../common/Icons.jsx';
import StatusBadge from '../common/StatusBadge.jsx';

const SECTION_TITLES = {
  overview: 'Overview',
  'new-request': 'New service request',
  requests: 'Requests',
  receipt: 'Intent receipt',
  versions: 'Version comparison',
  commitments: 'Commitments & outcomes',
  verify: 'Action verification',
  conversation: 'Client conversation',
  replay: 'Decision replay',
  'what-if': 'What-if simulation',
  policies: 'Policies',
  audit: 'Audit log',
  settings: 'Workspace settings',
};

export default function TopBar() {
  const { user, isDemoMode } = useAuth();
  const {
    activeSection,
    globalSearch,
    setGlobalSearch,
    setMobileMenuOpen,
    notifications,
    markAllRead,
    markRead,
    setSelectedCaseId,
    setActiveSection,
    derivedMetrics,
  } = useClariX();
  const { isDark, toggleTheme } = useTheme();

  const [openNotif, setOpenNotif] = useState(false);
  const popRef = useRef(null);

  useEffect(() => {
    const onDoc = (e) => {
      if (popRef.current && !popRef.current.contains(e.target)) setOpenNotif(false);
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, []);

  const roleLabel = ROLE_LABELS[user?.role] || 'Workspace';
  const sectionLabel =
    activeSection === 'overview' && user?.role === 'support_agent'
      ? 'Work queue'
      : activeSection === 'overview' && user?.role === 'reviewer'
        ? 'Review queue'
        : activeSection === 'overview' && user?.role === 'company_admin'
          ? 'Analytics'
          : SECTION_TITLES[activeSection] || 'Workspace';

  return (
    <header className="sticky top-0 z-10 h-14 bg-cx-surface border-b border-cx-border px-4 md:px-6 flex items-center justify-between gap-4">
      {/* Left: mobile menu + breadcrumb */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          className="lg:hidden cx-btn-ghost p-1.5"
          aria-label="Open navigation"
        >
          <MenuIcon className="w-4 h-4" />
        </button>

        <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-[13px] min-w-0">
          <span className="text-cx-muted hidden sm:inline truncate">{roleLabel}</span>
          <span className="text-cx-muted hidden sm:inline">/</span>
          <span className="font-medium text-cx-primary truncate">{sectionLabel}</span>
          {isDemoMode && (
            <span className="hidden md:inline-flex items-center ml-2 rounded px-1.5 py-0.5 text-[10.5px] font-medium bg-cx-subtle border border-cx-border text-cx-secondary">
              Isolated demo data
            </span>
          )}
        </nav>
      </div>

      {/* Right: search, theme, notifications */}
      <div className="flex items-center gap-2">
        <div className="relative hidden md:block">
          <SearchIcon className="w-3.5 h-3.5 text-cx-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
            placeholder="Search cases, projects..."
            className="cx-input w-56 xl:w-64 pl-8 pr-3 py-1.5 text-[13px]"
          />
        </div>

        <button
          type="button"
          onClick={toggleTheme}
          className="cx-btn-ghost p-2"
          title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
          aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
        >
          {isDark ? <SunIcon className="w-4 h-4" /> : <MoonIcon className="w-4 h-4" />}
        </button>

        <div className="relative" ref={popRef}>
          <button
            type="button"
            onClick={() => setOpenNotif((o) => !o)}
            className="cx-btn-ghost relative p-2"
            aria-label="Notifications"
          >
            <BellIcon className="w-4 h-4" />
            {derivedMetrics.unreadCount > 0 && (
              <span
                className="absolute top-1.5 right-1.5 h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: 'var(--status-blocked)' }}
              />
            )}
          </button>

          {openNotif && (
            <div className="absolute right-0 mt-2 w-80 cx-panel shadow-cx-md p-2 z-50 animate-fade-in">
              <div className="flex items-center justify-between px-2.5 py-2 border-b border-cx-border">
                <span className="text-xs font-semibold text-cx-primary">Notifications</span>
                <button
                  type="button"
                  onClick={markAllRead}
                  className="text-[11px] font-medium text-cx-accent hover:underline"
                >
                  Mark all read
                </button>
              </div>
              <div className="max-h-72 overflow-y-auto divide-y divide-cx-border">
                {notifications.map((n) => (
                  <button
                    key={n.id}
                    type="button"
                    onClick={() => {
                      markRead(n.id);
                      if (n.caseId) {
                        setSelectedCaseId(n.caseId);
                        setActiveSection(user?.role === 'client' ? 'receipt' : 'verify');
                      }
                      setOpenNotif(false);
                    }}
                    className={`w-full text-left px-2.5 py-2.5 hover:bg-cx-hover transition-colors ${
                      n.read ? 'opacity-75' : ''
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <StatusBadge status={n.status} size="sm" />
                      <span className="cx-mono text-[10.5px] text-cx-muted">{n.time}</span>
                    </div>
                    <p className="text-xs font-medium text-cx-primary">{n.title}</p>
                    <p className="text-[11.5px] text-cx-secondary mt-0.5 leading-snug">{n.body}</p>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

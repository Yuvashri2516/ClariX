import React from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useClariX } from '../../context/ClariXContext.jsx';
import { ROLE_LABELS } from '../../data/mockData.js';
import ClariXLogo from '../brand/ClariXLogo.jsx';
import {
  HomeIcon,
  PlusIcon,
  FileTextIcon,
  GitCompareIcon,
  CheckSquareIcon,
  InboxIcon,
  MessageSquareIcon,
  ClipboardCheckIcon,
  HistoryIcon,
  SlidersIcon,
  BarChartIcon,
  ShieldIcon,
  SettingsIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  XIcon,
  LogOutIcon,
} from '../common/Icons.jsx';

/**
 * Role-aware navigation structure.
 * Backend permissions remain authoritative; UI strictly shows only permitted sections.
 */
const NAV_BY_ROLE = {
  client: [
    {
      group: 'Workspace',
      items: [
        { id: 'overview', label: 'Overview', Icon: HomeIcon },
        { id: 'new-request', label: 'New request', Icon: PlusIcon },
        { id: 'requests', label: 'Requests', Icon: InboxIcon },
      ],
    },
    {
      group: 'Verification',
      items: [
        { id: 'receipt', label: 'Intent receipt', Icon: FileTextIcon },
        { id: 'versions', label: 'Version comparison', Icon: GitCompareIcon },
        { id: 'commitments', label: 'Commitments & outcomes', Icon: CheckSquareIcon },
      ],
    },
  ],
  support_agent: [
    {
      group: 'Operations',
      items: [
        { id: 'overview', label: 'Work queue', Icon: InboxIcon },
        { id: 'verify', label: 'Action verification', Icon: ClipboardCheckIcon },
        { id: 'conversation', label: 'Client conversation', Icon: MessageSquareIcon },
      ],
    },
    {
      group: 'Assurance',
      items: [
        { id: 'commitments', label: 'Commitments & outcomes', Icon: CheckSquareIcon },
        { id: 'replay', label: 'Decision replay', Icon: HistoryIcon },
        { id: 'what-if', label: 'What-if simulation', Icon: SlidersIcon },
      ],
    },
  ],
  reviewer: [
    {
      group: 'Review',
      items: [
        { id: 'overview', label: 'Review queue', Icon: ClipboardCheckIcon },
        { id: 'verify', label: 'Action verification', Icon: FileTextIcon },
        { id: 'replay', label: 'Decision replay', Icon: HistoryIcon },
      ],
    },
    {
      group: 'Governance',
      items: [
        { id: 'policies', label: 'Policy checks', Icon: ShieldIcon },
        { id: 'audit', label: 'Audit log', Icon: InboxIcon },
      ],
    },
  ],
  company_admin: [
    {
      group: 'Overview',
      items: [
        { id: 'overview', label: 'Analytics', Icon: BarChartIcon },
        { id: 'audit', label: 'Audit log', Icon: InboxIcon },
      ],
    },
    {
      group: 'Governance',
      items: [
        { id: 'policies', label: 'Policies', Icon: ShieldIcon },
        { id: 'verify', label: 'Inspect cases', Icon: ClipboardCheckIcon },
        { id: 'settings', label: 'Workspace settings', Icon: SettingsIcon },
      ],
    },
  ],
};

export default function Sidebar() {
  const { user, isDemoMode, switchDemoRole, signOut } = useAuth();
  const {
    activeSection,
    setActiveSection,
    sidebarCollapsed,
    setSidebarCollapsed,
    mobileMenuOpen,
    setMobileMenuOpen,
    derivedMetrics,
  } = useClariX();

  const role = user?.role || 'support_agent';
  const groups = NAV_BY_ROLE[role] || NAV_BY_ROLE.support_agent;

  const renderContent = (isMobile = false) => {
    const collapsed = sidebarCollapsed && !isMobile;

    return (
      <div className="flex h-full flex-col bg-cx-surface">
        {/* Brand area */}
        <div className="flex items-center justify-between h-14 px-3.5 border-b border-cx-border shrink-0">
          <button
            type="button"
            onClick={() => {
              setActiveSection('overview');
              setMobileMenuOpen(false);
            }}
            className="flex items-center gap-2 min-w-0"
            title="ClariX home"
          >
            <ClariXLogo size={24} compact={collapsed} wordmarkClassName="text-[16px]" />
          </button>
          {isMobile ? (
            <button
              type="button"
              onClick={() => setMobileMenuOpen(false)}
              className="cx-btn-ghost p-1"
              aria-label="Close navigation"
            >
              <XIcon className="w-4 h-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setSidebarCollapsed((c) => !c)}
              className="hidden lg:inline-flex cx-btn-ghost p-1"
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              {collapsed ? (
                <ChevronRightIcon className="w-4 h-4" />
              ) : (
                <ChevronLeftIcon className="w-4 h-4" />
              )}
            </button>
          )}
        </div>

        {/* Organization & Role header */}
        {!collapsed && (
          <div className="px-3.5 py-3 border-b border-cx-border">
            <p className="text-[12.5px] font-medium text-cx-primary truncate">
              {user?.organization || 'ClariX Workspace'}
            </p>
            <div className="flex items-center gap-1.5 mt-0.5">
              <span className="text-[11.5px] text-cx-secondary">{ROLE_LABELS[role]}</span>
              {isDemoMode && (
                <span className="text-[10.5px] font-medium px-1.5 py-0.2 rounded bg-cx-subtle border border-cx-border text-cx-muted">
                  Demo
                </span>
              )}
            </div>
          </div>
        )}

        {/* Navigation groups */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-5" aria-label="Primary navigation">
          {groups.map((grp) => (
            <div key={grp.group}>
              {!collapsed && (
                <p className="px-2 pb-1.5 text-[11px] font-medium text-cx-muted">
                  {grp.group}
                </p>
              )}
              <div className="space-y-0.5">
                {grp.items.map(({ id, label, Icon }) => {
                  const active = activeSection === id;
                  const badgeCount =
                    id === 'overview' && role === 'reviewer'
                      ? derivedMetrics.reviewQueue
                      : id === 'overview' && role === 'support_agent'
                        ? derivedMetrics.decisionCounts.BLOCK
                        : 0;

                  return (
                    <button
                      key={id}
                      type="button"
                      title={collapsed ? label : undefined}
                      onClick={() => {
                        setActiveSection(id);
                        setMobileMenuOpen(false);
                      }}
                      className={`w-full flex items-center gap-2.5 rounded-cx-sm px-2.5 py-1.5 text-[13px] transition-colors ${
                        active
                          ? 'bg-cx-accent-soft text-cx-accent font-medium'
                          : 'text-cx-secondary hover:bg-cx-hover hover:text-cx-primary font-normal'
                      } ${collapsed ? 'justify-center px-1.5' : ''}`}
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {!collapsed && <span className="truncate flex-1 text-left">{label}</span>}
                      {!collapsed && badgeCount > 0 && (
                        <span className="cx-mono text-[11px] font-medium text-cx-muted">
                          {badgeCount}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Isolated DEMO-ONLY role switcher (never rendered for real auth sessions) */}
        {isDemoMode && !collapsed && (
          <div className="px-3 py-3 border-t border-cx-border bg-cx-subtle/60">
            <label htmlFor="demo-role-switch" className="block text-[11px] font-medium text-cx-muted mb-1.5">
              Demo view (isolated)
            </label>
            <select
              id="demo-role-switch"
              value={role}
              onChange={(e) => {
                switchDemoRole(e.target.value);
                setActiveSection('overview');
              }}
              className="cx-input w-full px-2.5 py-1.5 text-xs"
            >
              <option value="client">Client</option>
              <option value="support_agent">Support Agent</option>
              <option value="reviewer">Reviewer</option>
              <option value="company_admin">Company Admin</option>
            </select>
          </div>
        )}

        {/* User profile & sign out */}
        <div className="p-2.5 border-t border-cx-border shrink-0">
          <div className={`flex items-center gap-2.5 rounded-cx-sm px-2 py-1.5 ${collapsed ? 'justify-center' : ''}`}>
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-cx-subtle border border-cx-border text-[11px] font-semibold text-cx-primary">
              {(user?.name || 'U')
                .split(' ')
                .slice(0, 2)
                .map((s) => s[0])
                .join('')}
            </span>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="text-[12.5px] font-medium text-cx-primary truncate leading-tight">
                  {user?.name}
                </p>
                <p className="text-[11px] text-cx-muted truncate leading-tight mt-0.5">
                  {user?.email}
                </p>
              </div>
            )}
            {!collapsed && (
              <button
                type="button"
                onClick={signOut}
                className="cx-btn-ghost p-1.5"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOutIcon className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    );
  };

  return (
    <>
      <aside
        className={`hidden lg:flex flex-col shrink-0 sticky top-0 h-screen border-r border-cx-border transition-all duration-200 z-20 ${
          sidebarCollapsed ? 'w-[60px]' : 'w-[244px]'
        }`}
      >
        {renderContent(false)}
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative w-[264px] max-w-[85vw] h-full border-r border-cx-border animate-slide-in z-10">
            {renderContent(true)}
          </aside>
        </div>
      )}
    </>
  );
}

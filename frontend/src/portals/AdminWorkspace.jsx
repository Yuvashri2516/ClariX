import React from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Cell,
} from 'recharts';
import { useTheme } from '../context/ThemeContext.jsx';
import { useClariX } from '../context/ClariXContext.jsx';
import StatusBadge, { RiskIndicator } from '../components/common/StatusBadge.jsx';
import ActionComparisonTable from '../components/common/ActionComparisonTable.jsx';

export default function AdminWorkspace() {
  const { isDark, toggleTheme } = useTheme();
  const {
    cases,
    selectedCase,
    setSelectedCaseId,
    activeSection,
    setActiveSection,
    derivedMetrics,
    policies,
    auditLog,
    apiInfo,
  } = useClariX();

  const axisColor = isDark ? '#848fa1' : '#687386';
  const gridColor = isDark ? '#2c323d' : '#e1e5eb';

  // Policies catalog
  if (activeSection === 'policies') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Policies</h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Action verification policies configured for this organization.
          </p>
        </div>
        <div className="cx-panel overflow-x-auto">
          <table className="w-full border-collapse text-[13px] min-w-[700px]">
            <thead>
              <tr className="cx-table-header">
                <th className="py-2.5 px-4">ID</th>
                <th className="py-2.5 px-4">Policy</th>
                <th className="py-2.5 px-4">Scope</th>
                <th className="py-2.5 px-4">Rule summary</th>
                <th className="py-2.5 px-4">Severity</th>
                <th className="py-2.5 px-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cx-border">
              {policies.map((p) => (
                <tr key={p.id} className="hover:bg-cx-hover/40">
                  <td className="py-3 px-4 cx-mono text-xs font-medium text-cx-primary">{p.id}</td>
                  <td className="py-3 px-4 font-medium text-cx-primary">{p.name}</td>
                  <td className="py-3 px-4 text-cx-secondary">{p.scope}</td>
                  <td className="py-3 px-4 text-cx-secondary max-w-md">{p.rule}</td>
                  <td className="py-3 px-4"><RiskIndicator level={p.severity} /></td>
                  <td className="py-3 px-4"><StatusBadge status="active" size="sm" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // Audit Log
  if (activeSection === 'audit') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Audit log</h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Immutable operational record of client confirmations, blocked proposals and outcome verifications.
          </p>
        </div>
        <div className="cx-panel overflow-x-auto">
          <table className="w-full border-collapse text-[13px] min-w-[740px]">
            <thead>
              <tr className="cx-table-header">
                <th className="py-2.5 px-4">Timestamp</th>
                <th className="py-2.5 px-4">Case</th>
                <th className="py-2.5 px-4">Actor</th>
                <th className="py-2.5 px-4">Event</th>
                <th className="py-2.5 px-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cx-border">
              {auditLog.map((a) => (
                <tr key={a.id} className="hover:bg-cx-hover/40">
                  <td className="py-2.5 px-4 cx-mono text-xs text-cx-muted whitespace-nowrap">{a.time}</td>
                  <td className="py-2.5 px-4 cx-mono text-xs font-medium text-cx-primary">{a.caseId}</td>
                  <td className="py-2.5 px-4 text-cx-primary">{a.actor}</td>
                  <td className="py-2.5 px-4 text-cx-secondary">{a.event}</td>
                  <td className="py-2.5 px-4"><StatusBadge status={a.status} size="sm" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  // Inspect Cases
  if (activeSection === 'verify') {
    return (
      <div className="space-y-5 animate-fade-in max-w-5xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Inspect cases</h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Read-only verification summary comparing confirmed client instructions with proposed actions.
            </p>
          </div>
          <select value={selectedCase.id} onChange={(e) => setSelectedCaseId(e.target.value)} className="cx-input px-3 py-1.5 text-[13px]">
            {cases.map((c) => <option key={c.id} value={c.id}>{c.id} — {c.clientOrg} ({c.decision})</option>)}
          </select>
        </div>

        <div className="cx-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-cx-border">
            <div>
              <span className="cx-mono text-xs font-semibold text-cx-primary">{selectedCase.id}</span>
              <h2 className="text-[17px] font-semibold text-cx-primary mt-0.5">{selectedCase.subject}</h2>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={selectedCase.decision} size="md" />
              <StatusBadge status={selectedCase.outcomeStatus} size="md" />
            </div>
          </div>
          <ActionComparisonTable caseItem={selectedCase} />
          <p className="text-[13px] text-cx-secondary">{selectedCase.decisionExplanation?.summary}</p>
        </div>
      </div>
    );
  }

  // Workspace Settings
  if (activeSection === 'settings') {
    return (
      <div className="space-y-5 animate-fade-in max-w-2xl">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Workspace settings</h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Appearance and backend connection status.
          </p>
        </div>

        <div className="cx-panel divide-y divide-cx-border">
          <div className="p-5 flex items-center justify-between gap-4">
            <div>
              <p className="text-[14px] font-medium text-cx-primary">Appearance</p>
              <p className="text-xs text-cx-secondary mt-0.5">
                Current theme: <span className="capitalize font-medium text-cx-primary">{isDark ? 'Dark' : 'Light'}</span>
              </p>
            </div>
            <button type="button" onClick={toggleTheme} className="cx-btn-secondary px-3.5 py-2 text-xs">
              Switch to {isDark ? 'light' : 'dark'}
            </button>
          </div>
          <div className="p-5 space-y-1">
            <p className="text-[14px] font-medium text-cx-primary">Data source</p>
            <p className="text-xs text-cx-secondary">
              {apiInfo.mode === 'live'
                ? apiInfo.label
                : 'Using isolated local sample dataset until VITE_API_BASE_URL is configured.'}
            </p>
          </div>
        </div>
      </div>
    );
  }

  // ANALYTICS OVERVIEW (Strict real derived counts — zero fake platform stats)
  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Analytics</h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Decision counts and outcome status computed directly from the active workspace cases.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setActiveSection('audit')}
          className="cx-btn-secondary px-3.5 py-2 text-xs"
        >
          View audit log
        </button>
      </div>

      {/* Concise numeric strip — no oversized identical neon cards */}
      <div className="cx-panel grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-cx-border">
        {[
          { label: 'Active cases', value: derivedMetrics.totalCases, note: 'In current workspace' },
          { label: 'Blocked before execution', value: derivedMetrics.decisionCounts.BLOCK, note: 'Mismatch prevented' },
          { label: 'Approved (awaiting evidence)', value: derivedMetrics.awaitingEvidence, note: 'Not yet verified outcome' },
          { label: 'Verified outcomes', value: derivedMetrics.verifiedOutcomes, note: 'Evidence attached' },
        ].map((item) => (
          <div key={item.label} className="p-4 sm:p-5">
            <p className="text-xs font-medium text-cx-secondary">{item.label}</p>
            <p className="cx-mono text-[26px] font-semibold text-cx-primary mt-1.5 leading-none">
              {item.value}
            </p>
            <p className="text-[11.5px] text-cx-muted mt-1.5">{item.note}</p>
          </div>
        ))}
      </div>

      {/* Meaningful charts derived strictly from actual workspace records */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <section className="lg:col-span-6 cx-panel p-5">
          <h2 className="text-[15px] font-semibold text-cx-primary">Decisions by status</h2>
          <p className="text-xs text-cx-secondary mt-0.5 mb-4">Count across current cases ({derivedMetrics.totalCases} total)</p>
          <div className="h-[240px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={derivedMetrics.decisionChart} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                <XAxis dataKey="name" stroke={axisColor} fontSize={12} tickLine={false} axisLine={{ stroke: gridColor }} />
                <YAxis stroke={axisColor} fontSize={12} allowDecimals={false} tickLine={false} axisLine={false} />
                <Tooltip />
                <Bar dataKey="value" name="Cases" radius={[4, 4, 0, 0]} maxBarSize={44}>
                  {derivedMetrics.decisionChart.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="lg:col-span-6 cx-panel p-5">
          <h2 className="text-[15px] font-semibold text-cx-primary">Observed mismatch causes</h2>
          <p className="text-xs text-cx-secondary mt-0.5 mb-4">Grouped from active decision explanations</p>
          {derivedMetrics.rootCauseChart.length === 0 ? (
            <p className="text-xs text-cx-muted py-16 text-center">No mismatches recorded in current cases.</p>
          ) : (
            <div className="h-[240px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={derivedMetrics.rootCauseChart} layout="vertical" margin={{ top: 4, right: 16, left: 10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridColor} horizontal={false} />
                  <XAxis type="number" stroke={axisColor} fontSize={11} allowDecimals={false} tickLine={false} />
                  <YAxis type="category" dataKey="cause" stroke={axisColor} fontSize={11} width={160} tickLine={false} axisLine={false} />
                  <Tooltip />
                  <Bar dataKey="count" name="Cases" fill={isDark ? '#91a7ff' : '#3454d1'} radius={[0, 4, 4, 0]} maxBarSize={26} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
      </div>

      {/* Organization Breakdown Table */}
      <section className="cx-panel overflow-x-auto">
        <div className="px-5 py-3.5 border-b border-cx-border">
          <h2 className="text-[15px] font-semibold text-cx-primary">By client organization</h2>
        </div>
        <table className="w-full border-collapse text-[13px] min-w-[600px]">
          <thead>
            <tr className="cx-table-header">
              <th className="py-2.5 px-5">Organization</th>
              <th className="py-2.5 px-4">Total</th>
              <th className="py-2.5 px-4">Approved</th>
              <th className="py-2.5 px-4">Blocked</th>
              <th className="py-2.5 px-4">Review</th>
              <th className="py-2.5 px-4">Clarify</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cx-border">
            {derivedMetrics.orgBreakdown.map((row) => (
              <tr key={row.org} className="hover:bg-cx-hover/40">
                <td className="py-3 px-5 font-medium text-cx-primary">{row.org}</td>
                <td className="py-3 px-4 cx-mono text-cx-primary">{row.total}</td>
                <td className="py-3 px-4 cx-mono text-cx-approved">{row.approved}</td>
                <td className="py-3 px-4 cx-mono text-cx-blocked">{row.blocked}</td>
                <td className="py-3 px-4 cx-mono text-cx-review">{row.review}</td>
                <td className="py-3 px-4 cx-mono text-cx-clarify">{row.clarify}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

import React from 'react';
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  LineChart,
  Line,
  Legend,
  AreaChart,
  Area,
} from 'recharts';
import { useClariX } from '../context/ClariXContext.jsx';
import AnimatedCounter from '../components/common/AnimatedCounter.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import { SkeletonCard, ProgressBar } from '../components/common/SkeletonLoader.jsx';
import {
  ChartBarIcon,
  CheckCircleIcon,
  BanIcon,
  AlertTriangleIcon,
  LayersIcon,
  ShieldAlertIcon,
  BuildingIcon,
  ClockIcon,
} from '../components/common/Icons.jsx';

const CustomTooltipStyle = {
  backgroundColor: 'rgba(7, 17, 36, 0.94)',
  border: '1px solid rgba(45, 212, 191, 0.35)',
  borderRadius: '12px',
  color: '#f8fafc',
  fontSize: '12px',
};

export default function AdminDashboard() {
  const { analytics, requests, activityLog, activeTab, isSyncing, setSelectedRequestId, navigatePortal } =
    useClariX();

  if (isSyncing) {
    return (
      <div className="space-y-5 animate-fade-in">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((i) => <SkeletonCard key={i} rows={1} />)}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <SkeletonCard rows={5} />
          <SkeletonCard rows={5} />
        </div>
      </div>
    );
  }

  const kpis = [
    { label: 'Total Requests', value: analytics.counts.total, sub: 'Tracked in active workspace', Icon: ChartBarIcon, color: 'text-tealx-300', bg: 'bg-tealx-500/15' },
    { label: 'Approved', value: analytics.counts.APPROVE, sub: 'Aligned with receipt', Icon: CheckCircleIcon, color: 'text-emerald-300', bg: 'bg-emerald-500/15' },
    { label: 'Blocked', value: analytics.counts.BLOCK, sub: 'Rejected actions stopped', Icon: BanIcon, color: 'text-rose-300', bg: 'bg-rose-500/15' },
    { label: 'Pending Reviews', value: analytics.counts.REVIEW + analytics.counts.CLARIFY, sub: 'Review & clarify queue', Icon: AlertTriangleIcon, color: 'text-amber-300', bg: 'bg-amber-500/15' },
    { label: 'Escalated Cases', value: analytics.counts.escalated, sub: 'Open supervisor tickets', Icon: LayersIcon, color: 'text-sky-300', bg: 'bg-sky-500/15' },
  ];

  // Executive KPI Row shared across overview & analytics
  const renderKpiRow = () => (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
      {kpis.map((card) => {
        const Icon = card.Icon;
        return (
          <div key={card.label} className="glass-card rounded-2xl p-5">
            <div className="flex items-start justify-between">
              <p className="text-xs font-medium text-slate-400">{card.label}</p>
              <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${card.bg} ${card.color}`}>
                <Icon className="w-4 h-4" />
              </div>
            </div>
            <p className="mt-2.5 text-3xl font-extrabold text-white">
              <AnimatedCounter value={card.value} />
            </p>
            <p className="mt-1 text-[11px] text-slate-400">{card.sub}</p>
          </div>
        );
      })}
    </div>
  );

  // OVERVIEW TAB
  if (activeTab === 'overview') {
    return (
      <div className="space-y-6 animate-fade-in">
        {renderKpiRow()}

        {/* Mock Analytics Banner */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-tealx-500/10 border border-tealx-400/25 px-4 py-2.5 text-xs text-tealx-200">
          <span>
            Live counters sync with your interactive actions above. Historical 7-day trend &amp; company rollups use clearly labelled mock data ready for Python/Pandas/SQL Flask API output.
          </span>
          <span className="font-mono font-bold text-tealx-300">
            Mismatches Logged: {analytics.mismatchesCaught}
          </span>
        </div>

        {/* Charts Row 1: Pie + Line */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div className="xl:col-span-5 glass-panel rounded-3xl p-5 md:p-6">
            <div className="mb-4">
              <h3 className="text-base font-bold text-white">Decision Distribution</h3>
              <p className="text-xs text-slate-400">Active cases split by ClariX status</p>
            </div>
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={analytics.decisionPie}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={62}
                    outerRadius={95}
                    paddingAngle={4}
                  >
                    {analytics.decisionPie.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} stroke="rgba(4,9,21,0.6)" strokeWidth={2} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={CustomTooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: '12px', color: '#cbd5e1' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="xl:col-span-7 glass-panel rounded-3xl p-5 md:p-6">
            <div className="mb-4">
              <h3 className="text-base font-bold text-white">7-Day Verification Trend</h3>
              <p className="text-xs text-slate-400">Interactive timeline of APPROVE, BLOCK, REVIEW &amp; CLARIFY outcomes</p>
            </div>
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analytics.trendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="day" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} />
                  <Tooltip contentStyle={CustomTooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Line type="monotone" dataKey="approve" name="APPROVE" stroke="#10B981" strokeWidth={2.5} dot={{ r: 4 }} />
                  <Line type="monotone" dataKey="block" name="BLOCK" stroke="#F43F5E" strokeWidth={2.5} dot={{ r: 4 }} />
                  <Line type="monotone" dataKey="review" name="REVIEW" stroke="#F59E0B" strokeWidth={2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="clarify" name="CLARIFY" stroke="#3B82F6" strokeWidth={2} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Charts Row 2: Root Cause Bar + Company Performance Bar */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div className="xl:col-span-6 glass-panel rounded-3xl p-5 md:p-6">
            <div className="mb-4">
              <h3 className="text-base font-bold text-white">Root Cause Analysis</h3>
              <p className="text-xs text-slate-400">Primary drivers of blocked actions and escalations</p>
            </div>
            <div className="h-[270px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.rootCauseData} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" horizontal={false} />
                  <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                  <YAxis type="category" dataKey="cause" stroke="#cbd5e1" fontSize={11} width={150} />
                  <Tooltip contentStyle={CustomTooltipStyle} />
                  <Bar dataKey="count" name="Incidents" radius={[0, 8, 8, 0]}>
                    {analytics.rootCauseData.map((entry, idx) => (
                      <Cell
                        key={entry.cause}
                        fill={['#F43F5E', '#F59E0B', '#2DD4BF', '#3B82F6', '#0EA5E9'][idx % 5]}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="xl:col-span-6 glass-panel rounded-3xl p-5 md:p-6">
            <div className="mb-4">
              <h3 className="text-base font-bold text-white">Company-wise Verification Volume</h3>
              <p className="text-xs text-slate-400">Approved vs Blocked vs Review performance</p>
            </div>
            <div className="h-[270px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.companyPerformance}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="company" stroke="#94a3b8" fontSize={10} tickFormatter={(v) => v.split(' ')[0]} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={CustomTooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="approved" name="Approved" stackId="a" fill="#10B981" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="blocked" name="Blocked" stackId="a" fill="#F43F5E" />
                  <Bar dataKey="review" name="Review" stackId="a" fill="#F59E0B" />
                  <Bar dataKey="clarify" name="Clarify" stackId="a" fill="#3B82F6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Recent Activity Feed */}
        <div className="glass-panel rounded-3xl p-5 md:p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2.5">
              <ClockIcon className="w-5 h-5 text-tealx-300" />
              <h3 className="text-base font-bold text-white">Recent Governance Activity</h3>
            </div>
            <button
              type="button"
              onClick={() => navigatePortal('admin', 'audit')}
              className="text-xs font-semibold text-tealx-300 hover:text-tealx-200"
            >
              Full audit log →
            </button>
          </div>
          <div className="space-y-2.5">
            {activityLog.slice(0, 5).map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white/[0.03] border border-white/10 px-4 py-3 text-xs">
                <div className="flex items-center gap-3 min-w-0">
                  <span className="font-mono text-slate-500 shrink-0">{item.time}</span>
                  <span className="font-bold text-tealx-300 shrink-0">{item.actor}</span>
                  <span className="text-slate-200 truncate">{item.action}</span>
                </div>
                <StatusBadge decision={item.decision} size="sm" showPulse={false} />
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  // DECISION ANALYTICS TAB
  if (activeTab === 'analytics') {
    return (
      <div className="space-y-6 animate-fade-in">
        {renderKpiRow()}
        <div className="glass-panel rounded-3xl p-6">
          <h2 className="text-xl font-bold text-white mb-1">Decision Volume Area Chart</h2>
          <p className="text-xs text-slate-400 mb-5">Cumulative verification throughput across the week</p>
          <div className="h-[340px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={analytics.trendData}>
                <defs>
                  <linearGradient id="gradApprove" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10B981" stopOpacity={0.45} />
                    <stop offset="95%" stopColor="#10B981" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="gradBlock" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#F43F5E" stopOpacity={0.5} />
                    <stop offset="95%" stopColor="#F43F5E" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="day" stroke="#94a3b8" />
                <YAxis stroke="#94a3b8" />
                <Tooltip contentStyle={CustomTooltipStyle} />
                <Legend />
                <Area type="monotone" dataKey="approve" name="APPROVE" stroke="#10B981" fill="url(#gradApprove)" strokeWidth={2.5} />
                <Area type="monotone" dataKey="block" name="BLOCK" stroke="#F43F5E" fill="url(#gradBlock)" strokeWidth={2.5} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    );
  }

  // ROOT CAUSE ANALYSIS TAB
  if (activeTab === 'rootcause') {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="glass-panel rounded-3xl p-6">
          <div className="flex items-center gap-3 mb-5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-rose-500/15 text-rose-300">
              <ShieldAlertIcon className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white">Root Cause Analysis</h2>
              <p className="text-xs text-slate-400">Aligned with analytics/clarix_analytics.py (Python, Pandas, NumPy &amp; SQL)</p>
            </div>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-7 h-[300px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.rootCauseData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="cause" stroke="#94a3b8" fontSize={10} interval={0} angle={-12} textAnchor="end" height={55} />
                  <YAxis stroke="#94a3b8" />
                  <Tooltip contentStyle={CustomTooltipStyle} />
                  <Bar dataKey="count" name="Mismatch Count" radius={[8, 8, 0, 0]} fill="#2DD4BF" />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="lg:col-span-5 space-y-3">
              {analytics.rootCauseData.map((item) => (
                <div key={item.cause} className="rounded-2xl bg-white/[0.03] border border-white/10 p-3.5 space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-bold text-white">{item.cause}</span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        item.impact === 'High'
                          ? 'bg-rose-500/20 text-rose-300'
                          : 'bg-amber-500/20 text-amber-300'
                      }`}
                    >
                      {item.impact}
                    </span>
                  </div>
                  <ProgressBar value={item.share} color={item.impact === 'High' ? 'red' : 'teal'} label={`${item.count} incidents`} />
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // COMPANY PERFORMANCE TAB
  if (activeTab === 'companies') {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="glass-panel rounded-3xl p-6">
          <div className="flex items-center gap-3 mb-5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-tealx-500/15 text-tealx-300">
              <BuildingIcon className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white">Company-wise Verification Performance</h2>
              <p className="text-xs text-slate-400">Benchmark first-pass accuracy, blocked mistakes, and SLA speed</p>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[700px]">
              <thead>
                <tr className="border-b border-white/10 text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="py-3 px-3">Company</th>
                  <th className="py-3 px-3">Approved</th>
                  <th className="py-3 px-3">Blocked</th>
                  <th className="py-3 px-3">Review</th>
                  <th className="py-3 px-3">Clarify</th>
                  <th className="py-3 px-3">Avg SLA (min)</th>
                  <th className="py-3 px-3 w-44">Accuracy</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5 text-sm">
                {analytics.companyPerformance.map((c) => (
                  <tr key={c.company} className="hover:bg-white/[0.04] transition">
                    <td className="py-3.5 px-3 font-semibold text-white">{c.company}</td>
                    <td className="py-3.5 px-3 font-mono text-emerald-300">{c.approved}</td>
                    <td className="py-3.5 px-3 font-mono text-rose-300">{c.blocked}</td>
                    <td className="py-3.5 px-3 font-mono text-amber-300">{c.review}</td>
                    <td className="py-3.5 px-3 font-mono text-blue-300">{c.clarify}</td>
                    <td className="py-3.5 px-3 font-mono text-slate-300">{c.avgResponseMin}m</td>
                    <td className="py-3.5 px-3">
                      <ProgressBar value={c.accuracy} color={c.accuracy >= 90 ? 'green' : c.accuracy >= 84 ? 'teal' : 'orange'} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  // AUDIT & ACTIVITY TAB
  return (
    <div className="space-y-6 animate-fade-in">
      <div className="glass-panel rounded-3xl p-6">
        <h2 className="text-xl font-bold text-white mb-1">Recorded Mismatches &amp; Audit Table</h2>
        <p className="text-xs text-slate-400 mb-5">Every flagged mismatch between Customer Intent Receipt and Company Agent action</p>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse min-w-[700px]">
            <thead>
              <tr className="border-b border-white/10 text-[11px] uppercase tracking-wider text-slate-400">
                <th className="py-3 px-3">Request</th>
                <th className="py-3 px-3">Company</th>
                <th className="py-3 px-3">Decision</th>
                <th className="py-3 px-3">Summary</th>
                <th className="py-3 px-3 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5 text-xs">
              {requests.map((r) => (
                <tr key={r.id} className="hover:bg-white/[0.04] transition">
                  <td className="py-3 px-3 font-mono font-bold text-tealx-300">{r.id}</td>
                  <td className="py-3 px-3 text-slate-200">{r.companyName}</td>
                  <td className="py-3 px-3"><StatusBadge decision={r.verification?.decision} size="sm" showPulse={false} /></td>
                  <td className="py-3 px-3 text-slate-300 max-w-md">{r.verification?.mismatchSummary}</td>
                  <td className="py-3 px-3 text-right">
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedRequestId(r.id);
                        navigatePortal('company', 'verify');
                      }}
                      className="btn-ghost rounded-lg px-3 py-1.5"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="glass-panel rounded-3xl p-6">
        <h3 className="text-base font-bold text-white mb-4">Chronological Event Log</h3>
        <div className="space-y-2.5">
          {activityLog.map((item) => (
            <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white/[0.03] border border-white/10 px-4 py-3 text-xs">
              <div className="flex items-center gap-3 min-w-0">
                <span className="font-mono text-slate-500">{item.time}</span>
                <span className="font-bold text-tealx-300">{item.actor}</span>
                <span className="text-slate-200">{item.action}</span>
              </div>
              <StatusBadge decision={item.decision} size="sm" showPulse={false} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

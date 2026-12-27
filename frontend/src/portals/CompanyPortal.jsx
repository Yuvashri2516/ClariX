import React, { useMemo, useState } from 'react';
import { useClariX } from '../context/ClariXContext.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import { ACTION_OPTIONS } from '../data/mockData.js';
import AnimatedCounter from '../components/common/AnimatedCounter.jsx';
import StatusBadge from '../components/common/StatusBadge.jsx';
import IntentReceiptCard from '../components/common/IntentReceiptCard.jsx';
import WorkflowTracker from '../components/common/WorkflowTracker.jsx';
import Modal from '../components/common/Modal.jsx';
import { ProgressBar, SkeletonCard } from '../components/common/SkeletonLoader.jsx';
import {
  ShieldAlertIcon,
  CheckCircleIcon,
  BanIcon,
  AlertTriangleIcon,
  HelpCircleIcon,
  EyeIcon,
  LayersIcon,
  SparklesIcon,
  ClockIcon,
  ClipboardListIcon,
} from '../components/common/Icons.jsx';

export default function CompanyPortal() {
  const {
    requests,
    selectedRequest,
    setSelectedRequestId,
    activeTab,
    navigatePortal,
    globalSearch,
    isSyncing,
    proposeAgentAction,
    resolveEscalation,
  } = useClariX();
  const { user } = useAuth();

  // Filters & sorting for request table
  const [decisionFilter, setDecisionFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('risk_desc');

  // Propose action form
  const [proposedType, setProposedType] = useState('REFUND');
  const [destination, setDestination] = useState('Original UPI Payment Source');
  const [summary, setSummary] = useState(
    'Initiate full refund of ₹4,299 to original UPI account and close ticket.'
  );
  const [amount, setAmount] = useState(4299);
  const [evaluating, setEvaluating] = useState(false);

  // Escalation case review modal
  const [reviewModalReq, setReviewModalReq] = useState(null);
  const [resolutionNote, setResolutionNote] = useState('');

  const filteredAndSorted = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    const list = requests.filter((r) => {
      const matchDecision =
        decisionFilter === 'ALL' || (r.verification?.decision || 'CLARIFY') === decisionFilter;
      const matchQuery =
        !q ||
        r.id.toLowerCase().includes(q) ||
        r.customerName.toLowerCase().includes(q) ||
        r.companyName.toLowerCase().includes(q) ||
        r.productName.toLowerCase().includes(q) ||
        r.customerMessage.toLowerCase().includes(q);
      return matchDecision && matchQuery;
    });
    return [...list].sort((a, b) => {
      if (sortBy === 'risk_desc') return (b.verification?.riskScore || 0) - (a.verification?.riskScore || 0);
      if (sortBy === 'risk_asc') return (a.verification?.riskScore || 0) - (b.verification?.riskScore || 0);
      return new Date(b.updatedAt) - new Date(a.updatedAt);
    });
  }, [requests, decisionFilter, sortBy, globalSearch]);

  const escalatedCases = useMemo(
    () => requests.filter((r) => r.escalation?.isEscalated),
    [requests]
  );

  const metrics = useMemo(() => {
    return {
      total: requests.length,
      approve: requests.filter((r) => r.verification?.decision === 'APPROVE').length,
      block: requests.filter((r) => r.verification?.decision === 'BLOCK').length,
      review: requests.filter((r) => r.verification?.decision === 'REVIEW').length,
      clarify: requests.filter((r) => r.verification?.decision === 'CLARIFY').length,
    };
  }, [requests]);

  const runProposalCheck = (override) => {
    if (!selectedRequest) return;
    const payload = override || {
      proposedType,
      destination,
      summary,
      amount,
      agentName: user?.name || 'Priya Menon',
    };
    setEvaluating(true);
    window.setTimeout(() => {
      proposeAgentAction(selectedRequest.id, payload);
      setEvaluating(false);
    }, 450);
  };

  const handleLoadWrongRefund = () => {
    setProposedType('REFUND');
    setDestination('Original UPI Payment Source');
    setSummary('Initiate full refund of ₹4,299 to original UPI account and close ticket.');
    setAmount(4299);
    runProposalCheck({
      proposedType: 'REFUND',
      destination: 'Original UPI Payment Source',
      summary: 'Initiate full refund of ₹4,299 to original UPI account and close ticket.',
      amount: 4299,
      agentName: user?.name || 'Priya Menon',
    });
  };

  const handleLoadCorrectReplacement = () => {
    const dest = selectedRequest?.receipt?.deliveryDestination || 'Office — Olympia Tech Park, Guindy, Chennai 600032';
    setProposedType('REPLACEMENT');
    setDestination(dest);
    setSummary('Dispatch same-SKU replacement unit to confirmed Office address. No refund initiated.');
    setAmount(0);
    runProposalCheck({
      proposedType: 'REPLACEMENT',
      destination: dest,
      summary: 'Dispatch same-SKU replacement unit to confirmed Office address. No refund initiated.',
      amount: 0,
      agentName: user?.name || 'Priya Menon',
    });
  };

  const handleSubmitReview = (markFinalVerified) => {
    if (!reviewModalReq) return;
    resolveEscalation(reviewModalReq.id, {
      resolutionNote:
        resolutionNote.trim() ||
        (markFinalVerified
          ? 'Switched to Replacement unit and confirmed Office address delivery per customer Intent Receipt.'
          : 'Escalation mismatch acknowledged and routed for action correction.'),
      resolverName: user?.name || 'Supervisor',
      markFinalVerified,
    });
    setResolutionNote('');
    setReviewModalReq(null);
  };

  if (isSyncing) {
    return (
      <div className="space-y-5 animate-fade-in">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => <SkeletonCard key={i} rows={1} />)}
        </div>
        <SkeletonCard rows={5} />
      </div>
    );
  }

  // OVERVIEW TAB
  if (activeTab === 'overview') {
    return (
      <div className="space-y-6 animate-fade-in">
        {/* Status Summary KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {[
            { label: 'APPROVE (Verified)', value: metrics.approve, Icon: CheckCircleIcon, color: 'text-emerald-300', bg: 'bg-emerald-500/15', border: 'border-emerald-400/25' },
            { label: 'BLOCK (Prevented)', value: metrics.block, Icon: BanIcon, color: 'text-rose-300', bg: 'bg-rose-500/15', border: 'border-rose-400/35' },
            { label: 'REVIEW (Escalated)', value: metrics.review, Icon: AlertTriangleIcon, color: 'text-amber-300', bg: 'bg-amber-500/15', border: 'border-amber-400/25' },
            { label: 'CLARIFY (Pending)', value: metrics.clarify, Icon: HelpCircleIcon, color: 'text-blue-300', bg: 'bg-blue-500/15', border: 'border-blue-400/25' },
          ].map((card) => {
            const Icon = card.Icon;
            return (
              <div key={card.label} className={`glass-card rounded-2xl p-5 border ${card.border}`}>
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-slate-300">{card.label}</p>
                  <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${card.bg} ${card.color}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                </div>
                <p className="mt-3 text-3xl font-extrabold text-white">
                  <AnimatedCounter value={card.value} />
                </p>
              </div>
            );
          })}
        </div>

        {/* Highlighted Alert for CLX-2041 */}
        {requests.some((r) => r.id === 'CLX-2041' && r.verification?.decision === 'BLOCK') && (
          <div className="glass-panel rounded-3xl p-5 md:p-6 border border-rose-400/45 bg-rose-500/[0.06] flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="space-y-1.5 max-w-3xl">
              <div className="flex flex-wrap items-center gap-2.5">
                <StatusBadge decision="BLOCK" size="sm" />
                <span className="font-mono text-xs font-bold text-rose-200">CLX-2041 · Priority Critical</span>
              </div>
              <h3 className="text-lg font-bold text-white">
                Rejected Refund Override Prevented in Real Time
              </h3>
              <p className="text-xs md:text-sm text-slate-300">
                Customer explicitly requested: <span className="text-white font-semibold">“Enakku refund venam. Replacement mattum podhum. Office address ku deliver pannunga.”</span> — Default refund macro was blocked before payout.
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setSelectedRequestId('CLX-2041');
                navigatePortal('company', 'verify');
              }}
              className="btn-primary shrink-0 rounded-xl px-5 py-3 text-xs font-bold"
            >
              Review Mismatch →
            </button>
          </div>
        )}

        <WorkflowTracker
          currentStage={selectedRequest?.workflowStage || 5}
          decision={selectedRequest?.verification?.decision || 'BLOCK'}
        />

        {/* Quick queue + selected snapshot */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div className="xl:col-span-7 glass-panel rounded-3xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-white">Active Agent Queue</h3>
              <button
                type="button"
                onClick={() => navigatePortal('company', 'requests')}
                className="text-xs font-semibold text-tealx-300 hover:text-tealx-200"
              >
                Full table & filters →
              </button>
            </div>
            <div className="space-y-3">
              {requests.slice(0, 5).map((r) => (
                <div
                  key={r.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white/[0.03] border border-white/10 p-3.5 hover:border-tealx-400/35 transition"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-tealx-300">{r.id}</span>
                      <span className="text-xs text-slate-400 truncate">{r.customerName} · {r.companyName}</span>
                    </div>
                    <p className="text-sm font-semibold text-white truncate mt-0.5">{r.productName}</p>
                    <p className="text-xs text-slate-400 truncate">Risk score: {r.verification?.riskScore || 0}/100</p>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <StatusBadge decision={r.verification?.decision} size="sm" showPulse={r.verification?.decision === 'BLOCK'} />
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedRequestId(r.id);
                        navigatePortal('company', 'verify');
                      }}
                      className="btn-ghost rounded-lg px-3 py-1.5 text-xs"
                    >
                      Verify
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="xl:col-span-5 glass-panel rounded-3xl p-5 space-y-4">
            <h3 className="text-base font-bold text-white">Escalation Watchlist</h3>
            <p className="text-xs text-slate-400">Open human review cases logged for governance</p>
            {escalatedCases.length === 0 ? (
              <p className="text-sm text-slate-400 py-8 text-center">No active escalations right now.</p>
            ) : (
              <div className="space-y-3">
                {escalatedCases.map((c) => (
                  <div key={c.id} className="rounded-2xl bg-white/[0.04] border border-amber-400/25 p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-amber-300">{c.escalation?.ticketId}</span>
                      <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-200 border border-rose-400/30">
                        {c.escalation?.priority}
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-white">{c.id} — {c.customerName}</p>
                    <p className="text-xs text-slate-300 line-clamp-2">{c.escalation?.reason}</p>
                    <div className="flex items-center justify-between pt-1">
                      <span className="text-[11px] text-slate-400 inline-flex items-center gap-1">
                        <ClockIcon className="w-3.5 h-3.5" /> SLA: {c.escalation?.slaRemaining || 'Active'}
                      </span>
                      <button
                        type="button"
                        onClick={() => setReviewModalReq(c)}
                        className="text-xs font-semibold text-tealx-300 hover:underline"
                      >
                        Open Review
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // MANAGE REQUESTS TAB (Search, Filter, Sort)
  if (activeTab === 'requests') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div className="glass-panel rounded-3xl p-5 md:p-6">
          <div className="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-white/10">
            <div>
              <h2 className="text-xl font-bold text-white">Customer Request Management</h2>
              <p className="text-xs text-slate-400 mt-0.5">Filter by ClariX decision status and sort by mismatch risk</p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex flex-wrap gap-1.5">
                {['ALL', 'APPROVE', 'BLOCK', 'REVIEW', 'CLARIFY'].map((status) => (
                  <button
                    key={status}
                    type="button"
                    onClick={() => setDecisionFilter(status)}
                    className={`rounded-full px-3 py-1.5 text-[11px] font-bold border transition ${
                      decisionFilter === status
                        ? 'bg-tealx-500/25 border-tealx-400/50 text-white'
                        : 'bg-white/5 border-white/10 text-slate-400 hover:text-white'
                    }`}
                  >
                    {status}
                  </button>
                ))}
              </div>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="glass-input rounded-xl px-3 py-1.5 text-xs"
              >
                <option value="risk_desc" className="bg-navy-900">Sort: Highest Risk</option>
                <option value="risk_asc" className="bg-navy-900">Sort: Lowest Risk</option>
                <option value="recent" className="bg-navy-900">Sort: Most Recent</option>
              </select>
            </div>
          </div>

          <div className="overflow-x-auto mt-4">
            <table className="w-full text-left border-collapse min-w-[780px]">
              <thead>
                <tr className="border-b border-white/10 text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="py-3 px-3">ID</th>
                  <th className="py-3 px-3">Customer & Company</th>
                  <th className="py-3 px-3">Product</th>
                  <th className="py-3 px-3">Proposed Action</th>
                  <th className="py-3 px-3">Decision</th>
                  <th className="py-3 px-3">Risk</th>
                  <th className="py-3 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5 text-sm">
                {filteredAndSorted.map((r) => (
                  <tr key={r.id} className="hover:bg-white/[0.04] transition">
                    <td className="py-3.5 px-3 font-mono text-xs font-bold text-tealx-300">{r.id}</td>
                    <td className="py-3.5 px-3">
                      <p className="font-semibold text-white text-xs">{r.customerName}</p>
                      <p className="text-[11px] text-slate-400">{r.companyName}</p>
                    </td>
                    <td className="py-3.5 px-3 text-xs text-slate-200 max-w-[180px] truncate">{r.productName}</td>
                    <td className="py-3.5 px-3">
                      <span className="font-mono text-[11px] px-2 py-0.5 rounded-md bg-white/5 border border-white/10 text-slate-200">
                        {r.proposedAction?.proposedType || 'NOT PROPOSED'}
                      </span>
                    </td>
                    <td className="py-3.5 px-3">
                      <StatusBadge decision={r.verification?.decision} size="sm" showPulse={false} />
                    </td>
                    <td className="py-3.5 px-3 w-32">
                      <ProgressBar
                        value={r.verification?.riskScore || 0}
                        color={
                          (r.verification?.riskScore || 0) >= 75
                            ? 'red'
                            : (r.verification?.riskScore || 0) >= 45
                              ? 'orange'
                              : 'green'
                        }
                      />
                    </td>
                    <td className="py-3.5 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedRequestId(r.id);
                          navigatePortal('company', 'verify');
                        }}
                        className="btn-ghost inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold"
                      >
                        <EyeIcon className="w-3.5 h-3.5" /> Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {filteredAndSorted.length === 0 && (
              <p className="text-center text-sm text-slate-400 py-10">No requests match your current search or filter.</p>
            )}
          </div>
        </div>
      </div>
    );
  }

  // ACTION GUARD & MISMATCH COMPARE TAB (CORE HACKATHON DEMO SCREEN)
  if (activeTab === 'verify') {
    const verification = selectedRequest?.verification;
    return (
      <div className="space-y-6 animate-fade-in">
        {/* Request switcher pills */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          {requests.map((r) => {
            const active = r.id === selectedRequest?.id;
            return (
              <button
                key={r.id}
                type="button"
                onClick={() => {
                  setSelectedRequestId(r.id);
                  if (r.proposedAction) {
                    setProposedType(r.proposedAction.proposedType);
                    setDestination(r.proposedAction.destination);
                    setSummary(r.proposedAction.summary);
                    setAmount(r.proposedAction.amount || 0);
                  }
                }}
                className={`shrink-0 inline-flex items-center gap-2 rounded-full px-3.5 py-2 text-xs font-semibold border transition ${
                  active
                    ? 'bg-tealx-500/22 border-tealx-400/50 text-white shadow-glow-teal'
                    : 'bg-white/5 border-white/10 text-slate-400 hover:text-white'
                }`}
              >
                <span className="font-mono">{r.id}</span>
                <span
                  className={`h-2 w-2 rounded-full ${
                    r.verification?.decision === 'BLOCK'
                      ? 'bg-rose-400'
                      : r.verification?.decision === 'APPROVE'
                        ? 'bg-emerald-400'
                        : r.verification?.decision === 'REVIEW'
                          ? 'bg-amber-400'
                          : 'bg-blue-400'
                  }`}
                />
              </button>
            );
          })}
        </div>

        <WorkflowTracker currentStage={selectedRequest?.workflowStage || 5} decision={verification?.decision} />

        {/* Live Decision Banner */}
        <div
          className={`glass-panel rounded-3xl p-5 md:p-6 border flex flex-col lg:flex-row lg:items-center justify-between gap-4 ${
            verification?.decision === 'BLOCK'
              ? 'border-rose-400/50 bg-rose-500/[0.07]'
              : verification?.decision === 'APPROVE'
                ? 'border-emerald-400/45 bg-emerald-500/[0.06]'
                : verification?.decision === 'REVIEW'
                  ? 'border-amber-400/45 bg-amber-500/[0.06]'
                  : 'border-blue-400/45 bg-blue-500/[0.06]'
          }`}
        >
          <div className="space-y-1.5 max-w-3xl">
            <div className="flex flex-wrap items-center gap-3">
              <StatusBadge decision={verification?.decision} size="lg" />
              <span className="font-mono text-xs text-slate-200 bg-white/8 px-3 py-1 rounded-full border border-white/10">
                Mismatch Risk: {verification?.riskScore || 0}/100
              </span>
            </div>
            <p className="text-sm font-semibold text-white mt-2">{verification?.finalStatus}</p>
            <p className="text-xs md:text-sm text-slate-300 leading-relaxed">{verification?.mismatchSummary}</p>
          </div>
          <div className="flex flex-wrap gap-2.5 shrink-0">
            <button
              type="button"
              onClick={handleLoadWrongRefund}
              className="rounded-xl bg-rose-500/20 border border-rose-400/45 px-4 py-2.5 text-xs font-bold text-rose-200 hover:bg-rose-500/30 transition"
            >
              Simulate Wrong Refund (BLOCK)
            </button>
            <button
              type="button"
              onClick={handleLoadCorrectReplacement}
              className="rounded-xl bg-emerald-500/20 border border-emerald-400/45 px-4 py-2.5 text-xs font-bold text-emerald-200 hover:bg-emerald-500/30 transition"
            >
              Apply Safe Replacement (APPROVE)
            </button>
          </div>
        </div>

        {/* Side-by-side: Confirmed Receipt vs Agent Proposed Action */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div className="xl:col-span-6">
            <IntentReceiptCard request={selectedRequest} readOnly />
          </div>

          <div className="xl:col-span-6 glass-panel rounded-3xl p-5 md:p-6 space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div className="flex items-center gap-2.5">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-500/15 text-sky-300">
                  <ShieldAlertIcon className="w-5 h-5" />
                </div>
                <div>
                  <h4 className="text-base font-bold text-white">Company Agent Proposed Action</h4>
                  <p className="text-xs text-slate-400">ClariX compares proposal against locked receipt</p>
                </div>
              </div>
              <SparklesIcon className="w-5 h-5 text-tealx-300" />
            </div>

            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Proposed Action Type</label>
                <select
                  value={proposedType}
                  onChange={(e) => setProposedType(e.target.value)}
                  className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
                >
                  {ACTION_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value} className="bg-navy-900">
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Target Destination / Channel</label>
                  <input
                    type="text"
                    value={destination}
                    onChange={(e) => setDestination(e.target.value)}
                    className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Refund Amt (₹)</label>
                  <input
                    type="number"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm font-mono"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Action Summary</label>
                <textarea
                  rows={2}
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  className="glass-input w-full rounded-xl p-3 text-sm"
                />
              </div>
              <button
                type="button"
                disabled={evaluating}
                onClick={() => runProposalCheck()}
                className="btn-primary w-full rounded-xl py-3 text-sm flex items-center justify-center gap-2 disabled:opacity-60"
              >
                {evaluating ? (
                  <>
                    <span className="h-4 w-4 rounded-full border-2 border-white/30 border-t-white animate-spin" />
                    Comparing with Intent Receipt...
                  </>
                ) : (
                  'Run ClariX Verification Check'
                )}
              </button>
            </div>

            {/* Mismatch Diff Table */}
            <div className="pt-3 border-t border-white/10">
              <h5 className="text-xs font-bold uppercase tracking-wider text-slate-300 mb-3">
                Detected Mismatches ({verification?.mismatches?.length || 0})
              </h5>
              {verification?.mismatches?.length > 0 ? (
                <div className="space-y-2.5">
                  {verification.mismatches.map((m, idx) => (
                    <div
                      key={idx}
                      className="rounded-2xl border border-rose-400/35 bg-rose-500/10 p-3.5 text-xs space-y-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-white">{m.field}</span>
                        <span className="rounded-full bg-rose-500/25 px-2 py-0.5 text-[10px] font-bold text-rose-200">
                          {m.severity} · {m.rootCause}
                        </span>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                        <div className="rounded-lg bg-emerald-500/10 px-2.5 py-1.5 text-emerald-200">
                          <span className="font-semibold">Customer: </span>{m.confirmedIntent}
                        </div>
                        <div className="rounded-lg bg-rose-500/15 px-2.5 py-1.5 text-rose-200">
                          <span className="font-semibold">Proposed: </span>{m.agentProposal}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="rounded-2xl border border-emerald-400/30 bg-emerald-500/10 p-4 text-xs text-emerald-200 flex items-center gap-2.5">
                  <CheckCircleIcon className="w-5 h-5 shrink-0" />
                  <span>Zero mismatches detected. Proposed action matches the locked Intent Receipt.</span>
                </div>
              )}

              {selectedRequest?.escalation?.isEscalated && (
                <div className="mt-4 flex justify-end">
                  <button
                    type="button"
                    onClick={() => setReviewModalReq(selectedRequest)}
                    className="btn-ghost rounded-xl px-4 py-2 text-xs font-semibold text-amber-200 border-amber-400/40"
                  >
                    Open Human Escalation Review →
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // HUMAN ESCALATIONS TAB
  if (activeTab === 'escalations') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div className="glass-panel rounded-3xl p-6">
          <div className="flex items-center gap-3 mb-5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15 text-amber-300">
              <LayersIcon className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white">Human Escalation Workflow</h2>
              <p className="text-xs text-slate-400">Review blocked or high-drift cases, record decisions, and publish final verification</p>
            </div>
          </div>

          <div className="space-y-4">
            {escalatedCases.map((c) => (
              <div key={c.id} className="glass-card rounded-2xl p-5 border border-white/10">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-amber-300">{c.escalation?.ticketId}</span>
                      <span className="font-mono text-xs text-slate-400">({c.id})</span>
                      <StatusBadge decision={c.verification?.decision} size="sm" showPulse={false} />
                    </div>
                    <h4 className="text-base font-bold text-white mt-1.5">
                      {c.customerName} · {c.productName}
                    </h4>
                    <p className="text-xs text-slate-300 mt-1">{c.escalation?.reason}</p>
                    <p className="text-[11px] text-slate-400 mt-1">
                      Assigned: <span className="text-slate-200">{c.escalation?.assignedTo}</span> · Status:{' '}
                      <span className="text-tealx-300 font-semibold">{c.escalation?.status}</span>
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setReviewModalReq(c)}
                    className="btn-primary rounded-xl px-4 py-2 text-xs font-semibold"
                  >
                    Case Review
                  </button>
                </div>

                {/* Mini Timeline */}
                {c.escalation?.timeline?.length > 0 && (
                  <div className="mt-4 pt-3 border-t border-white/10 space-y-1.5">
                    {c.escalation.timeline.map((t, i) => (
                      <div key={i} className="flex items-start gap-2 text-xs text-slate-300">
                        <span className="font-mono text-slate-500 shrink-0">{t.time}</span>
                        <span className="font-semibold text-tealx-300 shrink-0">{t.actor}:</span>
                        <span>{t.note}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Review Modal */}
        <Modal
          isOpen={Boolean(reviewModalReq)}
          onClose={() => setReviewModalReq(null)}
          title={`Human Case Review — ${reviewModalReq?.id || ''}`}
          subtitle={`${reviewModalReq?.escalation?.ticketId || ''} · ${reviewModalReq?.companyName || ''}`}
        >
          {reviewModalReq && (
            <div className="space-y-4">
              <div className="rounded-2xl bg-navy-950/70 border border-white/10 p-4 text-sm text-white">
                “{reviewModalReq.customerMessage}”
              </div>
              <div className="flex items-center justify-between text-xs">
                <StatusBadge decision={reviewModalReq.verification?.decision} size="sm" />
                <span className="font-mono text-slate-300">
                  Risk Score: {reviewModalReq.verification?.riskScore}/100
                </span>
              </div>
              <p className="text-xs text-slate-300 leading-relaxed">
                <strong className="text-white">Recommended Fix: </strong>
                {reviewModalReq.verification?.recommendedAction}
              </p>
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  Supervisor Review Note
                </label>
                <textarea
                  rows={3}
                  value={resolutionNote}
                  onChange={(e) => setResolutionNote(e.target.value)}
                  className="glass-input w-full rounded-xl p-3 text-sm"
                  placeholder="Document how the mismatch was corrected to match the customer's Intent Receipt..."
                />
              </div>
              <div className="flex flex-wrap justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => handleSubmitReview(false)}
                  className="btn-ghost rounded-xl px-4 py-2 text-xs font-semibold"
                >
                  Log Review Note
                </button>
                <button
                  type="button"
                  onClick={() => handleSubmitReview(true)}
                  className="btn-primary rounded-xl px-5 py-2 text-xs font-semibold"
                >
                  Approve Fix & Final Verify
                </button>
              </div>
            </div>
          )}
        </Modal>
      </div>
    );
  }

  // EVIDENCE & COMMITMENTS TAB
  return (
    <div className="space-y-5 animate-fade-in">
      <div className="glass-panel rounded-3xl p-6">
        <div className="flex items-center gap-3 mb-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-300">
            <ClipboardListIcon className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-white">Business Evidence & Commitment Ledger</h2>
            <p className="text-xs text-slate-400">Audit-grade trail linking messages, signed Intent Receipts, and fulfillment promises</p>
          </div>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {requests.map((r) => (
            <div key={r.id} className="glass-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <span className="font-mono text-xs font-bold text-tealx-300">{r.id} · {r.receipt?.receiptId}</span>
                  <h4 className="text-sm font-bold text-white mt-0.5">{r.companyName} — {r.productName}</h4>
                </div>
                <StatusBadge decision={r.verification?.decision} size="sm" showPulse={false} />
              </div>
              <div className="space-y-1.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Evidence Vault</p>
                {(r.evidence || []).map((ev) => (
                  <div key={ev.id} className="flex items-center justify-between text-xs rounded-lg bg-white/5 px-3 py-2">
                    <span className="text-slate-200">{ev.label}</span>
                    <span className="font-mono text-[10px] text-tealx-300">{ev.timestamp}</span>
                  </div>
                ))}
              </div>
              <div className="space-y-1.5 pt-1">
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Commitments</p>
                {(r.commitments || []).map((cm) => (
                  <div key={cm.id} className="flex items-center justify-between text-xs rounded-lg bg-emerald-500/8 border border-emerald-400/20 px-3 py-2">
                    <span className="text-emerald-100">{cm.title}</span>
                    <span className="text-[10px] font-semibold text-emerald-300">{cm.status}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Case Review Modal accessible globally in Company Portal */}
      <Modal
        isOpen={Boolean(reviewModalReq)}
        onClose={() => setReviewModalReq(null)}
        title={`Case Review — ${reviewModalReq?.id || ''}`}
      >
        {reviewModalReq && (
          <div className="space-y-4">
            <p className="text-sm text-white">“{reviewModalReq.customerMessage}”</p>
            <textarea
              rows={3}
              value={resolutionNote}
              onChange={(e) => setResolutionNote(e.target.value)}
              className="glass-input w-full rounded-xl p-3 text-sm"
              placeholder="Enter review note..."
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => handleSubmitReview(true)} className="btn-primary rounded-xl px-4 py-2 text-xs">
                Resolve & Final Verify
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

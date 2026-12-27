import React, { useMemo, useState } from 'react';
import { useClariX } from '../context/ClariXContext.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import AnimatedCounter from '../components/common/AnimatedCounter.jsx';
import StatusBadge, { STATUS_STYLES } from '../components/common/StatusBadge.jsx';
import IntentReceiptCard from '../components/common/IntentReceiptCard.jsx';
import WorkflowTracker from '../components/common/WorkflowTracker.jsx';
import { SkeletonCard, ProgressBar } from '../components/common/SkeletonLoader.jsx';
import {
  SendIcon,
  ReceiptIcon,
  CheckCircleIcon,
  ClockIcon,
  ShieldAlertIcon,
  SparklesIcon,
  BellIcon,
  ArrowUpRightIcon,
} from '../components/common/Icons.jsx';

const SHOWCASE_MESSAGE =
  'Enakku refund venam. Replacement mattum podhum. Office address ku deliver pannunga.';

export default function CustomerPortal() {
  const {
    requests,
    selectedRequest,
    setSelectedRequestId,
    activeTab,
    navigatePortal,
    globalSearch,
    isSyncing,
    notifications,
    markNotificationRead,
    markAllNotificationsRead,
    submitCustomerRequest,
    confirmIntentReceipt,
    correctIntentReceipt,
  } = useClariX();
  const { user } = useAuth();

  // Submit form state
  const [companyName, setCompanyName] = useState('NovaMart Retail');
  const [productName, setProductName] = useState('AeroSound Pro Wireless Headset');
  const [orderId, setOrderId] = useState('ORD-89104');
  const [channel, setChannel] = useState('WhatsApp Voice-to-Text (Tanglish)');
  const [deliveryAddress, setDeliveryAddress] = useState('Office — Olympia Tech Park, Guindy, Chennai 600032');
  const [message, setMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const filteredRequests = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    if (!q) return requests;
    return requests.filter(
      (r) =>
        r.id.toLowerCase().includes(q) ||
        r.productName.toLowerCase().includes(q) ||
        r.companyName.toLowerCase().includes(q) ||
        r.customerMessage.toLowerCase().includes(q)
    );
  }, [requests, globalSearch]);

  const stats = useMemo(() => {
    const confirmed = requests.filter(
      (r) => r.receipt?.status === 'confirmed' || r.receipt?.status === 'corrected'
    ).length;
    const protectedCount = requests.filter((r) => r.verification?.decision === 'BLOCK').length;
    const commitments = requests.reduce((sum, r) => sum + (r.commitments?.length || 0), 0);
    return { total: requests.length, confirmed, protectedCount, commitments };
  }, [requests]);

  const handleLoadShowcase = () => {
    setCompanyName('NovaMart Retail');
    setProductName('AeroSound Pro Wireless Headset');
    setOrderId('ORD-89104');
    setChannel('WhatsApp Voice-to-Text (Tanglish)');
    setDeliveryAddress('Office — Olympia Tech Park, Guindy, Chennai 600032');
    setMessage(SHOWCASE_MESSAGE);
  };

  const handleCreateRequest = (e) => {
    e.preventDefault();
    if (!message.trim()) return;
    setSubmitting(true);
    window.setTimeout(() => {
      submitCustomerRequest({
        customerName: user?.name || 'Arjun Karthik',
        customerId: user?.id || 'USR-CUST-01',
        companyName,
        productName,
        orderId,
        channel,
        message: message.trim(),
        deliveryAddress,
      });
      setMessage('');
      setSubmitting(false);
      navigatePortal('customer', 'receipt');
    }, 520);
  };

  if (isSyncing) {
    return (
      <div className="space-y-5 animate-fade-in">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => <SkeletonCard key={i} rows={1} />)}
        </div>
        <SkeletonCard rows={4} />
      </div>
    );
  }

  // OVERVIEW TAB
  if (activeTab === 'overview') {
    return (
      <div className="space-y-6 animate-fade-in">
        {/* Welcome Hero Banner */}
        <div className="glass-panel rounded-3xl p-6 md:p-7 relative overflow-hidden border border-tealx-400/20">
          <div className="pointer-events-none absolute -top-20 -right-12 h-56 w-56 rounded-full bg-tealx-400/18 blur-3xl" />
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5 relative">
            <div className="max-w-2xl">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-tealx-500/15 border border-tealx-400/35 px-3 py-1 text-[11px] font-semibold text-tealx-200 mb-3">
                <SparklesIcon className="w-3.5 h-3.5" />
                Protected by ClariX Customer Intent Receipts
              </span>
              <h2 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
                Welcome back, {user?.name?.split(' ')[0] || 'Arjun'}
              </h2>
              <p className="mt-1.5 text-sm text-slate-300 leading-relaxed">
                Every request you submit generates a verifiable Intent Receipt so companies can never override your rejected actions or misroute your delivery.
              </p>
            </div>
            <div className="flex flex-wrap gap-3 shrink-0">
              <button
                type="button"
                onClick={() => navigatePortal('customer', 'submit')}
                className="btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-3 text-sm"
              >
                <SendIcon className="w-4 h-4" />
                New Request
              </button>
              <button
                type="button"
                onClick={() => {
                  setSelectedRequestId('CLX-2041');
                  navigatePortal('customer', 'receipt');
                }}
                className="btn-ghost inline-flex items-center gap-2 rounded-xl px-5 py-3 text-sm"
              >
                <ReceiptIcon className="w-4 h-4 text-tealx-300" />
                View Showcase Receipt
              </button>
            </div>
          </div>
        </div>

        {/* Animated KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {[
            { label: 'Active Requests', value: stats.total, sub: 'Tracked in real time', Icon: ReceiptIcon, color: 'text-tealx-300', bg: 'bg-tealx-500/15' },
            { label: 'Confirmed Receipts', value: stats.confirmed, sub: 'Locked as source of truth', Icon: CheckCircleIcon, color: 'text-emerald-300', bg: 'bg-emerald-500/15' },
            { label: 'Wrong Actions Blocked', value: stats.protectedCount, sub: 'Rejected refunds stopped', Icon: ShieldAlertIcon, color: 'text-rose-300', bg: 'bg-rose-500/15' },
            { label: 'Tracked Commitments', value: stats.commitments, sub: 'Delivery & SLA promises', Icon: ClockIcon, color: 'text-sky-300', bg: 'bg-sky-500/15' },
          ].map((card) => {
            const Icon = card.Icon;
            return (
              <div key={card.label} className="glass-card rounded-2xl p-5">
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-xs font-medium text-slate-400">{card.label}</p>
                    <p className="mt-2 text-3xl font-extrabold text-white">
                      <AnimatedCounter value={card.value} />
                    </p>
                  </div>
                  <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${card.bg} ${card.color}`}>
                    <Icon className="w-5 h-5" />
                  </div>
                </div>
                <p className="mt-2 text-xs text-slate-400">{card.sub}</p>
              </div>
            );
          })}
        </div>

        {/* Showcase Workflow Tracker */}
        <WorkflowTracker
          currentStage={selectedRequest?.workflowStage || 5}
          decision={selectedRequest?.verification?.decision || 'BLOCK'}
        />

        {/* Quick Intent Receipt + Request List */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div className="xl:col-span-7">
            <IntentReceiptCard
              request={selectedRequest}
              onConfirm={(id) => confirmIntentReceipt(id, user?.name || 'Customer')}
              onCorrect={(id, data) => correctIntentReceipt(id, data, user?.name || 'Customer')}
            />
          </div>

          <div className="xl:col-span-5 glass-panel rounded-3xl p-5 flex flex-col">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-bold text-white">Your Requests</h3>
                <p className="text-xs text-slate-400">Select any item to inspect its receipt</p>
              </div>
              <button
                type="button"
                onClick={() => navigatePortal('customer', 'tracking')}
                className="text-xs font-semibold text-tealx-300 hover:text-tealx-200 inline-flex items-center gap-1"
              >
                Track all <ArrowUpRightIcon className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="space-y-3 overflow-y-auto max-h-[440px] pr-1">
              {filteredRequests.map((req) => {
                const active = req.id === selectedRequest?.id;
                return (
                  <button
                    key={req.id}
                    type="button"
                    onClick={() => setSelectedRequestId(req.id)}
                    className={`w-full text-left rounded-2xl p-4 border transition-all duration-200 ${
                      active
                        ? 'bg-tealx-500/14 border-tealx-400/45 shadow-glow-teal'
                        : 'bg-white/[0.03] border-white/10 hover:bg-white/[0.07] hover:border-white/25'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-tealx-300">{req.id}</span>
                      <StatusBadge decision={req.verification?.decision} size="sm" showPulse={active} />
                    </div>
                    <p className="mt-1.5 text-sm font-semibold text-white truncate">{req.productName}</p>
                    <p className="mt-0.5 text-xs text-slate-400 line-clamp-2">“{req.customerMessage}”</p>
                    <div className="mt-2.5 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{req.companyName}</span>
                      <span className="capitalize text-slate-300">{req.receipt?.status?.replace('_', ' ')}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // SUBMIT REQUEST TAB
  if (activeTab === 'submit') {
    return (
      <div className="max-w-4xl mx-auto space-y-6 animate-fade-in">
        <div className="glass-panel rounded-3xl p-6 md:p-8 border border-tealx-400/20">
          <div className="flex flex-wrap items-start justify-between gap-4 pb-5 border-b border-white/10">
            <div>
              <h2 className="text-2xl font-bold text-white tracking-tight">Submit Customer Request</h2>
              <p className="text-sm text-slate-400 mt-1">
                ClariX understands English, Tanglish (Tamil-English), and Hinglish to generate a locked Intent Receipt instantly.
              </p>
            </div>
            <button
              type="button"
              onClick={handleLoadShowcase}
              className="btn-ghost inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold text-tealx-200 border-tealx-400/35"
            >
              <SparklesIcon className="w-4 h-4 text-tealx-300" />
              Load Tanglish Demo
            </button>
          </div>

          <form onSubmit={handleCreateRequest} className="mt-6 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Company / Store</label>
                <select
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
                >
                  <option className="bg-navy-900">NovaMart Retail</option>
                  <option className="bg-navy-900">SkyLine Electronics</option>
                  <option className="bg-navy-900">FreshCart Direct</option>
                  <option className="bg-navy-900">Aura Apparel</option>
                  <option className="bg-navy-900">PulseCare Pharma</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Order ID</label>
                <input
                  type="text"
                  value={orderId}
                  onChange={(e) => setOrderId(e.target.value)}
                  className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Product / Service</label>
                <input
                  type="text"
                  required
                  value={productName}
                  onChange={(e) => setProductName(e.target.value)}
                  className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Communication Channel</label>
                <select
                  value={channel}
                  onChange={(e) => setChannel(e.target.value)}
                  className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
                >
                  <option className="bg-navy-900">WhatsApp Voice-to-Text (Tanglish)</option>
                  <option className="bg-navy-900">Web Support Chat</option>
                  <option className="bg-navy-900">Email Ticket</option>
                  <option className="bg-navy-900">In-App Support</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                Preferred Delivery Destination
              </label>
              <input
                type="text"
                value={deliveryAddress}
                onChange={(e) => setDeliveryAddress(e.target.value)}
                className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
                placeholder="e.g., Office — Olympia Tech Park, Guindy, Chennai 600032"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                Your Request Message (Natural Language)
              </label>
              <textarea
                rows={4}
                required
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                className="glass-input w-full rounded-2xl p-4 text-sm leading-relaxed"
                placeholder='Example: "Enakku refund venam. Replacement mattum podhum. Office address ku deliver pannunga."'
              />
              <p className="mt-1.5 text-[11px] text-slate-400">
                Try mentioning what you <span className="text-emerald-300 font-semibold">want</span> and what you{' '}
                <span className="text-rose-300 font-semibold">reject</span> (e.g., &ldquo;refund venam&rdquo;, &ldquo;no store credit&rdquo;, &ldquo;do not cancel&rdquo;).
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setMessage('')}
                className="btn-ghost rounded-xl px-5 py-2.5 text-sm"
              >
                Clear
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-2.5 text-sm disabled:opacity-60"
              >
                {submitting ? (
                  <>
                    <span className="h-4 w-4 rounded-full border-2 border-white/30 border-t-white animate-spin" />
                    Generating Intent Receipt...
                  </>
                ) : (
                  <>
                    <SparklesIcon className="w-4 h-4" />
                    Generate Customer Intent Receipt
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  // INTENT RECEIPT TAB
  if (activeTab === 'receipt') {
    return (
      <div className="space-y-6 animate-fade-in">
        {/* Request selector chips */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          {filteredRequests.map((req) => {
            const active = req.id === selectedRequest?.id;
            return (
              <button
                key={req.id}
                type="button"
                onClick={() => setSelectedRequestId(req.id)}
                className={`shrink-0 inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold border transition ${
                  active
                    ? 'bg-tealx-500/20 border-tealx-400/50 text-white shadow-glow-teal'
                    : 'bg-white/5 border-white/10 text-slate-400 hover:text-white'
                }`}
              >
                <span className="font-mono">{req.id}</span>
                <span className="hidden sm:inline max-w-[140px] truncate">{req.productName}</span>
              </button>
            );
          })}
        </div>

        <WorkflowTracker
          currentStage={selectedRequest?.workflowStage || 2}
          decision={selectedRequest?.verification?.decision || 'CLARIFY'}
        />

        <IntentReceiptCard
          request={selectedRequest}
          onConfirm={(id) => confirmIntentReceipt(id, user?.name || 'Customer')}
          onCorrect={(id, data) => correctIntentReceipt(id, data, user?.name || 'Customer')}
        />

        {/* Proposed Action Feedback to Customer */}
        {selectedRequest?.proposedAction && (
          <div className="glass-panel rounded-3xl p-6 border border-white/10">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
              <div>
                <h4 className="text-base font-bold text-white">Company Verification Status</h4>
                <p className="text-xs text-slate-400">
                  Real-time check of {selectedRequest.companyName}&rsquo;s proposed action
                </p>
              </div>
              <StatusBadge decision={selectedRequest.verification?.decision} size="lg" />
            </div>
            <p className="text-sm text-slate-200 leading-relaxed">
              {selectedRequest.verification?.mismatchSummary}
            </p>
            <div className="mt-4 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => navigatePortal('company', 'verify')}
                className="btn-ghost rounded-xl px-4 py-2 text-xs font-semibold text-tealx-200"
              >
                Inspect in Company Portal →
              </button>
            </div>
          </div>
        )}
      </div>
    );
  }

  // TRACKING & COMMITMENTS TAB
  if (activeTab === 'tracking') {
    const allCommitments = filteredRequests.flatMap((r) =>
      (r.commitments || []).map((c) => ({ ...c, requestId: r.id, companyName: r.companyName, decision: r.verification?.decision }))
    );

    return (
      <div className="space-y-6 animate-fade-in">
        <div className="glass-panel rounded-3xl p-6">
          <h3 className="text-lg font-bold text-white mb-1">Request Status Tracking</h3>
          <p className="text-xs text-slate-400 mb-5">Live verification status across all customer requests</p>
          <div className="space-y-4">
            {filteredRequests.map((req) => (
              <div
                key={req.id}
                className="rounded-2xl bg-white/[0.03] border border-white/10 p-4 hover:border-tealx-400/35 transition"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-tealx-300">{req.id}</span>
                      <span className="text-xs text-slate-400">· {req.companyName}</span>
                    </div>
                    <p className="text-sm font-semibold text-white mt-0.5">{req.productName}</p>
                    <p className="text-xs text-slate-400 mt-0.5">{req.verification?.finalStatus}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge decision={req.verification?.decision} size="sm" />
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedRequestId(req.id);
                        navigatePortal('customer', 'receipt');
                      }}
                      className="btn-ghost rounded-lg px-3 py-1.5 text-xs font-semibold"
                    >
                      Open
                    </button>
                  </div>
                </div>
                <div className="mt-3">
                  <ProgressBar
                    value={Math.round((req.workflowStage / 9) * 100)}
                    color={
                      req.verification?.decision === 'BLOCK'
                        ? 'red'
                        : req.verification?.decision === 'APPROVE'
                          ? 'green'
                          : req.verification?.decision === 'REVIEW'
                            ? 'orange'
                            : 'blue'
                    }
                    label={`Workflow Step ${req.workflowStage} of 9`}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="glass-panel rounded-3xl p-6">
          <h3 className="text-lg font-bold text-white mb-1">Commitment Tracker</h3>
          <p className="text-xs text-slate-400 mb-5">Promises locked by ClariX verification receipts</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {allCommitments.map((c) => (
              <div key={c.id} className="glass-card rounded-2xl p-4 flex items-start justify-between gap-3">
                <div>
                  <span className="font-mono text-[10px] text-tealx-300">{c.requestId} · {c.id}</span>
                  <h4 className="text-sm font-bold text-white mt-1">{c.title}</h4>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Owner: <span className="text-slate-200">{c.owner}</span> · Due: {c.dueDate}
                  </p>
                  <p className="mt-2 text-xs font-semibold text-tealx-200">{c.status}</p>
                </div>
                <span
                  className={`shrink-0 rounded-full px-2.5 py-1 text-[10px] font-bold border ${
                    c.verified
                      ? 'bg-emerald-500/15 border-emerald-400/35 text-emerald-300'
                      : 'bg-amber-500/15 border-amber-400/35 text-amber-300'
                  }`}
                >
                  {c.verified ? 'Protected' : 'Pending'}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  // NOTIFICATIONS TAB
  return (
    <div className="glass-panel rounded-3xl p-6 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 mb-5 border-b border-white/10">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-tealx-500/15 text-tealx-300">
            <BellIcon className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white">Notification Center</h3>
            <p className="text-xs text-slate-400">Real-time receipt, block, review, and approval updates</p>
          </div>
        </div>
        <button type="button" onClick={markAllNotificationsRead} className="btn-ghost rounded-xl px-4 py-2 text-xs font-semibold">
          Mark all as read
        </button>
      </div>
      <div className="space-y-3">
        {notifications.map((n) => {
          const cfg = STATUS_STYLES[n.type] || STATUS_STYLES.CLARIFY;
          return (
            <div
              key={n.id}
              onClick={() => markNotificationRead(n.id)}
              className={`cursor-pointer rounded-2xl p-4 border transition flex flex-wrap items-start justify-between gap-3 ${
                n.read
                  ? 'bg-white/[0.02] border-white/10'
                  : 'bg-tealx-500/[0.07] border-tealx-400/35 shadow-glow-teal'
              }`}
            >
              <div className="space-y-1 max-w-2xl">
                <div className="flex items-center gap-2">
                  <StatusBadge decision={n.type} size="sm" showPulse={!n.read} />
                  <span className="text-sm font-bold text-white">{n.title}</span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">{n.message}</p>
              </div>
              <div className="flex items-center gap-2">
                <span className={`text-[11px] font-medium ${cfg.text}`}>{n.time}</span>
                {n.requestId && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedRequestId(n.requestId);
                      navigatePortal('customer', 'receipt');
                    }}
                    className="btn-ghost rounded-lg px-2.5 py-1 text-[11px]"
                  >
                    Inspect
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

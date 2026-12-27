import React, { useMemo, useState } from 'react';
import { useAuth } from '../context/AuthContext.jsx';
import { useClariX } from '../context/ClariXContext.jsx';
import {
  PROJECTS,
  SERVICE_CATEGORIES,
  TIMEZONES,
  ENVIRONMENTS,
} from '../data/mockData.js';
import StatusBadge from '../components/common/StatusBadge.jsx';
import Timeline from '../components/common/Timeline.jsx';
import Modal from '../components/common/Modal.jsx';
import ActionComparisonTable from '../components/common/ActionComparisonTable.jsx';
import {
  PlusIcon,
  CheckCircleIcon,
  FileTextIcon,
  GitCompareIcon,
  ArrowRightIcon,
} from '../components/common/Icons.jsx';

export default function ClientWorkspace() {
  const { user } = useAuth();
  const {
    cases,
    selectedCase,
    setSelectedCaseId,
    activeSection,
    setActiveSection,
    globalSearch,
    submitServiceRequest,
    confirmReceipt,
    submitReceiptCorrection,
    cancelReceipt,
  } = useClariX();

  // New request form state
  const [project, setProject] = useState(PROJECTS[0].name);
  const [category, setCategory] = useState(SERVICE_CATEGORIES[0]);
  const [subject, setSubject] = useState('');
  const [originalMessage, setOriginalMessage] = useState('');
  const [language, setLanguage] = useState('English');
  const [environment, setEnvironment] = useState('UAT');
  const [deadline, setDeadline] = useState('2026-12-30T16:00');
  const [clientTimezone, setClientTimezone] = useState(user?.timezone || 'Europe/London (GMT)');
  const [restrictions, setRestrictions] = useState('');

  // Receipt correction modal
  const [correctionOpen, setCorrectionOpen] = useState(false);
  const [corrEnv, setCorrEnv] = useState('UAT');
  const [corrRestrictions, setCorrRestrictions] = useState('');
  const [corrMessage, setCorrMessage] = useState('');
  const [corrSummary, setCorrSummary] = useState('');

  const filteredCases = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    if (!q) return cases;
    return cases.filter(
      (c) =>
        c.id.toLowerCase().includes(q) ||
        c.project.toLowerCase().includes(q) ||
        c.subject.toLowerCase().includes(q) ||
        c.originalMessage.toLowerCase().includes(q)
    );
  }, [cases, globalSearch]);

  const awaitingConfirmation = cases.filter(
    (c) => c.receipt?.status === 'pending_confirmation'
  );
  const verifiedOutcomes = cases.filter((c) => c.outcomeStatus === 'Verified outcome');
  const upcomingCommitments = cases.flatMap((c) =>
    (c.commitments || []).map((cm) => ({ ...cm, caseId: c.id, project: c.project }))
  );

  const openCorrection = () => {
    setCorrEnv(selectedCase.receipt?.environment || 'UAT');
    setCorrRestrictions(selectedCase.receipt?.restrictions || '');
    setCorrMessage(selectedCase.originalMessage || '');
    setCorrSummary('');
    setCorrectionOpen(true);
  };

  const handleSaveCorrection = (e) => {
    e.preventDefault();
    submitReceiptCorrection(
      selectedCase.id,
      {
        environment: corrEnv,
        restrictions: corrRestrictions,
        originalMessage: corrMessage,
        summary: corrSummary || `Revised environment to ${corrEnv} and updated restrictions.`,
      },
      user?.name || 'Client'
    );
    setCorrectionOpen(false);
  };

  const handleCreate = (e) => {
    e.preventDefault();
    if (!subject.trim() || !originalMessage.trim()) return;
    const projMeta = PROJECTS.find((p) => p.name === project);
    submitServiceRequest({
      project,
      service: projMeta?.service,
      category,
      subject: subject.trim(),
      originalMessage: originalMessage.trim(),
      language,
      environment,
      deadline,
      clientTimezone,
      restrictions: restrictions.trim(),
      clientName: user?.name,
      clientOrg: user?.organization,
    });
    setSubject('');
    setOriginalMessage('');
    setRestrictions('');
    setActiveSection('receipt');
  };

  // A. CLIENT OVERVIEW (Actionable lists, restrained layout)
  if (activeSection === 'overview') {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">
              Client overview
            </h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Review instructions awaiting confirmation, active commitments and verified delivery outcomes.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setActiveSection('new-request')}
            className="cx-btn-primary inline-flex items-center gap-1.5 px-3.5 py-2"
          >
            <PlusIcon className="w-4 h-4" />
            New service request
          </button>
        </div>

        {/* Action required: Requests awaiting confirmation */}
        {awaitingConfirmation.length > 0 && (
          <section className="cx-panel overflow-hidden">
            <div className="px-4 py-3 border-b border-cx-border bg-cx-subtle/60 flex items-center justify-between">
              <h2 className="text-[13.5px] font-semibold text-cx-primary">
                Awaiting your confirmation ({awaitingConfirmation.length})
              </h2>
              <span className="text-xs text-cx-muted">
                Execution is paused until confirmed
              </span>
            </div>
            <div className="divide-y divide-cx-border">
              {awaitingConfirmation.map((c) => (
                <div key={c.id} className="px-4 py-3.5 flex flex-wrap items-center justify-between gap-3 hover:bg-cx-hover/40 transition-colors">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="cx-mono text-xs font-medium text-cx-primary">{c.id}</span>
                      <span className="text-xs text-cx-muted">{c.project}</span>
                      <StatusBadge status="pending_confirmation" size="sm" />
                    </div>
                    <p className="text-[13.5px] font-medium text-cx-primary mt-1 truncate">{c.subject}</p>
                    <p className="text-xs text-cx-secondary mt-0.5 line-clamp-1">&ldquo;{c.originalMessage}&rdquo;</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedCaseId(c.id);
                      setActiveSection('receipt');
                    }}
                    className="cx-btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
                  >
                    Review receipt
                    <ArrowRightIcon className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Recent Service Requests */}
          <section className="lg:col-span-7 cx-panel overflow-hidden">
            <div className="px-4 py-3 border-b border-cx-border flex items-center justify-between">
              <h2 className="text-[14px] font-semibold text-cx-primary">Service requests</h2>
              <button
                type="button"
                onClick={() => setActiveSection('requests')}
                className="text-xs font-medium text-cx-accent hover:underline"
              >
                View all
              </button>
            </div>
            <div className="divide-y divide-cx-border">
              {filteredCases.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => {
                    setSelectedCaseId(c.id);
                    setActiveSection('requests');
                  }}
                  className="w-full text-left px-4 py-3 flex items-center justify-between gap-3 hover:bg-cx-hover/50 transition-colors"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="cx-mono text-xs font-medium text-cx-primary">{c.id}</span>
                      <span className="text-xs text-cx-muted">{c.project} · <span className="cx-mono">{c.service}</span></span>
                    </div>
                    <p className="text-[13.5px] font-medium text-cx-primary mt-0.5 truncate">{c.subject}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <StatusBadge status={c.decision} size="sm" />
                  </div>
                </button>
              ))}
            </div>
          </section>

          {/* Upcoming Commitments & Recent Verified Outcomes */}
          <div className="lg:col-span-5 space-y-5">
            <section className="cx-panel overflow-hidden">
              <div className="px-4 py-3 border-b border-cx-border">
                <h2 className="text-[14px] font-semibold text-cx-primary">Upcoming commitments</h2>
              </div>
              <div className="divide-y divide-cx-border">
                {upcomingCommitments.slice(0, 4).map((cm) => (
                  <div key={cm.id} className="px-4 py-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="cx-mono text-[11px] text-cx-muted">{cm.caseId} · {cm.project}</span>
                      <span className="text-[11px] text-cx-secondary">{cm.remainingTime}</span>
                    </div>
                    <p className="text-[13px] font-medium text-cx-primary mt-0.5">{cm.promisedAction}</p>
                    <p className="text-[11.5px] text-cx-muted mt-0.5">{cm.ownerTeam} · {cm.deadlineClient}</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="cx-panel overflow-hidden">
              <div className="px-4 py-3 border-b border-cx-border">
                <h2 className="text-[14px] font-semibold text-cx-primary">Recent verified outcomes</h2>
              </div>
              {verifiedOutcomes.length === 0 ? (
                <p className="px-4 py-5 text-xs text-cx-muted">No verified outcomes yet.</p>
              ) : (
                <div className="divide-y divide-cx-border">
                  {verifiedOutcomes.map((c) => (
                    <div key={c.id} className="px-4 py-3 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[13px] font-medium text-cx-primary truncate">{c.subject}</p>
                        <p className="cx-mono text-[11px] text-cx-muted">{c.id} · Evidence attached</p>
                      </div>
                      <StatusBadge status="Verified outcome" size="sm" />
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
      </div>
    );
  }

  // B. NEW SERVICE REQUEST
  if (activeSection === 'new-request') {
    return (
      <div className="max-w-3xl space-y-6 animate-fade-in">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">
            New service request
          </h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Submit instructions in English, Tamil or Tanglish. Your original message is preserved verbatim alongside a confirmable Intent Receipt.
          </p>
        </div>

        <form onSubmit={handleCreate} className="cx-panel p-6 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Project</label>
              <select value={project} onChange={(e) => setProject(e.target.value)} className="cx-input w-full px-3 py-2">
                {PROJECTS.map((p) => (
                  <option key={p.id} value={p.name}>{p.name} ({p.service})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Request category</label>
              <select value={category} onChange={(e) => setCategory(e.target.value)} className="cx-input w-full px-3 py-2">
                {SERVICE_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Subject</label>
            <input
              type="text"
              required
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="e.g., Deploy build 2.5 to UAT only"
              className="cx-input w-full px-3 py-2"
            />
          </div>

          <div>
            <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Detailed instructions</label>
            <textarea
              rows={4}
              required
              value={originalMessage}
              onChange={(e) => setOriginalMessage(e.target.value)}
              placeholder="English, Tamil or Tanglish — e.g., 'Please deploy build 2.5 to UAT only. Production deploy pannadhinga until sign-off.'"
              className="cx-input w-full px-3 py-2 leading-relaxed"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Preferred language</label>
              <select value={language} onChange={(e) => setLanguage(e.target.value)} className="cx-input w-full px-3 py-2">
                <option>English</option>
                <option>Tamil</option>
                <option>Tanglish (Tamil-English)</option>
              </select>
            </div>
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Target environment</label>
              <select value={environment} onChange={(e) => setEnvironment(e.target.value)} className="cx-input w-full px-3 py-2">
                {ENVIRONMENTS.map((env) => (
                  <option key={env}>{env}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Timezone</label>
              <select value={clientTimezone} onChange={(e) => setClientTimezone(e.target.value)} className="cx-input w-full px-3 py-2">
                {TIMEZONES.map((tz) => (
                  <option key={tz}>{tz}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Desired completion</label>
              <input
                type="datetime-local"
                value={deadline}
                onChange={(e) => setDeadline(e.target.value)}
                className="cx-input w-full px-3 py-2 cx-mono text-[13px]"
              />
            </div>
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Scope / explicit restrictions</label>
              <input
                type="text"
                value={restrictions}
                onChange={(e) => setRestrictions(e.target.value)}
                placeholder="e.g., Hold Production until sign-off"
                className="cx-input w-full px-3 py-2"
              />
            </div>
          </div>

          <div className="pt-3 border-t border-cx-border flex items-center justify-end gap-2.5">
            <button type="button" onClick={() => setActiveSection('overview')} className="cx-btn-secondary px-4 py-2">
              Cancel
            </button>
            <button type="submit" className="cx-btn-primary px-4 py-2">
              Submit request
            </button>
          </div>
        </form>
      </div>
    );
  }

  // C. REQUEST DETAILS (Master-detail)
  if (activeSection === 'requests') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Requests</h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Inspect original instructions, proposed company actions, evidence and delivery status.
          </p>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Request list */}
          <div className="xl:col-span-4 cx-panel overflow-hidden divide-y divide-cx-border">
            {filteredCases.map((c) => {
              const active = c.id === selectedCase.id;
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setSelectedCaseId(c.id)}
                  className={`w-full text-left px-4 py-3.5 transition-colors ${
                    active ? 'bg-cx-accent-soft' : 'hover:bg-cx-hover/60'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="cx-mono text-xs font-semibold text-cx-primary">{c.id}</span>
                    <StatusBadge status={c.decision} size="sm" />
                  </div>
                  <p className="text-[13px] font-medium text-cx-primary mt-1 truncate">{c.subject}</p>
                  <p className="text-[11.5px] text-cx-muted mt-0.5">{c.project} · <span className="cx-mono">{c.service}</span></p>
                </button>
              );
            })}
          </div>

          {/* Request detail */}
          <div className="xl:col-span-8 space-y-5">
            <div className="cx-panel p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-cx-border">
                <div>
                  <div className="flex items-center gap-2 text-xs text-cx-muted">
                    <span className="cx-mono font-semibold text-cx-primary">{selectedCase.id}</span>
                    <span>·</span>
                    <span>{selectedCase.project} / <span className="cx-mono">{selectedCase.service}</span></span>
                    <span>·</span>
                    <span>{selectedCase.category}</span>
                  </div>
                  <h2 className="text-[18px] font-semibold text-cx-primary mt-1">{selectedCase.subject}</h2>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={selectedCase.decision} size="md" />
                  <StatusBadge status={selectedCase.outcomeStatus} size="md" />
                </div>
              </div>

              <div>
                <p className="text-[11.5px] font-medium text-cx-muted mb-1">Original client message ({selectedCase.language})</p>
                <p className="cx-subpanel p-3.5 text-[14px] text-cx-primary leading-relaxed">
                  &ldquo;{selectedCase.originalMessage}&rdquo;
                </p>
                {selectedCase.normalizedNote && (
                  <p className="mt-2 text-xs text-cx-secondary">
                    <strong className="font-medium text-cx-primary">English meaning:</strong> {selectedCase.normalizedNote}
                  </p>
                )}
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <h3 className="text-[13.5px] font-semibold text-cx-primary">Action comparison</h3>
                  <button
                    type="button"
                    onClick={() => setActiveSection('receipt')}
                    className="text-xs font-medium text-cx-accent hover:underline"
                  >
                    Open Intent Receipt
                  </button>
                </div>
                <ActionComparisonTable caseItem={selectedCase} />
              </div>
            </div>

            <div className="cx-panel p-5">
              <h3 className="text-[14px] font-semibold text-cx-primary mb-4">Activity timeline</h3>
              <Timeline items={selectedCase.timeline} />
            </div>
          </div>
        </div>
      </div>
    );
  }

  // D. INTENT RECEIPT
  if (activeSection === 'receipt') {
    const r = selectedCase.receipt;
    return (
      <div className="space-y-5 animate-fade-in max-w-4xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Intent receipt</h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Authoritative record of what you asked for, what is restricted, and what requires sign-off.
            </p>
          </div>
          <select
            value={selectedCase.id}
            onChange={(e) => setSelectedCaseId(e.target.value)}
            className="cx-input px-3 py-1.5 text-[13px]"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>{c.id} — {c.project}</option>
            ))}
          </select>
        </div>

        {/* Digital Receipt Sheet */}
        <article className="cx-panel overflow-hidden">
          <div className="px-6 py-4 bg-cx-subtle/70 border-b border-cx-border flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <FileTextIcon className="w-4 h-4 text-cx-secondary" />
              <span className="cx-mono text-[13px] font-semibold text-cx-primary">{r.receiptId}</span>
              <span className="cx-mono text-xs text-cx-muted">Version {r.activeVersion}</span>
            </div>
            <StatusBadge status={r.status} size="md" />
          </div>

          <div className="p-6 space-y-5">
            <div>
              <p className="text-[11.5px] font-medium text-cx-muted mb-1">Original message ({selectedCase.language})</p>
              <p className="text-[14.5px] text-cx-primary leading-relaxed">&ldquo;{selectedCase.originalMessage}&rdquo;</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-cx-border">
              <div>
                <p className="text-[11.5px] font-medium text-cx-muted mb-2">Requested actions</p>
                <ul className="space-y-1.5 text-[13.5px] text-cx-primary">
                  {(r.requestedActions || []).map((a, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <CheckCircleIcon className="w-4 h-4 text-cx-approved shrink-0 mt-0.5" />
                      <span>{a}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="text-[11.5px] font-medium text-cx-muted mb-2">Explicitly rejected / restricted</p>
                <ul className="space-y-1.5 text-[13.5px] text-cx-primary">
                  {(r.rejectedActions || []).map((a, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <span className="h-1.5 w-1.5 rounded-full mt-2 shrink-0" style={{ backgroundColor: 'var(--status-blocked)' }} />
                      <span>{a}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-4 border-t border-cx-border text-[13px]">
              <div>
                <p className="text-[11.5px] text-cx-muted">Environment</p>
                <p className="font-medium text-cx-primary mt-0.5">{r.environment}</p>
              </div>
              <div>
                <p className="text-[11.5px] text-cx-muted">Permitted scope</p>
                <p className="font-medium text-cx-primary mt-0.5">{r.permittedScope}</p>
              </div>
              <div>
                <p className="text-[11.5px] text-cx-muted">Deadline</p>
                <p className="cx-mono text-[12.5px] text-cx-primary mt-0.5">{r.deadline}</p>
              </div>
            </div>

            <div className="cx-subpanel p-3.5 text-[12.5px] text-cx-secondary">
              <strong className="text-cx-primary font-medium">Restrictions: </strong>
              {r.restrictions}
            </div>

            <div className="pt-4 border-t border-cx-border flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-cx-muted max-w-md">
                Confirming locks Version {r.activeVersion} as the verification baseline. Requesting a correction supersedes this version and invalidates approvals tied to it.
              </p>
              <div className="flex flex-wrap items-center gap-2">
                {r.versions?.length > 1 && (
                  <button
                    type="button"
                    onClick={() => setActiveSection('versions')}
                    className="cx-btn-ghost inline-flex items-center gap-1.5 px-3 py-2 text-xs"
                  >
                    <GitCompareIcon className="w-3.5 h-3.5" />
                    Previous versions ({r.versions.length})
                  </button>
                )}
                {r.status !== 'cancelled' && (
                  <button
                    type="button"
                    onClick={() => cancelReceipt(selectedCase.id, user?.name || 'Client')}
                    className="cx-btn-danger px-3 py-2"
                  >
                    Cancel receipt
                  </button>
                )}
                <button
                  type="button"
                  onClick={openCorrection}
                  className="cx-btn-secondary px-3.5 py-2"
                >
                  Request correction
                </button>
                <button
                  type="button"
                  disabled={r.status === 'cancelled'}
                  onClick={() => confirmReceipt(selectedCase.id, user?.name || 'Client')}
                  className="cx-btn-primary px-4 py-2"
                >
                  {r.status === 'confirmed' ? 'Re-confirm receipt' : 'Confirm receipt'}
                </button>
              </div>
            </div>
          </div>
        </article>

        <Modal
          isOpen={correctionOpen}
          onClose={() => setCorrectionOpen(false)}
          title="Request receipt correction"
          subtitle={`Creates Version ${r.activeVersion + 1} for ${r.receiptId} and supersedes Version ${r.activeVersion}.`}
        >
          <form onSubmit={handleSaveCorrection} className="space-y-4">
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Updated environment</label>
              <select value={corrEnv} onChange={(e) => setCorrEnv(e.target.value)} className="cx-input w-full px-3 py-2">
                {ENVIRONMENTS.map((env) => <option key={env}>{env}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Updated instruction</label>
              <textarea
                rows={3}
                value={corrMessage}
                onChange={(e) => setCorrMessage(e.target.value)}
                className="cx-input w-full px-3 py-2"
              />
            </div>
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Restrictions / exclusions</label>
              <input
                type="text"
                value={corrRestrictions}
                onChange={(e) => setCorrRestrictions(e.target.value)}
                className="cx-input w-full px-3 py-2"
              />
            </div>
            <div>
              <label className="block text-[12.5px] font-medium text-cx-primary mb-1.5">Summary of change</label>
              <input
                type="text"
                value={corrSummary}
                onChange={(e) => setCorrSummary(e.target.value)}
                placeholder="e.g., Restricted deployment to UAT only"
                className="cx-input w-full px-3 py-2"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setCorrectionOpen(false)} className="cx-btn-secondary px-4 py-2">
                Cancel
              </button>
              <button type="submit" className="cx-btn-primary px-4 py-2">
                Publish Version {r.activeVersion + 1}
              </button>
            </div>
          </form>
        </Modal>
      </div>
    );
  }

  // E. RECEIPT VERSION COMPARISON
  if (activeSection === 'versions') {
    const versions = selectedCase.receipt?.versions || [];
    const prev = versions.length >= 2 ? versions[versions.length - 2] : versions[0];
    const curr = versions[versions.length - 1];
    const changedEnv = prev?.environment !== curr?.environment;

    return (
      <div className="space-y-5 animate-fade-in max-w-5xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">
              Receipt version comparison
            </h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Compare prior and active instructions side by side. Superseded approvals are marked invalidated.
            </p>
          </div>
          <select
            value={selectedCase.id}
            onChange={(e) => setSelectedCaseId(e.target.value)}
            className="cx-input px-3 py-1.5 text-[13px]"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>{c.id} ({c.receipt.versions.length}v)</option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Previous version */}
          <div className="cx-panel p-5 space-y-3 opacity-90">
            <div className="flex items-center justify-between pb-3 border-b border-cx-border">
              <span className="cx-mono text-[13px] font-semibold text-cx-primary">
                Version {prev.version}
              </span>
              <StatusBadge status={prev.status} size="sm" />
            </div>
            <p className="text-[13.5px] text-cx-secondary">&ldquo;{prev.originalMessage}&rdquo;</p>
            <dl className="text-[13px] space-y-2 pt-2 border-t border-cx-border">
              <div className="flex justify-between">
                <dt className="text-cx-muted">Environment</dt>
                <dd className="font-medium text-cx-primary">{prev.environment}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-cx-muted">Action</dt>
                <dd className="font-medium text-cx-primary">{prev.action}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-cx-muted">Restrictions</dt>
                <dd className="text-cx-secondary text-right max-w-[60%]">{prev.restrictions}</dd>
              </div>
            </dl>
            {prev.invalidatedApproval && (
              <div
                className="rounded-cx-sm border px-3 py-2 text-xs"
                style={{
                  color: 'var(--status-blocked)',
                  backgroundColor: 'var(--status-blocked-bg)',
                  borderColor: 'var(--status-blocked-border)',
                }}
              >
                {prev.invalidatedApproval}
              </div>
            )}
          </div>

          {/* Current active version */}
          <div className="cx-panel p-5 space-y-3 border-cx-accent/40">
            <div className="flex items-center justify-between pb-3 border-b border-cx-border">
              <span className="cx-mono text-[13px] font-semibold text-cx-primary">
                Version {curr.version} (Current)
              </span>
              <StatusBadge status={curr.status} size="sm" />
            </div>
            <p className="text-[13.5px] text-cx-primary font-medium">&ldquo;{curr.originalMessage}&rdquo;</p>
            <dl className="text-[13px] space-y-2 pt-2 border-t border-cx-border">
              <div className="flex justify-between items-center">
                <dt className="text-cx-muted">Environment</dt>
                <dd
                  className={`font-semibold ${changedEnv ? 'px-2 py-0.5 rounded' : 'text-cx-primary'}`}
                  style={
                    changedEnv
                      ? { color: 'var(--status-clarify)', backgroundColor: 'var(--status-clarify-bg)' }
                      : undefined
                  }
                >
                  {curr.environment} {changedEnv ? '(Changed)' : ''}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-cx-muted">Action</dt>
                <dd className="font-medium text-cx-primary">{curr.action}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-cx-muted">Restrictions</dt>
                <dd className="text-cx-primary text-right max-w-[60%]">{curr.restrictions}</dd>
              </div>
            </dl>
          </div>
        </div>
      </div>
    );
  }

  // F. COMMITMENTS AND OUTCOMES
  return (
    <div className="space-y-5 animate-fade-in">
      <div>
        <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">
          Commitments &amp; outcomes
        </h1>
        <p className="text-[13.5px] text-cx-secondary mt-0.5">
          Track promised deliverables, dual timezones and execution evidence. Approved actions are only marked verified once evidence is attached.
        </p>
      </div>

      <div className="cx-panel overflow-x-auto">
        <table className="w-full border-collapse text-[13px] min-w-[780px]">
          <thead>
            <tr className="cx-table-header">
              <th className="py-2.5 px-4">Case</th>
              <th className="py-2.5 px-4">Promised action</th>
              <th className="py-2.5 px-4">Responsible team</th>
              <th className="py-2.5 px-4">Client timezone</th>
              <th className="py-2.5 px-4">Company timezone</th>
              <th className="py-2.5 px-4">Evidence</th>
              <th className="py-2.5 px-4">Outcome</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cx-border">
            {upcomingCommitments.map((cm) => (
              <tr key={cm.id} className="hover:bg-cx-hover/40 transition-colors">
                <td className="py-3 px-4 cx-mono text-xs font-medium text-cx-primary">{cm.caseId}</td>
                <td className="py-3 px-4 text-cx-primary font-medium max-w-xs">{cm.promisedAction}</td>
                <td className="py-3 px-4 text-cx-secondary">{cm.ownerTeam}</td>
                <td className="py-3 px-4 cx-mono text-xs text-cx-secondary">{cm.deadlineClient}</td>
                <td className="py-3 px-4 cx-mono text-xs text-cx-secondary">{cm.deadlineCompany}</td>
                <td className="py-3 px-4 text-xs text-cx-secondary max-w-[180px]">{cm.evidence}</td>
                <td className="py-3 px-4">
                  <StatusBadge
                    status={cm.outcomeVerified ? 'Verified outcome' : 'Awaiting evidence'}
                    size="sm"
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

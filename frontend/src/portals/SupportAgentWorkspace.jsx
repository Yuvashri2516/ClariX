import React, { useMemo, useState } from 'react';
import { useAuth } from '../context/AuthContext.jsx';
import { useClariX } from '../context/ClariXContext.jsx';
import { ACTION_TYPES, ENVIRONMENTS, evaluateActionComparison } from '../data/mockData.js';
import StatusBadge, { RiskIndicator } from '../components/common/StatusBadge.jsx';
import ActionComparisonTable from '../components/common/ActionComparisonTable.jsx';
import Timeline from '../components/common/Timeline.jsx';
import { SendIcon, LockIcon, SlidersIcon, FileCheckIcon, HistoryIcon } from '../components/common/Icons.jsx';

export default function SupportAgentWorkspace() {
  const { user } = useAuth();
  const {
    cases,
    selectedCase,
    setSelectedCaseId,
    activeSection,
    setActiveSection,
    globalSearch,
    proposeAction,
    addMessage,
    verifyOutcomeWithEvidence,
  } = useClariX();

  // Queue filters & sort
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('updated');

  // Proposal composer state
  const [propEnv, setPropEnv] = useState(selectedCase?.proposedAction?.environment || 'Production');
  const [propAction, setPropAction] = useState(selectedCase?.proposedAction?.action || 'Deploy');
  const [propBuild, setPropBuild] = useState(selectedCase?.proposedAction?.build || selectedCase?.build || '2.4');
  const [propRationale, setPropRationale] = useState('');

  // Conversation composer
  const [msgText, setMsgText] = useState('');
  const [msgType, setMsgType] = useState('reply'); // reply | internal

  // Evidence attachment
  const [evLabel, setEvLabel] = useState('');
  const [evRef, setEvRef] = useState('');

  // What-If simulation state
  const [simEnv, setSimEnv] = useState('UAT');
  const [simAction, setSimAction] = useState('Deploy');
  const [simBuild, setSimBuild] = useState(selectedCase?.build || '2.4');

  const selectAndSync = (c) => {
    setSelectedCaseId(c.id);
    setPropEnv(c.proposedAction?.environment || c.receipt?.environment || 'UAT');
    setPropAction(c.proposedAction?.action || 'Deploy');
    setPropBuild(c.proposedAction?.build || c.build || '2.4');
    setSimEnv(c.receipt?.environment || 'UAT');
    setSimBuild(c.build || '2.4');
  };

  const filteredQueue = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    const list = cases.filter((c) => {
      const matchStatus = statusFilter === 'ALL' || c.decision === statusFilter;
      const matchQuery =
        !q ||
        c.id.toLowerCase().includes(q) ||
        c.clientOrg.toLowerCase().includes(q) ||
        c.project.toLowerCase().includes(q) ||
        c.service.toLowerCase().includes(q) ||
        c.subject.toLowerCase().includes(q);
      return matchStatus && matchQuery;
    });
    const riskRank = { High: 3, Medium: 2, Low: 1 };
    return [...list].sort((a, b) => {
      if (sortBy === 'risk') return (riskRank[b.risk] || 0) - (riskRank[a.risk] || 0);
      return new Date(b.updatedAt) - new Date(a.updatedAt);
    });
  }, [cases, statusFilter, sortBy, globalSearch]);

  const whatIfResult = useMemo(() => {
    if (!selectedCase) return null;
    return evaluateActionComparison({
      receipt: selectedCase.receipt,
      proposed: {
        project: selectedCase.project,
        service: selectedCase.service,
        build: simBuild,
        environment: simEnv,
        action: simAction,
      },
    });
  }, [selectedCase, simEnv, simAction, simBuild]);

  const handleRunProposal = (e) => {
    e.preventDefault();
    proposeAction(selectedCase.id, {
      project: selectedCase.project,
      service: selectedCase.service,
      build: propBuild,
      environment: propEnv,
      action: propAction,
      rationale: propRationale,
      proposedBy: user?.name || 'Daniel Brooks',
    });
    setPropRationale('');
  };

  const handleSendMessage = (e) => {
    e.preventDefault();
    if (!msgText.trim()) return;
    addMessage(selectedCase.id, {
      sender: user?.name || 'Daniel Brooks',
      role: 'support_agent',
      type: msgType,
      text: msgText,
    });
    setMsgText('');
  };

  const handleAttachEvidence = (e) => {
    e.preventDefault();
    verifyOutcomeWithEvidence(selectedCase.id, {
      label: evLabel.trim() || 'Execution verification log',
      ref: evRef.trim() || `LOG-${Math.floor(1000 + Math.random() * 8999)}`,
      actorName: user?.name || 'Daniel Brooks',
    });
    setEvLabel('');
    setEvRef('');
  };

  // A. WORK QUEUE (Master-Detail Enterprise Service Desk)
  if (activeSection === 'overview') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Work queue</h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Compare proposed engineering actions against confirmed client receipts before execution.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="cx-input px-2.5 py-1.5 text-xs"
              aria-label="Filter by decision status"
            >
              <option value="ALL">All statuses</option>
              <option value="BLOCK">Blocked</option>
              <option value="REVIEW">Review required</option>
              <option value="CLARIFY">Clarification</option>
              <option value="APPROVE">Approved</option>
            </select>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="cx-input px-2.5 py-1.5 text-xs"
              aria-label="Sort cases"
            >
              <option value="updated">Sort: Last updated</option>
              <option value="risk">Sort: Highest risk</option>
            </select>
          </div>
        </div>

        {/* Master-detail split layout */}
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Dense searchable work queue table */}
          <div className="xl:col-span-7 cx-panel overflow-x-auto">
            <table className="w-full border-collapse text-[13px] min-w-[600px]">
              <thead>
                <tr className="cx-table-header">
                  <th className="py-2.5 px-3.5">Case</th>
                  <th className="py-2.5 px-3">Client / Project</th>
                  <th className="py-2.5 px-3">Risk</th>
                  <th className="py-2.5 px-3">Decision</th>
                  <th className="py-2.5 px-3">Deadline</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-cx-border">
                {filteredQueue.map((c) => {
                  const selected = c.id === selectedCase?.id;
                  return (
                    <tr
                      key={c.id}
                      tabIndex={0}
                      onClick={() => selectAndSync(c)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          selectAndSync(c);
                        }
                      }}
                      className={`cursor-pointer transition-colors ${
                        selected ? 'bg-cx-accent-soft' : 'hover:bg-cx-hover/60'
                      }`}
                    >
                      <td className="py-3 px-3.5">
                        <p className="cx-mono text-xs font-semibold text-cx-primary">{c.id}</p>
                        <p className="text-[11px] text-cx-muted truncate max-w-[140px]">{c.assignedAgent}</p>
                      </td>
                      <td className="py-3 px-3">
                        <p className="font-medium text-cx-primary truncate max-w-[220px]">{c.subject}</p>
                        <p className="text-[11.5px] text-cx-secondary truncate">
                          {c.clientOrg} · {c.project}
                        </p>
                      </td>
                      <td className="py-3 px-3">
                        <RiskIndicator level={c.risk} />
                      </td>
                      <td className="py-3 px-3">
                        <StatusBadge status={c.decision} size="sm" />
                      </td>
                      <td className="py-3 px-3 cx-mono text-[11.5px] text-cx-secondary whitespace-nowrap">
                        {c.remainingTime}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {filteredQueue.length === 0 && (
              <p className="px-4 py-10 text-center text-[13px] text-cx-muted">
                No cases match the active filter or search term.
              </p>
            )}
          </div>

          {/* Sticky detail summary pane */}
          <aside className="xl:col-span-5 cx-panel p-5 space-y-4 sticky top-[76px]">
            <div className="flex items-start justify-between gap-2 pb-3 border-b border-cx-border">
              <div>
                <div className="flex items-center gap-2 text-xs text-cx-muted">
                  <span className="cx-mono font-semibold text-cx-primary">{selectedCase.id}</span>
                  <span>·</span>
                  <span className="cx-mono">{selectedCase.service}</span>
                </div>
                <h2 className="text-[16px] font-semibold text-cx-primary mt-1">{selectedCase.subject}</h2>
              </div>
              <StatusBadge status={selectedCase.decision} size="sm" />
            </div>

            <div>
              <p className="text-[11.5px] text-cx-muted mb-1">
                Confirmed client instruction (Receipt v{selectedCase.receipt.activeVersion})
              </p>
              <p className="text-[13.5px] text-cx-primary leading-relaxed">
                &ldquo;{selectedCase.originalMessage}&rdquo;
              </p>
            </div>

            <ActionComparisonTable caseItem={selectedCase} />

            <div className="text-[12.5px] text-cx-secondary leading-relaxed cx-subpanel p-3">
              <strong className="font-medium text-cx-primary">Decision rationale: </strong>
              {selectedCase.decisionExplanation?.summary}
            </div>

            <div className="flex flex-wrap gap-2 pt-1">
              <button
                type="button"
                onClick={() => setActiveSection('verify')}
                className="cx-btn-primary px-3.5 py-2"
              >
                Open full verification
              </button>
              <button
                type="button"
                onClick={() => setActiveSection('conversation')}
                className="cx-btn-secondary px-3.5 py-2"
              >
                Conversation
              </button>
            </div>
          </aside>
        </div>
      </div>
    );
  }

  // B. ACTION VERIFICATION — SIGNATURE CLARIX SCREEN
  if (activeSection === 'verify') {
    const exp = selectedCase.decisionExplanation;
    return (
      <div className="space-y-5 animate-fade-in">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-xs text-cx-muted">
              <span className="cx-mono font-semibold text-cx-primary">{selectedCase.id}</span>
              <span>·</span>
              <span>Project: <strong className="text-cx-primary font-medium">{selectedCase.project}</strong></span>
              <span>·</span>
              <span>Service: <span className="cx-mono text-cx-primary">{selectedCase.service}</span></span>
              <span>·</span>
              <span>Client: {selectedCase.clientOrg}</span>
            </div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary mt-1">
              Action verification
            </h1>
          </div>
          <select
            value={selectedCase.id}
            onChange={(e) => {
              const found = cases.find((c) => c.id === e.target.value);
              if (found) selectAndSync(found);
            }}
            className="cx-input px-3 py-1.5 text-[13px]"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>{c.id} — {c.project} ({c.decision})</option>
            ))}
          </select>
        </div>

        {/* Restrained Decision Banner */}
        <div
          className="rounded-cx border px-4 py-3.5 flex flex-wrap items-center justify-between gap-3"
          style={{
            backgroundColor:
              selectedCase.decision === 'BLOCK'
                ? 'var(--status-blocked-bg)'
                : selectedCase.decision === 'REVIEW'
                  ? 'var(--status-review-bg)'
                  : selectedCase.decision === 'APPROVE'
                    ? 'var(--status-approved-bg)'
                    : 'var(--status-clarify-bg)',
            borderColor:
              selectedCase.decision === 'BLOCK'
                ? 'var(--status-blocked-border)'
                : selectedCase.decision === 'REVIEW'
                  ? 'var(--status-review-border)'
                  : selectedCase.decision === 'APPROVE'
                    ? 'var(--status-approved-border)'
                    : 'var(--status-clarify-border)',
          }}
        >
          <div className="space-y-1 max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={selectedCase.decision} size="md" />
              <span className="cx-mono text-xs text-cx-secondary">{selectedCase.decisionId}</span>
              <span className="text-cx-muted">·</span>
              <StatusBadge status={selectedCase.outcomeStatus} size="sm" />
            </div>
            <p className="text-[13.5px] font-medium text-cx-primary">{exp?.summary}</p>
          </div>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Comparison Matrix & Policy Explanation */}
          <div className="xl:col-span-7 space-y-5">
            <div className="cx-panel p-5 space-y-4">
              <div>
                <p className="text-[11.5px] font-medium text-cx-muted mb-1">
                  Original client message · Confirmed receipt Version {selectedCase.receipt.activeVersion}
                </p>
                <p className="cx-subpanel p-3.5 text-[14px] text-cx-primary leading-relaxed">
                  &ldquo;{selectedCase.originalMessage}&rdquo;
                </p>
              </div>

              <div>
                <h2 className="text-[14px] font-semibold text-cx-primary mb-2.5">
                  Side-by-side field verification
                </h2>
                <ActionComparisonTable caseItem={selectedCase} />
              </div>
            </div>

            <div className="cx-panel p-5 space-y-3">
              <h2 className="text-[14px] font-semibold text-cx-primary">Policy checks &amp; explanation</h2>
              <div className="divide-y divide-cx-border border border-cx-border rounded-cx overflow-hidden">
                {(exp?.triggeredPolicies || []).map((pol) => (
                  <div key={pol.id} className="px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-[13px]">
                    <div>
                      <span className="cx-mono text-xs font-medium text-cx-primary">{pol.id}</span>
                      <p className="text-xs text-cx-secondary mt-0.5">{pol.note}</p>
                    </div>
                    <span
                      className="text-[11px] font-semibold"
                      style={{
                        color:
                          pol.result === 'Failed'
                            ? 'var(--status-blocked)'
                            : pol.result === 'Passed'
                              ? 'var(--status-approved)'
                              : 'var(--status-review)',
                      }}
                    >
                      {pol.result}
                    </span>
                  </div>
                ))}
              </div>
              {exp?.recommendedStep && (
                <p className="text-[12.5px] text-cx-secondary">
                  <strong className="font-medium text-cx-primary">Recommended action: </strong>
                  {exp.recommendedStep}
                </p>
              )}
            </div>
          </div>

          {/* Right: Propose / Revise Company Action */}
          <form onSubmit={handleRunProposal} className="xl:col-span-5 cx-panel p-5 space-y-4">
            <div className="pb-3 border-b border-cx-border">
              <h2 className="text-[14px] font-semibold text-cx-primary">Propose or correct action</h2>
              <p className="text-xs text-cx-secondary mt-0.5">
                Re-verify before releasing any deployment, schema or access change.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-cx-primary mb-1.5">Environment</label>
                <select value={propEnv} onChange={(e) => setPropEnv(e.target.value)} className="cx-input w-full px-3 py-2 text-[13px]">
                  {ENVIRONMENTS.map((env) => <option key={env}>{env}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-cx-primary mb-1.5">Build</label>
                <input
                  type="text"
                  value={propBuild}
                  onChange={(e) => setPropBuild(e.target.value)}
                  className="cx-input cx-mono w-full px-3 py-2 text-[13px]"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-cx-primary mb-1.5">Action type</label>
              <select value={propAction} onChange={(e) => setPropAction(e.target.value)} className="cx-input w-full px-3 py-2 text-[13px]">
                {ACTION_TYPES.map((act) => <option key={act}>{act}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-cx-primary mb-1.5">Rationale</label>
              <textarea
                rows={3}
                value={propRationale}
                onChange={(e) => setPropRationale(e.target.value)}
                placeholder="Document why this action is being submitted..."
                className="cx-input w-full px-3 py-2 text-[13px]"
              />
            </div>

            <button type="submit" className="cx-btn-primary w-full py-2.5">
              Verify proposed action
            </button>

            <div className="pt-3 border-t border-cx-border flex items-center justify-between text-xs">
              <button
                type="button"
                onClick={() => setActiveSection('replay')}
                className="text-cx-accent hover:underline"
              >
                View decision replay
              </button>
              <button
                type="button"
                onClick={() => setActiveSection('what-if')}
                className="text-cx-accent hover:underline"
              >
                Open what-if simulation
              </button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  // C. CLIENT CONVERSATION
  if (activeSection === 'conversation') {
    return (
      <div className="space-y-5 animate-fade-in max-w-4xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">
              Client conversation
            </h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Client instructions are clearly separated from internal engineering notes.
            </p>
          </div>
          <select
            value={selectedCase.id}
            onChange={(e) => setSelectedCaseId(e.target.value)}
            className="cx-input px-3 py-1.5 text-[13px]"
          >
            {cases.map((c) => <option key={c.id} value={c.id}>{c.id} — {c.clientOrg}</option>)}
          </select>
        </div>

        <div className="cx-panel p-5 space-y-4">
          {selectedCase.conversation.map((m) => {
            const isInternal = m.type === 'internal';
            return (
              <div
                key={m.id}
                className={`rounded-cx border p-4 ${
                  isInternal ? 'bg-cx-subtle border-cx-border' : 'bg-cx-surface border-cx-border'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <div className="flex items-center gap-2 text-xs">
                    <span className="font-semibold text-cx-primary">{m.sender}</span>
                    {isInternal ? (
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium px-1.5 py-0.5 rounded bg-cx-hover text-cx-secondary">
                        <LockIcon className="w-3 h-3" /> Internal note
                      </span>
                    ) : (
                      <span className="text-[11px] text-cx-muted capitalize">
                        {m.role.replace('_', ' ')}
                      </span>
                    )}
                  </div>
                  <span className="cx-mono text-[11px] text-cx-muted">{m.time}</span>
                </div>
                <p className="text-[14px] text-cx-primary leading-relaxed">{m.text}</p>
                {m.translation && (
                  <p className="mt-2 pt-2 border-t border-cx-border text-xs text-cx-secondary">
                    <strong className="text-cx-primary font-medium">Normalized English:</strong> {m.translation}
                  </p>
                )}
              </div>
            );
          })}

          <form onSubmit={handleSendMessage} className="pt-4 border-t border-cx-border space-y-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setMsgType('reply')}
                className={`px-3 py-1 rounded text-xs font-medium border ${
                  msgType === 'reply'
                    ? 'bg-cx-accent-soft border-cx-accent/40 text-cx-accent'
                    : 'bg-cx-surface border-cx-border text-cx-secondary'
                }`}
              >
                Client reply
              </button>
              <button
                type="button"
                onClick={() => setMsgType('internal')}
                className={`px-3 py-1 rounded text-xs font-medium border ${
                  msgType === 'internal'
                    ? 'bg-cx-accent-soft border-cx-accent/40 text-cx-accent'
                    : 'bg-cx-surface border-cx-border text-cx-secondary'
                }`}
              >
                Internal note
              </button>
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={msgText}
                onChange={(e) => setMsgText(e.target.value)}
                placeholder={msgType === 'internal' ? 'Add internal context for reviewers...' : 'Reply to client...'}
                className="cx-input flex-1 px-3 py-2"
              />
              <button type="submit" className="cx-btn-primary inline-flex items-center gap-1.5 px-4 py-2">
                <SendIcon className="w-3.5 h-3.5" />
                Send
              </button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  // D. COMMITMENTS & OUTCOME EVIDENCE
  if (activeSection === 'commitments') {
    return (
      <div className="space-y-5 animate-fade-in max-w-4xl">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">
            Commitments &amp; outcome verification
          </h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Approving an action permits execution; marking Verified Outcome requires post-execution evidence under <span className="cx-mono">POL-OUT-005</span>.
          </p>
        </div>

        <div className="cx-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-cx-border">
            <div>
              <span className="cx-mono text-xs font-semibold text-cx-primary">{selectedCase.id}</span>
              <span className="text-xs text-cx-muted ml-2">{selectedCase.subject}</span>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={selectedCase.decision} size="sm" />
              <StatusBadge status={selectedCase.outcomeStatus} size="sm" />
            </div>
          </div>

          <div className="space-y-2.5">
            {selectedCase.evidence.map((ev) => (
              <div key={ev.id} className="cx-subpanel px-3.5 py-2.5 flex items-center justify-between gap-3 text-[13px]">
                <div className="flex items-center gap-2.5">
                  <FileCheckIcon className="w-4 h-4 text-cx-approved shrink-0" />
                  <span className="text-cx-primary font-medium">{ev.label}</span>
                  <span className="cx-mono text-[11px] text-cx-muted">{ev.ref}</span>
                </div>
                <span className="cx-mono text-[11px] text-cx-muted">{ev.timestamp}</span>
              </div>
            ))}
          </div>

          <form onSubmit={handleAttachEvidence} className="pt-4 border-t border-cx-border space-y-3">
            <h3 className="text-[13.5px] font-semibold text-cx-primary">Attach execution evidence</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                type="text"
                value={evLabel}
                onChange={(e) => setEvLabel(e.target.value)}
                placeholder="e.g., UAT deploy log & health check"
                className="cx-input px-3 py-2"
              />
              <input
                type="text"
                value={evRef}
                onChange={(e) => setEvRef(e.target.value)}
                placeholder="Reference ID (e.g., LOG-4419)"
                className="cx-input cx-mono px-3 py-2"
              />
            </div>
            <button
              type="submit"
              disabled={selectedCase.decision !== 'APPROVE'}
              className="cx-btn-primary px-4 py-2"
            >
              Attach evidence &amp; verify outcome
            </button>
            {selectedCase.decision !== 'APPROVE' && (
              <p className="text-xs text-cx-muted">
                Action must be approved before outcome evidence can mark this case verified.
              </p>
            )}
          </form>
        </div>
      </div>
    );
  }

  // E. DECISION REPLAY
  if (activeSection === 'replay') {
    return (
      <div className="space-y-5 animate-fade-in max-w-4xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Decision replay</h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Chronological reconstruction of receipt changes, proposals and automated verification checks.
            </p>
          </div>
          <select
            value={selectedCase.id}
            onChange={(e) => setSelectedCaseId(e.target.value)}
            className="cx-input px-3 py-1.5 text-[13px]"
          >
            {cases.map((c) => <option key={c.id} value={c.id}>{c.id} — {c.project}</option>)}
          </select>
        </div>

        <div className="cx-panel p-5 space-y-4">
          <div className="flex items-center gap-2 text-xs text-cx-muted pb-3 border-b border-cx-border">
            <HistoryIcon className="w-4 h-4" />
            <span>Replaying decision</span>
            <span className="cx-mono font-semibold text-cx-primary">{selectedCase.decisionId}</span>
          </div>
          <ol className="divide-y divide-cx-border">
            {(selectedCase.replaySteps || []).map((step, i) => (
              <li key={step.id} className="py-3 flex items-start gap-4 text-[13.5px]">
                <span className="cx-mono text-xs text-cx-muted w-6 shrink-0 pt-0.5">0{i + 1}</span>
                <span className="cx-mono text-xs text-cx-secondary w-24 shrink-0 pt-0.5">{step.time}</span>
                <p className="text-cx-primary">{step.event}</p>
              </li>
            ))}
          </ol>
        </div>

        <div className="cx-panel p-5">
          <h2 className="text-[14px] font-semibold text-cx-primary mb-4">Full case timeline</h2>
          <Timeline items={selectedCase.timeline} />
        </div>
      </div>
    );
  }

  // F. WHAT-IF SIMULATION
  return (
    <div className="space-y-5 animate-fade-in max-w-4xl">
      <div>
        <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">What-if simulation</h1>
        <p className="text-[13.5px] text-cx-secondary mt-0.5">
          Preview how ClariX evaluates alternative actions before submitting a proposal. Does not mutate the live case.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-start">
        <div className="md:col-span-5 cx-panel p-5 space-y-4">
          <div className="flex items-center gap-2 text-[13.5px] font-semibold text-cx-primary pb-2 border-b border-cx-border">
            <SlidersIcon className="w-4 h-4 text-cx-secondary" />
            Alternative parameters
          </div>
          <div>
            <label className="block text-xs font-medium text-cx-primary mb-1.5">Case</label>
            <select
              value={selectedCase.id}
              onChange={(e) => {
                const found = cases.find((c) => c.id === e.target.value);
                if (found) selectAndSync(found);
              }}
              className="cx-input w-full px-3 py-2 text-[13px]"
            >
              {cases.map((c) => <option key={c.id} value={c.id}>{c.id} — {c.project}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-cx-primary mb-1.5">Simulated environment</label>
            <select value={simEnv} onChange={(e) => setSimEnv(e.target.value)} className="cx-input w-full px-3 py-2 text-[13px]">
              {ENVIRONMENTS.map((env) => <option key={env}>{env}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-cx-primary mb-1.5">Simulated action</label>
            <select value={simAction} onChange={(e) => setSimAction(e.target.value)} className="cx-input w-full px-3 py-2 text-[13px]">
              {ACTION_TYPES.map((act) => <option key={act}>{act}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-cx-primary mb-1.5">Simulated build</label>
            <input
              type="text"
              value={simBuild}
              onChange={(e) => setSimBuild(e.target.value)}
              className="cx-input cx-mono w-full px-3 py-2 text-[13px]"
            />
          </div>
        </div>

        <div className="md:col-span-7 cx-panel p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-cx-border">
            <h2 className="text-[14px] font-semibold text-cx-primary">Projected verification result</h2>
            {whatIfResult && <StatusBadge status={whatIfResult.decision} size="md" />}
          </div>

          <ActionComparisonTable
            caseItem={selectedCase}
            proposedOverride={{
              project: selectedCase.project,
              service: selectedCase.service,
              build: simBuild,
              environment: simEnv,
              action: simAction,
            }}
          />

          <p className="cx-subpanel p-3.5 text-[13px] text-cx-secondary leading-relaxed">
            <strong className="text-cx-primary font-medium">Preview explanation: </strong>
            {whatIfResult?.summary}
          </p>
        </div>
      </div>
    </div>
  );
}

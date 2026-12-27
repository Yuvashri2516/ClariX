import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext.jsx';
import { useClariX } from '../context/ClariXContext.jsx';
import StatusBadge, { RiskIndicator } from '../components/common/StatusBadge.jsx';
import ActionComparisonTable from '../components/common/ActionComparisonTable.jsx';
import Timeline from '../components/common/Timeline.jsx';

export default function ReviewerWorkspace() {
  const { user } = useAuth();
  const {
    cases,
    selectedCase,
    setSelectedCaseId,
    activeSection,
    policies,
    auditLog,
    recordReviewerDecision,
  } = useClariX();

  const [reviewNote, setReviewNote] = useState('');

  const reviewCases = cases.filter(
    (c) => c.reviewerState?.required || c.decision === 'BLOCK' || c.decision === 'REVIEW'
  );

  const handleDecision = (outcome) => {
    recordReviewerDecision(selectedCase.id, {
      outcome,
      note:
        reviewNote.trim() ||
        (outcome === 'keep_blocked'
          ? 'Confirmed block: proposal conflicts with active Intent Receipt.'
          : outcome === 'approve_exception'
            ? 'Exception approved following documented operational review.'
            : 'Returned to agent for client clarification.'),
      reviewerName: user?.name || 'Meera Nair',
    });
    setReviewNote('');
  };

  if (activeSection === 'policies') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Policy checks</h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Reference policies enforced by the backend ClariX policy engine (read-only view).
          </p>
        </div>
        <div className="cx-panel overflow-x-auto">
          <table className="w-full border-collapse text-[13px] min-w-[700px]">
            <thead>
              <tr className="cx-table-header">
                <th className="py-2.5 px-4">Policy ID</th>
                <th className="py-2.5 px-4">Name</th>
                <th className="py-2.5 px-4">Scope</th>
                <th className="py-2.5 px-4">Rule</th>
                <th className="py-2.5 px-4">Severity</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cx-border">
              {policies.map((p) => (
                <tr key={p.id}>
                  <td className="py-3 px-4 cx-mono text-xs font-medium text-cx-primary">{p.id}</td>
                  <td className="py-3 px-4 font-medium text-cx-primary">{p.name}</td>
                  <td className="py-3 px-4 text-cx-secondary">{p.scope}</td>
                  <td className="py-3 px-4 text-cx-secondary max-w-md">{p.rule}</td>
                  <td className="py-3 px-4"><RiskIndicator level={p.severity} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (activeSection === 'audit') {
    return (
      <div className="space-y-5 animate-fade-in">
        <div>
          <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Audit log</h1>
          <p className="text-[13.5px] text-cx-secondary mt-0.5">
            Chronological record of verification decisions, receipt updates and reviewer actions.
          </p>
        </div>
        <div className="cx-panel overflow-x-auto">
          <table className="w-full border-collapse text-[13px] min-w-[720px]">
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

  if (activeSection === 'replay') {
    return (
      <div className="space-y-5 animate-fade-in max-w-4xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">Decision replay</h1>
            <p className="text-[13.5px] text-cx-secondary mt-0.5">
              Trace each receipt update and policy decision before completing review.
            </p>
          </div>
          <select value={selectedCase.id} onChange={(e) => setSelectedCaseId(e.target.value)} className="cx-input px-3 py-1.5 text-[13px]">
            {cases.map((c) => <option key={c.id} value={c.id}>{c.id} — {c.project}</option>)}
          </select>
        </div>
        <div className="cx-panel p-5">
          <Timeline items={selectedCase.timeline} />
        </div>
      </div>
    );
  }

  // Review Queue & Verify (master-detail)
  return (
    <div className="space-y-5 animate-fade-in">
      <div>
        <h1 className="text-[24px] font-semibold tracking-[-0.02em] text-cx-primary">
          {activeSection === 'verify' ? 'Action verification' : 'Review queue'}
        </h1>
        <p className="text-[13.5px] text-cx-secondary mt-0.5">
          Independently inspect blocked and policy-flagged proposals against active client receipts.
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <div className="xl:col-span-4 cx-panel overflow-hidden divide-y divide-cx-border">
          {(reviewCases.length ? reviewCases : cases).map((c) => {
            const active = c.id === selectedCase.id;
            return (
              <button
                key={c.id}
                type="button"
                onClick={() => setSelectedCaseId(c.id)}
                className={`w-full text-left px-4 py-3.5 transition-colors ${active ? 'bg-cx-accent-soft' : 'hover:bg-cx-hover/60'}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="cx-mono text-xs font-semibold text-cx-primary">{c.id}</span>
                  <StatusBadge status={c.decision} size="sm" />
                </div>
                <p className="text-[13px] font-medium text-cx-primary mt-1 truncate">{c.subject}</p>
                <p className="text-[11.5px] text-cx-muted mt-0.5">{c.reviewerState?.status || 'Reviewed'} · Risk: {c.risk}</p>
              </button>
            );
          })}
        </div>

        <div className="xl:col-span-8 space-y-5">
          <div className="cx-panel p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-cx-border">
              <div>
                <div className="flex items-center gap-2 text-xs text-cx-muted">
                  <span className="cx-mono font-semibold text-cx-primary">{selectedCase.id}</span>
                  <span>·</span>
                  <span className="cx-mono">{selectedCase.decisionId}</span>
                  <span>·</span>
                  <span>{selectedCase.clientOrg}</span>
                </div>
                <h2 className="text-[17px] font-semibold text-cx-primary mt-1">{selectedCase.subject}</h2>
              </div>
              <StatusBadge status={selectedCase.decision} size="md" />
            </div>

            <p className="cx-subpanel p-3.5 text-[13.5px] text-cx-primary leading-relaxed">
              &ldquo;{selectedCase.originalMessage}&rdquo;
            </p>

            <ActionComparisonTable caseItem={selectedCase} />

            <div className="text-[13px] text-cx-secondary leading-relaxed">
              <strong className="font-medium text-cx-primary">Policy explanation: </strong>
              {selectedCase.decisionExplanation?.summary}
            </div>

            <div className="pt-4 border-t border-cx-border space-y-3">
              <label className="block text-xs font-medium text-cx-primary">Reviewer rationale</label>
              <textarea
                rows={2}
                value={reviewNote}
                onChange={(e) => setReviewNote(e.target.value)}
                placeholder="Document your independent review decision..."
                className="cx-input w-full px-3 py-2 text-[13px]"
              />
              <div className="flex flex-wrap gap-2">
                <button type="button" onClick={() => handleDecision('keep_blocked')} className="cx-btn-danger px-3.5 py-2">
                  Confirm block
                </button>
                <button type="button" onClick={() => handleDecision('request_clarification')} className="cx-btn-secondary px-3.5 py-2">
                  Request clarification
                </button>
                <button type="button" onClick={() => handleDecision('approve_exception')} className="cx-btn-primary px-3.5 py-2">
                  Approve exception
                </button>
              </div>
            </div>
          </div>

          {selectedCase.reviewerState?.notes?.length > 0 && (
            <div className="cx-panel p-5 space-y-2">
              <h3 className="text-[13.5px] font-semibold text-cx-primary">Review log</h3>
              {selectedCase.reviewerState.notes.map((n, i) => (
                <div key={i} className="cx-subpanel px-3.5 py-2.5 text-xs">
                  <div className="flex justify-between text-cx-muted mb-0.5">
                    <span className="font-medium text-cx-primary">{n.actor}</span>
                    <span className="cx-mono">{n.time}</span>
                  </div>
                  <p className="text-cx-secondary">{n.note}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { INITIAL_CASES, POLICIES, evaluateActionComparison } from '../data/mockData.js';
import clarixApi from '../services/api.js';

const ClariXContext = createContext(null);

const INITIAL_AUDIT = [
  { id: 'AUD-912', time: '2026-12-27 04:40 UTC', actor: 'ClariX Policy Engine', caseId: 'CLX-2041', event: 'Blocked Production deployment of atlas-api 2.4 (DEC-4410)', status: 'BLOCK' },
  { id: 'AUD-911', time: '2026-12-27 03:15 UTC', actor: 'ClariX Policy Engine', caseId: 'CLX-2042', event: 'Flagged Staging DB migration for human review (DEC-4409)', status: 'REVIEW' },
  { id: 'AUD-910', time: '2026-12-26 20:10 UTC', actor: 'Healthcare Integration', caseId: 'CLX-2043', event: 'Verified UAT outcome via latency log LOG-9921 (312ms p95)', status: 'APPROVE' },
  { id: 'AUD-909', time: '2026-12-26 19:08 UTC', actor: 'ClariX Policy Engine', caseId: 'CLX-2044', event: 'Requested client clarification for omitted expiry/env (DEC-4408)', status: 'CLARIFY' },
  { id: 'AUD-908', time: '2026-12-26 15:04 UTC', actor: 'Hannah Lindqvist', caseId: 'CLX-2041', event: 'Confirmed Receipt v2 (UAT only); invalidated approval APR-881', status: 'APPROVE' },
];

const INITIAL_NOTIFICATIONS = [
  {
    id: 'NTF-1',
    caseId: 'CLX-2041',
    title: 'Execution blocked — CLX-2041',
    body: 'Proposed Production deploy contradicted confirmed Receipt v2 (UAT).',
    status: 'BLOCK',
    time: '04:40 UTC',
    read: false,
  },
  {
    id: 'NTF-2',
    caseId: 'CLX-2042',
    title: 'Review required — CLX-2042',
    body: 'Automated schema migration hook triggered POL-DB-002.',
    status: 'REVIEW',
    time: '03:15 UTC',
    read: false,
  },
  {
    id: 'NTF-3',
    caseId: 'CLX-2044',
    title: 'Clarification needed — CLX-2044',
    body: 'Waiting for RouteMesh environment and expiry confirmation.',
    status: 'CLARIFY',
    time: 'Yesterday',
    read: true,
  },
];

export function ClariXProvider({ children }) {
  const [cases, setCases] = useState(INITIAL_CASES);
  const [selectedCaseId, setSelectedCaseId] = useState('CLX-2041');
  const [activeSection, setActiveSection] = useState('overview');
  const [globalSearch, setGlobalSearch] = useState('');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notifications, setNotifications] = useState(INITIAL_NOTIFICATIONS);
  const [auditLog, setAuditLog] = useState(INITIAL_AUDIT);
  const [toasts, setToasts] = useState([]);

  const apiInfo = useMemo(() => clarixApi.getMode(), []);

  const pushToast = useCallback(({ title, body, status = 'CLARIFY' }) => {
    const id = `TST-${Date.now()}-${Math.floor(Math.random() * 999)}`;
    setToasts((prev) => [{ id, title, body, status }, ...prev].slice(0, 3));
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const recordAudit = useCallback((actor, caseId, event, status = 'PENDING') => {
    const stamp = new Date().toISOString().replace('T', ' ').slice(0, 16) + ' UTC';
    setAuditLog((prev) => [
      { id: `AUD-${Math.floor(920 + Math.random() * 900)}`, time: stamp, actor, caseId, event, status },
      ...prev,
    ]);
  }, []);

  const pushNotification = useCallback(({ caseId, title, body, status = 'CLARIFY' }) => {
    setNotifications((prev) => [
      { id: `NTF-${Date.now()}`, caseId, title, body, status, time: 'Just now', read: false },
      ...prev,
    ]);
    pushToast({ title, body, status });
  }, [pushToast]);

  const markAllRead = useCallback(() => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  }, []);

  const markRead = useCallback((id) => {
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n)));
  }, []);

  // Client: Submit a new IT service request
  const submitServiceRequest = useCallback(
    ({ project, service, category, subject, originalMessage, language, environment, deadline, clientTimezone, restrictions, clientName, clientOrg }) => {
      const nextNum = 2046 + cases.length;
      const newId = `CLX-${nextNum}`;
      const receiptId = `RCP-${nextNum}`;
      const nowIso = new Date().toISOString();
      const newCase = {
        id: newId,
        project,
        service: service || `${project.toLowerCase()}-svc`,
        build: '1.0',
        clientOrg: clientOrg || 'Northstar Systems',
        clientName: clientName || 'Hannah Lindqvist',
        clientTimezone: clientTimezone || 'UTC',
        companyTimezone: 'Asia/Kolkata (IST)',
        assignedAgent: 'Daniel Brooks',
        category,
        subject,
        language: language || 'English',
        originalMessage,
        normalizedNote: language?.toLowerCase().includes('tanglish') || language?.toLowerCase().includes('tamil')
          ? 'Original message preserved verbatim. Backend NLP normalization will populate once connected.'
          : null,
        deadline: deadline || nowIso,
        deadlineDisplayClient: deadline ? `${deadline} (${clientTimezone})` : 'Pending schedule',
        deadlineDisplayCompany: deadline ? `${deadline} (compare IST)` : 'Pending schedule',
        remainingTime: 'Scheduled',
        risk: environment === 'Production' ? 'High' : 'Low',
        decision: 'CLARIFY',
        decisionId: `DEC-${4420 + cases.length}`,
        outcomeStatus: 'Not executed',
        createdAt: nowIso,
        updatedAt: nowIso,
        receipt: {
          receiptId,
          activeVersion: 1,
          status: 'pending_confirmation',
          confirmedAt: null,
          requestedActions: [subject],
          rejectedActions: restrictions ? [restrictions] : ['None specified yet'],
          permittedScope: `${service || project} (${environment || 'UAT'})`,
          restrictions: restrictions || 'Confirm scope prior to execution.',
          environment: environment || 'UAT',
          deadline: deadline || 'TBD',
          versions: [
            {
              version: 1,
              status: 'active',
              timestamp: nowIso,
              author: clientName || 'Client',
              summary: 'Initial service request receipt awaiting client confirmation.',
              originalMessage,
              environment: environment || 'UAT',
              action: category === 'Software deployment' ? 'Deploy' : category === 'Access management' ? 'Grant Access' : 'Update Config',
              build: '1.0',
              requestedActions: [subject],
              rejectedActions: restrictions ? [restrictions] : ['None specified'],
              restrictions: restrictions || 'None specified',
              invalidatedApproval: null,
            },
          ],
        },
        proposedAction: null,
        decisionExplanation: {
          summary: 'Awaiting client confirmation of Intent Receipt v1 before any company action is proposed.',
          rootCause: 'Unconfirmed receipt',
          triggeredPolicies: [
            { id: 'POL-ENV-001', result: 'Pending', note: 'Will evaluate once proposal is submitted.' },
          ],
          recommendedStep: 'Confirm or refine Intent Receipt v1.',
        },
        replaySteps: [
          { id: 'R1', time: 'Now', event: `Request ${newId} submitted and Intent Receipt v1 generated.` },
        ],
        conversation: [
          {
            id: `MSG-${Date.now()}`,
            sender: clientName || 'Client',
            role: 'client',
            type: 'instruction',
            time: 'Just now',
            text: originalMessage,
          },
        ],
        commitments: [
          {
            id: `CMT-${600 + cases.length}`,
            promisedAction: `Verify receipt and scope for ${subject}`,
            ownerTeam: 'Platform Release Engineering',
            deadlineClient: deadline || 'TBD',
            deadlineCompany: deadline || 'TBD',
            remainingTime: 'Scheduled',
            status: 'Awaiting confirmation',
            evidence: 'Pending receipt confirmation',
            outcomeVerified: false,
          },
        ],
        evidence: [
          { id: `EV-${Date.now()}`, label: 'Original client request', type: 'Message', ref: newId, timestamp: 'Just now' },
        ],
        timeline: [
          { id: `TL-${Date.now()}`, time: 'Just now', actor: clientName || 'Client', title: `Submitted request ${newId}`, detail: subject, status: 'PENDING' },
        ],
        reviewerState: { required: false, assignedTo: null, status: 'Not required', notes: [] },
      };

      setCases((prev) => [newCase, ...prev]);
      setSelectedCaseId(newId);
      recordAudit(clientName || 'Client', newId, `Created service request (${receiptId} v1 awaiting confirmation)`, 'PENDING');
      pushNotification({
        caseId: newId,
        title: `Request submitted — ${newId}`,
        body: `Intent Receipt ${receiptId} v1 generated. Please confirm to lock scope.`,
        status: 'CLARIFY',
      });
      return newCase;
    },
    [cases.length, recordAudit, pushNotification]
  );

  // Client: Confirm receipt
  const confirmReceipt = useCallback(
    (caseId, actorName = 'Client') => {
      const nowIso = new Date().toISOString();
      setCases((prev) =>
        prev.map((c) => {
          if (c.id !== caseId) return c;
          return {
            ...c,
            updatedAt: nowIso,
            receipt: { ...c.receipt, status: 'confirmed', confirmedAt: nowIso },
            timeline: [
              { id: `TL-${Date.now()}`, time: 'Just now', actor: actorName, title: `Confirmed Intent Receipt v${c.receipt.activeVersion}`, detail: 'Locked client instruction as the active verification baseline.', status: 'APPROVE' },
              ...c.timeline,
            ],
          };
        })
      );
      recordAudit(actorName, caseId, 'Confirmed active Intent Receipt', 'APPROVE');
      pushNotification({ caseId, title: `Receipt confirmed — ${caseId}`, body: 'Company actions will now be checked against this version.', status: 'APPROVE' });
    },
    [recordAudit, pushNotification]
  );

  // Client: Request correction (creates new Receipt version & marks prior superseded)
  const submitReceiptCorrection = useCallback(
    (caseId, { environment, restrictions, originalMessage, summary }, actorName = 'Client') => {
      const nowIso = new Date().toISOString();
      setCases((prev) =>
        prev.map((c) => {
          if (c.id !== caseId) return c;
          const nextVer = c.receipt.activeVersion + 1;
          const prevVersions = c.receipt.versions.map((v) =>
            v.status === 'active'
              ? { ...v, status: 'superseded', invalidatedApproval: c.decision === 'APPROVE' ? `${c.decisionId} invalidated by v${nextVer}` : v.invalidatedApproval }
              : v
          );
          const newVer = {
            version: nextVer,
            status: 'active',
            timestamp: nowIso,
            author: actorName,
            summary: summary || 'Client revised environment or scope restrictions.',
            originalMessage: originalMessage || c.originalMessage,
            environment: environment || c.receipt.environment,
            action: prevVersions[prevVersions.length - 1]?.action || 'Deploy',
            build: c.build,
            requestedActions: [`${prevVersions[prevVersions.length - 1]?.action || 'Deploy'} build ${c.build} to ${environment || c.receipt.environment}`],
            rejectedActions: restrictions ? [restrictions] : c.receipt.rejectedActions,
            restrictions: restrictions || c.receipt.restrictions,
            invalidatedApproval: null,
          };
          return {
            ...c,
            updatedAt: nowIso,
            originalMessage: newVer.originalMessage,
            receipt: {
              ...c.receipt,
              activeVersion: nextVer,
              environment: newVer.environment,
              restrictions: newVer.restrictions,
              status: 'confirmed',
              confirmedAt: nowIso,
              versions: [...prevVersions, newVer],
            },
            timeline: [
              { id: `TL-${Date.now()}`, time: 'Just now', actor: actorName, title: `Updated Intent Receipt to v${nextVer}`, detail: `Previous version marked superseded. Active environment: ${newVer.environment}.`, status: 'CLARIFY' },
              ...c.timeline,
            ],
          };
        })
      );
      recordAudit(actorName, caseId, 'Published new Intent Receipt version (prior superseded)', 'CLARIFY');
      pushNotification({ caseId, title: `Receipt updated — ${caseId}`, body: 'A new receipt version is now authoritative; prior approvals are invalidated.', status: 'CLARIFY' });
    },
    [recordAudit, pushNotification]
  );

  // Client: Cancel receipt
  const cancelReceipt = useCallback(
    (caseId, actorName = 'Client') => {
      const nowIso = new Date().toISOString();
      setCases((prev) =>
        prev.map((c) => {
          if (c.id !== caseId) return c;
          return {
            ...c,
            updatedAt: nowIso,
            decision: 'BLOCK',
            receipt: { ...c.receipt, status: 'cancelled' },
            timeline: [
              { id: `TL-${Date.now()}`, time: 'Just now', actor: actorName, title: 'Cancelled Intent Receipt', detail: 'Pending company actions halted.', status: 'BLOCK' },
              ...c.timeline,
            ],
          };
        })
      );
      recordAudit(actorName, caseId, 'Cancelled Intent Receipt — execution halted', 'BLOCK');
      pushNotification({ caseId, title: `Receipt cancelled — ${caseId}`, body: 'Execution is halted until a new request is submitted.', status: 'BLOCK' });
    },
    [recordAudit, pushNotification]
  );

  // Support Agent: Propose / update action & run verification comparison
  const proposeAction = useCallback(
    (caseId, { project, service, build, environment, action, rationale, proposedBy = 'Daniel Brooks' }) => {
      let result = null;
      const nowIso = new Date().toISOString();
      setCases((prev) =>
        prev.map((c) => {
          if (c.id !== caseId) return c;
          const proposal = {
            proposalId: `PRP-${Math.floor(910 + Math.random() * 80)}`,
            proposedBy,
            proposedAt: nowIso,
            project: project || c.project,
            service: service || c.service,
            build: build || c.build,
            environment: environment || c.receipt.environment,
            action: action || 'Deploy',
            rationale: rationale || `Proposed ${action} of ${service || c.service} ${build || c.build} to ${environment}.`,
            policyRefs: ['POL-ENV-001', 'POL-PROD-004'],
          };
          result = evaluateActionComparison({ receipt: c.receipt, proposed: proposal });
          const nextDecisionId = `DEC-${Math.floor(4430 + Math.random() * 500)}`;
          return {
            ...c,
            updatedAt: nowIso,
            risk: result.risk,
            decision: result.decision,
            decisionId: nextDecisionId,
            // Approved action is NEVER automatically verified outcome
            outcomeStatus: result.decision === 'APPROVE' ? 'Awaiting evidence' : 'Not executed',
            proposedAction: proposal,
            decisionExplanation: {
              summary: result.summary,
              rootCause: result.rootCause,
              triggeredPolicies: result.triggeredPolicies,
              recommendedStep: result.recommendedStep,
            },
            reviewerState:
              result.decision === 'BLOCK' || result.decision === 'REVIEW'
                ? { ...c.reviewerState, required: true, assignedTo: 'Meera Nair', status: 'Awaiting review' }
                : c.reviewerState,
            replaySteps: [
              ...c.replaySteps,
              { id: `R-${Date.now()}`, time: 'Now', event: `Proposed ${proposal.action} to ${proposal.environment} → ${result.decision} (${nextDecisionId}).` },
            ],
            timeline: [
              { id: `TL-${Date.now()}`, time: 'Just now', actor: proposedBy, title: `Verification: ${result.decision} (${nextDecisionId})`, detail: result.summary, status: result.decision },
              ...c.timeline,
            ],
          };
        })
      );
      if (result) {
        recordAudit(proposedBy, caseId, `Proposed ${action} (${environment}) → ${result.decision}`, result.decision);
        pushNotification({ caseId, title: `Decision ${result.decision} — ${caseId}`, body: result.summary, status: result.decision });
      }
      return result;
    },
    [recordAudit, pushNotification]
  );

  // Add conversation message or internal note
  const addMessage = useCallback((caseId, { sender, role, type, text }) => {
    if (!text?.trim()) return;
    setCases((prev) =>
      prev.map((c) => {
        if (c.id !== caseId) return c;
        return {
          ...c,
          conversation: [
            ...c.conversation,
            { id: `MSG-${Date.now()}`, sender, role, type: type || 'reply', time: 'Just now', text: text.trim() },
          ],
        };
      })
    );
  }, []);

  // Attach evidence & mark Verified Outcome (strictly separated from APPROVE)
  const verifyOutcomeWithEvidence = useCallback(
    (caseId, { label, ref, actorName = 'Daniel Brooks' }) => {
      const nowIso = new Date().toISOString();
      setCases((prev) =>
        prev.map((c) => {
          if (c.id !== caseId) return c;
          return {
            ...c,
            updatedAt: nowIso,
            outcomeStatus: 'Verified outcome',
            evidence: [
              { id: `EV-${Date.now()}`, label: label || 'Post-execution verification log', type: 'Execution Log', ref: ref || `LOG-${Math.floor(1000 + Math.random() * 8999)}`, timestamp: 'Just now' },
              ...c.evidence,
            ],
            commitments: c.commitments.map((cm) => ({
              ...cm,
              status: 'Fulfilled',
              outcomeVerified: true,
              evidence: ref || 'Execution log verified',
            })),
            timeline: [
              { id: `TL-${Date.now()}`, time: 'Just now', actor: actorName, title: 'Outcome verified with evidence', detail: `${label || 'Execution log'} (${ref || 'attached'}) satisfied POL-OUT-005.`, status: 'APPROVE' },
              ...c.timeline,
            ],
          };
        })
      );
      recordAudit(actorName, caseId, `Verified outcome with evidence ${ref || ''}`, 'APPROVE');
      pushNotification({ caseId, title: `Outcome verified — ${caseId}`, body: 'Evidence attached and commitment marked fulfilled.', status: 'APPROVE' });
    },
    [recordAudit, pushNotification]
  );

  // Reviewer decision
  const recordReviewerDecision = useCallback(
    (caseId, { outcome, note, reviewerName = 'Meera Nair' }) => {
      const statusMap = {
        keep_blocked: 'BLOCK',
        approve_exception: 'APPROVE',
        request_clarification: 'CLARIFY',
      };
      const nextStatus = statusMap[outcome] || 'REVIEW';
      const nowIso = new Date().toISOString();
      setCases((prev) =>
        prev.map((c) => {
          if (c.id !== caseId) return c;
          return {
            ...c,
            updatedAt: nowIso,
            decision: nextStatus,
            outcomeStatus: nextStatus === 'APPROVE' ? 'Awaiting evidence' : 'Not executed',
            reviewerState: {
              ...c.reviewerState,
              status: outcome === 'keep_blocked' ? 'Confirmed blocked' : outcome === 'approve_exception' ? 'Exception approved' : 'Clarification requested',
              notes: [{ actor: reviewerName, time: 'Just now', outcome, note }, ...(c.reviewerState?.notes || [])],
            },
            timeline: [
              { id: `TL-${Date.now()}`, time: 'Just now', actor: reviewerName, title: `Reviewer decision: ${nextStatus}`, detail: note, status: nextStatus },
              ...c.timeline,
            ],
          };
        })
      );
      recordAudit(reviewerName, caseId, `Reviewer recorded ${nextStatus}: ${note}`, nextStatus);
      pushNotification({ caseId, title: `Review logged — ${caseId}`, body: note, status: nextStatus });
    },
    [recordAudit, pushNotification]
  );

  const selectedCase = useMemo(
    () => cases.find((c) => c.id === selectedCaseId) || cases[0],
    [cases, selectedCaseId]
  );

  const derivedMetrics = useMemo(() => {
    const decisionCounts = { APPROVE: 0, BLOCK: 0, REVIEW: 0, CLARIFY: 0 };
    const rootCauses = {};
    const byOrg = {};
    let verifiedOutcomes = 0;
    let awaitingEvidence = 0;
    let reviewQueue = 0;

    cases.forEach((c) => {
      if (decisionCounts[c.decision] !== undefined) decisionCounts[c.decision] += 1;
      if (c.outcomeStatus === 'Verified outcome') verifiedOutcomes += 1;
      if (c.outcomeStatus === 'Awaiting evidence') awaitingEvidence += 1;
      if (c.reviewerState?.required && c.reviewerState?.status === 'Awaiting review') reviewQueue += 1;
      if (c.decisionExplanation?.rootCause) {
        const key = c.decisionExplanation.rootCause;
        rootCauses[key] = (rootCauses[key] || 0) + 1;
      }
      if (!byOrg[c.clientOrg]) {
        byOrg[c.clientOrg] = { org: c.clientOrg, total: 0, blocked: 0, approved: 0, review: 0, clarify: 0 };
      }
      byOrg[c.clientOrg].total += 1;
      if (c.decision === 'BLOCK') byOrg[c.clientOrg].blocked += 1;
      if (c.decision === 'APPROVE') byOrg[c.clientOrg].approved += 1;
      if (c.decision === 'REVIEW') byOrg[c.clientOrg].review += 1;
      if (c.decision === 'CLARIFY') byOrg[c.clientOrg].clarify += 1;
    });

    return {
      totalCases: cases.length,
      decisionCounts,
      verifiedOutcomes,
      awaitingEvidence,
      reviewQueue,
      decisionChart: [
        { name: 'Approved', value: decisionCounts.APPROVE, color: '#15803d' },
        { name: 'Blocked', value: decisionCounts.BLOCK, color: '#b91c1c' },
        { name: 'Review', value: decisionCounts.REVIEW, color: '#b45309' },
        { name: 'Clarify', value: decisionCounts.CLARIFY, color: '#1d4ed8' },
      ],
      rootCauseChart: Object.entries(rootCauses).map(([cause, count]) => ({ cause, count })),
      orgBreakdown: Object.values(byOrg),
      unreadCount: notifications.filter((n) => !n.read).length,
    };
  }, [cases, notifications]);

  return (
    <ClariXContext.Provider
      value={{
        cases,
        selectedCase,
        selectedCaseId,
        setSelectedCaseId,
        activeSection,
        setActiveSection,
        globalSearch,
        setGlobalSearch,
        sidebarCollapsed,
        setSidebarCollapsed,
        mobileMenuOpen,
        setMobileMenuOpen,
        notifications,
        markAllRead,
        markRead,
        auditLog,
        policies: POLICIES,
        toasts,
        dismissToast,
        apiInfo,
        derivedMetrics,
        submitServiceRequest,
        confirmReceipt,
        submitReceiptCorrection,
        cancelReceipt,
        proposeAction,
        addMessage,
        verifyOutcomeWithEvidence,
        recordReviewerDecision,
      }}
    >
      {children}
    </ClariXContext.Provider>
  );
}

export function useClariX() {
  const ctx = useContext(ClariXContext);
  if (!ctx) throw new Error('useClariX must be used inside ClariXProvider');
  return ctx;
}

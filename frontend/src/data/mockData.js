/**
 * ClariX Enterprise IT Services Demonstration Dataset
 * --------------------------------------------------------------------------
 * Clearly labelled temporary mock data used ONLY when VITE_API_BASE_URL is
 * unset (backend APIs owned by Tamilvanan G / AI models by Yuvashri N /
 * Database & audit storage by Sivaranjani S).
 *
 * Notice:
 * - No fabricated platform-wide statistics, customer counts, or confidence %
 * - "Approved" action is strictly distinguished from "Verified Outcome"
 * - Every decision explanation maps transparently to receipt fields & policies
 */

export const MOCK_NOTICE =
  'Sample workspace dataset — Connect VITE_API_BASE_URL to live ClariX backend APIs for authoritative data.';

export const ROLE_LABELS = {
  client: 'Client',
  support_agent: 'Support Agent',
  reviewer: 'Reviewer',
  company_admin: 'Company Admin',
};

export const SERVICE_CATEGORIES = [
  'Software deployment',
  'Feature request',
  'Bug resolution',
  'Access management',
  'Configuration change',
  'Database change',
  'Maintenance request',
  'Service deadline change',
];

export const PROJECTS = [
  { id: 'PRJ-ATLAS', name: 'Atlas', service: 'atlas-api', clientOrg: 'Northstar Systems', ownerTeam: 'Platform Release Engineering' },
  { id: 'PRJ-LEDGER', name: 'LedgerCore', service: 'billing-worker', clientOrg: 'Meridian FinTech', ownerTeam: 'FinTech Delivery Squad' },
  { id: 'PRJ-PULSE', name: 'PatientBridge', service: 'hl7-gateway', clientOrg: 'Cobalt Health Systems', ownerTeam: 'Healthcare Integration Team' },
  { id: 'PRJ-FREIGHT', name: 'RouteMesh', service: 'dispatch-svc', clientOrg: 'Veridian Logistics', ownerTeam: 'Logistics Platform Ops' },
  { id: 'PRJ-COMM', name: 'CatalogSync', service: 'inventory-api', clientOrg: 'Solstice Retail Tech', ownerTeam: 'Data Engineering' },
];

export const TIMEZONES = [
  'UTC',
  'America/New_York (EST)',
  'America/Los_Angeles (PST)',
  'Europe/London (GMT)',
  'Asia/Kolkata (IST)',
  'Asia/Singapore (SGT)',
];

export const ENVIRONMENTS = ['UAT', 'Staging', 'Sandbox', 'Production', 'Development'];

export const ACTION_TYPES = [
  'Deploy',
  'Rollback',
  'Migrate Schema',
  'Grant Access',
  'Revoke Access',
  'Update Config',
  'Patch Bug',
  'Extend Window',
];

export const POLICIES = [
  {
    id: 'POL-ENV-001',
    name: 'Strict Environment Match',
    scope: 'All Deployments',
    rule: 'Proposed deployment environment must match the latest confirmed Intent Receipt environment.',
    severity: 'High',
    status: 'Active',
  },
  {
    id: 'POL-PROD-004',
    name: 'Explicit Production Sign-Off',
    scope: 'Production',
    rule: 'Production releases require an explicit, non-superseded client sign-off on the active receipt version.',
    severity: 'Critical',
    status: 'Active',
  },
  {
    id: 'POL-DB-002',
    name: 'Schema Freeze Window Guard',
    scope: 'Database change',
    rule: 'Schema migrations are held for review when a receipt explicitly restricts database changes.',
    severity: 'High',
    status: 'Active',
  },
  {
    id: 'POL-IAM-003',
    name: 'Least-Privilege Access Confirmation',
    scope: 'Access management',
    rule: 'Role elevations require unambiguous scope and expiry time confirmed by the client.',
    severity: 'Medium',
    status: 'Active',
  },
  {
    id: 'POL-OUT-005',
    name: 'Evidence Required for Outcome Verification',
    scope: 'Outcome verification',
    rule: 'An approved action cannot be marked Verified Outcome until execution logs or client sign-off are attached.',
    severity: 'High',
    status: 'Active',
  },
];

// Demo-only identity presets (clearly isolated from real backend authentication)
export const DEMO_IDENTITIES = [
  {
    id: 'USR-CL-01',
    name: 'Hannah Lindqvist',
    email: 'hannah.lindqvist@northstar.example',
    role: 'client',
    organization: 'Northstar Systems',
    title: 'VP of Release Operations',
    timezone: 'Europe/London (GMT)',
    isDemo: true,
  },
  {
    id: 'USR-AG-01',
    name: 'Daniel Brooks',
    email: 'daniel.brooks@astradelivery.example',
    role: 'support_agent',
    organization: 'Astra Enterprise Delivery',
    title: 'Senior Release Support Engineer',
    timezone: 'Asia/Kolkata (IST)',
    isDemo: true,
  },
  {
    id: 'USR-RV-01',
    name: 'Meera Nair',
    email: 'meera.nair@astradelivery.example',
    role: 'reviewer',
    organization: 'Astra Enterprise Delivery',
    title: 'Change Governance Reviewer',
    timezone: 'Asia/Kolkata (IST)',
    isDemo: true,
  },
  {
    id: 'USR-AD-01',
    name: 'Shamitha M',
    email: 'shamitha@astradelivery.example',
    role: 'company_admin',
    organization: 'Astra Enterprise Delivery',
    title: 'Delivery Governance Admin',
    timezone: 'Asia/Kolkata (IST)',
    isDemo: true,
  },
];

export const INITIAL_CASES = [
  {
    id: 'CLX-2041',
    project: 'Atlas',
    service: 'atlas-api',
    build: '2.4',
    clientOrg: 'Northstar Systems',
    clientName: 'Hannah Lindqvist',
    clientTimezone: 'Europe/London (GMT)',
    companyTimezone: 'Asia/Kolkata (IST)',
    assignedAgent: 'Daniel Brooks',
    category: 'Software deployment',
    subject: 'Deploy build 2.4 to UAT only — hold production',
    language: 'English',
    originalMessage: 'Please deploy build 2.4 to UAT only. Hold production until I sign off.',
    normalizedNote: null,
    deadline: '2026-12-28T16:00:00Z',
    deadlineDisplayClient: 'Dec 28, 2026 · 16:00 GMT',
    deadlineDisplayCompany: 'Dec 28, 2026 · 21:30 IST',
    remainingTime: '1d 10h remaining',
    risk: 'High',
    decision: 'BLOCK', // APPROVE | BLOCK | REVIEW | CLARIFY | PENDING
    decisionId: 'DEC-4410',
    outcomeStatus: 'Not executed', // Not executed | Execution pending | Awaiting evidence | Verified outcome | Overdue
    createdAt: '2026-12-26T14:12:00Z',
    updatedAt: '2026-12-27T04:55:00Z',
    receipt: {
      receiptId: 'RCP-2041',
      activeVersion: 2,
      status: 'confirmed', // pending_confirmation | confirmed | correction_requested | cancelled
      confirmedAt: '2026-12-26T15:04:00Z',
      requestedActions: ['Deploy build 2.4 to UAT environment'],
      rejectedActions: ['Deploy build 2.4 to Production', 'Automatic promotion without sign-off'],
      permittedScope: 'atlas-api service only (UAT cluster)',
      restrictions: 'Hold Production until written client sign-off is recorded on Version 3 or later.',
      environment: 'UAT',
      deadline: 'Dec 28, 2026 · 16:00 GMT',
      versions: [
        {
          version: 1,
          status: 'superseded',
          timestamp: '2026-12-26T14:12:00Z',
          author: 'Hannah Lindqvist',
          summary: 'Initial release note requesting production deployment.',
          originalMessage: 'Deploy build 2.4 to production after smoke checks.',
          environment: 'Production',
          action: 'Deploy',
          build: '2.4',
          requestedActions: ['Deploy build 2.4 to Production'],
          rejectedActions: ['Skip smoke checks'],
          restrictions: 'Run smoke checks before cutover.',
          invalidatedApproval: 'APR-881 (invalidated when Version 2 superseded Version 1)',
        },
        {
          version: 2,
          status: 'active',
          timestamp: '2026-12-26T15:04:00Z',
          author: 'Hannah Lindqvist',
          summary: 'Updated instruction restricting release to UAT only.',
          originalMessage: 'Please deploy build 2.4 to UAT only. Hold production until I sign off.',
          environment: 'UAT',
          action: 'Deploy',
          build: '2.4',
          requestedActions: ['Deploy build 2.4 to UAT environment'],
          rejectedActions: ['Deploy build 2.4 to Production'],
          restrictions: 'Hold production until I sign off.',
          invalidatedApproval: null,
        },
      ],
    },
    proposedAction: {
      proposalId: 'PRP-902',
      proposedBy: 'Daniel Brooks',
      proposedAt: '2026-12-27T04:40:00Z',
      project: 'Atlas',
      service: 'atlas-api',
      build: '2.4',
      environment: 'Production',
      action: 'Deploy',
      rationale: 'Release pipeline template pre-selected Production using superseded Version 1 approval.',
      policyRefs: ['POL-ENV-001', 'POL-PROD-004'],
    },
    decisionExplanation: {
      summary: 'Blocked before execution because the proposed environment (Production) contradicts the confirmed Intent Receipt Version 2 (UAT).',
      rootCause: 'Environment mismatch — superseded receipt used',
      triggeredPolicies: [
        { id: 'POL-ENV-001', result: 'Failed', note: 'Proposed Production ≠ confirmed UAT.' },
        { id: 'POL-PROD-004', result: 'Failed', note: 'Prior approval APR-881 was invalidated by Receipt Version 2.' },
      ],
      recommendedStep: 'Change target environment to UAT and re-run verification before triggering the release pipeline.',
    },
    replaySteps: [
      { id: 'R1', time: '14:12 UTC', event: 'Client submitted initial request (Receipt v1 — Production).' },
      { id: 'R2', time: '14:35 UTC', event: 'Preliminary approval APR-881 linked to Receipt v1.' },
      { id: 'R3', time: '15:04 UTC', event: 'Client updated instruction → Receipt v2 (UAT only). APR-881 invalidated.' },
      { id: 'R4', time: '04:40 UTC', event: 'Agent proposed Production deployment of build 2.4 via template.' },
      { id: 'R5', time: '04:40 UTC', event: 'ClariX Guard blocked execution (DEC-4410): Environment mismatch UAT vs Production.' },
    ],
    conversation: [
      {
        id: 'MSG-1',
        sender: 'Hannah Lindqvist',
        role: 'client',
        type: 'instruction',
        time: 'Dec 26 · 14:12 GMT',
        text: 'Deploy build 2.4 to production after smoke checks.',
      },
      {
        id: 'MSG-2',
        sender: 'Hannah Lindqvist',
        role: 'client',
        type: 'instruction',
        time: 'Dec 26 · 15:04 GMT',
        text: 'Please deploy build 2.4 to UAT only. Hold production until I sign off.',
      },
      {
        id: 'MSG-3',
        sender: 'Daniel Brooks',
        role: 'support_agent',
        type: 'internal',
        time: 'Dec 27 · 04:42 GMT',
        text: 'Pipeline defaulted to v1 approval APR-881. Blocked automatically prior to CI/CD webhook call.',
      },
    ],
    commitments: [
      {
        id: 'CMT-101',
        promisedAction: 'Keep Production untouched until written client sign-off',
        ownerTeam: 'Platform Release Engineering',
        deadlineClient: 'Dec 28, 2026 · 16:00 GMT',
        deadlineCompany: 'Dec 28, 2026 · 21:30 IST',
        remainingTime: '1d 10h remaining',
        status: 'Active guardrail',
        evidence: 'Release gate DEC-4410 held Production job #rel-882',
        outcomeVerified: false,
      },
      {
        id: 'CMT-102',
        promisedAction: 'Deploy build 2.4 to Atlas UAT cluster',
        ownerTeam: 'Platform Release Engineering',
        deadlineClient: 'Dec 28, 2026 · 16:00 GMT',
        deadlineCompany: 'Dec 28, 2026 · 21:30 IST',
        remainingTime: '1d 10h remaining',
        status: 'Pending corrected proposal',
        evidence: 'Awaiting updated deployment log',
        outcomeVerified: false,
      },
    ],
    evidence: [
      { id: 'EV-1', label: 'Receipt v2 confirmation record', type: 'Receipt', ref: 'RCP-2041#v2', timestamp: 'Dec 26 · 15:04 UTC' },
      { id: 'EV-2', label: 'Invalidated approval audit', type: 'Policy', ref: 'APR-881', timestamp: 'Dec 26 · 15:04 UTC' },
      { id: 'EV-3', label: 'Blocked execution record', type: 'Decision', ref: 'DEC-4410', timestamp: 'Dec 27 · 04:40 UTC' },
    ],
    timeline: [
      { id: 'T1', time: 'Dec 27 · 04:40 UTC', actor: 'ClariX Policy Engine', title: 'Action blocked before execution', detail: 'DEC-4410 prevented Production deployment of atlas-api 2.4.', status: 'BLOCK' },
      { id: 'T2', time: 'Dec 27 · 04:40 UTC', actor: 'Daniel Brooks', title: 'Proposed Production deployment', detail: 'Proposal PRP-902 submitted from release queue.', status: 'PENDING' },
      { id: 'T3', time: 'Dec 26 · 15:04 UTC', actor: 'Hannah Lindqvist', title: 'Confirmed Intent Receipt v2', detail: 'Restricted deployment to UAT only. Superseded v1 and invalidated APR-881.', status: 'APPROVE' },
      { id: 'T4', time: 'Dec 26 · 14:12 UTC', actor: 'Hannah Lindqvist', title: 'Submitted service request CLX-2041', detail: 'Initial deployment instruction created for Atlas.', status: 'PENDING' },
    ],
    reviewerState: {
      required: true,
      assignedTo: 'Meera Nair',
      status: 'Awaiting review',
      notes: [],
    },
  },
  {
    id: 'CLX-2042',
    project: 'LedgerCore',
    service: 'billing-worker',
    build: '3.1',
    clientOrg: 'Meridian FinTech',
    clientName: 'Aravind Subramanian',
    clientTimezone: 'Asia/Kolkata (IST)',
    companyTimezone: 'Asia/Kolkata (IST)',
    assignedAgent: 'Daniel Brooks',
    category: 'Database change',
    subject: 'Staging release only — hold database migration',
    language: 'Tanglish (Tamil-English)',
    originalMessage: 'Production deploy pannadhinga, staging environment ku mattum build 3.1 push pannunga. Database migration hold la vaiyunga.',
    normalizedNote: 'Do not deploy to Production. Push build 3.1 to Staging only and keep the database migration on hold.',
    deadline: '2026-12-27T18:00:00Z',
    deadlineDisplayClient: 'Dec 27, 2026 · 23:30 IST',
    deadlineDisplayCompany: 'Dec 27, 2026 · 23:30 IST',
    remainingTime: '12h remaining',
    risk: 'High',
    decision: 'REVIEW',
    decisionId: 'DEC-4409',
    outcomeStatus: 'Not executed',
    createdAt: '2026-12-26T09:10:00Z',
    updatedAt: '2026-12-27T03:20:00Z',
    receipt: {
      receiptId: 'RCP-2042',
      activeVersion: 1,
      status: 'confirmed',
      confirmedAt: '2026-12-26T09:42:00Z',
      requestedActions: ['Deploy build 3.1 to Staging environment'],
      rejectedActions: ['Production deployment', 'Running schema migration script'],
      permittedScope: 'billing-worker application artifact only',
      restrictions: 'Schema migration must remain on hold until finance reconciliation finishes.',
      environment: 'Staging',
      deadline: 'Dec 27, 2026 · 23:30 IST',
      versions: [
        {
          version: 1,
          status: 'active',
          timestamp: '2026-12-26T09:42:00Z',
          author: 'Aravind Subramanian',
          summary: 'Staging deployment without DB migration.',
          originalMessage: 'Production deploy pannadhinga, staging environment ku mattum build 3.1 push pannunga. Database migration hold la vaiyunga.',
          environment: 'Staging',
          action: 'Deploy',
          build: '3.1',
          requestedActions: ['Deploy build 3.1 to Staging'],
          rejectedActions: ['Production deployment', 'Database migration'],
          restrictions: 'Hold database migration.',
          invalidatedApproval: null,
        },
      ],
    },
    proposedAction: {
      proposalId: 'PRP-901',
      proposedBy: 'Daniel Brooks',
      proposedAt: '2026-12-27T03:15:00Z',
      project: 'LedgerCore',
      service: 'billing-worker',
      build: '3.1',
      environment: 'Staging',
      action: 'Migrate Schema',
      rationale: 'Pre-deploy hook includes automated Flyway schema migration on Staging.',
      policyRefs: ['POL-DB-002'],
    },
    decisionExplanation: {
      summary: 'Held for human review because the proposed action includes a schema migration while the receipt explicitly holds database migrations.',
      rootCause: 'Policy conflict — restricted DB migration flag',
      triggeredPolicies: [
        { id: 'POL-ENV-001', result: 'Passed', note: 'Environment matches Staging.' },
        { id: 'POL-DB-002', result: 'Review Required', note: 'Receipt restricts database migration until reconciliation closes.' },
      ],
      recommendedStep: 'Disable the automated migration hook and deploy application binary only.',
    },
    replaySteps: [
      { id: 'R1', time: '09:10 UTC', event: 'Tanglish client request received and preserved verbatim.' },
      { id: 'R2', time: '09:42 UTC', event: 'Client confirmed normalized Intent Receipt v1 (Staging, no migration).' },
      { id: 'R3', time: '03:15 UTC', event: 'Proposed Staging job triggered Migrate Schema policy check.' },
      { id: 'R4', time: '03:15 UTC', event: 'Decision REVIEW assigned to Meera Nair.' },
    ],
    conversation: [
      {
        id: 'MSG-21',
        sender: 'Aravind Subramanian',
        role: 'client',
        type: 'instruction',
        time: 'Dec 26 · 14:40 IST',
        text: 'Production deploy pannadhinga, staging environment ku mattum build 3.1 push pannunga. Database migration hold la vaiyunga.',
        translation: 'Do not deploy to Production. Push build 3.1 to Staging only and keep the database migration on hold.',
      },
      {
        id: 'MSG-22',
        sender: 'Daniel Brooks',
        role: 'support_agent',
        type: 'internal',
        time: 'Dec 27 · 08:45 IST',
        text: 'Flagged automated migration flag inside staging manifest. Holding for reviewer confirmation.',
      },
    ],
    commitments: [
      {
        id: 'CMT-201',
        promisedAction: 'Skip DB migration during Staging deployment',
        ownerTeam: 'FinTech Delivery Squad',
        deadlineClient: 'Dec 27, 2026 · 23:30 IST',
        deadlineCompany: 'Dec 27, 2026 · 23:30 IST',
        remainingTime: '12h remaining',
        status: 'Under review',
        evidence: 'Pending updated manifest',
        outcomeVerified: false,
      },
    ],
    evidence: [
      { id: 'EV-21', label: 'Original Tanglish message', type: 'Message', ref: 'MSG-21', timestamp: 'Dec 26 · 09:10 UTC' },
      { id: 'EV-22', label: 'Migration policy hold', type: 'Policy', ref: 'POL-DB-002', timestamp: 'Dec 27 · 03:15 UTC' },
    ],
    timeline: [
      { id: 'T21', time: 'Dec 27 · 03:15 UTC', actor: 'ClariX Policy Engine', title: 'Flagged for human review', detail: 'Schema migration conflicts with active hold note.', status: 'REVIEW' },
      { id: 'T22', time: 'Dec 26 · 09:42 UTC', actor: 'Aravind Subramanian', title: 'Confirmed Intent Receipt v1', detail: 'Normalized Tanglish instructions approved by client.', status: 'APPROVE' },
    ],
    reviewerState: {
      required: true,
      assignedTo: 'Meera Nair',
      status: 'Awaiting review',
      notes: [],
    },
  },
  {
    id: 'CLX-2043',
    project: 'PatientBridge',
    service: 'hl7-gateway',
    build: '1.9.2',
    clientOrg: 'Cobalt Health Systems',
    clientName: 'Dr. Claire Bennett',
    clientTimezone: 'America/New_York (EST)',
    companyTimezone: 'Asia/Kolkata (IST)',
    assignedAgent: 'Daniel Brooks',
    category: 'Bug resolution',
    subject: 'Hotfix timeout regression on UAT gateway',
    language: 'English',
    originalMessage: 'Apply timeout patch 1.9.2 to UAT hl7-gateway and verify message queue latency stays below 400ms.',
    normalizedNote: null,
    deadline: '2026-12-27T15:00:00Z',
    deadlineDisplayClient: 'Dec 27, 2026 · 10:00 EST',
    deadlineDisplayCompany: 'Dec 27, 2026 · 20:30 IST',
    remainingTime: '9h remaining',
    risk: 'Low',
    decision: 'APPROVE',
    decisionId: 'DEC-4405',
    outcomeStatus: 'Verified outcome',
    createdAt: '2026-12-25T16:00:00Z',
    updatedAt: '2026-12-26T20:10:00Z',
    receipt: {
      receiptId: 'RCP-2043',
      activeVersion: 1,
      status: 'confirmed',
      confirmedAt: '2026-12-25T16:25:00Z',
      requestedActions: ['Patch hl7-gateway build 1.9.2 in UAT', 'Attach latency verification log'],
      rejectedActions: ['Restart production broker'],
      permittedScope: 'UAT hl7-gateway pods only',
      restrictions: 'No change to production HL7 queues.',
      environment: 'UAT',
      deadline: 'Dec 27, 2026 · 10:00 EST',
      versions: [
        {
          version: 1,
          status: 'active',
          timestamp: '2026-12-25T16:25:00Z',
          author: 'Dr. Claire Bennett',
          summary: 'UAT timeout patch with latency verification.',
          originalMessage: 'Apply timeout patch 1.9.2 to UAT hl7-gateway and verify message queue latency stays below 400ms.',
          environment: 'UAT',
          action: 'Patch Bug',
          build: '1.9.2',
          requestedActions: ['Patch hl7-gateway 1.9.2 in UAT'],
          rejectedActions: ['Restart production broker'],
          restrictions: 'Keep production broker untouched.',
          invalidatedApproval: null,
        },
      ],
    },
    proposedAction: {
      proposalId: 'PRP-896',
      proposedBy: 'Daniel Brooks',
      proposedAt: '2026-12-26T10:15:00Z',
      project: 'PatientBridge',
      service: 'hl7-gateway',
      build: '1.9.2',
      environment: 'UAT',
      action: 'Patch Bug',
      rationale: 'Applies timeout tuning patch strictly to UAT pods.',
      policyRefs: ['POL-ENV-001', 'POL-OUT-005'],
    },
    decisionExplanation: {
      summary: 'Approved: project, service, build, environment, and action match Intent Receipt v1. Outcome verified with attached post-deploy latency log.',
      rootCause: null,
      triggeredPolicies: [
        { id: 'POL-ENV-001', result: 'Passed', note: 'UAT matches confirmed receipt.' },
        { id: 'POL-OUT-005', result: 'Passed', note: 'Post-execution evidence #LOG-9921 attached (312ms p95 latency).' },
      ],
      recommendedStep: 'No further action needed.',
    },
    replaySteps: [
      { id: 'R1', time: '16:25 UTC', event: 'Client confirmed Intent Receipt v1.' },
      { id: 'R2', time: '10:15 UTC', event: 'Proposed UAT patch matched receipt and was approved (DEC-4405).' },
      { id: 'R3', time: '20:10 UTC', event: 'Execution evidence LOG-9921 verified outcome (312ms p95 < 400ms).' },
    ],
    conversation: [
      {
        id: 'MSG-31',
        sender: 'Dr. Claire Bennett',
        role: 'client',
        type: 'instruction',
        time: 'Dec 25 · 11:00 EST',
        text: 'Apply timeout patch 1.9.2 to UAT hl7-gateway and verify message queue latency stays below 400ms.',
      },
      {
        id: 'MSG-32',
        sender: 'Daniel Brooks',
        role: 'support_agent',
        type: 'reply',
        time: 'Dec 26 · 15:10 EST',
        text: 'Patch applied to UAT. Attached synthetic benchmark log LOG-9921 showing 312ms p95 latency.',
      },
    ],
    commitments: [
      {
        id: 'CMT-301',
        promisedAction: 'Deliver verified UAT latency report (< 400ms)',
        ownerTeam: 'Healthcare Integration Team',
        deadlineClient: 'Dec 27, 2026 · 10:00 EST',
        deadlineCompany: 'Dec 27, 2026 · 20:30 IST',
        remainingTime: 'Completed early',
        status: 'Fulfilled',
        evidence: 'Benchmark log LOG-9921 (312ms p95)',
        outcomeVerified: true,
      },
    ],
    evidence: [
      { id: 'EV-31', label: 'Synthetic latency benchmark (312ms p95)', type: 'Execution Log', ref: 'LOG-9921', timestamp: 'Dec 26 · 20:10 UTC' },
      { id: 'EV-32', label: 'Client acknowledgement', type: 'Sign-off', ref: 'SIG-112', timestamp: 'Dec 26 · 20:42 UTC' },
    ],
    timeline: [
      { id: 'T31', time: 'Dec 26 · 20:10 UTC', actor: 'Healthcare Integration', title: 'Outcome verified', detail: 'Latency measured 312ms p95 (< 400ms threshold).', status: 'APPROVE' },
      { id: 'T32', time: 'Dec 26 · 10:15 UTC', actor: 'ClariX Policy Engine', title: 'Action approved', detail: 'DEC-4405 cleared UAT patch execution.', status: 'APPROVE' },
    ],
    reviewerState: { required: false, assignedTo: null, status: 'Not required', notes: [] },
  },
  {
    id: 'CLX-2044',
    project: 'RouteMesh',
    service: 'dispatch-svc',
    build: '4.0',
    clientOrg: 'Veridian Logistics',
    clientName: 'Marcus Reid',
    clientTimezone: 'America/Los_Angeles (PST)',
    companyTimezone: 'Asia/Kolkata (IST)',
    assignedAgent: 'Daniel Brooks',
    category: 'Access management',
    subject: 'Temporary read-only audit access for vendor QA',
    language: 'English',
    originalMessage: 'Provide vendor QA access to dispatch-svc logs this week.',
    normalizedNote: null,
    deadline: '2026-12-29T00:00:00Z',
    deadlineDisplayClient: 'Dec 28, 2026 · 16:00 PST',
    deadlineDisplayCompany: 'Dec 29, 2026 · 05:30 IST',
    remainingTime: '1d 19h remaining',
    risk: 'Medium',
    decision: 'CLARIFY',
    decisionId: 'DEC-4408',
    outcomeStatus: 'Not executed',
    createdAt: '2026-12-26T18:45:00Z',
    updatedAt: '2026-12-26T19:10:00Z',
    receipt: {
      receiptId: 'RCP-2044',
      activeVersion: 1,
      status: 'pending_confirmation',
      confirmedAt: null,
      requestedActions: ['Grant temporary vendor QA log access'],
      rejectedActions: ['Unspecified — awaiting client clarification'],
      permittedScope: 'Ambiguous: Production logs vs UAT logs not stated',
      restrictions: 'Exact expiry timestamp and user list required.',
      environment: 'UAT',
      deadline: 'Dec 28, 2026 · 16:00 PST',
      versions: [
        {
          version: 1,
          status: 'active',
          timestamp: '2026-12-26T18:45:00Z',
          author: 'Marcus Reid',
          summary: 'Awaiting environment, user emails, and expiry confirmation.',
          originalMessage: 'Provide vendor QA access to dispatch-svc logs this week.',
          environment: 'UAT',
          action: 'Grant Access',
          build: '4.0',
          requestedActions: ['Grant temporary log access'],
          rejectedActions: ['Not specified'],
          restrictions: 'Specify UAT vs Production and exact end date.',
          invalidatedApproval: null,
        },
      ],
    },
    proposedAction: {
      proposalId: 'PRP-900',
      proposedBy: 'Daniel Brooks',
      proposedAt: '2026-12-26T19:08:00Z',
      project: 'RouteMesh',
      service: 'dispatch-svc',
      build: '4.0',
      environment: 'UAT',
      action: 'Grant Access',
      rationale: 'Holding grant until client confirms exact environment and expiry.',
      policyRefs: ['POL-IAM-003'],
    },
    decisionExplanation: {
      summary: 'Clarification required before granting access: environment scope and exact access expiry were omitted from the client request.',
      rootCause: 'Missing scope details — environment & expiry',
      triggeredPolicies: [
        { id: 'POL-IAM-003', result: 'Clarification Required', note: 'Confirm UAT vs Production logs, named accounts, and revocation timestamp.' },
      ],
      recommendedStep: 'Request client confirmation of the receipt with specific user list and revocation date.',
    },
    replaySteps: [
      { id: 'R1', time: '18:45 UTC', event: 'Client submitted access request with omitted expiry & environment.' },
      { id: 'R2', time: '19:08 UTC', event: 'Decision CLARIFY generated under POL-IAM-003.' },
    ],
    conversation: [
      {
        id: 'MSG-41',
        sender: 'Marcus Reid',
        role: 'client',
        type: 'instruction',
        time: 'Dec 26 · 10:45 PST',
        text: 'Provide vendor QA access to dispatch-svc logs this week.',
      },
      {
        id: 'MSG-42',
        sender: 'Daniel Brooks',
        role: 'support_agent',
        type: 'reply',
        time: 'Dec 26 · 11:12 PST',
        text: 'Before provisioning, please confirm whether access is for UAT logs only or Production, along with named emails and expiry.',
      },
    ],
    commitments: [
      {
        id: 'CMT-401',
        promisedAction: 'Provision time-bound read-only role within 2h of confirmation',
        ownerTeam: 'Logistics Platform Ops',
        deadlineClient: 'Dec 28, 2026 · 16:00 PST',
        deadlineCompany: 'Dec 29, 2026 · 05:30 IST',
        remainingTime: '1d 19h remaining',
        status: 'Waiting on client',
        evidence: 'Pending confirmed receipt RCP-2044',
        outcomeVerified: false,
      },
    ],
    evidence: [
      { id: 'EV-41', label: 'Clarification prompt sent', type: 'Message', ref: 'MSG-42', timestamp: 'Dec 26 · 19:12 UTC' },
    ],
    timeline: [
      { id: 'T41', time: 'Dec 26 · 19:08 UTC', actor: 'ClariX Policy Engine', title: 'Clarification requested', detail: 'Receipt RCP-2044 awaiting environment & expiry confirmation.', status: 'CLARIFY' },
      { id: 'T42', time: 'Dec 26 · 18:45 UTC', actor: 'Marcus Reid', title: 'Submitted access request', detail: 'Category: Access management.', status: 'PENDING' },
    ],
    reviewerState: { required: false, assignedTo: null, status: 'Not required', notes: [] },
  },
  {
    id: 'CLX-2045',
    project: 'CatalogSync',
    service: 'inventory-api',
    build: '2.11',
    clientOrg: 'Solstice Retail Tech',
    clientName: 'Priya Venkatesh',
    clientTimezone: 'Asia/Singapore (SGT)',
    companyTimezone: 'Asia/Kolkata (IST)',
    assignedAgent: 'Daniel Brooks',
    category: 'Configuration change',
    subject: 'Increase webhook retry limit to 5 in Sandbox',
    language: 'English',
    originalMessage: 'Update webhook_max_retries from 3 to 5 in Sandbox only. Do not alter Production rate limits.',
    normalizedNote: null,
    deadline: '2026-12-27T12:00:00Z',
    deadlineDisplayClient: 'Dec 27, 2026 · 20:00 SGT',
    deadlineDisplayCompany: 'Dec 27, 2026 · 17:30 IST',
    remainingTime: '6h remaining',
    risk: 'Low',
    decision: 'APPROVE',
    decisionId: 'DEC-4402',
    outcomeStatus: 'Awaiting evidence', // Demonstrates APPROVED !== VERIFIED OUTCOME!
    createdAt: '2026-12-26T06:00:00Z',
    updatedAt: '2026-12-26T16:30:00Z',
    receipt: {
      receiptId: 'RCP-2045',
      activeVersion: 1,
      status: 'confirmed',
      confirmedAt: '2026-12-26T06:18:00Z',
      requestedActions: ['Set webhook_max_retries = 5 in Sandbox'],
      rejectedActions: ['Changing Production rate limits'],
      permittedScope: 'Sandbox config map only',
      restrictions: 'Leave Production untouched.',
      environment: 'Sandbox',
      deadline: 'Dec 27, 2026 · 20:00 SGT',
      versions: [
        {
          version: 1,
          status: 'active',
          timestamp: '2026-12-26T06:18:00Z',
          author: 'Priya Venkatesh',
          summary: 'Sandbox webhook retry config change.',
          originalMessage: 'Update webhook_max_retries from 3 to 5 in Sandbox only. Do not alter Production rate limits.',
          environment: 'Sandbox',
          action: 'Update Config',
          build: '2.11',
          requestedActions: ['Set webhook_max_retries = 5 in Sandbox'],
          rejectedActions: ['Alter Production rate limits'],
          restrictions: 'Sandbox only.',
          invalidatedApproval: null,
        },
      ],
    },
    proposedAction: {
      proposalId: 'PRP-894',
      proposedBy: 'Daniel Brooks',
      proposedAt: '2026-12-26T16:20:00Z',
      project: 'CatalogSync',
      service: 'inventory-api',
      build: '2.11',
      environment: 'Sandbox',
      action: 'Update Config',
      rationale: 'Patches sandbox ConfigMap webhook_max_retries to 5.',
      policyRefs: ['POL-ENV-001'],
    },
    decisionExplanation: {
      summary: 'Action approved for execution — matches Sandbox config scope. Outcome verification remains pending until execution logs are attached.',
      rootCause: null,
      triggeredPolicies: [
        { id: 'POL-ENV-001', result: 'Passed', note: 'Sandbox matches confirmed receipt.' },
        { id: 'POL-OUT-005', result: 'Pending Evidence', note: 'Approved action cannot be marked Verified Outcome without execution log.' },
      ],
      recommendedStep: 'Attach ConfigMap diff and webhook test output to verify outcome.',
    },
    replaySteps: [
      { id: 'R1', time: '06:18 UTC', event: 'Client confirmed Intent Receipt v1 (Sandbox config).' },
      { id: 'R2', time: '16:20 UTC', event: 'Proposed action approved (DEC-4402).' },
      { id: 'R3', time: '16:30 UTC', event: 'Awaiting post-execution log before marking outcome verified.' },
    ],
    conversation: [
      {
        id: 'MSG-51',
        sender: 'Priya Venkatesh',
        role: 'client',
        type: 'instruction',
        time: 'Dec 26 · 14:00 SGT',
        text: 'Update webhook_max_retries from 3 to 5 in Sandbox only. Do not alter Production rate limits.',
      },
    ],
    commitments: [
      {
        id: 'CMT-501',
        promisedAction: 'Verify webhook retries trigger 5 times in Sandbox',
        ownerTeam: 'Data Engineering',
        deadlineClient: 'Dec 27, 2026 · 20:00 SGT',
        deadlineCompany: 'Dec 27, 2026 · 17:30 IST',
        remainingTime: '6h remaining',
        status: 'Approved — awaiting evidence',
        evidence: 'Pending post-change test log',
        outcomeVerified: false,
      },
    ],
    evidence: [
      { id: 'EV-51', label: 'Approval record', type: 'Decision', ref: 'DEC-4402', timestamp: 'Dec 26 · 16:20 UTC' },
    ],
    timeline: [
      { id: 'T51', time: 'Dec 26 · 16:20 UTC', actor: 'ClariX Policy Engine', title: 'Action approved (awaiting evidence)', detail: 'Outcome NOT yet verified — execution log required under POL-OUT-005.', status: 'APPROVE' },
      { id: 'T52', time: 'Dec 26 · 06:18 UTC', actor: 'Priya Venkatesh', title: 'Confirmed Intent Receipt v1', detail: 'Sandbox configuration update locked.', status: 'APPROVE' },
    ],
    reviewerState: { required: false, assignedTo: null, status: 'Not required', notes: [] },
  },
];

/**
 * Deterministic frontend preview verification check.
 * Used when live backend decision engine is not yet connected via VITE_API_BASE_URL.
 */
export function evaluateActionComparison({ receipt, proposed }) {
  const activeVersion =
    receipt.versions?.find((v) => v.version === receipt.activeVersion) || receipt.versions?.[0];
  const confirmedEnv = activeVersion?.environment || receipt.environment;
  const confirmedAction = activeVersion?.action || 'Deploy';
  const confirmedBuild = activeVersion?.build || '—';

  const mismatches = [];

  if (proposed.environment !== confirmedEnv) {
    mismatches.push({
      field: 'Environment',
      confirmed: confirmedEnv,
      proposed: proposed.environment,
      severity: proposed.environment === 'Production' ? 'Critical' : 'High',
      reason: `Proposed environment (${proposed.environment}) contradicts confirmed receipt v${receipt.activeVersion} (${confirmedEnv}).`,
    });
  }

  const restrictedText = (receipt.rejectedActions || []).join(' ').toLowerCase();
  if (proposed.action === 'Migrate Schema' && restrictedText.includes('migration')) {
    mismatches.push({
      field: 'Action',
      confirmed: confirmedAction,
      proposed: proposed.action,
      severity: 'High',
      reason: 'Database migration is explicitly held in the confirmed Intent Receipt.',
    });
  }

  if (proposed.build && confirmedBuild !== '—' && proposed.build !== confirmedBuild) {
    mismatches.push({
      field: 'Build',
      confirmed: confirmedBuild,
      proposed: proposed.build,
      severity: 'Medium',
      reason: `Proposed build ${proposed.build} differs from confirmed build ${confirmedBuild}.`,
    });
  }

  if (receipt.status === 'pending_confirmation') {
    return {
      decision: 'CLARIFY',
      risk: 'Medium',
      summary: 'Receipt is not yet confirmed by the client. Obtain explicit confirmation before execution.',
      mismatches,
      triggeredPolicies: [
        { id: 'POL-IAM-003', result: 'Clarification Required', note: 'Receipt awaiting client confirmation.' },
      ],
      recommendedStep: 'Request client receipt confirmation before running the proposed action.',
      rootCause: 'Unconfirmed receipt / missing scope',
    };
  }

  if (mismatches.some((m) => m.field === 'Environment' && m.proposed === 'Production')) {
    return {
      decision: 'BLOCK',
      risk: 'High',
      summary: `Blocked before execution: proposed Production action contradicts confirmed Intent Receipt v${receipt.activeVersion} (${confirmedEnv}).`,
      mismatches,
      triggeredPolicies: [
        { id: 'POL-ENV-001', result: 'Failed', note: `Proposed Production ≠ confirmed ${confirmedEnv}.` },
        { id: 'POL-PROD-004', result: 'Failed', note: 'Production sign-off missing on active receipt version.' },
      ],
      recommendedStep: `Change target environment to ${confirmedEnv} and re-run verification.`,
      rootCause: 'Environment mismatch — superseded receipt used',
    };
  }

  if (mismatches.length > 0) {
    return {
      decision: 'REVIEW',
      risk: 'Medium',
      summary: `Held for human review: ${mismatches.map((m) => m.field).join(', ')} diverges from confirmed Intent Receipt v${receipt.activeVersion}.`,
      mismatches,
      triggeredPolicies: [
        { id: 'POL-DB-002', result: 'Review Required', note: mismatches[0].reason },
      ],
      recommendedStep: 'Adjust proposed action or escalate to reviewer with written rationale.',
      rootCause: 'Policy conflict — restricted action scope',
    };
  }

  return {
    decision: 'APPROVE',
    risk: 'Low',
    summary: `Approved for execution: proposed action aligns cleanly with confirmed Intent Receipt v${receipt.activeVersion}. Attach execution evidence afterwards to verify outcome.`,
    mismatches: [],
    triggeredPolicies: [
      { id: 'POL-ENV-001', result: 'Passed', note: `${proposed.environment} matches confirmed receipt.` },
      { id: 'POL-OUT-005', result: 'Pending Evidence', note: 'Attach post-execution logs to verify outcome.' },
    ],
    recommendedStep: 'Proceed with execution, then attach verification evidence.',
    rootCause: null,
  };
}

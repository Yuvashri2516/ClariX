import React from 'react';

const DECISION_MAP = {
  APPROVE: {
    label: 'Approved',
    color: 'var(--status-approved)',
    bg: 'var(--status-approved-bg)',
    border: 'var(--status-approved-border)',
  },
  BLOCK: {
    label: 'Blocked',
    color: 'var(--status-blocked)',
    bg: 'var(--status-blocked-bg)',
    border: 'var(--status-blocked-border)',
  },
  REVIEW: {
    label: 'Review required',
    color: 'var(--status-review)',
    bg: 'var(--status-review-bg)',
    border: 'var(--status-review-border)',
  },
  CLARIFY: {
    label: 'Clarification',
    color: 'var(--status-clarify)',
    bg: 'var(--status-clarify-bg)',
    border: 'var(--status-clarify-border)',
  },
  PENDING: {
    label: 'Pending',
    color: 'var(--status-pending)',
    bg: 'var(--status-pending-bg)',
    border: 'var(--status-pending-border)',
  },
  'Verified outcome': {
    label: 'Verified outcome',
    color: 'var(--status-approved)',
    bg: 'var(--status-approved-bg)',
    border: 'var(--status-approved-border)',
  },
  'Awaiting evidence': {
    label: 'Awaiting evidence',
    color: 'var(--status-review)',
    bg: 'var(--status-review-bg)',
    border: 'var(--status-review-border)',
  },
  'Not executed': {
    label: 'Not executed',
    color: 'var(--status-pending)',
    bg: 'var(--status-pending-bg)',
    border: 'var(--status-pending-border)',
  },
  Overdue: {
    label: 'Overdue',
    color: 'var(--status-blocked)',
    bg: 'var(--status-blocked-bg)',
    border: 'var(--status-blocked-border)',
  },
  confirmed: {
    label: 'Confirmed',
    color: 'var(--status-approved)',
    bg: 'var(--status-approved-bg)',
    border: 'var(--status-approved-border)',
  },
  pending_confirmation: {
    label: 'Awaiting confirmation',
    color: 'var(--status-clarify)',
    bg: 'var(--status-clarify-bg)',
    border: 'var(--status-clarify-border)',
  },
  cancelled: {
    label: 'Cancelled',
    color: 'var(--status-blocked)',
    bg: 'var(--status-blocked-bg)',
    border: 'var(--status-blocked-border)',
  },
  superseded: {
    label: 'Superseded',
    color: 'var(--status-pending)',
    bg: 'var(--status-pending-bg)',
    border: 'var(--status-pending-border)',
  },
  active: {
    label: 'Active',
    color: 'var(--status-approved)',
    bg: 'var(--status-approved-bg)',
    border: 'var(--status-approved-border)',
  },
};

export function StatusBadge({ status = 'PENDING', label, size = 'sm', dot = true, className = '' }) {
  const cfg = DECISION_MAP[status] || DECISION_MAP.PENDING;
  const text = label || cfg.label;
  const sizing = size === 'md' ? 'px-2.5 py-1 text-xs gap-1.5' : 'px-2 py-0.5 text-[11px] gap-1.5';

  return (
    <span
      className={`inline-flex items-center rounded-full border font-medium whitespace-nowrap ${sizing} ${className}`}
      style={{
        color: cfg.color,
        backgroundColor: cfg.bg,
        borderColor: cfg.border,
      }}
    >
      {dot && (
        <span
          className="h-1.5 w-1.5 rounded-full shrink-0"
          style={{ backgroundColor: cfg.color }}
        />
      )}
      {text}
    </span>
  );
}

export function RiskIndicator({ level = 'Low' }) {
  const map = {
    High: 'text-cx-blocked',
    Critical: 'text-cx-blocked',
    Medium: 'text-cx-review',
    Low: 'text-cx-secondary',
  };
  return <span className={`text-xs font-medium ${map[level] || 'text-cx-secondary'}`}>{level}</span>;
}

export default StatusBadge;

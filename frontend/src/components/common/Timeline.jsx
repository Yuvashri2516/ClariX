import React from 'react';

const DOT_COLOR = {
  APPROVE: 'var(--status-approved)',
  BLOCK: 'var(--status-blocked)',
  REVIEW: 'var(--status-review)',
  CLARIFY: 'var(--status-clarify)',
  PENDING: 'var(--border-strong)',
};

/**
 * Case-specific chronological activity timeline (replaces generic 9-step bar).
 */
export default function Timeline({ items = [] }) {
  if (!items.length) {
    return <p className="text-[13px] text-cx-muted py-4">No activity recorded yet.</p>;
  }

  return (
    <ol className="relative space-y-4 pl-5">
      <span
        aria-hidden="true"
        className="absolute left-[5px] top-1.5 bottom-1.5 w-px bg-cx-border"
      />
      {items.map((item) => (
        <li key={item.id} className="relative">
          <span
            aria-hidden="true"
            className="absolute -left-5 top-1.5 h-[11px] w-[11px] rounded-full border-2 border-cx-surface"
            style={{ backgroundColor: DOT_COLOR[item.status] || DOT_COLOR.PENDING }}
          />
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <p className="text-[13px] font-medium text-cx-primary">{item.title}</p>
            <span className="cx-mono text-[11px] text-cx-muted">{item.time}</span>
          </div>
          {item.detail && (
            <p className="text-[13px] text-cx-secondary mt-0.5 leading-relaxed">{item.detail}</p>
          )}
          {item.actor && (
            <p className="text-[11px] text-cx-muted mt-0.5">{item.actor}</p>
          )}
        </li>
      ))}
    </ol>
  );
}

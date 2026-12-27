import React from 'react';
import { CheckCircleIcon, AlertTriangleIcon, XCircleIcon } from './Icons.jsx';

/**
 * Signature ClariX Action Comparison Table
 * Compares: Client confirmed (active Intent Receipt version) vs Company proposed
 * Highlights ONLY the mismatched rows so reviewers see risk in seconds.
 */
export default function ActionComparisonTable({ caseItem, proposedOverride }) {
  if (!caseItem) return null;

  const receipt = caseItem.receipt || {};
  const activeVersion =
    receipt.versions?.find((v) => v.version === receipt.activeVersion) || receipt.versions?.[0];
  const proposed = proposedOverride || caseItem.proposedAction;

  const rows = [
    {
      field: 'Project',
      confirmed: caseItem.project,
      proposed: proposed?.project || '—',
      mono: false,
    },
    {
      field: 'Service',
      confirmed: caseItem.service,
      proposed: proposed?.service || '—',
      mono: true,
    },
    {
      field: 'Build',
      confirmed: activeVersion?.build || caseItem.build || '—',
      proposed: proposed?.build || '—',
      mono: true,
    },
    {
      field: 'Environment',
      confirmed: activeVersion?.environment || receipt.environment || '—',
      proposed: proposed?.environment || '—',
      mono: false,
    },
    {
      field: 'Action',
      confirmed: activeVersion?.action || '—',
      proposed: proposed?.action || '—',
      mono: false,
    },
  ];

  const isActionConflict = (field, conf, prop) => {
    if (!proposed || prop === '—') return false;
    if (field === 'Action' && prop === 'Migrate Schema') {
      const restricted = (receipt.rejectedActions || []).join(' ').toLowerCase();
      if (restricted.includes('migration')) return true;
    }
    return String(conf).toLowerCase() !== String(prop).toLowerCase();
  };

  return (
    <div className="overflow-x-auto border border-cx-border rounded-cx">
      <table className="w-full border-collapse text-[13px] min-w-[460px]">
        <thead>
          <tr className="cx-table-header">
            <th className="py-2.5 px-3.5 w-[24%]">Field</th>
            <th className="py-2.5 px-3.5 w-[34%]">
              Client confirmed{' '}
              <span className="cx-mono text-[11px] font-normal text-cx-muted">
                (v{receipt.activeVersion})
              </span>
            </th>
            <th className="py-2.5 px-3.5 w-[34%]">Company proposed</th>
            <th className="py-2.5 px-3 text-right w-[8%]">Check</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-cx-border">
          {rows.map((row) => {
            const mismatch = isActionConflict(row.field, row.confirmed, row.proposed);
            const isCritical = mismatch && row.field === 'Environment' && row.proposed === 'Production';
            return (
              <tr
                key={row.field}
                className="transition-colors"
                style={
                  mismatch
                    ? {
                        backgroundColor: isCritical
                          ? 'var(--status-blocked-bg)'
                          : 'var(--status-review-bg)',
                      }
                    : { backgroundColor: 'var(--bg-surface)' }
                }
              >
                <td className="py-2.5 px-3.5 font-medium text-cx-secondary">{row.field}</td>
                <td
                  className={`py-2.5 px-3.5 text-cx-primary ${row.mono ? 'cx-mono text-[12.5px]' : ''}`}
                >
                  {row.confirmed}
                </td>
                <td
                  className={`py-2.5 px-3.5 ${row.mono ? 'cx-mono text-[12.5px]' : ''} ${
                    mismatch ? 'font-semibold' : 'text-cx-primary'
                  }`}
                  style={
                    mismatch
                      ? { color: isCritical ? 'var(--status-blocked)' : 'var(--status-review)' }
                      : undefined
                  }
                >
                  {row.proposed}
                </td>
                <td className="py-2.5 px-3 text-right">
                  {!proposed ? (
                    <span className="text-cx-muted text-[11px]">—</span>
                  ) : isCritical ? (
                    <XCircleIcon className="w-4 h-4 inline-block text-cx-blocked" />
                  ) : mismatch ? (
                    <AlertTriangleIcon className="w-4 h-4 inline-block text-cx-review" />
                  ) : (
                    <CheckCircleIcon className="w-4 h-4 inline-block text-cx-approved" />
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

import React from 'react';
import { useClariX } from '../../context/ClariXContext.jsx';
import { XIcon } from './Icons.jsx';

const STRIPE = {
  APPROVE: 'var(--status-approved)',
  BLOCK: 'var(--status-blocked)',
  REVIEW: 'var(--status-review)',
  CLARIFY: 'var(--status-clarify)',
  PENDING: 'var(--status-pending)',
};

export default function ToastNotifications() {
  const { toasts, dismissToast } = useClariX();
  if (!toasts.length) return null;

  return (
    <div className="fixed bottom-5 right-5 z-[60] flex flex-col gap-2 w-full max-w-sm px-4 sm:px-0 pointer-events-none">
      {toasts.map((t) => (
        <div
          key={t.id}
          className="pointer-events-auto cx-panel shadow-cx-md px-4 py-3 flex items-start gap-3 animate-fade-in"
          style={{ borderLeft: `3px solid ${STRIPE[t.status] || STRIPE.PENDING}` }}
        >
          <div className="min-w-0 flex-1">
            <p className="text-[13px] font-semibold text-cx-primary leading-snug">{t.title}</p>
            {t.body && <p className="text-xs text-cx-secondary mt-0.5 leading-relaxed">{t.body}</p>}
          </div>
          <button
            type="button"
            onClick={() => dismissToast(t.id)}
            className="text-cx-muted hover:text-cx-primary p-0.5"
            aria-label="Dismiss notification"
          >
            <XIcon className="w-3.5 h-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
}

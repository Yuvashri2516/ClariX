import React, { useState } from 'react';
import { ReceiptIcon, CheckCircleIcon, BanIcon, EditIcon, LockIcon, ShieldCheckIcon } from './Icons.jsx';
import { ProgressBar } from './SkeletonLoader.jsx';
import Modal from './Modal.jsx';

export default function IntentReceiptCard({
  request,
  onConfirm,
  onCorrect,
  readOnly = false,
  compact = false,
}) {
  const [editOpen, setEditOpen] = useState(false);
  const receipt = request?.receipt;
  const [reqDraft, setReqDraft] = useState('');
  const [rejDraft, setRejDraft] = useState('');
  const [destDraft, setDestDraft] = useState('');
  const [notesDraft, setNotesDraft] = useState('');

  if (!receipt) return null;

  const isConfirmed = receipt.status === 'confirmed' || receipt.status === 'corrected';

  const openCorrectionModal = () => {
    setReqDraft((receipt.requestedActions || []).join('\n'));
    setRejDraft((receipt.rejectedActions || []).join('\n'));
    setDestDraft(receipt.deliveryDestination || '');
    setNotesDraft(receipt.customerNotes || '');
    setEditOpen(true);
  };

  const handleSaveCorrection = (e) => {
    e.preventDefault();
    onCorrect?.(request.id, {
      requestedActions: reqDraft.split('\n').map((s) => s.trim()).filter(Boolean),
      rejectedActions: rejDraft.split('\n').map((s) => s.trim()).filter(Boolean),
      deliveryDestination: destDraft.trim(),
      customerNotes: notesDraft.trim(),
    });
    setEditOpen(false);
  };

  return (
    <>
      <div className="receipt-edge glass-panel rounded-3xl p-5 md:p-6 relative overflow-hidden">
        {/* Decorative top glow */}
        <div className="pointer-events-none absolute -top-20 right-0 h-40 w-40 rounded-full bg-tealx-400/15 blur-2xl" />

        {/* Header */}
        <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-dashed border-white/15">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-tealx-500/15 border border-tealx-400/35 text-tealx-300 shadow-glow-teal">
              <ReceiptIcon className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h4 className="text-base font-bold text-white tracking-tight">Customer Intent Receipt</h4>
                <span className="font-mono text-[11px] px-2 py-0.5 rounded-md bg-white/8 text-tealx-300 border border-tealx-400/25">
                  {receipt.receiptId}
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-0.5">
                {request.id} · {request.orderId} · {request.languageTag}
              </p>
            </div>
          </div>

          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold border ${
              isConfirmed
                ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-300'
                : 'bg-blue-500/15 border-blue-400/40 text-blue-300'
            }`}
          >
            {isConfirmed ? <LockIcon className="w-3.5 h-3.5" /> : <ShieldCheckIcon className="w-3.5 h-3.5" />}
            {receipt.status === 'corrected'
              ? 'Corrected & Locked'
              : receipt.status === 'confirmed'
                ? 'Customer Confirmed'
                : 'Pending Confirmation'}
          </span>
        </div>

        {/* Original Customer Quote */}
        <div className="mt-4 rounded-2xl bg-navy-950/65 border border-white/10 p-4">
          <p className="text-[11px] uppercase tracking-widest text-tealx-300 font-semibold mb-1.5">
            Original Customer Message
          </p>
          <p className="text-sm md:text-[15px] font-medium text-white leading-relaxed">
            “{request.customerMessage}”
          </p>
          {request.englishTranslation && request.englishTranslation !== request.customerMessage && (
            <p className="mt-2 text-xs text-slate-400 border-t border-white/10 pt-2">
              <span className="text-slate-300 font-semibold">Normalized Meaning:</span> {request.englishTranslation}
            </p>
          )}
        </div>

        {/* Requested vs Rejected Actions Grid */}
        <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {/* Requested */}
          <div className="rounded-2xl border border-emerald-400/25 bg-emerald-500/8 p-4">
            <div className="flex items-center gap-2 text-emerald-300 text-xs font-bold uppercase tracking-wider mb-2.5">
              <CheckCircleIcon className="w-4 h-4" />
              Requested Actions (Allowed)
            </div>
            <ul className="space-y-2">
              {(receipt.requestedActions || []).map((action, idx) => (
                <li key={idx} className="flex items-start gap-2 text-sm text-emerald-100">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
                  <span>{action}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Rejected */}
          <div className="rounded-2xl border border-rose-400/30 bg-rose-500/10 p-4">
            <div className="flex items-center gap-2 text-rose-300 text-xs font-bold uppercase tracking-wider mb-2.5">
              <BanIcon className="w-4 h-4" />
              Rejected Actions (Blocked)
            </div>
            <ul className="space-y-2">
              {(receipt.rejectedActions || []).map((action, idx) => (
                <li key={idx} className="flex items-start gap-2 text-sm text-rose-100">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-rose-400" />
                  <span className="line-through decoration-rose-400/70">{action}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Destination & Constraints */}
        {!compact && (
          <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-3.5 text-xs">
            <div className="rounded-xl bg-white/5 border border-white/10 p-3.5">
              <p className="text-slate-400 uppercase tracking-wider font-semibold text-[10px]">
                Verified Delivery Destination
              </p>
              <p className="mt-1 text-sm font-medium text-white">{receipt.deliveryDestination}</p>
            </div>
            <div className="rounded-xl bg-white/5 border border-white/10 p-3.5">
              <p className="text-slate-400 uppercase tracking-wider font-semibold text-[10px]">
                Guardrail Confidence
              </p>
              <div className="mt-2">
                <ProgressBar
                  value={receipt.confidence}
                  color={receipt.confidence >= 85 ? 'green' : receipt.confidence >= 70 ? 'orange' : 'blue'}
                />
              </div>
            </div>
          </div>
        )}

        {/* Key Constraints */}
        {receipt.keyConstraints?.length > 0 && !compact && (
          <div className="mt-3 flex flex-wrap gap-2">
            {receipt.keyConstraints.map((c, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1.5 rounded-full bg-tealx-500/10 border border-tealx-400/25 px-3 py-1 text-[11px] font-medium text-tealx-200"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-tealx-400" />
                {c}
              </span>
            ))}
          </div>
        )}

        {/* Customer Actions */}
        {!readOnly && (
          <div className="mt-5 pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-slate-400">
              {receipt.customerNotes
                ? `Note: "${receipt.customerNotes}"`
                : 'Locking this receipt prevents companies from executing rejected actions.'}
            </p>
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={openCorrectionModal}
                className="btn-ghost inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold"
              >
                <EditIcon className="w-3.5 h-3.5" />
                Correct Receipt
              </button>
              <button
                type="button"
                onClick={() => onConfirm?.(request.id)}
                className="btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold"
              >
                <CheckCircleIcon className="w-3.5 h-3.5" />
                {isConfirmed ? 'Re-Confirm Receipt' : 'Confirm Intent Receipt'}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Interactive Receipt Correction Modal */}
      <Modal
        isOpen={editOpen}
        onClose={() => setEditOpen(false)}
        title="Correct Customer Intent Receipt"
        subtitle={`Editing ${receipt.receiptId} for ${request.id}. Enter one item per line.`}
      >
        <form onSubmit={handleSaveCorrection} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-emerald-300 mb-1.5">
              Requested Actions (Allowed)
            </label>
            <textarea
              rows={3}
              value={reqDraft}
              onChange={(e) => setReqDraft(e.target.value)}
              className="glass-input w-full rounded-xl p-3 text-sm"
              placeholder="e.g., Replace damaged item (same SKU)"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-rose-300 mb-1.5">
              Rejected Actions (Strictly Blocked)
            </label>
            <textarea
              rows={3}
              value={rejDraft}
              onChange={(e) => setRejDraft(e.target.value)}
              className="glass-input w-full rounded-xl p-3 text-sm"
              placeholder="e.g., Refund to original payment method"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
              Delivery Destination
            </label>
            <input
              type="text"
              value={destDraft}
              onChange={(e) => setDestDraft(e.target.value)}
              className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
              Additional Note for Agent
            </label>
            <input
              type="text"
              value={notesDraft}
              onChange={(e) => setNotesDraft(e.target.value)}
              className="glass-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              placeholder="Optional clarification note..."
            />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={() => setEditOpen(false)} className="btn-ghost rounded-xl px-4 py-2 text-sm">
              Cancel
            </button>
            <button type="submit" className="btn-primary rounded-xl px-5 py-2 text-sm">
              Save & Lock Correction
            </button>
          </div>
        </form>
      </Modal>
    </>
  );
}

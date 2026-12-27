import React from 'react';
import { CheckCircleIcon, BanIcon } from './Icons.jsx';

const STAGES = [
  { step: 1, title: 'Submitted', sub: 'Customer request' },
  { step: 2, title: 'Receipt', sub: 'Intent generated' },
  { step: 3, title: 'Confirmed', sub: 'Customer sign-off' },
  { step: 4, title: 'Proposed', sub: 'Agent action' },
  { step: 5, title: 'Compared', sub: 'ClariX guard' },
  { step: 6, title: 'Decision', sub: 'Block / Flag' },
  { step: 7, title: 'Review', sub: 'Agent check' },
  { step: 8, title: 'Audit Log', sub: 'Admin recorded' },
  { step: 9, title: 'Verified', sub: 'Final status' },
];

export default function WorkflowTracker({ currentStage = 5, decision = 'BLOCK', compact = false }) {
  const isBlocked = decision === 'BLOCK';
  const progressPct = Math.round(((Math.min(currentStage, 9) - 1) / (STAGES.length - 1)) * 100);

  return (
    <div className="glass-panel rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h4 className="text-sm font-bold text-white tracking-tight">
            ClariX 9-Step Verification Workflow
          </h4>
          <p className="text-xs text-slate-400">
            Stage {Math.min(currentStage, 9)} of 9 —{' '}
            <span className={isBlocked ? 'text-rose-300 font-semibold' : 'text-tealx-300 font-semibold'}>
              {STAGES[Math.min(currentStage, 9) - 1]?.title}: {STAGES[Math.min(currentStage, 9) - 1]?.sub}
            </span>
          </p>
        </div>
        <span className="font-mono text-xs px-2.5 py-1 rounded-full bg-white/5 border border-white/10 text-tealx-300">
          {progressPct}% complete
        </span>
      </div>

      {/* Animated connector track */}
      <div className="relative overflow-x-auto pb-2">
        <div className={`${compact ? 'min-w-[680px]' : 'min-w-[760px]'} relative pt-2`}>
          {/* Base line */}
          <div className="absolute top-[22px] left-5 right-5 h-1 rounded-full bg-white/10" />
          {/* Active progress line */}
          <div
            className={`absolute top-[22px] left-5 h-1 rounded-full transition-all duration-700 ${
              isBlocked && currentStage >= 5 && currentStage < 9
                ? 'bg-gradient-to-r from-tealx-400 via-amber-400 to-rose-500'
                : 'bg-gradient-to-r from-tealx-400 to-emerald-400'
            }`}
            style={{ width: `calc(${progressPct}% - 12px)` }}
          />

          <div className="relative grid grid-cols-9 gap-1">
            {STAGES.map((stage) => {
              const completed = stage.step < currentStage || (stage.step === 9 && currentStage === 9);
              const active = stage.step === currentStage && !(stage.step === 9 && currentStage === 9);
              const blockNode = isBlocked && stage.step === 6 && currentStage >= 6 && currentStage < 9;

              return (
                <div key={stage.step} className="flex flex-col items-center text-center group">
                  <div
                    className={`relative z-10 flex h-8 w-8 items-center justify-center rounded-full border text-xs font-bold transition-all duration-300 ${
                      blockNode
                        ? 'bg-rose-500/25 border-rose-400 text-rose-200 status-pulse-block scale-110'
                        : completed
                          ? 'bg-tealx-500/25 border-tealx-400 text-tealx-200 shadow-glow-teal'
                          : active
                            ? 'bg-cyan-500/25 border-cyan-300 text-white scale-110 ring-4 ring-tealx-400/20'
                            : 'bg-navy-900 border-white/15 text-slate-500'
                    }`}
                  >
                    {blockNode ? (
                      <BanIcon className="w-4 h-4" />
                    ) : completed ? (
                      <CheckCircleIcon className="w-4 h-4" />
                    ) : (
                      stage.step
                    )}
                  </div>
                  <p
                    className={`mt-2 text-[11px] font-semibold leading-tight ${
                      blockNode
                        ? 'text-rose-300'
                        : active || completed
                          ? 'text-white'
                          : 'text-slate-500'
                    }`}
                  >
                    {stage.title}
                  </p>
                  {!compact && (
                    <p className="text-[10px] text-slate-400 leading-tight mt-0.5">{stage.sub}</p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}

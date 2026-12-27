import React from 'react';

export function SkeletonCard({ rows = 3 }) {
  return (
    <div className="glass-panel rounded-2xl p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div className="h-4 w-32 rounded-lg skeleton-shimmer" />
        <div className="h-6 w-20 rounded-full skeleton-shimmer" />
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-3.5 rounded-md skeleton-shimmer"
          style={{ width: `${92 - i * 14}%` }}
        />
      ))}
    </div>
  );
}

export function ProgressBar({ value = 0, color = 'teal', label }) {
  const palette = {
    teal: 'from-tealx-500 to-cyan-400',
    green: 'from-emerald-500 to-tealx-400',
    red: 'from-rose-500 to-orange-400',
    orange: 'from-amber-500 to-yellow-400',
    blue: 'from-blue-500 to-cyan-400',
  };
  return (
    <div className="space-y-1.5">
      {label && (
        <div className="flex items-center justify-between text-xs text-slate-300">
          <span>{label}</span>
          <span className="font-mono font-semibold text-white">{Math.round(value)}%</span>
        </div>
      )}
      <div className="h-2 w-full overflow-hidden rounded-full bg-white/10">
        <div
          className={`h-full rounded-full bg-gradient-to-r ${palette[color] || palette.teal} animate-progress-grow transition-all duration-700`}
          style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
        />
      </div>
    </div>
  );
}

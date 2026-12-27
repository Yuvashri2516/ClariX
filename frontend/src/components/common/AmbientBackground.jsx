import React from 'react';

const PARTICLES = [
  { top: '12%', left: '8%', size: 4, dx: '18px', dur: '13s', delay: '0s', color: 'rgba(45, 212, 191, 0.6)' },
  { top: '24%', left: '22%', size: 3, dx: '-14px', dur: '16s', delay: '1.2s', color: 'rgba(153, 246, 228, 0.5)' },
  { top: '68%', left: '14%', size: 5, dx: '22px', dur: '15s', delay: '2.4s', color: 'rgba(20, 184, 166, 0.45)' },
  { top: '82%', left: '34%', size: 3, dx: '-16px', dur: '12s', delay: '0.8s', color: 'rgba(255, 255, 255, 0.35)' },
  { top: '18%', left: '46%', size: 3, dx: '15px', dur: '17s', delay: '3.1s', color: 'rgba(56, 189, 248, 0.45)' },
  { top: '42%', left: '54%', size: 4, dx: '-20px', dur: '14s', delay: '1.8s', color: 'rgba(45, 212, 191, 0.42)' },
  { top: '76%', left: '62%', size: 4, dx: '16px', dur: '18s', delay: '0.4s', color: 'rgba(94, 234, 212, 0.4)' },
  { top: '14%', left: '78%', size: 5, dx: '-22px', dur: '15s', delay: '2.9s', color: 'rgba(14, 165, 233, 0.45)' },
  { top: '36%', left: '88%', size: 3, dx: '12px', dur: '13s', delay: '1.1s', color: 'rgba(255, 255, 255, 0.38)' },
  { top: '62%', left: '92%', size: 4, dx: '-18px', dur: '16s', delay: '2.2s', color: 'rgba(45, 212, 191, 0.5)' },
  { top: '88%', left: '82%', size: 3, dx: '14px', dur: '14s', delay: '0.6s', color: 'rgba(153, 246, 228, 0.42)' },
  { top: '52%', left: '6%', size: 3, dx: '20px', dur: '19s', delay: '3.5s', color: 'rgba(56, 189, 248, 0.36)' },
];

export default function AmbientBackground({ showParticles = false }) {
  return (
    <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true">
      {/* Subtle animated gradient layer */}
      <div className="bg-animated-gradient absolute inset-0" />
      <div className="grid-overlay absolute inset-0 opacity-70" />

      {/* Soft ambient navy/teal orbs */}
      <div
        className="animate-float-slow absolute -top-28 -left-24 h-96 w-96 rounded-full blur-3xl"
        style={{ background: 'radial-gradient(circle, rgba(20,184,166,0.22) 0%, transparent 68%)' }}
      />
      <div
        className="animate-float-delayed absolute top-1/3 -right-32 h-[28rem] w-[28rem] rounded-full blur-3xl"
        style={{ background: 'radial-gradient(circle, rgba(14,165,233,0.18) 0%, transparent 70%)' }}
      />
      <div
        className="animate-float-slow absolute -bottom-36 left-1/3 h-[26rem] w-[26rem] rounded-full blur-3xl"
        style={{ background: 'radial-gradient(circle, rgba(13,148,136,0.16) 0%, transparent 68%)' }}
      />

      {/* Lightweight GPU-accelerated floating particles */}
      {showParticles &&
        PARTICLES.map((p, idx) => (
          <span
            key={idx}
            className="auth-particle"
            style={{
              top: p.top,
              left: p.left,
              width: `${p.size}px`,
              height: `${p.size}px`,
              backgroundColor: p.color,
              boxShadow: `0 0 ${p.size * 3}px ${p.color}`,
              '--p-dx': p.dx,
              '--p-dur': p.dur,
              '--p-delay': p.delay,
              '--p-opacity-min': '0.16',
              '--p-opacity-max': '0.62',
            }}
          />
        ))}
    </div>
  );
}

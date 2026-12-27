import React from 'react';

/**
 * ClariX Original Brand Mark System
 * ---------------------------------------------------------------------------
 * Concept: Asymmetrical Dual-Path Convergence X
 * - Two independent geometric paths enter from opposite sides:
 *     Left pair  → Client's intended instruction
 *     Right pair → Company's proposed action
 * - They converge around a precise central negative-space diamond aperture,
 *   representing the verified point of alignment before execution.
 * - Constructed with clean vector geometry so the silhouette stays legible
 *   at 16px, 24px, 32px, 48px, and presentation sizes.
 *
 * Wordmark capitalization is strictly: ClariX
 */

const VARIANT_COLORS = {
  color: {
    client: '#14213B',
    company: '#3454D1',
    text: '#14213B',
    textAccent: '#3454D1',
  },
  light: {
    client: '#14213B',
    company: '#3454D1',
    text: '#14213B',
    textAccent: '#3454D1',
  },
  dark: {
    client: '#F1F3F5',
    company: '#91A7FF',
    text: '#F1F3F5',
    textAccent: '#91A7FF',
  },
  mono: {
    client: 'currentColor',
    company: 'currentColor',
    text: 'currentColor',
    textAccent: 'currentColor',
  },
  auto: {
    client: 'var(--brand-mark-client)',
    company: 'var(--brand-mark-company)',
    text: 'var(--text-primary)',
    textAccent: 'var(--accent)',
  },
};

export function ClariXSymbol({ size = 24, variant = 'auto', className = '' }) {
  const palette = VARIANT_COLORS[variant] || VARIANT_COLORS.auto;

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="ClariX symbol"
    >
      {/* Left independent path — Client Intent (slightly firmer upper-left lead) */}
      <path d="M4.5 5.5H10.2L15.1 12.1L12.1 15.2L4.5 5.5Z" fill={palette.client} />
      <path d="M4.5 26.5H10.2L15.1 19.9L12.1 16.8L4.5 26.5Z" fill={palette.client} />
      {/* Right independent path — Company Action (slightly inset for asymmetrical tension) */}
      <path d="M27.5 5.5H21.8L16.9 12.1L19.9 15.2L27.5 5.5Z" fill={palette.company} />
      <path d="M27.5 26.5H21.8L16.9 19.9L19.9 16.8L27.5 26.5Z" fill={palette.company} />
    </svg>
  );
}

export function ClariXWordmark({ variant = 'auto', className = 'text-[17px]' }) {
  const palette = VARIANT_COLORS[variant] || VARIANT_COLORS.auto;

  return (
    <span
      className={`font-semibold tracking-[-0.03em] leading-none select-none ${className}`}
      style={{ color: palette.text }}
    >
      Clari
      <span style={{ color: palette.textAccent }}>X</span>
    </span>
  );
}

export function ClariXLogo({
  size = 24,
  variant = 'auto',
  compact = false,
  className = '',
  wordmarkClassName = 'text-[17px]',
}) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <ClariXSymbol size={size} variant={variant} className="shrink-0" />
      {!compact && <ClariXWordmark variant={variant} className={wordmarkClassName} />}
    </span>
  );
}

/**
 * Minimal geometric loading mark built directly from the two ClariX paths
 * converging toward the verified alignment point.
 */
export function ClariXBrandLoader({ size = 28, label }) {
  return (
    <span className="inline-flex flex-col items-center gap-2" role="status" aria-live="polite">
      <svg
        width={size}
        height={size}
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="clarix-symbol-loader"
      >
        <g className="clarix-path-left">
          <path d="M4.5 5.5H10.2L15.1 12.1L12.1 15.2L4.5 5.5Z" fill="var(--brand-mark-client)" />
          <path d="M4.5 26.5H10.2L15.1 19.9L12.1 16.8L4.5 26.5Z" fill="var(--brand-mark-client)" />
        </g>
        <g className="clarix-path-right">
          <path d="M27.5 5.5H21.8L16.9 12.1L19.9 15.2L27.5 5.5Z" fill="var(--brand-mark-company)" />
          <path d="M27.5 26.5H21.8L16.9 19.9L19.9 16.8L27.5 26.5Z" fill="var(--brand-mark-company)" />
        </g>
      </svg>
      {label && <span className="text-xs text-cx-secondary">{label}</span>}
    </span>
  );
}

export default ClariXLogo;

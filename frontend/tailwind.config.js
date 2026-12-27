/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        cx: {
          bg: 'var(--bg-app)',
          surface: 'var(--bg-surface)',
          subtle: 'var(--bg-subtle)',
          hover: 'var(--bg-hover)',
          border: 'var(--border-default)',
          'border-strong': 'var(--border-strong)',
          primary: 'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          muted: 'var(--text-muted)',
          accent: 'var(--accent)',
          'accent-hover': 'var(--accent-hover)',
          'accent-soft': 'var(--accent-soft)',
          navy: 'var(--brand-navy)',
          approved: 'var(--status-approved)',
          'approved-bg': 'var(--status-approved-bg)',
          'approved-border': 'var(--status-approved-border)',
          blocked: 'var(--status-blocked)',
          'blocked-bg': 'var(--status-blocked-bg)',
          'blocked-border': 'var(--status-blocked-border)',
          review: 'var(--status-review)',
          'review-bg': 'var(--status-review-bg)',
          'review-border': 'var(--status-review-border)',
          clarify: 'var(--status-clarify)',
          'clarify-bg': 'var(--status-clarify-bg)',
          'clarify-border': 'var(--status-clarify-border)',
          pending: 'var(--status-pending)',
          'pending-bg': 'var(--status-pending-bg)',
          'pending-border': 'var(--status-pending-border)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      borderRadius: {
        cx: '8px',
        'cx-sm': '6px',
        'cx-lg': '10px',
      },
      boxShadow: {
        'cx-xs': 'var(--shadow-xs)',
        'cx-sm': 'var(--shadow-sm)',
        'cx-md': 'var(--shadow-md)',
      },
      animation: {
        'fade-in': 'cxFadeIn 0.2s cubic-bezier(0.16, 1, 0.3, 1) both',
        'slide-in': 'cxSlideIn 0.22s cubic-bezier(0.16, 1, 0.3, 1) both',
      },
      keyframes: {
        cxFadeIn: {
          from: { opacity: '0', transform: 'translateY(4px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        cxSlideIn: {
          from: { opacity: '0', transform: 'translateX(-8px)' },
          to: { opacity: '1', transform: 'translateX(0)' },
        },
      },
    },
  },
  plugins: [],
};

import React, { useEffect, useId, useRef, useState } from 'react';
import { useAuth } from '../context/AuthContext.jsx';
import { useTheme } from '../context/ThemeContext.jsx';
import { ClariXSymbol } from '../components/brand/ClariXLogo.jsx';
import {
  MailIcon,
  LockIcon,
  SunIcon,
  MoonIcon,
  ChevronDownIcon,
  EyeIcon,
  EyeOffIcon,
  ArrowRightIcon,
  UsersIcon,
  InboxIcon,
  ClipboardCheckIcon,
  ShieldIcon,
} from '../components/common/Icons.jsx';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const DEMO_ROLES = [
  { role: 'client', label: 'Client', Icon: UsersIcon },
  { role: 'support_agent', label: 'Support Agent', Icon: InboxIcon },
  { role: 'reviewer', label: 'Reviewer', Icon: ClipboardCheckIcon },
  { role: 'company_admin', label: 'Company Admin', Icon: ShieldIcon },
];

export default function AuthPage() {
  const { signIn, enterDemoWorkspace } = useAuth();
  const { isDark, setTheme } = useTheme();

  const isDemoEnabled = import.meta.env.VITE_ENABLE_DEMO !== 'false';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [capsLockOn, setCapsLockOn] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({ email: '', password: '' });
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const [demoLoadingRole, setDemoLoadingRole] = useState(null);
  const [themeMenuOpen, setThemeMenuOpen] = useState(false);

  const emailId = useId();
  const passwordId = useId();
  const emailErrId = useId();
  const passwordErrId = useId();
  const formErrId = useId();
  const capsLockId = useId();
  const demoMenuId = useId();

  const isSubmittingRef = useRef(false);
  const themeWrapperRef = useRef(null);
  const demoWrapperRef = useRef(null);
  const demoTriggerRef = useRef(null);
  const demoItemRefs = useRef([]);

  // Combined palette: first reference enterprise blues/navy + second reference geometric background
  const colors = isDark
    ? {
        bg: '#0D111B',
        surface: '#171A20',
        surfaceHover: '#1F2530',
        pillBg: '#171A20',
        pillBorder: '#2B3445',
        pillShadow: '0 6px 20px rgba(0, 0, 0, 0.35)',
        cardBorder: '#2B3445',
        cardShadow: '0 24px 60px rgba(0, 0, 0, 0.50), 0 4px 16px rgba(0, 0, 0, 0.30)',
        textPrimary: '#F3F4F6',
        textSecondary: '#A3AAB8',
        brandBlue: '#91A7FF',
        buttonBg: '#1765F5',
        buttonHover: '#1255D1',
        buttonText: '#FFFFFF',
        inputBg: '#101216',
        inputBorder: '#303640',
        iconColor: '#848FA1',
        focusBorder: '#91A7FF',
        focusRing: 'rgba(145, 167, 255, 0.22)',
        error: '#F87171',
        errorBg: 'rgba(248, 113, 113, 0.10)',
        errorBorder: 'rgba(248, 113, 113, 0.30)',
        divider: '#272D38',
        // Background geometry (Dark)
        geoSurfaceA: '#17223A',
        geoSurfaceB: '#1E2C4A',
        geoStrokeBrand: '#91A7FF',
        geoStrokeAccent: '#405EB0',
        geoStrokeNeutral: '#64748B',
        geoPlaneOpacityA: 0.46,
        geoPlaneOpacityB: 0.26,
        geoStrokeOpacityStrong: 0.16,
        geoStrokeOpacitySoft: 0.09,
        edgeWashLeft: 'rgba(23, 34, 58, 0.72)',
        edgeWashRight: 'rgba(30, 44, 74, 0.56)',
      }
    : {
        bg: '#F5F7FC',
        surface: '#FFFFFF',
        surfaceHover: '#F2F5FA',
        pillBg: '#FFFFFF',
        pillBorder: '#E7EDF6',
        pillShadow: '0 6px 20px rgba(23, 52, 128, 0.06), 0 1px 4px rgba(16, 26, 58, 0.03)',
        cardBorder: '#E6ECF5',
        cardShadow: '0 22px 60px rgba(23, 52, 128, 0.09), 0 4px 16px rgba(16, 26, 58, 0.03)',
        textPrimary: '#101A3A',
        textSecondary: '#64708A',
        brandBlue: '#1765F5',
        buttonBg: '#1765F5',
        buttonHover: '#1255D1',
        buttonText: '#FFFFFF',
        inputBg: '#FFFFFF',
        inputBorder: '#D3DBE6',
        iconColor: '#64708A',
        focusBorder: '#1765F5',
        focusRing: 'rgba(23, 101, 245, 0.14)',
        error: '#B42318',
        errorBg: '#FEF3F2',
        errorBorder: '#FECDCA',
        divider: '#E8EDF5',
        // Background geometry (Light — pale lavender / ice-blue)
        geoSurfaceA: '#E1E9FC',
        geoSurfaceB: '#D8E1FB',
        geoStrokeBrand: '#3454D1',
        geoStrokeAccent: '#6483DF',
        geoStrokeNeutral: '#94A3B8',
        geoPlaneOpacityA: 0.56,
        geoPlaneOpacityB: 0.34,
        geoStrokeOpacityStrong: 0.14,
        geoStrokeOpacitySoft: 0.08,
        edgeWashLeft: 'rgba(225, 233, 252, 0.72)',
        edgeWashRight: 'rgba(232, 238, 253, 0.64)',
      };

  // Close theme dropdown on outside click or Escape
  useEffect(() => {
    if (!themeMenuOpen) return undefined;
    const onPointerDown = (e) => {
      if (themeWrapperRef.current && !themeWrapperRef.current.contains(e.target)) {
        setThemeMenuOpen(false);
      }
    };
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setThemeMenuOpen(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [themeMenuOpen]);

  // Close demo menu on outside click or Escape
  useEffect(() => {
    if (!demoOpen) return undefined;
    const onPointerDown = (e) => {
      if (demoWrapperRef.current && !demoWrapperRef.current.contains(e.target)) {
        setDemoOpen(false);
      }
    };
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        setDemoOpen(false);
        demoTriggerRef.current?.focus();
      }
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [demoOpen]);

  const checkCapsLock = (e) => {
    if (typeof e.getModifierState === 'function') {
      setCapsLockOn(e.getModifierState('CapsLock'));
    }
  };

  const validateFields = () => {
    const trimmedEmail = email.trim();
    const next = { email: '', password: '' };

    if (!trimmedEmail || !EMAIL_PATTERN.test(trimmedEmail)) {
      next.email = 'Enter a valid email address.';
    }
    if (!password) {
      next.password = 'Enter your password.';
    }

    setFieldErrors(next);
    return !next.email && !next.password;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (isSubmittingRef.current) return;

    setFormError('');
    if (!validateFields()) return;

    isSubmittingRef.current = true;
    setSubmitting(true);

    window.setTimeout(() => {
      try {
        const res = signIn({ email: email.trim(), password });
        if (!res?.ok) {
          setFormError('Unable to sign in. Check your email and password.');
        }
      } catch {
        setFormError('Unable to connect. Please try again.');
      } finally {
        isSubmittingRef.current = false;
        setSubmitting(false);
      }
    }, 280);
  };

  const handleDemoEnter = (role) => {
    if (isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setDemoLoadingRole(role);
    setSubmitting(true);
    setFormError('');

    window.setTimeout(() => {
      try {
        enterDemoWorkspace(role);
      } catch {
        setFormError('Unable to connect. Please try again.');
      } finally {
        isSubmittingRef.current = false;
        setDemoLoadingRole(null);
        setSubmitting(false);
        setDemoOpen(false);
      }
    }, 220);
  };

  const handleDemoMenuKeyDown = (e, idx) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      demoItemRefs.current[(idx + 1) % DEMO_ROLES.length]?.focus();
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      demoItemRefs.current[(idx - 1 + DEMO_ROLES.length) % DEMO_ROLES.length]?.focus();
    } else if (e.key === 'Home') {
      e.preventDefault();
      demoItemRefs.current[0]?.focus();
    } else if (e.key === 'End') {
      e.preventDefault();
      demoItemRefs.current[DEMO_ROLES.length - 1]?.focus();
    }
  };

  const toggleDemoMenu = () => {
    setDemoOpen((prev) => {
      const next = !prev;
      if (next) {
        window.requestAnimationFrame(() => {
          demoItemRefs.current[0]?.focus();
        });
      }
      return next;
    });
  };

  const inputBaseStyle = (hasError) => ({
    backgroundColor: colors.inputBg,
    color: colors.textPrimary,
    border: `1px solid ${hasError ? colors.error : colors.inputBorder}`,
    '--auth-focus-border': hasError ? colors.error : colors.focusBorder,
    '--auth-focus-ring': hasError ? colors.errorBg : colors.focusRing,
  });

  const passwordDescribedBy = [
    fieldErrors.password ? passwordErrId : null,
    capsLockOn ? capsLockId : null,
  ]
    .filter(Boolean)
    .join(' ') || undefined;

  return (
    <div
      className="relative min-h-screen w-full flex flex-col justify-between font-sans overflow-x-clip transition-colors duration-150 motion-reduce:transition-none"
      style={{
        backgroundColor: colors.bg,
        backgroundImage: `linear-gradient(108deg, ${colors.edgeWashLeft} 0%, ${colors.bg} 34%, ${colors.bg} 66%, ${colors.edgeWashRight} 100%)`,
        color: colors.textPrimary,
      }}
    >
      {/* Scoped input focus, button & gentle background drift styles */}
      <style>{`
        .clarix-auth-input:focus {
          outline: none;
          border-color: var(--auth-focus-border);
          box-shadow: 0 0 0 3px var(--auth-focus-ring);
        }
        .clarix-auth-btn {
          background-color: var(--auth-btn-bg);
          color: var(--auth-btn-fg);
        }
        .clarix-auth-btn:hover:not(:disabled) {
          background-color: var(--auth-btn-hover);
        }
        .clarix-auth-btn:active:not(:disabled) {
          transform: translateY(0.5px);
        }
        .clarix-auth-menu-enter {
          animation: clarixAuthMenuIn 160ms cubic-bezier(0.16, 1, 0.3, 1) both;
        }
        @keyframes clarixAuthMenuIn {
          from { opacity: 0; transform: translateY(-4px); }
          to { opacity: 1; transform: translateY(0); }
        }
        @keyframes clarixGeoDriftLeft {
          0%, 100% { transform: translate3d(0, 0, 0); }
          50% { transform: translate3d(8px, -6px, 0); }
        }
        @keyframes clarixGeoDriftRight {
          0%, 100% { transform: translate3d(0, 0, 0); }
          50% { transform: translate3d(-9px, 7px, 0); }
        }
        @media (min-width: 768px) {
          .clarix-geo-left {
            animation: clarixGeoDriftLeft 32s ease-in-out infinite;
            will-change: transform;
          }
          .clarix-geo-right {
            animation: clarixGeoDriftRight 38s ease-in-out infinite;
            will-change: transform;
          }
        }
        @media (prefers-reduced-motion: reduce) {
          .clarix-auth-menu-enter,
          .clarix-geo-left,
          .clarix-geo-right {
            animation: none !important;
          }
        }
      `}</style>

      {/* BACKGROUND ONLY from second reference: soft ice-blue/lavender geometric SVG */}
      <div
        className="pointer-events-none fixed inset-0 overflow-hidden select-none z-0"
        aria-hidden="true"
      >
        <svg
          viewBox="0 0 1440 900"
          preserveAspectRatio="xMidYMid slice"
          className="hidden sm:block h-full w-full"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <defs>
            <linearGradient id="clxLeftPlane" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor={colors.geoSurfaceA} stopOpacity="1" />
              <stop offset="100%" stopColor={colors.geoSurfaceA} stopOpacity="0" />
            </linearGradient>
            <linearGradient id="clxLeftPlaneLower" x1="0" y1="1" x2="1" y2="0">
              <stop offset="0%" stopColor={colors.geoSurfaceB} stopOpacity="1" />
              <stop offset="100%" stopColor={colors.geoSurfaceB} stopOpacity="0" />
            </linearGradient>
            <linearGradient id="clxRightPlane" x1="1" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colors.geoSurfaceA} stopOpacity="1" />
              <stop offset="100%" stopColor={colors.geoSurfaceA} stopOpacity="0" />
            </linearGradient>
            <linearGradient id="clxRightPlaneLower" x1="1" y1="1" x2="0" y2="0">
              <stop offset="0%" stopColor={colors.geoSurfaceB} stopOpacity="1" />
              <stop offset="100%" stopColor={colors.geoSurfaceB} stopOpacity="0" />
            </linearGradient>
            <linearGradient id="clxFadeLeft" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor={colors.geoStrokeBrand} stopOpacity="1" />
              <stop offset="72%" stopColor={colors.geoStrokeAccent} stopOpacity="0.45" />
              <stop offset="100%" stopColor={colors.geoStrokeAccent} stopOpacity="0" />
            </linearGradient>
            <linearGradient id="clxFadeRight" x1="1" y1="0" x2="0" y2="0">
              <stop offset="0%" stopColor={colors.geoStrokeBrand} stopOpacity="1" />
              <stop offset="72%" stopColor={colors.geoStrokeAccent} stopOpacity="0.45" />
              <stop offset="100%" stopColor={colors.geoStrokeAccent} stopOpacity="0" />
            </linearGradient>
            <radialGradient id="clxCenterCalm" cx="50%" cy="50%" r="36%">
              <stop offset="0%" stopColor={colors.bg} stopOpacity="0.90" />
              <stop offset="68%" stopColor={colors.bg} stopOpacity="0.38" />
              <stop offset="100%" stopColor={colors.bg} stopOpacity="0" />
            </radialGradient>
          </defs>

          <g className="clarix-geo-left">
            <polygon
              points="-80,-40 160,-40 495,380 345,455 -80,95"
              fill="url(#clxLeftPlane)"
              opacity={colors.geoPlaneOpacityA}
            />
            <polygon
              points="-80,740 190,940 505,530 370,470 -80,820"
              fill="url(#clxLeftPlaneLower)"
              opacity={colors.geoPlaneOpacityB}
            />
            <polygon
              points="160,-40 218,-40 520,335 495,380"
              fill={colors.geoStrokeBrand}
              opacity={isDark ? 0.055 : 0.045}
            />
            <polygon
              points="-40,565 110,492 250,625 90,710"
              fill={colors.geoSurfaceB}
              opacity={isDark ? 0.28 : 0.42}
            />
            <g stroke="url(#clxFadeLeft)" strokeLinecap="round">
              <line x1="-60" y1="60" x2="540" y2="470" strokeWidth="1.25" opacity={colors.geoStrokeOpacityStrong} />
              <line x1="-60" y1="108" x2="505" y2="495" strokeWidth="1" opacity={colors.geoStrokeOpacitySoft} />
              <line x1="-60" y1="156" x2="450" y2="506" strokeWidth="0.9" opacity={colors.geoStrokeOpacitySoft} />
              <line x1="-40" y1="860" x2="520" y2="480" strokeWidth="1.15" opacity={colors.geoStrokeOpacityStrong} />
              <line x1="-40" y1="812" x2="470" y2="464" strokeWidth="0.95" opacity={colors.geoStrokeOpacitySoft} />
            </g>
            <line
              x1="44"
              y1="452"
              x2="260"
              y2="452"
              stroke={colors.geoStrokeNeutral}
              strokeWidth="0.9"
              opacity={isDark ? 0.14 : 0.24}
            />
            <path
              d="M110 210 L215 282 L180 318"
              stroke={colors.geoStrokeAccent}
              strokeWidth="1"
              opacity={isDark ? 0.16 : 0.14}
            />
          </g>

          <g className="clarix-geo-right">
            <polygon
              points="1520,40 1240,-40 935,345 1075,420 1520,165"
              fill="url(#clxRightPlane)"
              opacity={colors.geoPlaneOpacityA}
            />
            <polygon
              points="1520,860 1265,940 960,515 1090,445 1520,735"
              fill="url(#clxRightPlaneLower)"
              opacity={colors.geoPlaneOpacityB}
            />
            <polygon
              points="1265,940 1202,940 925,555 960,515"
              fill={colors.geoStrokeBrand}
              opacity={isDark ? 0.055 : 0.045}
            />
            <polygon
              points="1320,255 1480,340 1480,475 1275,380"
              fill={colors.geoSurfaceB}
              opacity={isDark ? 0.26 : 0.42}
            />
            <g stroke="url(#clxFadeRight)" strokeLinecap="round">
              <line x1="1500" y1="88" x2="915" y2="438" strokeWidth="1.2" opacity={colors.geoStrokeOpacityStrong} />
              <line x1="1500" y1="140" x2="958" y2="466" strokeWidth="0.95" opacity={colors.geoStrokeOpacitySoft} />
              <line x1="1500" y1="818" x2="930" y2="452" strokeWidth="1.2" opacity={colors.geoStrokeOpacityStrong} />
              <line x1="1500" y1="766" x2="972" y2="436" strokeWidth="0.95" opacity={colors.geoStrokeOpacitySoft} />
              <line x1="1500" y1="716" x2="1028" y2="425" strokeWidth="0.85" opacity={colors.geoStrokeOpacitySoft} />
            </g>
            <line
              x1="1185"
              y1="444"
              x2="1396"
              y2="444"
              stroke={colors.geoStrokeNeutral}
              strokeWidth="0.9"
              opacity={isDark ? 0.14 : 0.24}
            />
            <path
              d="M1318 655 L1212 586 L1246 550"
              stroke={colors.geoStrokeAccent}
              strokeWidth="1"
              opacity={isDark ? 0.16 : 0.14}
            />
          </g>

          <ellipse cx="720" cy="450" rx="460" ry="340" fill="url(#clxCenterCalm)" />
        </svg>

        {/* Simplified corner geometry for mobile (< 640px) */}
        <svg
          viewBox="0 0 390 844"
          preserveAspectRatio="xMidYMid slice"
          className="block sm:hidden h-full w-full"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <polygon
            points="-30,-20 155,-20 82,120 -30,190"
            fill={colors.geoSurfaceA}
            opacity={isDark ? 0.42 : 0.65}
          />
          <line
            x1="-20"
            y1="145"
            x2="145"
            y2="32"
            stroke={colors.geoStrokeBrand}
            strokeWidth="1"
            opacity={isDark ? 0.16 : 0.12}
          />
          <polygon
            points="420,864 235,864 315,720 420,655"
            fill={colors.geoSurfaceB}
            opacity={isDark ? 0.42 : 0.6}
          />
          <line
            x1="410"
            y1="695"
            x2="250"
            y2="812"
            stroke={colors.geoStrokeBrand}
            strokeWidth="1"
            opacity={isDark ? 0.16 : 0.12}
          />
        </svg>
      </div>

      {/* LAYOUT FROM FIRST REFERENCE: ClariX pill (top-left) + Light/Dark pill (top-right) */}
      <header className="relative z-30 w-full px-5 pt-5 sm:px-8 sm:pt-7 flex items-center justify-between gap-4 shrink-0">
        <div
          className="inline-flex items-center gap-2.5 rounded-full px-4 py-2 sm:px-5 sm:py-2.5 transition-colors duration-150"
          style={{
            backgroundColor: colors.pillBg,
            border: `1px solid ${colors.pillBorder}`,
            boxShadow: colors.pillShadow,
          }}
        >
          <ClariXSymbol size={24} variant={isDark ? 'dark' : 'light'} />
          <span
            className="text-[17px] font-bold tracking-[-0.025em] leading-none select-none"
            style={{ color: colors.textPrimary }}
          >
            Clari<span style={{ color: colors.brandBlue }}>X</span>
          </span>
        </div>

        <div className="relative" ref={themeWrapperRef}>
          <button
            type="button"
            onClick={() => setThemeMenuOpen((o) => !o)}
            aria-haspopup="menu"
            aria-expanded={themeMenuOpen}
            aria-label={`Theme: ${isDark ? 'Dark' : 'Light'}. Change theme`}
            className="inline-flex items-center gap-2 rounded-full px-4 py-2 sm:px-4.5 sm:py-2.5 text-[13.5px] font-medium transition-colors duration-150 cursor-pointer"
            style={{
              backgroundColor: colors.pillBg,
              color: colors.textPrimary,
              border: `1px solid ${colors.pillBorder}`,
              boxShadow: colors.pillShadow,
            }}
          >
            {isDark ? <MoonIcon className="w-4 h-4" /> : <SunIcon className="w-4 h-4" />}
            <span>{isDark ? 'Dark' : 'Light'}</span>
            <ChevronDownIcon className="w-3.5 h-3.5 opacity-60" />
          </button>

          {themeMenuOpen && (
            <div
              role="menu"
              className="clarix-auth-menu-enter absolute right-0 mt-2 w-36 rounded-[14px] p-1.5 z-40"
              style={{
                backgroundColor: colors.surface,
                border: `1px solid ${colors.cardBorder}`,
                boxShadow: isDark
                  ? '0 12px 28px rgba(0, 0, 0, 0.48)'
                  : '0 14px 32px rgba(23, 52, 128, 0.12)',
              }}
            >
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setTheme('light');
                  setThemeMenuOpen(false);
                }}
                className="w-full flex items-center gap-2 rounded-[10px] px-3 py-2 text-[13px] font-medium transition-colors cursor-pointer"
                style={{
                  color: !isDark ? '#1765F5' : '#A3AAB8',
                  backgroundColor: !isDark ? 'rgba(23, 101, 245, 0.08)' : 'transparent',
                }}
              >
                <SunIcon className="w-4 h-4" />
                Light
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setTheme('dark');
                  setThemeMenuOpen(false);
                }}
                className="w-full flex items-center gap-2 rounded-[10px] px-3 py-2 text-[13px] font-medium transition-colors cursor-pointer"
                style={{
                  color: isDark ? '#91A7FF' : '#64708A',
                  backgroundColor: isDark ? 'rgba(145, 167, 255, 0.14)' : 'transparent',
                }}
              >
                <MoonIcon className="w-4 h-4" />
                Dark
              </button>
            </div>
          )}
        </div>
      </header>

      {/* LAYOUT FROM FIRST REFERENCE: Compact centered card with left-aligned content */}
      <main className="relative z-20 flex-1 flex items-center justify-center px-5 py-6 sm:py-8">
        <div
          className="w-full max-w-[470px] rounded-[20px] px-6 py-7 sm:px-9 sm:py-9 transition-colors duration-150 motion-reduce:transition-none"
          style={{
            backgroundColor: colors.surface,
            border: `1px solid ${colors.cardBorder}`,
            boxShadow: colors.cardShadow,
          }}
        >
          <div className="mb-6 text-left">
            <h1
              className="text-[28px] sm:text-[32px] font-bold tracking-[-0.03em] leading-[1.18]"
              style={{ color: colors.textPrimary }}
            >
              Access your workspace
            </h1>
            <p
              className="mt-2 text-[14px] sm:text-[14.5px] leading-[1.5] max-w-[460px]"
              style={{ color: colors.textSecondary }}
            >
              Use your organization work account. Access permissions are assigned by your workspace identity.
            </p>
          </div>

          <form onSubmit={handleSubmit} noValidate className="space-y-4 text-left">
            {/* Work email with envelope icon */}
            <div>
              <label
                htmlFor={emailId}
                className="block text-[13.5px] font-semibold mb-1.5"
                style={{ color: colors.textPrimary }}
              >
                Work email
              </label>
              <div className="relative">
                <span
                  aria-hidden="true"
                  className="absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none flex"
                  style={{ color: colors.iconColor }}
                >
                  <MailIcon className="w-[17px] h-[17px]" />
                </span>
                <input
                  id={emailId}
                  name="email"
                  type="email"
                  autoComplete="email"
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck="false"
                  required
                  aria-invalid={Boolean(fieldErrors.email)}
                  aria-describedby={fieldErrors.email ? emailErrId : undefined}
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value);
                    if (fieldErrors.email) setFieldErrors((prev) => ({ ...prev, email: '' }));
                    if (formError) setFormError('');
                  }}
                  placeholder="name@company.com"
                  disabled={submitting}
                  className="clarix-auth-input w-full h-[46px] rounded-[12px] pl-10 pr-4 text-[14.5px] transition-[border-color,box-shadow] duration-150 motion-reduce:transition-none disabled:opacity-60"
                  style={inputBaseStyle(Boolean(fieldErrors.email))}
                />
              </div>
              {fieldErrors.email && (
                <p
                  id={emailErrId}
                  role="alert"
                  className="mt-1 text-[12px] leading-snug"
                  style={{ color: colors.error }}
                >
                  {fieldErrors.email}
                </p>
              )}
            </div>

            {/* Password with lock icon + visibility eye icon */}
            <div>
              <label
                htmlFor={passwordId}
                className="block text-[13.5px] font-semibold mb-1.5"
                style={{ color: colors.textPrimary }}
              >
                Password
              </label>
              <div className="relative">
                <span
                  aria-hidden="true"
                  className="absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none flex"
                  style={{ color: colors.iconColor }}
                >
                  <LockIcon className="w-[17px] h-[17px]" />
                </span>
                <input
                  id={passwordId}
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  aria-invalid={Boolean(fieldErrors.password)}
                  aria-describedby={passwordDescribedBy}
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (fieldErrors.password) setFieldErrors((prev) => ({ ...prev, password: '' }));
                    if (formError) setFormError('');
                  }}
                  onKeyDown={checkCapsLock}
                  onKeyUp={checkCapsLock}
                  onBlur={() => setCapsLockOn(false)}
                  placeholder="Enter your password"
                  disabled={submitting}
                  className="clarix-auth-input w-full h-[46px] rounded-[12px] pl-10 pr-11 text-[14.5px] transition-[border-color,box-shadow] duration-150 motion-reduce:transition-none disabled:opacity-60"
                  style={inputBaseStyle(Boolean(fieldErrors.password))}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                  disabled={submitting}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 inline-flex h-8 w-8 items-center justify-center rounded-[8px] transition-opacity duration-150 hover:opacity-80 cursor-pointer disabled:opacity-50"
                  style={{ color: colors.iconColor }}
                >
                  {showPassword ? (
                    <EyeOffIcon className="w-[18px] h-[18px]" />
                  ) : (
                    <EyeIcon className="w-[18px] h-[18px]" />
                  )}
                </button>
              </div>
              {capsLockOn && !fieldErrors.password && (
                <p
                  id={capsLockId}
                  className="mt-1 text-[12px] leading-snug"
                  style={{ color: colors.textSecondary }}
                >
                  Caps Lock is on.
                </p>
              )}
              {fieldErrors.password && (
                <p
                  id={passwordErrId}
                  role="alert"
                  className="mt-1 text-[12px] leading-snug"
                  style={{ color: colors.error }}
                >
                  {fieldErrors.password}
                </p>
              )}
            </div>

            {formError && (
              <div
                id={formErrId}
                role="alert"
                className="rounded-[12px] border px-3.5 py-2.5 text-[12.5px] leading-relaxed"
                style={{
                  color: colors.error,
                  backgroundColor: colors.errorBg,
                  borderColor: colors.errorBorder,
                }}
              >
                {formError}
              </div>
            )}

            {/* Full-width blue Sign in button */}
            <button
              type="submit"
              disabled={submitting}
              className="clarix-auth-btn w-full h-[46px] rounded-[12px] text-[15px] font-semibold inline-flex items-center justify-center gap-2 transition-[background-color,transform,opacity] duration-150 motion-reduce:transition-none cursor-pointer disabled:opacity-70 disabled:cursor-not-allowed mt-1"
              style={{
                '--auth-btn-bg': colors.buttonBg,
                '--auth-btn-hover': colors.buttonHover,
                '--auth-btn-fg': colors.buttonText,
                boxShadow: isDark
                  ? '0 6px 18px rgba(23, 101, 245, 0.28)'
                  : '0 6px 18px rgba(23, 101, 245, 0.20)',
              }}
            >
              {submitting && !demoLoadingRole ? (
                <>
                  <span
                    aria-hidden="true"
                    className="h-4 w-4 rounded-full border-2 border-white/40 border-t-white animate-spin"
                  />
                  <span>Signing in...</span>
                </>
              ) : (
                'Sign in'
              )}
            </button>
          </form>

          {/* Horizontal divider + Bottom row */}
          <div
            ref={demoWrapperRef}
            className="mt-6 pt-5"
            style={{ borderTop: `1px solid ${colors.divider}` }}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span
                className="text-[13.5px]"
                style={{ color: colors.textSecondary }}
              >
                Evaluating the workspace?
              </span>
              {isDemoEnabled && (
                <button
                  ref={demoTriggerRef}
                  type="button"
                  onClick={toggleDemoMenu}
                  aria-expanded={demoOpen}
                  aria-haspopup="menu"
                  aria-controls={demoMenuId}
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 text-[13.5px] font-semibold transition-opacity duration-150 hover:opacity-80 cursor-pointer disabled:opacity-50"
                  style={{ color: colors.brandBlue }}
                >
                  <span>Explore demo</span>
                  <ArrowRightIcon className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {isDemoEnabled && demoOpen && (
              <div
                id={demoMenuId}
                role="menu"
                aria-label="Select a demo workspace"
                className="clarix-auth-menu-enter mt-3 w-full rounded-[12px] p-1.5"
                style={{
                  backgroundColor: isDark ? '#10141E' : '#F6F8FD',
                  border: `1px solid ${colors.cardBorder}`,
                }}
              >
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1">
                  {DEMO_ROLES.map(({ role, label, Icon }, idx) => {
                    const isLoading = demoLoadingRole === role;
                    return (
                      <button
                        key={role}
                        ref={(el) => {
                          demoItemRefs.current[idx] = el;
                        }}
                        type="button"
                        role="menuitem"
                        disabled={submitting}
                        onClick={() => handleDemoEnter(role)}
                        onKeyDown={(e) => handleDemoMenuKeyDown(e, idx)}
                        className="w-full flex items-center justify-between gap-2.5 rounded-[9px] px-3 py-2 text-[13px] font-medium transition-colors duration-150 cursor-pointer disabled:opacity-60"
                        style={{ color: colors.textPrimary }}
                        onMouseEnter={(e) => {
                          e.currentTarget.style.backgroundColor = colors.surface;
                        }}
                        onMouseLeave={(e) => {
                          e.currentTarget.style.backgroundColor = 'transparent';
                        }}
                        onFocus={(e) => {
                          e.currentTarget.style.backgroundColor = colors.surface;
                        }}
                        onBlur={(e) => {
                          e.currentTarget.style.backgroundColor = 'transparent';
                        }}
                      >
                        <span className="inline-flex items-center gap-2">
                          <span style={{ color: colors.textSecondary }} className="flex">
                            <Icon className="w-4 h-4" />
                          </span>
                          <span>{label}</span>
                        </span>
                        {isLoading && (
                          <span
                            aria-hidden="true"
                            className="h-3.5 w-3.5 rounded-full border-2 border-current border-t-transparent animate-spin"
                            style={{ color: colors.brandBlue }}
                          />
                        )}
                      </button>
                    );
                  })}
                </div>
                <p
                  className="mt-1.5 pt-1.5 px-2 text-[11px]"
                  style={{
                    color: colors.textSecondary,
                    borderTop: `1px solid ${colors.divider}`,
                  }}
                >
                  Demo workspaces use isolated sample data.
                </p>
              </div>
            )}
          </div>
        </div>
      </main>

      {/* Bottom spacer for vertical centering matching first reference */}
      <div className="h-6 sm:h-10 shrink-0" aria-hidden="true" />
    </div>
  );
}

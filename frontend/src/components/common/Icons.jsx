import React from 'react';

const p = (className = 'w-4 h-4') => ({
  className,
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.65,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  viewBox: '0 0 24 24',
  'aria-hidden': 'true',
});

export const HomeIcon = ({ className }) => (
  <svg {...p(className)}><path d="m3 9.5 9-7 9 7V20a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9.5Z" /><path d="M9 21V12h6v9" /></svg>
);
export const InboxIcon = ({ className }) => (
  <svg {...p(className)}><path d="M22 12h-6l-2 3h-4l-2-3H2" /><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11Z" /></svg>
);
export const FileTextIcon = ({ className }) => (
  <svg {...p(className)}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" /><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8" /></svg>
);
export const GitCompareIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="18" cy="18" r="3" /><circle cx="6" cy="6" r="3" /><path d="M13 6h3a2 2 0 0 1 2 2v7M11 18H8a2 2 0 0 1-2-2V9" /></svg>
);
export const PlusIcon = ({ className }) => (
  <svg {...p(className)}><path d="M12 5v14M5 12h14" /></svg>
);
export const CheckCircleIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="12" cy="12" r="9" /><path d="m8.5 12.2 2.3 2.3 4.7-4.8" /></svg>
);
export const XCircleIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="12" cy="12" r="9" /><path d="m15 9-6 6M9 9l6 6" /></svg>
);
export const AlertTriangleIcon = ({ className }) => (
  <svg {...p(className)}><path d="m10.29 3.86-8.4 14.5A1.5 1.5 0 0 0 3.18 20.6h17.64a1.5 1.5 0 0 0 1.29-2.24l-8.4-14.5a1.5 1.5 0 0 0-2.58 0Z" /><path d="M12 9v4M12 16.5h.01" /></svg>
);
export const HelpCircleIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="12" cy="12" r="9" /><path d="M9.4 9.2a2.7 2.7 0 0 1 5.2 1c0 1.7-2.6 2.3-2.6 3.5M12 17h.01" /></svg>
);
export const ClockIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
);
export const SearchIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
);
export const BellIcon = ({ className }) => (
  <svg {...p(className)}><path d="M18 8a6 6 0 0 0-12 0c0 7-3 8.5-3 8.5h18S18 15 18 8Z" /><path d="M13.73 20a2 2 0 0 1-3.46 0" /></svg>
);
export const SunIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" /></svg>
);
export const MoonIcon = ({ className }) => (
  <svg {...p(className)}><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79Z" /></svg>
);
export const EyeIcon = ({ className }) => (
  <svg {...p(className)}><path d="M2 12s3.5-6.5 10-6.5S22 12 22 12s-3.5 6.5-10 6.5S2 12 2 12Z" /><circle cx="12" cy="12" r="2.8" /></svg>
);
export const EyeOffIcon = ({ className }) => (
  <svg {...p(className)}><path d="M9.9 4.2A10.7 10.7 0 0 1 12 4c6.5 0 10 8 10 8a17.6 17.6 0 0 1-2.16 3.19M6.61 6.61A16.5 16.5 0 0 0 2 12s3.5 8 10 8a9.8 9.8 0 0 0 5.39-1.61M14.12 14.12a3 3 0 1 1-4.24-4.24M3 3l18 18" /></svg>
);
export const MenuIcon = ({ className }) => (
  <svg {...p(className)}><path d="M4 6h16M4 12h16M4 18h16" /></svg>
);
export const XIcon = ({ className }) => (
  <svg {...p(className)}><path d="M18 6 6 18M6 6l12 12" /></svg>
);
export const ChevronLeftIcon = ({ className }) => (
  <svg {...p(className)}><path d="m15 18-6-6 6-6" /></svg>
);
export const ChevronRightIcon = ({ className }) => (
  <svg {...p(className)}><path d="m9 18 6-6-6-6" /></svg>
);
export const LogOutIcon = ({ className }) => (
  <svg {...p(className)}><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" /></svg>
);
export const BarChartIcon = ({ className }) => (
  <svg {...p(className)}><path d="M3 3v18h18M7 16v-5M12 16V8M17 16v-3" /></svg>
);
export const ShieldIcon = ({ className }) => (
  <svg {...p(className)}><path d="M12 22s8-3.8 8-9.5V5.5L12 2.5 4 5.5v7C4 18.2 12 22 12 22Z" /></svg>
);
export const HistoryIcon = ({ className }) => (
  <svg {...p(className)}><path d="M3 12a9 9 0 1 0 3-6.7L3 8" /><path d="M3 3v5h5M12 7v5l3 2" /></svg>
);
export const SlidersIcon = ({ className }) => (
  <svg {...p(className)}><path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6" /></svg>
);
export const SettingsIcon = ({ className }) => (
  <svg {...p(className)}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" /></svg>
);
export const MessageSquareIcon = ({ className }) => (
  <svg {...p(className)}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z" /></svg>
);
export const ArrowRightIcon = ({ className }) => (
  <svg {...p(className)}><path d="M5 12h14M13 6l6 6-6 6" /></svg>
);
export const SendIcon = ({ className }) => (
  <svg {...p(className)}><path d="m22 2-7 20-4-9-9-4 20-7ZM22 2 11 13" /></svg>
);
export const CheckSquareIcon = ({ className }) => (
  <svg {...p(className)}><rect x="3" y="3" width="18" height="18" rx="3" /><path d="m8.5 12 2.4 2.4 4.6-4.8" /></svg>
);
export const ClipboardCheckIcon = ({ className }) => (
  <svg {...p(className)}><rect x="8" y="2" width="8" height="4" rx="1" /><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" /><path d="m9 14 2 2 4-4" /></svg>
);
export const UsersIcon = ({ className }) => (
  <svg {...p(className)}><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" /></svg>
);
export const LockIcon = ({ className }) => (
  <svg {...p(className)}><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 1 1 8 0v4" /></svg>
);
export const PlayIcon = ({ className }) => (
  <svg {...p(className)}><polygon points="6 4 20 12 6 20 6 4" /></svg>
);
export const FileCheckIcon = ({ className }) => (
  <svg {...p(className)}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" /><path d="M14 2v6h6M9 15l2 2 4-4" /></svg>
);
export const FilterIcon = ({ className }) => (
  <svg {...p(className)}><path d="M3 5h18l-7 8v6l-4-2v-4L3 5Z" /></svg>
);
export const MailIcon = ({ className }) => (
  <svg {...p(className)}><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" /></svg>
);
export const ChevronDownIcon = ({ className }) => (
  <svg {...p(className)}><path d="m6 9 6 6 6-6" /></svg>
);

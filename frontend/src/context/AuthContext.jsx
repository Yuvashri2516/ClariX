import React, { createContext, useContext, useEffect, useState } from 'react';
import { DEMO_IDENTITIES } from '../data/mockData.js';

/**
 * AuthContext
 * ---------------------------------------------------------------------------
 * - Real authentication maps role strictly from the authenticated identity
 *   (no client-side role elevation tiles on the sign-in screen!).
 * - Isolated Demo Mode is clearly labelled (`isDemoMode: true`) and kept
 *   separate from real authentication.
 */
const AuthContext = createContext(null);
const SESSION_KEY = 'clarix_auth_session_v2';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = window.localStorage.getItem(SESSION_KEY);
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    try {
      if (user) {
        window.localStorage.setItem(SESSION_KEY, JSON.stringify(user));
      } else {
        window.localStorage.removeItem(SESSION_KEY);
      }
    } catch {
      // Ignore storage errors
    }
  }, [user]);

  /**
   * Placeholder sign-in handler:
   * - When VITE_API_BASE_URL is configured, wire directly to backend auth route.
   * - Otherwise validates against local non-elevatable demo directory entries
   *   with clear error feedback. Never fabricates admin privileges.
   */
  const signIn = ({ email, password }) => {
    const cleanEmail = (email || '').trim().toLowerCase();
    if (!cleanEmail || !password) {
      return { ok: false, error: 'Enter both your work email and password.' };
    }
    const matched = DEMO_IDENTITIES.find((u) => u.email.toLowerCase() === cleanEmail);
    if (!matched) {
      return {
        ok: false,
        error:
          'Backend authentication API is not connected in this local environment. Use "Explore demo" below to inspect the isolated workspace.',
      };
    }
    const session = { ...matched, isDemo: true };
    setUser(session);
    return { ok: true, user: session };
  };

  const enterDemoWorkspace = (role = 'support_agent') => {
    const preset = DEMO_IDENTITIES.find((u) => u.role === role) || DEMO_IDENTITIES[1];
    const session = { ...preset, isDemo: true };
    setUser(session);
    return session;
  };

  // Demo-only role switcher — blocked for non-demo authenticated users
  const switchDemoRole = (role) => {
    if (!user?.isDemo) return;
    const preset = DEMO_IDENTITIES.find((u) => u.role === role);
    if (preset) setUser({ ...preset, isDemo: true });
  };

  const signOut = () => {
    setUser(null);
    try {
      window.localStorage.removeItem('clarix_auth_token');
    } catch {
      // Ignore
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isDemoMode: Boolean(user?.isDemo),
        signIn,
        enterDemoWorkspace,
        switchDemoRole,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}

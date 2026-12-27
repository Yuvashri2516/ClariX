import axios from 'axios';

/**
 * ClariX Axios API Client
 * --------------------------------------------------------------------------
 * IMPORTANT: No backend endpoints are invented here.
 * When your team's Flask REST API is ready, set VITE_API_BASE_URL in `.env`
 * and wire each method below to the exact published Flask route.
 */
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export const isLiveApiConfigured = Boolean(API_BASE_URL.trim());

export const apiClient = axios.create({
  baseURL: API_BASE_URL || undefined,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach auth token hook when Flask JWT/session auth is connected
apiClient.interceptors.request.use((config) => {
  const token = window.localStorage.getItem('clarix_auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

/**
 * Integration Adapter Layer
 * Maps frontend actions cleanly to future Flask API routes without coupling UI components.
 */
export const clarixApi = {
  getMode() {
    return isLiveApiConfigured
      ? { mode: 'live', label: `Connected: ${API_BASE_URL}` }
      : { mode: 'mock', label: 'Isolated Sample Data (Backend API Ready)' };
  },

  async checkHealth() {
    if (!isLiveApiConfigured) {
      return { ok: true, mode: 'mock', message: 'Running on clearly labelled mock state.' };
    }
    const response = await apiClient.get('/');
    return { ok: true, mode: 'live', data: response.data };
  },

  /**
   * Placeholder hooks — wire exact Flask REST routes here once published by backend team:
   * - fetchRequests()
   * - submitRequest(payload)
   * - confirmIntentReceipt(receiptId, payload)
   * - verifyProposedAction(requestId, proposal)
   * - escalateCase(requestId, payload)
   * - fetchAdminAnalytics()
   */
  async syncNotice() {
    return {
      configured: isLiveApiConfigured,
      baseUrl: API_BASE_URL || null,
    };
  },
};

export default clarixApi;

import axios from 'axios';

// Use VITE_API_BASE_URL in production (e.g. Vercel -> Render),
// falling back to '/api' for local Vite dev proxy compatibility.
const rawApiBase = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
export const API_BASE_URL = rawApiBase
  ? (rawApiBase.endsWith('/api') ? rawApiBase : `${rawApiBase}/api`)
  : '/api';

const rawDocsUrl = (import.meta.env.VITE_API_DOCS_URL || '').trim();
const backendOrigin = rawApiBase
  ? rawApiBase.replace(/\/api$/, '')
  : (import.meta.env.PROD ? '' : 'http://127.0.0.1:8000');
export const API_DOCS_URL = rawDocsUrl || (backendOrigin ? `${backendOrigin}/docs` : '/docs');

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  // Aligned with backend ceiling: nav (20s) + axe (15s) + optional AI (5s) + buffer
  timeout: 65000,
});

export const checkHealth = async () => {
  try {
    const response = await api.get('/health', { timeout: 10000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { status: 'error', message: error.message };
  }
};

export const startScan = async (url, wcag_level = 'AA', job_id = null, signal = undefined) => {
  try {
    const payload = { url, wcag_level };
    if (job_id) payload.job_id = job_id;
    const response = await api.post('/scan', payload, {
      timeout: 65000,
      signal,
    });
    return response.data;
  } catch (error) {
    if (axios.isCancel(error) || error.code === 'ERR_CANCELED') {
      throw { canceled: true, detail: 'Scan canceled by user.' };
    }
    throw error.response?.data || { detail: error.message || 'Scan failed to execute' };
  }
};

export const getScanProgress = async (jobId) => {
  try {
    const response = await api.get(`/scan/progress/${encodeURIComponent(jobId)}`, {
      timeout: 5000,
    });
    return response.data;
  } catch {
    return null;
  }
};

export const getScanHistory = async () => {
  try {
    const response = await api.get('/history', { timeout: 15000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to fetch history' };
  }
};

export const getScanDetails = async (scanId) => {
  try {
    const response = await api.get(`/scan/${scanId}`, { timeout: 15000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to fetch scan details' };
  }
};

export const generateAiRecommendations = async (scanId) => {
  try {
    const response = await api.post(`/ai/recommendations/${scanId}`, {}, { timeout: 30000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to generate AI recommendations' };
  }
};

export const generateViolationRecommendation = async (violationId) => {
  try {
    const response = await api.post(`/ai/recommendations/violation/${violationId}`, {}, { timeout: 25000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to generate recommendation for violation' };
  }
};

export const getEvaluationAnalytics = async () => {
  try {
    const response = await api.get('/analytics', { timeout: 15000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to fetch analytics' };
  }
};

export const getPdfReportUrl = (scanId) => `${API_BASE_URL}/report/pdf/${scanId}`;

export const downloadPdfReport = async (scanId, domain = 'report') => {
  try {
    const response = await api.get(`/report/pdf/${scanId}`, {
      responseType: 'blob',
      timeout: 30000,
    });
    const blob = new Blob([response.data], { type: 'application/pdf' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const cleanDomain = domain.replace(/[^a-zA-Z0-9_-]/g, '_');
    link.setAttribute('download', `AccessPulse-Report-${cleanDomain}-${scanId}.pdf`);
    document.body.appendChild(link);
    link.click();
    link.parentNode.removeChild(link);
    window.URL.revokeObjectURL(url);
    return true;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to download PDF report' };
  }
};

export const deleteScan = async (scanId) => {
  try {
    const response = await api.delete(`/scan/${scanId}`, { timeout: 15000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to delete scan record' };
  }
};

export const clearAllHistory = async () => {
  try {
    const response = await api.delete('/history', { timeout: 15000 });
    return response.data;
  } catch (error) {
    throw error.response?.data || { detail: error.message || 'Failed to clear scan history' };
  }
};

export default api;

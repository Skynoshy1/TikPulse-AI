import type { AnalysisJobOut, AnalysisReport, Niche } from './types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export async function createAnalysis(
  channelInput: string,
  niche?: Niche,
  forceRefresh = false,
): Promise<AnalysisJobOut> {
  const payload: Record<string, unknown> = { channel_input: channelInput, force_refresh: forceRefresh };
  if (niche) payload.niche = niche;
  const res = await fetch(`${API_BASE}/api/analyses`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const msg = Array.isArray(err.detail)
      ? err.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join('; ')
      : err.detail || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return res.json();
}

export async function getAnalysisStatus(jobId: string): Promise<AnalysisJobOut> {
  const res = await fetch(`${API_BASE}/api/analyses/${jobId}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function getAnalysisReport(jobId: string): Promise<AnalysisReport> {
  const res = await fetch(`${API_BASE}/api/analyses/${jobId}/report`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const msg = Array.isArray(err.detail)
      ? err.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join('; ')
      : err.detail || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return res.json();
}

export function getExportMarkdownUrl(jobId: string): string {
  return `${API_BASE}/api/analyses/${jobId}/export?format=markdown`;
}

const BASE = '';  // proxied by vite

import type {
  FullConfig,
  RunInfo,
  RunRequest,
  UncertaintyBandParams,
} from './types/model';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json();
}

/* ---- Config ---- */
export const getConfig = () => request<Record<string, unknown>>('/api/config');
export const updateConfig = (body: FullConfig) =>
  request<Record<string, unknown>>('/api/config', { method: 'PUT', body: JSON.stringify(body) });
export const resetConfig = () =>
  request<Record<string, unknown>>('/api/config/reset', { method: 'POST' });
export const getRegions = () =>
  request<Record<string, unknown>>('/api/regions');

/* ---- Scenarios ---- */
export const getScenarios = () =>
  request<Record<string, unknown>>('/api/scenarios');
export const updateScenario = (key: string, body: Record<string, unknown>) =>
  request<unknown>(`/api/scenarios/${key}`, { method: 'PUT', body: JSON.stringify(body) });
export const resetScenarios = () =>
  request<unknown>('/api/scenarios/reset', { method: 'POST' });
export const getBands = () =>
  request<Record<string, UncertaintyBandParams>>('/api/bands');
export const updateBand = (key: string, body: UncertaintyBandParams) =>
  request<UncertaintyBandParams>(`/api/bands/${key}`, {
    method: 'PUT',
    body: JSON.stringify(body),
  });

/* ---- Runs ---- */

export const startRun = (body: RunRequest) =>
  request<RunInfo>('/api/runs/start', { method: 'POST', body: JSON.stringify(body) });
export const listRuns = () => request<RunInfo[]>('/api/runs');
export const getRun = (id: string) => request<RunInfo>(`/api/runs/${id}`);
export const pauseRun = (id: string) =>
  request<unknown>(`/api/runs/${id}/pause`, { method: 'POST' });
export const resumeRun = (id: string) =>
  request<unknown>(`/api/runs/${id}/resume`, { method: 'POST' });
export const cancelRun = (id: string) =>
  request<unknown>(`/api/runs/${id}/cancel`, { method: 'POST' });
export const deleteRun = (id: string) =>
  request<unknown>(`/api/runs/${id}`, { method: 'DELETE' });
export const listRunFiles = (id: string) =>
  request<{ data: string[]; figures: string[]; other: string[] }>(`/api/runs/${id}/files`);

/* ---- Analysis ---- */
export const runSensitivity = (body: { baseline_prev_2030: number; dt?: number; run_id?: string }) =>
  request<unknown>('/api/sensitivity', { method: 'POST', body: JSON.stringify(body) });
export const runMonteCarlo = (body: { n_samples?: number; dt?: number; run_id?: string }) =>
  request<unknown>('/api/monte-carlo', { method: 'POST', body: JSON.stringify(body) });

/* ---- Calibration ---- */
export const getCalibration = (runId: string) =>
  request<{ run_id: string; report: string }>(`/api/calibration/${runId}`);

/* ---- Figures ---- */
export const listFigures = (runId: string) =>
  request<{ run_id: string; figures: string[] }>(`/api/figures/${runId}`);
export const figureUrl = (runId: string, name: string) =>
  `/api/figures/${runId}/${name}`;

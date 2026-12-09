import type { LocationOption, RoutePlanRequest, RoutePlanResponse } from '../types/routing';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ||
  'http://127.0.0.1:8000';

export class ApiError extends Error {
  details?: unknown;
  constructor(message: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.details = details;
  }
}

export async function geocodeLocations(
  query: string,
  signal?: AbortSignal,
): Promise<LocationOption[]> {
  if (query.trim().length < 2) return [];
  const url = `${API_BASE}/api/geocode/?q=${encodeURIComponent(query.trim())}&limit=6`;
  const res = await fetch(url, { signal });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ApiError(data.error || 'Geocoding failed.');
  }
  return data.results ?? [];
}

export async function planTruckRoutes(
  payload: RoutePlanRequest,
  signal?: AbortSignal,
): Promise<RoutePlanResponse> {
  const res = await fetch(`${API_BASE}/api/routes/plan/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    let msg = data.error || 'Failed to compute routes.';
    if (data.details && typeof data.details === 'object') {
      const firstErr = Object.values(data.details).flat()[0];
      if (typeof firstErr === 'string') {
        msg = firstErr;
      } else if (firstErr && typeof firstErr === 'object') {
        const nested = Object.values(firstErr as Record<string, unknown>).flat()[0];
        if (typeof nested === 'string') msg = nested;
      }
    }
    throw new ApiError(msg, data.details);
  }
  return data as RoutePlanResponse;
}

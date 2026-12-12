export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";
const ACCESS_KEY = "gymflow_token";
const REFRESH_KEY = "gymflow_refresh";
const GYM_KEY = "gymflow_gym_id";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const isBrowser = () => typeof window !== "undefined";

export function getToken() {
  return isBrowser() ? window.localStorage.getItem(ACCESS_KEY) : null;
}

export function setTokens(access: string, refresh: string) {
  window.localStorage.setItem(ACCESS_KEY, access);
  window.localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearToken() {
  if (!isBrowser()) return;
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
  window.localStorage.removeItem(GYM_KEY);
}

/** Super admin only: which gym the admin is acting in (sent as X-Gym-Id). */
export function setActingGym(gymId: string | null) {
  if (gymId) window.localStorage.setItem(GYM_KEY, gymId);
  else window.localStorage.removeItem(GYM_KEY);
}

function headers(extra?: HeadersInit): Record<string, string> {
  const token = getToken();
  const gym = isBrowser() ? window.localStorage.getItem(GYM_KEY) : null;
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(gym ? { "X-Gym-Id": gym } : {}),
    ...((extra as Record<string, string>) || {})
  };
}

let refreshing: Promise<boolean> | null = null;

async function refreshTokens(): Promise<boolean> {
  const refresh = isBrowser() ? window.localStorage.getItem(REFRESH_KEY) : null;
  if (!refresh) return false;
  refreshing ??= fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh })
  })
    .then(async (r) => {
      if (!r.ok) return false;
      const data = await r.json();
      setTokens(data.access_token, data.refresh_token);
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

function errorMessage(status: number, text: string): string {
  try {
    const body = JSON.parse(text);
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d: { msg?: string; loc?: unknown[] }) => `${(d.loc || []).slice(-1)}: ${d.msg}`).join("; ");
  } catch {
    /* not JSON */
  }
  return text || `Request failed (${status})`;
}

async function request(path: string, options: RequestInit, retry: boolean): Promise<Response> {
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers: headers(options.headers) });
  if (response.status === 401 && retry && (await refreshTokens())) return request(path, options, false);
  if (response.status === 401 && isBrowser() && !window.location.pathname.startsWith("/login")) {
    clearToken();
    window.location.href = "/login";
  }
  if (!response.ok) throw new ApiError(response.status, errorMessage(response.status, await response.text()));
  return response;
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await request(path, options, true);
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

/** For SVG (QR codes) and CSV downloads, which need the auth header too. */
export async function apiBlobUrl(path: string): Promise<string> {
  const response = await request(path, {}, true);
  return URL.createObjectURL(await response.blob());
}

export const post = <T,>(path: string, body: unknown) => api<T>(path, { method: "POST", body: JSON.stringify(body) });
export const patch = <T,>(path: string, body: unknown) => api<T>(path, { method: "PATCH", body: JSON.stringify(body) });
export const put = <T,>(path: string, body: unknown) => api<T>(path, { method: "PUT", body: JSON.stringify(body) });
export const del = (path: string) => api<void>(path, { method: "DELETE" });

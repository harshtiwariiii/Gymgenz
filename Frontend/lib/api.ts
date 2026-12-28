/**
 * API client. The session lives in httpOnly cookies set by the API, so page scripts
 * (and any injected script) never see a token. Every request:
 *  - sends cookies (credentials: "include"),
 *  - sends X-Requested-With, which the API requires for cookie-authenticated writes (CSRF guard).
 */
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";
const GYM_KEY = "gymflow_gym_id";
const BROWSER_HEADER = { "X-Requested-With": "gymflow" };

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const isBrowser = () => typeof window !== "undefined";

/** Super admin only: which gym the admin is acting in (sent as X-Gym-Id). Not a secret. */
export function setActingGym(gymId: string | null) {
  if (gymId) window.localStorage.setItem(GYM_KEY, gymId);
  else window.localStorage.removeItem(GYM_KEY);
}

function headers(extra?: HeadersInit): Record<string, string> {
  const gym = isBrowser() ? window.localStorage.getItem(GYM_KEY) : null;
  return {
    "Content-Type": "application/json",
    ...BROWSER_HEADER,
    ...(gym ? { "X-Gym-Id": gym } : {}),
    ...((extra as Record<string, string>) || {})
  };
}

let refreshing: Promise<boolean> | null = null;

/** Swap the refresh cookie for a new pair of cookies. One refresh at a time. */
async function refreshSession(): Promise<boolean> {
  refreshing ??= fetch(`${API_BASE}/auth/refresh`, { method: "POST", credentials: "include", headers: headers() })
    .then((r) => r.ok)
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
  const response = await fetch(`${API_BASE}${path}`, { ...options, credentials: "include", headers: headers(options.headers) });
  if (response.status === 401 && retry && (await refreshSession())) return request(path, options, false);
  if (response.status === 401 && isBrowser() && !window.location.pathname.startsWith("/login") && path !== "/auth/me") {
    dropCard();
    window.location.href = "/login";
  }
  if (!response.ok) throw new ApiError(response.status, errorMessage(response.status, await response.text()));
  return response;
}

/** Writes still waiting for an answer, by method, path and body. */
const inFlight = new Map<string, Promise<unknown>>();

export function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  // A double tap on Save (slow mobile data, a QR scanner that reads twice) sends the
  // same write twice. While the first is still on its way, the second gets the same
  // answer instead of recording a second payment or membership. Once it has answered,
  // an identical write goes through again (a second cash payment of the same amount).
  const method = (options.method || "GET").toUpperCase();
  const key = method !== "GET" && (options.body == null || typeof options.body === "string") ? `${method} ${path} ${options.body ?? ""}` : null;
  const running = key ? inFlight.get(key) : undefined;
  if (running) return running as Promise<T>;
  const work = (async () => {
    const response = await request(path, options, true);
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  })();
  if (key) {
    inFlight.set(key, work);
    work.then(() => inFlight.delete(key), () => inFlight.delete(key));
  }
  return work;
}

/** For SVG (QR codes) and CSV downloads, which need the session cookie too. */
export async function apiBlob(path: string): Promise<Blob> {
  return (await request(path, {}, true)).blob();
}
export const apiBlobUrl = async (path: string) => URL.createObjectURL(await apiBlob(path));

/** The member's own QR card, kept on their phone so it opens at the gym's door without
 * internet (public/offline.js shows it). Only the picture, their name and the gym's name;
 * signing out removes it. */
const CARD_KEY = "gymflow_card";
export function keepCard(card: { name: string; gym: string; svg: string }) {
  try {
    window.localStorage.setItem(CARD_KEY, JSON.stringify(card));
  } catch {
    // storage full or blocked: the card just won't open offline
  }
}
export const dropCard = () => window.localStorage.removeItem(CARD_KEY);

/** Saves a file the API serves (CSV export, JSON data export) under the given name. */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const url = await apiBlobUrl(path);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** No-session calls (forgot / reset password, the website's demo form). */
export async function publicPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { method: "POST", credentials: "include", headers: headers(), body: JSON.stringify(body) });
  if (!response.ok) throw new ApiError(response.status, errorMessage(response.status, await response.text()));
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Signs in; the API answers with httpOnly cookies and no tokens in the body. */
export async function login(email: string, password: string): Promise<void> {
  const response = await fetch(`${API_BASE}/auth/login`, { method: "POST", credentials: "include", headers: headers(), body: JSON.stringify({ email, password }) });
  if (response.status === 429) throw new ApiError(429, "Too many attempts. Wait 15 minutes and try again.");
  if (response.status === 403) throw new ApiError(403, errorMessage(403, await response.text()));  // gym paused
  if (!response.ok) throw new ApiError(response.status, "Wrong email or password.");
  // Older versions kept tokens in localStorage; make sure none are left behind.
  window.localStorage.removeItem("gymflow_token");
  window.localStorage.removeItem("gymflow_refresh");
}

/** Ends the session on every device and clears the cookies. */
export async function logout(): Promise<void> {
  await fetch(`${API_BASE}/auth/logout`, { method: "POST", credentials: "include", headers: headers() }).catch(() => undefined);
  if (isBrowser()) {
    window.localStorage.removeItem(GYM_KEY);
    dropCard();
  }
}

/** Every member matching the query (e.g. "status=active"), fetched 200 at a time, the API's page size. */
export async function allMembers<T>(query = ""): Promise<T[]> {
  const out: T[] = [];
  for (let offset = 0; offset < 50_000; offset += 200) {
    const page = await api<T[]>(`/members?limit=200&offset=${offset}${query ? `&${query}` : ""}`);
    out.push(...page);
    if (page.length < 200) break;
  }
  return out;
}

export const post = <T,>(path: string, body: unknown) => api<T>(path, { method: "POST", body: JSON.stringify(body) });
export const patch = <T,>(path: string, body: unknown) => api<T>(path, { method: "PATCH", body: JSON.stringify(body) });
export const put = <T,>(path: string, body: unknown) => api<T>(path, { method: "PUT", body: JSON.stringify(body) });
export const del = (path: string) => api<void>(path, { method: "DELETE" });

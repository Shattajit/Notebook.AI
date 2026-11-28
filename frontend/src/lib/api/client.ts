/** Centralized API client. All backend communication goes through here. */
import { config } from "@/config/env";

export interface ApiErrorBody {
  code: string;
  message: string;
  request_id?: string | null;
  details?: unknown;
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly body: ApiErrorBody,
  ) {
    super(body.message);
    this.name = "ApiError";
  }
}

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
export const CSRF_COOKIE = "nb_csrf";
export const CSRF_HEADER = "X-CSRF-Token";

export function readCookie(name: string, cookieString?: string): string | null {
  const source = cookieString ?? (typeof document === "undefined" ? "" : document.cookie);
  for (const part of source.split(";")) {
    const [key, ...rest] = part.trim().split("=");
    if (key === name) return decodeURIComponent(rest.join("="));
  }
  return null;
}

export function csrfHeaders(method: string): Record<string, string> {
  if (SAFE_METHODS.has(method.toUpperCase())) return {};
  const token = readCookie(CSRF_COOKIE);
  return token ? { [CSRF_HEADER]: token } : {};
}

export async function toApiError(response: Response): Promise<ApiError> {
  const payload: unknown = await response.json().catch(() => null);
  const error = (payload as { error?: ApiErrorBody } | null)?.error;
  return new ApiError(response.status, error ?? { code: "unknown", message: response.statusText || "Request failed" });
}

export interface ApiClient {
  get<T>(path: string, init?: RequestInit): Promise<T>;
  post<T>(path: string, body?: unknown, init?: RequestInit): Promise<T>;
  patch<T>(path: string, body?: unknown, init?: RequestInit): Promise<T>;
  delete(path: string, init?: RequestInit): Promise<void>;
  raw(path: string, init: RequestInit): Promise<Response>;
}

export function createApiClient(baseUrl: string, fetchImpl: typeof fetch = (...a) => fetch(...a)): ApiClient {
  async function raw(path: string, init: RequestInit): Promise<Response> {
    const method = (init.method ?? "GET").toUpperCase();
    return fetchImpl(`${baseUrl}${path}`, {
      ...init,
      method,
      credentials: "include",
      headers: { Accept: "application/json", ...csrfHeaders(method), ...init.headers },
    });
  }

  async function request<T>(path: string, init: RequestInit): Promise<T> {
    const response = await raw(path, init);
    if (!response.ok) throw await toApiError(response);
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  const withJson = (method: string, body: unknown, init: RequestInit = {}): RequestInit => ({
    ...init,
    method,
    headers: { ...(body === undefined ? {} : { "Content-Type": "application/json" }), ...init.headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  return {
    raw,
    get: (path, init) => request(path, { ...init, method: "GET" }),
    post: (path, body, init) => request(path, withJson("POST", body, init)),
    patch: (path, body, init) => request(path, withJson("PATCH", body, init)),
    delete: (path, init) => request(path, { ...init, method: "DELETE" }),
  };
}

export const api = createApiClient(config.apiBaseUrl);

export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    const details = error.body.details;
    if (Array.isArray(details) && details.length > 0) {
      const first = details[0] as { message?: string };
      if (first.message) return `${error.message}: ${first.message}`;
    }
    return error.message;
  }
  if (error instanceof TypeError) return "Cannot reach the server. Check your connection.";
  return error instanceof Error ? error.message : "Something went wrong";
}

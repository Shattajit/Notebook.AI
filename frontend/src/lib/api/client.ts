/** Centralized API client. All backend communication goes through here. */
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
    public readonly payload: unknown = null,
  ) {
    super(body.message);
    this.name = "ApiError";
  }
}

export interface ApiClient {
  get<T>(path: string, init?: RequestInit): Promise<T>;
}

export function createApiClient(baseUrl: string, fetchImpl: typeof fetch = fetch): ApiClient {
  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const response = await fetchImpl(`${baseUrl}${path}`, {
      ...init,
      credentials: "include",
      headers: { Accept: "application/json", ...init.headers },
    });
    const payload: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const error = (payload as { error?: ApiErrorBody } | null)?.error;
      throw new ApiError(response.status, error ?? { code: "unknown", message: response.statusText }, payload);
    }
    return payload as T;
  }
  return { get: (path, init) => request(path, { ...init, method: "GET" }) };
}

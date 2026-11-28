/** Single place that reads environment configuration. No other module touches process.env. */
export interface AppConfig {
  apiBaseUrl: string;
}

export function loadConfig(env: Record<string, string | undefined> = process.env): AppConfig {
  const apiBaseUrl = env.NEXT_PUBLIC_API_BASE_URL;
  if (!apiBaseUrl) {
    throw new Error("NEXT_PUBLIC_API_BASE_URL is not set (see .env.example)");
  }
  return { apiBaseUrl: apiBaseUrl.replace(/\/+$/, "") };
}

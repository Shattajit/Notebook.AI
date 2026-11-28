/** Single place that reads environment configuration. No other module touches process.env. */
export interface AppConfig {
  apiBaseUrl: string;
  maxUploadMb: number;
  allowedExtensions: string[];
  passwordMinLength: number;
}

type Env = Record<string, string | undefined>;

export function loadConfig(env: Env): AppConfig {
  const maxUploadMb = Number(env.NEXT_PUBLIC_MAX_UPLOAD_MB ?? "10");
  if (!Number.isFinite(maxUploadMb) || maxUploadMb <= 0) {
    throw new Error("NEXT_PUBLIC_MAX_UPLOAD_MB must be a positive number");
  }
  const passwordMinLength = Number(env.NEXT_PUBLIC_PASSWORD_MIN_LENGTH ?? "8");
  return {
    passwordMinLength: Number.isFinite(passwordMinLength) && passwordMinLength > 0 ? passwordMinLength : 8,
    apiBaseUrl: (env.NEXT_PUBLIC_API_BASE_URL ?? "/api/v1").replace(/\/+$/, ""),
    maxUploadMb,
    allowedExtensions: (env.NEXT_PUBLIC_ALLOWED_EXTENSIONS ?? "pdf,docx,txt,md")
      .split(",")
      .map((e) => e.trim().toLowerCase())
      .filter(Boolean),
  };
}

// NEXT_PUBLIC_* values are inlined at build time, so they must be referenced statically.
export const config: AppConfig = loadConfig({
  NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL,
  NEXT_PUBLIC_MAX_UPLOAD_MB: process.env.NEXT_PUBLIC_MAX_UPLOAD_MB,
  NEXT_PUBLIC_ALLOWED_EXTENSIONS: process.env.NEXT_PUBLIC_ALLOWED_EXTENSIONS,
  NEXT_PUBLIC_PASSWORD_MIN_LENGTH: process.env.NEXT_PUBLIC_PASSWORD_MIN_LENGTH,
});

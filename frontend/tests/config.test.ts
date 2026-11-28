import { describe, expect, it } from "vitest";
import { loadConfig } from "@/config/env";

describe("loadConfig", () => {
  it("falls back to same-origin defaults", () => {
    const cfg = loadConfig({});
    expect(cfg.apiBaseUrl).toBe("/api/v1");
    expect(cfg.maxUploadMb).toBe(10);
    expect(cfg.allowedExtensions).toEqual(["pdf", "docx", "txt", "md"]);
    expect(cfg.passwordMinLength).toBe(8);
  });

  it("strips trailing slashes from the API URL", () => {
    expect(loadConfig({ NEXT_PUBLIC_API_BASE_URL: "http://x/api/v1//" }).apiBaseUrl).toBe("http://x/api/v1");
  });

  it("parses and normalises the allowed extensions", () => {
    expect(loadConfig({ NEXT_PUBLIC_ALLOWED_EXTENSIONS: " PDF, txt ,," }).allowedExtensions).toEqual(["pdf", "txt"]);
  });

  it("rejects an invalid upload limit instead of silently using it", () => {
    expect(() => loadConfig({ NEXT_PUBLIC_MAX_UPLOAD_MB: "abc" })).toThrow(/MAX_UPLOAD/);
    expect(() => loadConfig({ NEXT_PUBLIC_MAX_UPLOAD_MB: "-1" })).toThrow(/MAX_UPLOAD/);
  });
});

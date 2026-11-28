import { describe, expect, it } from "vitest";
import { loadConfig } from "@/config/env";

describe("loadConfig", () => {
  it("strips trailing slashes", () => {
    expect(loadConfig({ NEXT_PUBLIC_API_BASE_URL: "http://x/api/v1//" }).apiBaseUrl).toBe("http://x/api/v1");
  });
  it("fails fast when the API URL is missing", () => {
    expect(() => loadConfig({})).toThrow(/NEXT_PUBLIC_API_BASE_URL/);
  });
});

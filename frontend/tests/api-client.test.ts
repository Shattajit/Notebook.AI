import { describe, expect, it, vi } from "vitest";
import { ApiError, createApiClient } from "@/lib/api/client";
import { fetchReadiness } from "@/features/health/api";

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));

describe("api client", () => {
  it("sends credentials and returns parsed JSON", async () => {
    const f = vi.fn().mockReturnValue(json({ status: "ok" }));
    const data = await createApiClient("http://api", f).get("/health/live");
    expect(data).toEqual({ status: "ok" });
    expect(f).toHaveBeenCalledWith("http://api/health/live", expect.objectContaining({ credentials: "include" }));
  });

  it("throws ApiError carrying the backend error body", async () => {
    const f = vi.fn().mockReturnValue(json({ error: { code: "http_error", message: "Not Found" } }, 404));
    await expect(createApiClient("http://api", f).get("/x")).rejects.toMatchObject({
      status: 404,
      body: { code: "http_error" },
    });
    await expect(createApiClient("http://api", f).get("/x")).rejects.toBeInstanceOf(ApiError);
  });
});

describe("fetchReadiness", () => {
  it("reports unreachable when the backend cannot be contacted", async () => {
    const client = createApiClient("http://api", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
    expect(await fetchReadiness(client)).toEqual({ status: "unreachable", database: "unknown" });
  });
  it("reports backend-declared 503 (database down) instead of unreachable", async () => {
    const client = createApiClient("http://api", vi.fn().mockReturnValue(json({ status: "unavailable", database: "down" }, 503)));
    expect(await fetchReadiness(client)).toEqual({ status: "unavailable", database: "down" });
  });
  it("returns ok payload", async () => {
    const client = createApiClient("http://api", vi.fn().mockReturnValue(json({ status: "ok", database: "up" })));
    expect(await fetchReadiness(client)).toEqual({ status: "ok", database: "up" });
  });
});

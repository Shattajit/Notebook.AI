import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, createApiClient, csrfHeaders, describeError, readCookie } from "@/lib/api/client";
import { validateFile } from "@/features/sources/api";

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));

afterEach(() => {
  document.cookie = "nb_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
});

describe("cookies and CSRF", () => {
  it("reads a named cookie", () => {
    expect(readCookie("b", "a=1; b=two%20words; c=3")).toBe("two words");
    expect(readCookie("zzz", "a=1")).toBeNull();
  });

  it("adds the CSRF header only to unsafe methods", () => {
    document.cookie = "nb_csrf=tok123";
    expect(csrfHeaders("GET")).toEqual({});
    expect(csrfHeaders("post")).toEqual({ "X-CSRF-Token": "tok123" });
    expect(csrfHeaders("DELETE")).toEqual({ "X-CSRF-Token": "tok123" });
  });
});

describe("api client", () => {
  it("sends credentials and the CSRF token on writes, and parses JSON", async () => {
    document.cookie = "nb_csrf=abc";
    const f = vi.fn().mockReturnValue(json({ id: "1" }));
    const data = await createApiClient("/api/v1", f).post("/notebooks", { title: "T" });
    expect(data).toEqual({ id: "1" });
    const [url, init] = f.mock.calls[0];
    expect(url).toBe("/api/v1/notebooks");
    expect(init).toMatchObject({ method: "POST", credentials: "include", body: '{"title":"T"}' });
    expect(init.headers).toMatchObject({ "X-CSRF-Token": "abc", "Content-Type": "application/json" });
  });

  it("does not send a CSRF header on reads", async () => {
    document.cookie = "nb_csrf=abc";
    const f = vi.fn().mockReturnValue(json([]));
    await createApiClient("/api/v1", f).get("/notebooks");
    expect(f.mock.calls[0][1].headers).not.toHaveProperty("X-CSRF-Token");
  });

  it("returns undefined for 204 responses", async () => {
    const f = vi.fn().mockReturnValue(Promise.resolve(new Response(null, { status: 204 })));
    await expect(createApiClient("/api/v1", f).delete("/notebooks/1")).resolves.toBeUndefined();
  });

  it("throws ApiError with the backend error body", async () => {
    const f = vi.fn().mockReturnValue(json({ error: { code: "not_found", message: "Notebook not found" } }, 404));
    await expect(createApiClient("/api/v1", f).get("/x")).rejects.toMatchObject({
      status: 404,
      body: { code: "not_found" },
    });
  });

  it("survives a non-JSON error body", async () => {
    const f = vi.fn().mockReturnValue(Promise.resolve(new Response("<html>bad gateway</html>", { status: 502, statusText: "Bad Gateway" })));
    const error = (await createApiClient("/api/v1", f).get("/x").catch((e: unknown) => e)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe("Bad Gateway");
  });
});

describe("describeError", () => {
  it("includes the first validation detail", () => {
    const e = new ApiError(422, { code: "validation_error", message: "Request validation failed", details: [{ message: "bad email" }] });
    expect(describeError(e)).toBe("Request validation failed: bad email");
  });
  it("explains network failures", () => {
    expect(describeError(new TypeError("fetch failed"))).toMatch(/reach the server/);
  });
});

describe("validateFile", () => {
  const file = (name: string, size = 10) => new File([new Uint8Array(size)], name);
  it("accepts supported types", () => {
    expect(validateFile(file("a.pdf"))).toBeNull();
    expect(validateFile(file("A.DOCX"))).toBeNull();
  });
  it("rejects unsupported, empty and oversized files with a reason", () => {
    expect(validateFile(file("a.exe"))).toMatch(/not a supported type/);
    expect(validateFile(file("a.txt", 0))).toMatch(/empty/);
    expect(validateFile(file("a.txt", 11 * 1024 * 1024))).toMatch(/larger than 10 MB/);
  });
});

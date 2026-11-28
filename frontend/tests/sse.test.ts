import { describe, expect, it } from "vitest";
import { readSse, SseParser } from "@/lib/sse";

const frame = (event: string, data: unknown) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;

describe("SseParser", () => {
  it("parses complete events", () => {
    const events = new SseParser().push(frame("message.delta", { text: "Hi" }) + frame("message.completed", { ok: 1 }));
    expect(events).toEqual([
      { event: "message.delta", data: { text: "Hi" } },
      { event: "message.completed", data: { ok: 1 } },
    ]);
  });

  it("reassembles an event split across arbitrary chunk boundaries", () => {
    const parser = new SseParser();
    const whole = frame("message.delta", { text: "héllo wörld" });
    const out = [];
    for (const ch of whole) out.push(...parser.push(ch)); // one character at a time
    expect(out).toEqual([{ event: "message.delta", data: { text: "héllo wörld" } }]);
  });

  it("handles CRLF line endings, comments and multi-line data", () => {
    const events = new SseParser().push(": keep-alive\r\n\r\nevent: x\r\ndata: {\"a\":\r\ndata: 1}\r\n\r\n");
    expect(events).toEqual([{ event: "x", data: { a: 1 } }]);
  });

  it("ignores malformed JSON instead of throwing", () => {
    expect(new SseParser().push("event: x\ndata: {nope\n\n")).toEqual([]);
  });

  it("does not emit a partial event", () => {
    expect(new SseParser().push("event: x\ndata: {\"a\":1}\n")).toEqual([]);
  });
});

describe("readSse", () => {
  it("streams events from a ReadableStream, including multi-byte characters split mid-codepoint", async () => {
    const bytes = new TextEncoder().encode(frame("message.delta", { text: "日本語" }) + frame("message.completed", {}));
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(bytes.slice(0, 40));
        controller.enqueue(bytes.slice(40));
        controller.close();
      },
    });
    const received = [];
    for await (const e of readSse(stream)) received.push(e);
    expect(received.map((e) => e.event)).toEqual(["message.delta", "message.completed"]);
    expect((received[0].data as { text: string }).text).toBe("日本語");
  });
});

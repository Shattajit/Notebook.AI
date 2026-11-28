import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Highlight, Meter, NumberStrip } from "@/features/inspector/primitives";

describe("inspector primitives", () => {
  it("highlights every occurrence of the given words, case-insensitively", () => {
    const { container } = render(<Highlight text="Travel expenses above 500 euros. Travel needs approval." terms={["travel", "500"]} />);
    const marks = Array.from(container.querySelectorAll("mark")).map((m) => m.textContent);
    expect(marks).toEqual(["Travel", "500", "Travel"]);
  });

  it("leaves text alone when there is nothing to highlight, and survives regex characters", () => {
    const { container } = render(<Highlight text="a (b) [c]" terms={[]} />);
    expect(container.textContent).toBe("a (b) [c]");
    const odd = render(<Highlight text="cost is $5 (net)" terms={["$5", "(net)"]} />);
    expect(Array.from(odd.container.querySelectorAll("mark")).map((m) => m.textContent)).toEqual(["$5", "(net)"]);
  });

  it("shows the real numbers it was given and how many more exist", () => {
    render(<NumberStrip values={[0.123, -0.4]} total={384} />);
    expect(screen.getByText("0.123")).toBeTruthy();
    expect(screen.getByText("-0.400")).toBeTruthy();
    expect(screen.getByText(/382 more/)).toBeTruthy();
  });

  it("clamps the similarity bar into 0..100%", () => {
    const { container } = render(<Meter value={1.7} marker={0.4} />);
    const bar = container.querySelector(".anim-bar") as HTMLElement;
    expect(bar.style.getPropertyValue("--w")).toBe("100%");
  });
});

describe("trace events in the answer stream", () => {
  it("are delivered to onTrace without disturbing the normal events", async () => {
    vi.resetModules();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        const enc = new TextEncoder();
        controller.enqueue(enc.encode('event: message.started\ndata: {"message_id":"m","user_message_id":"u"}\n\n'));
        controller.enqueue(enc.encode('event: trace\ndata: {"stage":"threshold","best_similarity":0.8,"minimum":0.4,"passed":true}\n\n'));
        controller.enqueue(enc.encode('event: message.delta\ndata: {"text":"Hi"}\n\n'));
        controller.close();
      },
    });
    vi.doMock("@/lib/api/client", () => ({
      api: { raw: async () => new Response(body, { status: 200 }) },
      toApiError: async () => new Error("unused"),
    }));
    const { streamAnswer } = await import("@/features/conversations/stream");
    const seen: string[] = [];
    await streamAnswer("c", "q", {
      onDelta: (t) => seen.push(`delta:${t}`),
      onCitation: () => undefined,
      onCompleted: () => undefined,
      onError: () => undefined,
      onTrace: (e) => seen.push(`trace:${e.stage}`),
    });
    expect(seen).toEqual(["trace:threshold", "delta:Hi"]);
    vi.doUnmock("@/lib/api/client");
  });
});

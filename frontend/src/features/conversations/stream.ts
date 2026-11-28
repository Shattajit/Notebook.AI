import { api, toApiError } from "@/lib/api/client";
import { readSse } from "@/lib/sse";
import type { TraceEvent } from "@/features/inspector/types";
import type { Citation } from "@/types/api";

export interface StreamHandlers {
  onStarted?: (ids: { message_id: string; user_message_id: string }) => void;
  onDelta: (text: string) => void;
  onCitation: (citation: Citation) => void;
  onCompleted: (final: { message_id: string; content: string; citations: Citation[] }) => void;
  onError: (error: { code: string; message: string }) => void;
  /** Pipeline-inspector detail; only sent when the backend flag is on. */
  onTrace?: (event: TraceEvent) => void;
}

/**
 * Sends a question and dispatches server-sent events as they arrive.
 * HTTP-level failures (auth, validation, a busy conversation) throw an ApiError before streaming.
 */
export async function streamAnswer(
  conversationId: string,
  content: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await api.raw(`/conversations/${conversationId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ content }),
    signal,
  });
  if (!response.ok) throw await toApiError(response);
  if (!response.body) throw new Error("The server returned no stream");

  for await (const { event, data } of readSse(response.body)) {
    const payload = data as never;
    switch (event) {
      case "message.started":
        handlers.onStarted?.(payload);
        break;
      case "message.delta":
        handlers.onDelta((payload as { text: string }).text);
        break;
      case "citation":
        handlers.onCitation(payload);
        break;
      case "message.completed":
        handlers.onCompleted(payload);
        break;
      case "message.error":
        handlers.onError(payload);
        break;
      case "trace":
        handlers.onTrace?.(payload);
        break;
    }
  }
}

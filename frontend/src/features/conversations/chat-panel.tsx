"use client";

import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, MessageSquarePlus, SendHorizontal, Sparkles, Square, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import {
  CitationList,
  renderWithCitations,
  type CitationTarget,
} from "@/features/citations/citations";
import { useInspector } from "@/features/inspector/context";
import { ApiError, describeError } from "@/lib/api/client";
import { cn } from "@/lib/utils";
import type { Citation, Conversation, Message } from "@/types/api";
import {
  conversationsKey,
  messagesKey,
  useConversations,
  useCreateConversation,
  useDeleteConversation,
  useMessages,
} from "./hooks";
import { streamAnswer } from "./stream";

export const SUGGESTED_QUESTIONS = [
  "Summarize the key points of my sources",
  "What are the main topics covered?",
  "List the important terms and what they mean",
];

interface PendingTurn {
  question: string;
  text: string;
  citations: Citation[];
  /** Server ids of this turn's messages, hidden from the saved history while it streams. */
  hide: string[];
}

function Bubble({ role, children }: { role: "user" | "assistant"; children: React.ReactNode }) {
  return (
    <div className={cn("flex", role === "user" ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[92%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
          role === "user" ? "bg-accent text-accent-fg" : "border border-border bg-surface",
        )}
      >
        {children}
      </div>
    </div>
  );
}

function AssistantMessage({
  message,
  onOpenCitation,
}: {
  message: Message;
  onOpenCitation: (t: CitationTarget) => void;
}) {
  return (
    <Bubble role="assistant">
      <div className="whitespace-pre-wrap" data-testid="assistant-message">
        {message.content ? renderWithCitations(message.content, message.citations, onOpenCitation) : null}
      </div>
      {message.status === "failed" && (
        <p role="alert" className="mt-2 flex items-start gap-1.5 text-xs text-danger">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
          {message.error ?? "This answer did not finish."}
        </p>
      )}
      <CitationList citations={message.citations} onOpen={onOpenCitation} />
    </Bubble>
  );
}

interface Props {
  notebookId: string;
  canAsk: boolean;
  sourcesProcessing: boolean;
  onOpenCitation: (t: CitationTarget) => void;
}

export function ChatPanel({ notebookId, canAsk, sourcesProcessing, onOpenCitation }: Props) {
  const qc = useQueryClient();
  const toast = useToast();
  const inspector = useInspector();
  const conversations = useConversations(notebookId);
  const createConversation = useCreateConversation(notebookId);
  const deleteConversation = useDeleteConversation(notebookId);
  // undefined = "not chosen yet": show the most recent conversation. null = explicit new chat.
  const [chosenId, setActiveId] = useState<string | null | undefined>(undefined);
  const activeId = chosenId !== undefined ? chosenId : (conversations.data?.[0]?.id ?? null);
  const messages = useMessages(activeId);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<PendingTurn | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const streaming = pending !== null;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages.data, pending?.text]);

  useEffect(() => () => abortRef.current?.abort(), []);

  async function send(question: string) {
    const text = question.trim();
    if (!text || streaming) return;
    // Lock the composer immediately (before any network call) so a quick double-press
    // cannot create two conversations or send the question twice.
    setDraft("");
    setPending({ question: text, text: "", citations: [], hide: [] });
    const watching = inspector.on;
    if (watching) inspector.startAsk(text);
    let conversationId = activeId;
    try {
      if (!conversationId) {
        const created: Conversation = await createConversation.mutateAsync();
        conversationId = created.id;
        setActiveId(created.id);
      }
    } catch (error) {
      toast.error(describeError(error));
      setPending(null);
      setDraft(text); // give the question back so nothing is lost
      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;
    let stoppedByUser = false;
    try {
      await streamAnswer(
        conversationId,
        text,
        {
          onStarted: (ids) =>
            setPending((p) => (p ? { ...p, hide: [ids.message_id, ids.user_message_id] } : p)),
          onDelta: (delta) => {
            setPending((p) => (p ? { ...p, text: p.text + delta } : p));
            if (watching) inspector.appendAnswer(delta);
          },
          onCitation: (c) => setPending((p) => (p ? { ...p, citations: [...p.citations, c] } : p)),
          onCompleted: () => undefined,
          onError: (e) => toast.error(e.message),
          onTrace: (event) => {
            if (watching) inspector.pushTrace(event);
          },
        },
        controller.signal,
      );
    } catch (error) {
      if (controller.signal.aborted) {
        stoppedByUser = true;
      } else if (error instanceof ApiError && error.status === 409) {
        toast.error("An answer is already being generated in this conversation.");
      } else {
        toast.error(describeError(error));
      }
    } finally {
      abortRef.current = null;
      if (watching) inspector.finishAsk();
      if (stoppedByUser) await new Promise((r) => setTimeout(r, 400)); // let the server record the interruption
      await Promise.all([
        qc.invalidateQueries({ queryKey: messagesKey(conversationId) }),
        qc.invalidateQueries({ queryKey: conversationsKey(notebookId) }),
      ]);
      setPending(null);
    }
  }

  async function removeConversation() {
    if (!activeId) return;
    try {
      await deleteConversation.mutateAsync(activeId);
      setActiveId(null);
      setConfirmDelete(false);
      toast.success("Conversation deleted");
    } catch (error) {
      toast.error(describeError(error));
    }
  }

  // While an answer streams, the pending bubbles already show this turn; the saved copies
  // (the user message and the empty "streaming" placeholder) would appear twice.
  const history = (messages.data ?? []).filter(
    (m) => !pending || (m.status !== "streaming" && !pending.hide.includes(m.id)),
  );
  const showEmpty = history.length === 0 && !pending;
  const composerDisabled = streaming || !canAsk;

  return (
    <section aria-label="Chat" className="flex h-full min-h-0 flex-col">
      <div className="flex items-center gap-2 border-b border-border px-4 py-3">
        <label htmlFor="conversation-select" className="sr-only">
          Conversation
        </label>
        <select
          id="conversation-select"
          value={activeId ?? ""}
          disabled={streaming}
          onChange={(e) => setActiveId(e.target.value || null)}
          className="h-9 min-w-0 flex-1 rounded-lg border border-border bg-surface px-2 text-sm"
        >
          <option value="">New conversation</option>
          {(conversations.data ?? []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.title}
            </option>
          ))}
        </select>
        <Button
          variant="secondary"
          size="icon"
          onClick={() => setActiveId(null)}
          disabled={streaming || activeId === null}
          aria-label="Start a new conversation"
        >
          <MessageSquarePlus className="h-4 w-4" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setConfirmDelete(true)}
          disabled={streaming || activeId === null}
          aria-label="Delete this conversation"
        >
          <Trash2 className="h-4 w-4" />
        </Button>
      </div>

      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite" aria-relevant="additions text">
        {activeId && messages.isPending ? (
          <div className="space-y-3" aria-busy="true" aria-label="Loading messages">
            <Skeleton className="ml-auto h-10 w-2/3" />
            <Skeleton className="h-24 w-5/6" />
          </div>
        ) : messages.isError ? (
          <ErrorState message={describeError(messages.error)} onRetry={() => messages.refetch()} />
        ) : showEmpty ? (
          <EmptyState
            icon={<Sparkles className="h-6 w-6" />}
            title={canAsk ? "Ask about your sources" : "Add a source to begin"}
            description={
              canAsk
                ? "Answers come only from this notebook, with citations you can open."
                : sourcesProcessing
                  ? "Your sources are still being processed. You can ask as soon as one is ready."
                  : "Upload a document in the Sources panel, then ask questions about it here."
            }
            action={
              canAsk && (
                <div className="flex flex-col gap-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <Button key={q} variant="secondary" size="sm" onClick={() => void send(q)}>
                      {q}
                    </Button>
                  ))}
                </div>
              )
            }
          />
        ) : (
          <>
            {history.map((m) =>
              m.role === "user" ? (
                <Bubble key={m.id} role="user">
                  <p className="whitespace-pre-wrap">{m.content}</p>
                </Bubble>
              ) : (
                <AssistantMessage key={m.id} message={m} onOpenCitation={onOpenCitation} />
              ),
            )}
            {pending && (
              <>
                <Bubble role="user">
                  <p className="whitespace-pre-wrap">{pending.question}</p>
                </Bubble>
                <Bubble role="assistant">
                  {pending.text ? (
                    <p className="whitespace-pre-wrap" data-testid="streaming-text">
                      {pending.text}
                    </p>
                  ) : (
                    <p className="text-muted" role="status">
                      Searching your sources…
                    </p>
                  )}
                </Bubble>
              </>
            )}
          </>
        )}
        <div ref={bottomRef} />
      </div>

      <form
        className="border-t border-border p-3"
        onSubmit={(e) => {
          e.preventDefault();
          void send(draft);
        }}
      >
        <div className="flex items-end gap-2">
          <label htmlFor="chat-input" className="sr-only">
            Ask a question about your sources
          </label>
          <textarea
            id="chat-input"
            value={draft}
            rows={2}
            maxLength={2000}
            disabled={composerDisabled}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                void send(draft);
              }
            }}
            placeholder={canAsk ? "Ask a question…" : "Add a ready source to start asking"}
            className="max-h-40 min-h-11 flex-1 resize-none rounded-xl border border-border bg-surface px-3 py-2.5 text-sm placeholder:text-muted focus-visible:border-accent disabled:opacity-60"
          />
          {streaming ? (
            <Button variant="secondary" size="icon" onClick={() => abortRef.current?.abort()} aria-label="Stop generating">
              <Square className="h-4 w-4" />
            </Button>
          ) : (
            <Button type="submit" size="icon" disabled={!draft.trim() || composerDisabled} aria-label="Send question">
              <SendHorizontal className="h-4 w-4" />
            </Button>
          )}
        </div>
        <p className="mt-1.5 text-xs text-muted">Enter to send · Shift+Enter for a new line</p>
      </form>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this conversation?"
        description="Its messages will be permanently removed. Your sources are not affected."
        confirmLabel="Delete conversation"
        loading={deleteConversation.isPending}
        onConfirm={removeConversation}
        onClose={() => setConfirmDelete(false)}
      />
    </section>
  );
}

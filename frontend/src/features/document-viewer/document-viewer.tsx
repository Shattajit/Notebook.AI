"use client";

import { ArrowLeft, FileText, Quote } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorState, Skeleton } from "@/components/ui/skeleton";
import { config } from "@/config/env";
import type { CitationTarget } from "@/features/citations/citations";
import { usePreview } from "@/features/sources/hooks";
import { describeError } from "@/lib/api/client";
import { cn } from "@/lib/utils";

interface Props {
  documentId: string;
  target: CitationTarget | null;
  onClose: () => void;
}

export function DocumentViewer({ documentId, target, onClose }: Props) {
  const preview = usePreview(documentId);
  const doc = preview.data?.document;
  const isPdf = doc?.mime_type === "application/pdf";
  // PDFs open on the original (at the cited page); other formats show the extracted text.
  const [chosenTab, setChosenTab] = useState<"original" | "text" | null>(null);
  const tab = chosenTab ?? (isPdf ? "original" : "text");
  const setTab = setChosenTab;
  const highlightRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (tab === "text") highlightRef.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [tab, preview.data, target]);

  return (
    <section aria-label="Document viewer" className="flex h-full min-h-0 flex-col">
      <div className="flex items-center gap-2 border-b border-border px-4 py-3">
        <Button variant="ghost" size="icon" onClick={onClose} aria-label="Back to notebook overview">
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-sm font-semibold">{doc?.filename ?? "Loading…"}</h2>
          {doc?.page_count != null && <p className="text-xs text-muted">{doc.page_count} pages</p>}
        </div>
        {isPdf && (
          <div role="tablist" aria-label="View" className="flex rounded-lg bg-surface-2 p-0.5 text-xs">
            {(["original", "text"] as const).map((t) => (
              <button
                key={t}
                role="tab"
                type="button"
                aria-selected={tab === t}
                onClick={() => setTab(t)}
                className={cn("rounded-md px-3 py-1 font-medium", tab === t ? "bg-surface shadow-sm" : "text-muted")}
              >
                {t === "original" ? "Original" : "Text"}
              </button>
            ))}
          </div>
        )}
      </div>

      {target && (
        <div className="flex gap-2 border-b border-border bg-accent-soft px-4 py-2.5 text-sm" data-testid="citation-banner">
          <Quote className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden />
          <p className="min-w-0">
            <span className="text-muted">
              Cited{target.page != null ? ` on page ${target.page}` : ""}:{" "}
            </span>
            “{target.quote}”
          </p>
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-y-auto">
        {preview.isPending ? (
          <div className="space-y-3 p-4" aria-busy="true">
            <Skeleton className="h-5 w-1/2" />
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
        ) : preview.isError ? (
          <ErrorState message={describeError(preview.error)} onRetry={() => preview.refetch()} />
        ) : isPdf && tab === "original" ? (
          <iframe
            key={target?.page ?? 0}
            title={`${doc?.filename} (original)`}
            src={`${config.apiBaseUrl}/sources/${documentId}/file#page=${target?.page ?? 1}`}
            className="h-full min-h-[480px] w-full bg-surface"
          />
        ) : (
          <ol className="space-y-3 p-4" aria-label="Extracted text">
            {preview.data.chunks.map((chunk) => {
              const highlighted = target?.chunkId === chunk.id;
              return (
                <li
                  key={chunk.id}
                  ref={highlighted ? (el) => void (highlightRef.current = el) : undefined}
                  data-highlighted={highlighted || undefined}
                  className={cn(
                    "rounded-xl border p-4 text-sm leading-relaxed",
                    highlighted ? "border-accent bg-highlight" : "border-border bg-surface",
                  )}
                >
                  <p className="mb-1.5 flex items-center gap-1.5 text-xs text-muted">
                    <FileText className="h-3 w-3" aria-hidden />
                    {chunk.section_title ?? `Passage ${chunk.chunk_index + 1}`}
                    {chunk.page_number != null && ` · page ${chunk.page_number}`}
                  </p>
                  <p className="whitespace-pre-wrap">{chunk.content}</p>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </section>
  );
}

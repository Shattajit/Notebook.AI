"use client";

import { ArrowLeft, BookOpenText, FileText, MessagesSquare, Pencil } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorState, Skeleton } from "@/components/ui/skeleton";
import { ApiError, describeError } from "@/lib/api/client";
import { cn } from "@/lib/utils";
import type { CitationTarget } from "@/features/citations/citations";
import { ChatPanel } from "@/features/conversations/chat-panel";
import { DocumentViewer } from "@/features/document-viewer/document-viewer";
import { useInspector } from "@/features/inspector/context";
import { InspectorPanel, InspectorToggle } from "@/features/inspector/panel";
import { isInProgress, useSources } from "@/features/sources/hooks";
import { SourcesPanel } from "@/features/sources/sources-panel";
import { useNotebook } from "./hooks";
import { NotebookDialog } from "./notebook-dialogs";

type MobileTab = "sources" | "main" | "chat";

const TABS: { id: MobileTab; label: string; icon: typeof FileText }[] = [
  { id: "sources", label: "Sources", icon: FileText },
  { id: "main", label: "Notebook", icon: BookOpenText },
  { id: "chat", label: "Chat", icon: MessagesSquare },
];

function Overview({ title, description, ready, total }: { title: string; description: string | null; ready: number; total: number }) {
  return (
    <div className="mx-auto max-w-xl p-6">
      <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
      {description && <p className="mt-2 text-sm text-muted">{description}</p>}
      <dl className="mt-6 grid grid-cols-2 gap-3">
        <div className="rounded-xl border border-border bg-surface p-4">
          <dt className="text-xs text-muted">Sources</dt>
          <dd className="mt-1 text-2xl font-semibold">{total}</dd>
        </div>
        <div className="rounded-xl border border-border bg-surface p-4">
          <dt className="text-xs text-muted">Ready to ask</dt>
          <dd className="mt-1 text-2xl font-semibold">{ready}</dd>
        </div>
      </dl>
      <ol className="mt-6 space-y-2 text-sm text-muted">
        <li>1. Add documents in the Sources panel.</li>
        <li>2. Wait until each one shows “Ready”.</li>
        <li>3. Ask questions in the chat. Click a citation to see the exact passage.</li>
      </ol>
    </div>
  );
}

export function NotebookWorkspace({ id }: { id: string }) {
  const notebook = useNotebook(id);
  const sources = useSources(id);
  const inspector = useInspector();
  const [target, setTarget] = useState<{ documentId: string; citation: CitationTarget | null } | null>(null);
  const [tab, setTab] = useState<MobileTab>("main");
  const [renaming, setRenaming] = useState(false);

  if (notebook.isPending) {
    return (
      <div className="mx-auto max-w-6xl space-y-4 p-6" aria-busy="true" aria-label="Loading notebook">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-96" />
      </div>
    );
  }
  if (notebook.isError) {
    const notFound = notebook.error instanceof ApiError && notebook.error.status === 404;
    return (
      <div className="mx-auto max-w-md p-10 text-center">
        <ErrorState
          message={notFound ? "This notebook doesn’t exist or you don’t have access to it." : describeError(notebook.error)}
          onRetry={notFound ? undefined : () => notebook.refetch()}
        />
        <Link href="/" className="text-sm font-medium text-accent underline">
          Back to your notebooks
        </Link>
      </div>
    );
  }

  const nb = notebook.data;
  const docs = sources.data ?? [];
  const ready = docs.filter((d) => d.processing_status === "COMPLETED").length;
  const processing = docs.some(isInProgress);

  function open(documentId: string, citation: CitationTarget | null) {
    setTarget({ documentId, citation });
    inspector.setShowing(false);
    setTab("main");
  }

  const watching = inspector.on && inspector.showing && (inspector.askRun !== null || inspector.ingestRun !== null);

  return (
    <div className="mx-auto flex h-[calc(100vh-3.5rem)] max-w-[1600px] flex-col">
      <div className="flex items-center gap-2 border-b border-border px-4 py-2.5">
        <Link href="/" aria-label="Back to notebooks" className="rounded-lg p-1.5 text-muted hover:bg-surface-2 hover:text-fg">
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <h1 className="min-w-0 truncate text-base font-semibold" data-testid="notebook-title">
          {nb.title}
        </h1>
        <Button variant="ghost" size="icon" onClick={() => setRenaming(true)} aria-label="Rename notebook">
          <Pencil className="h-4 w-4" />
        </Button>
        <InspectorToggle />
      </div>

      <div role="tablist" aria-label="Workspace sections" className="grid grid-cols-3 border-b border-border lg:hidden">
        {TABS.map(({ id: tabId, label, icon: Icon }) => (
          <button
            key={tabId}
            role="tab"
            type="button"
            aria-selected={tab === tabId}
            onClick={() => setTab(tabId)}
            className={cn(
              "flex items-center justify-center gap-1.5 py-2.5 text-sm font-medium",
              tab === tabId ? "border-b-2 border-accent text-fg" : "text-muted",
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {label}
          </button>
        ))}
      </div>

      <div className="grid min-h-0 flex-1 lg:grid-cols-[300px_minmax(0,1fr)_420px]">
        <div className={cn("min-h-0 border-border lg:block lg:border-r", tab === "sources" ? "block" : "hidden")}>
          <SourcesPanel
            notebookId={id}
            selectedId={target?.documentId ?? null}
            onOpen={(doc) => open(doc.id, null)}
            onRemoved={(removed) => setTarget((t) => (t?.documentId === removed ? null : t))}
          />
        </div>
        <div className={cn("min-h-0 overflow-y-auto lg:block", tab === "main" ? "block" : "hidden")}>
          {watching ? (
            <InspectorPanel />
          ) : target ? (
            <DocumentViewer
              key={`${target.documentId}:${target.citation?.chunkId ?? ""}:${target.citation?.page ?? ""}`}
              documentId={target.documentId}
              target={target.citation}
              onClose={() => setTarget(null)}
            />
          ) : (
            <Overview title={nb.title} description={nb.description} ready={ready} total={docs.length} />
          )}
        </div>
        <div className={cn("min-h-0 border-border bg-bg lg:block lg:border-l", tab === "chat" ? "block" : "hidden")}>
          <ChatPanel
            notebookId={id}
            canAsk={ready > 0}
            sourcesProcessing={processing}
            onOpenCitation={(t) => open(t.documentId, t)}
          />
        </div>
      </div>

      <NotebookDialog open={renaming} notebook={nb} onClose={() => setRenaming(false)} />
    </div>
  );
}

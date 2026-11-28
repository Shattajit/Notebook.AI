"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Loader2,
  RotateCw,
  Trash2,
  Upload,
  Workflow,
  X,
} from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { config } from "@/config/env";
import { useInspector } from "@/features/inspector/context";
import { describeError } from "@/lib/api/client";
import { cn, formatBytes } from "@/lib/utils";
import type { SourceDocument } from "@/types/api";
import { uploadSource, validateFile } from "./api";
import { refreshSources, useDeleteSource, useRetrySource, useSources } from "./hooks";

interface UploadItem {
  key: number;
  name: string;
  progress: number;
  error?: string;
}

function StatusBadge({ doc }: { doc: SourceDocument }) {
  switch (doc.processing_status) {
    case "COMPLETED":
      return (
        <span className="inline-flex items-center gap-1 text-xs text-success">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> Ready
        </span>
      );
    case "FAILED":
      return (
        <span className="inline-flex items-center gap-1 text-xs text-danger">
          <AlertTriangle className="h-3.5 w-3.5" aria-hidden /> Failed
        </span>
      );
    case "PROCESSING":
      return (
        <span className="inline-flex items-center gap-1 text-xs text-warn">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> Processing
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1 text-xs text-muted">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> Queued
        </span>
      );
  }
}

interface Props {
  notebookId: string;
  selectedId: string | null;
  onOpen: (doc: SourceDocument) => void;
  onRemoved: (id: string) => void;
}

export function SourcesPanel({ notebookId, selectedId, onOpen, onRemoved }: Props) {
  const toast = useToast();
  const inspector = useInspector();
  const qc = useQueryClient();
  const sources = useSources(notebookId);
  const remove = useDeleteSource(notebookId);
  const retry = useRetrySource(notebookId);
  const inputRef = useRef<HTMLInputElement>(null);
  const counter = useRef(0);
  const [uploads, setUploads] = useState<UploadItem[]>([]);
  const [dragging, setDragging] = useState(false);
  const [deleting, setDeleting] = useState<SourceDocument | null>(null);

  function patchUpload(key: number, patch: Partial<UploadItem>) {
    setUploads((cur) => cur.map((u) => (u.key === key ? { ...u, ...patch } : u)));
  }

  async function addFiles(files: FileList | File[]) {
    for (const file of Array.from(files)) {
      const problem = validateFile(file);
      if (problem) {
        toast.error(problem);
        continue;
      }
      const key = ++counter.current;
      setUploads((cur) => [...cur, { key, name: file.name, progress: 0 }]);
      try {
        const created = await uploadSource(notebookId, file, (p) => patchUpload(key, { progress: p }));
        if (inspector.on) inspector.startIngest(created.id, created.filename);
        setUploads((cur) => cur.filter((u) => u.key !== key));
        await refreshSources(qc, notebookId);
      } catch (error) {
        patchUpload(key, { error: describeError(error) });
      }
    }
  }

  async function confirmDelete() {
    if (!deleting) return;
    try {
      await remove.mutateAsync(deleting.id);
      onRemoved(deleting.id);
      toast.success(`Removed ${deleting.filename}`);
      setDeleting(null);
    } catch (error) {
      toast.error(describeError(error));
    }
  }

  async function retrySource(doc: SourceDocument) {
    try {
      await retry.mutateAsync(doc.id);
      toast.info(`Retrying ${doc.filename}`);
    } catch (error) {
      toast.error(describeError(error));
    }
  }

  const items = sources.data ?? [];

  return (
    <section aria-label="Sources" className="flex h-full min-h-0 flex-col">
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <h2 className="text-sm font-semibold">Sources</h2>
        <Button size="sm" onClick={() => inputRef.current?.click()}>
          <Upload className="h-3.5 w-3.5" aria-hidden />
          Add source
        </Button>
        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          data-testid="source-input"
          accept={config.allowedExtensions.map((e) => `.${e}`).join(",")}
          onChange={(e) => {
            if (e.target.files) void addFiles(e.target.files);
            e.target.value = ""; // allow re-selecting the same file
          }}
        />
      </div>

      <div
        className={cn("min-h-0 flex-1 overflow-y-auto p-3", dragging && "bg-accent-soft")}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          void addFiles(e.dataTransfer.files);
        }}
      >
        {uploads.length > 0 && (
          <ul className="mb-3 space-y-2" aria-label="Uploads in progress">
            {uploads.map((u) => (
              <li key={u.key} className="rounded-lg border border-border bg-surface p-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate">{u.name}</span>
                  {u.error ? (
                    <button
                      type="button"
                      aria-label={`Dismiss failed upload ${u.name}`}
                      onClick={() => setUploads((cur) => cur.filter((x) => x.key !== u.key))}
                      className="text-muted hover:text-fg"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  ) : (
                    <span className="text-xs text-muted">{Math.round(u.progress * 100)}%</span>
                  )}
                </div>
                {u.error ? (
                  <p role="alert" className="mt-1 text-xs text-danger">
                    {u.error}
                  </p>
                ) : (
                  <div
                    role="progressbar"
                    aria-label={`Uploading ${u.name}`}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={Math.round(u.progress * 100)}
                    className="mt-2 h-1.5 overflow-hidden rounded-full bg-surface-2"
                  >
                    <div className="h-full bg-accent transition-all" style={{ width: `${u.progress * 100}%` }} />
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}

        {sources.isPending ? (
          <div className="space-y-2" aria-busy="true" aria-label="Loading sources">
            <Skeleton className="h-16" />
            <Skeleton className="h-16" />
          </div>
        ) : sources.isError ? (
          <ErrorState message={describeError(sources.error)} onRetry={() => sources.refetch()} />
        ) : items.length === 0 && uploads.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-6 w-6" />}
            title="No sources yet"
            description={`Add ${config.allowedExtensions.map((e) => e.toUpperCase()).join(", ")} files (up to ${config.maxUploadMb} MB). Drag and drop works too.`}
          />
        ) : (
          <ul className="space-y-2">
            {items.map((doc) => {
              const ready = doc.processing_status === "COMPLETED";
              return (
                <li
                  key={doc.id}
                  data-testid="source-item"
                  className={cn(
                    "rounded-xl border bg-surface p-3 transition-colors",
                    selectedId === doc.id ? "border-accent" : "border-border",
                  )}
                >
                  <div className="flex items-start gap-2">
                    <FileText className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden />
                    <div className="min-w-0 flex-1">
                      {ready ? (
                        <button
                          type="button"
                          onClick={() => onOpen(doc)}
                          className="block max-w-full truncate text-left text-sm font-medium hover:underline"
                          title={doc.filename}
                        >
                          {doc.filename}
                        </button>
                      ) : (
                        <p className="truncate text-sm font-medium" title={doc.filename}>
                          {doc.filename}
                        </p>
                      )}
                      <p className="mt-0.5 flex items-center gap-2 text-xs text-muted">
                        <span>{formatBytes(doc.file_size)}</span>
                        {doc.page_count != null && <span>{doc.page_count} pages</span>}
                        <StatusBadge doc={doc} />
                      </p>
                      {doc.processing_status === "FAILED" && doc.processing_error && (
                        <p className="mt-1 text-xs text-danger">{doc.processing_error}</p>
                      )}
                    </div>
                    <div className="flex shrink-0">
                      {inspector.on && ready && (
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-7 w-7"
                          onClick={() => inspector.startIngest(doc.id, doc.filename)}
                          aria-label={`Watch how ${doc.filename} was processed`}
                          title="Watch how this file was processed"
                        >
                          <Workflow className="h-3.5 w-3.5" />
                        </Button>
                      )}
                      {doc.processing_status === "FAILED" && (
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-7 w-7"
                          onClick={() => retrySource(doc)}
                          aria-label={`Retry ${doc.filename}`}
                        >
                          <RotateCw className="h-3.5 w-3.5" />
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-7 w-7"
                        onClick={() => setDeleting(doc)}
                        aria-label={`Remove ${doc.filename}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <ConfirmDialog
        open={!!deleting}
        title="Remove this source?"
        description={`“${deleting?.filename ?? ""}” will be removed from the notebook. Existing answers stay, but citations to it are removed.`}
        confirmLabel="Remove source"
        loading={remove.isPending}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </section>
  );
}

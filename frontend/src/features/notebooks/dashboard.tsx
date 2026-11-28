"use client";

import { FileText, NotebookPen, Pencil, Plus, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { describeError } from "@/lib/api/client";
import { formatRelative } from "@/lib/utils";
import type { Notebook } from "@/types/api";
import { useDeleteNotebook, useNotebooks } from "./hooks";
import { NotebookDialog } from "./notebook-dialogs";

const SEARCH_DEBOUNCE_MS = 250;

function useDebounced<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(id);
  }, [value, delay]);
  return debounced;
}

function NotebookCard({
  notebook,
  onRename,
  onDelete,
}: {
  notebook: Notebook;
  onRename: () => void;
  onDelete: () => void;
}) {
  return (
    <li className="group relative rounded-2xl border border-border bg-surface transition-shadow hover:shadow-md">
      <Link
        href={`/notebooks/${notebook.id}`}
        className="block rounded-2xl p-5 pb-14 focus-visible:outline-offset-0"
        aria-label={`Open notebook ${notebook.title}`}
      >
        <h3 className="line-clamp-2 text-base font-semibold leading-snug">{notebook.title}</h3>
        <p className="mt-1.5 line-clamp-2 min-h-10 text-sm text-muted">
          {notebook.description || "No description"}
        </p>
      </Link>
      <div className="absolute inset-x-0 bottom-0 flex items-center justify-between px-5 pb-4 text-xs text-muted">
        <span className="flex items-center gap-1.5">
          <FileText className="h-3.5 w-3.5" aria-hidden />
          {notebook.source_count} {notebook.source_count === 1 ? "source" : "sources"}
          <span aria-hidden>·</span>
          {formatRelative(notebook.updated_at)}
        </span>
        <span className="flex gap-0.5">
          <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onRename} aria-label={`Rename ${notebook.title}`}>
            <Pencil className="h-3.5 w-3.5" />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onDelete} aria-label={`Delete ${notebook.title}`}>
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </span>
      </div>
    </li>
  );
}

export function Dashboard() {
  const router = useRouter();
  const toast = useToast();
  const [search, setSearch] = useState("");
  const query = useDebounced(search, SEARCH_DEBOUNCE_MS);
  const notebooks = useNotebooks(query);
  const remove = useDeleteNotebook();
  const [creating, setCreating] = useState(false);
  const [renaming, setRenaming] = useState<Notebook | null>(null);
  const [deleting, setDeleting] = useState<Notebook | null>(null);

  async function confirmDelete() {
    if (!deleting) return;
    try {
      await remove.mutateAsync(deleting.id);
      toast.success(`Deleted “${deleting.title}”`);
      setDeleting(null);
    } catch (error) {
      toast.error(describeError(error));
    }
  }

  const items = notebooks.data ?? [];
  const isSearching = query.trim().length > 0;

  return (
    <main className="mx-auto max-w-6xl px-4 py-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Your notebooks</h1>
          <p className="text-sm text-muted">Most recently updated first.</p>
        </div>
        <Button onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" aria-hidden />
          New notebook
        </Button>
      </div>

      <div className="relative mb-6 max-w-md">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search notebooks"
          aria-label="Search notebooks"
          className="h-10 w-full rounded-lg border border-border bg-surface pl-9 pr-3 text-sm placeholder:text-muted focus-visible:border-accent"
        />
      </div>

      {notebooks.isPending ? (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading notebooks">
          {[0, 1, 2].map((i) => (
            <li key={i}>
              <Skeleton className="h-36" />
            </li>
          ))}
        </ul>
      ) : notebooks.isError ? (
        <ErrorState message={describeError(notebooks.error)} onRetry={() => notebooks.refetch()} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<NotebookPen className="h-6 w-6" />}
          title={isSearching ? "No notebooks match your search" : "Create your first notebook"}
          description={
            isSearching
              ? "Try a different word, or clear the search."
              : "A notebook holds the documents you want to ask questions about."
          }
          action={
            !isSearching && (
              <Button onClick={() => setCreating(true)}>
                <Plus className="h-4 w-4" aria-hidden />
                New notebook
              </Button>
            )
          }
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((notebook) => (
            <NotebookCard
              key={notebook.id}
              notebook={notebook}
              onRename={() => setRenaming(notebook)}
              onDelete={() => setDeleting(notebook)}
            />
          ))}
        </ul>
      )}

      <NotebookDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(nb) => router.push(`/notebooks/${nb.id}`)}
      />
      <NotebookDialog open={!!renaming} notebook={renaming ?? undefined} onClose={() => setRenaming(null)} />
      <ConfirmDialog
        open={!!deleting}
        title="Delete this notebook?"
        description={`“${deleting?.title ?? ""}” and all of its sources and conversations will be permanently deleted.`}
        confirmLabel="Delete notebook"
        loading={remove.isPending}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </main>
  );
}

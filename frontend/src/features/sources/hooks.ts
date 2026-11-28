"use client";

import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { DocumentPreview, SourceDocument } from "@/types/api";

export const sourcesKey = (notebookId: string) => ["sources", notebookId] as const;
const IN_PROGRESS = new Set(["UPLOADED", "QUEUED", "PROCESSING"]);
const POLL_MS = 2000;

export const isInProgress = (doc: SourceDocument) => IN_PROGRESS.has(doc.processing_status);

export function useSources(notebookId: string) {
  return useQuery({
    queryKey: sourcesKey(notebookId),
    queryFn: () => api.get<SourceDocument[]>(`/notebooks/${notebookId}/sources`),
    // Poll only while something is still being processed.
    refetchInterval: (query) => (query.state.data?.some(isInProgress) ? POLL_MS : false),
  });
}

export function refreshSources(qc: QueryClient, notebookId: string) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: sourcesKey(notebookId) }),
    qc.invalidateQueries({ queryKey: ["notebook", notebookId] }),
    qc.invalidateQueries({ queryKey: ["notebooks"] }),
  ]);
}

export function useDeleteSource(notebookId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.delete(`/sources/${id}`),
    onSuccess: (_d, id) => {
      qc.removeQueries({ queryKey: ["preview", id] });
      return refreshSources(qc, notebookId);
    },
  });
}

export function useRetrySource(notebookId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.post<SourceDocument>(`/sources/${id}/retry`),
    onSuccess: () => refreshSources(qc, notebookId),
  });
}

export function usePreview(documentId: string | null) {
  return useQuery({
    queryKey: ["preview", documentId],
    queryFn: () => api.get<DocumentPreview>(`/sources/${documentId}/preview`),
    enabled: !!documentId,
    staleTime: 5 * 60_000,
  });
}

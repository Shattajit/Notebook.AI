"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { Notebook } from "@/types/api";

export const notebooksKey = (q = "") => ["notebooks", q] as const;
export const notebookKey = (id: string) => ["notebook", id] as const;

export function useNotebooks(query: string) {
  return useQuery({
    queryKey: notebooksKey(query),
    queryFn: () =>
      api.get<Notebook[]>(`/notebooks${query.trim() ? `?q=${encodeURIComponent(query.trim())}` : ""}`),
    placeholderData: (previous) => previous, // keep the list on screen while a search loads
  });
}

export function useNotebook(id: string) {
  return useQuery({ queryKey: notebookKey(id), queryFn: () => api.get<Notebook>(`/notebooks/${id}`) });
}

export function useCreateNotebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { title: string; description?: string | null }) => api.post<Notebook>("/notebooks", v),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notebooks"] }),
  });
}

export function useUpdateNotebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...values }: { id: string; title?: string; description?: string | null }) =>
      api.patch<Notebook>(`/notebooks/${id}`, values),
    onSuccess: (notebook) => {
      qc.setQueryData(notebookKey(notebook.id), notebook);
      return qc.invalidateQueries({ queryKey: ["notebooks"] });
    },
  });
}

export function useDeleteNotebook() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.delete(`/notebooks/${id}`),
    onSuccess: (_data, id) => {
      qc.removeQueries({ queryKey: notebookKey(id) });
      return qc.invalidateQueries({ queryKey: ["notebooks"] });
    },
  });
}

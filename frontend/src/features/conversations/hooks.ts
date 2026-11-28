"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { Conversation, Message } from "@/types/api";

export const conversationsKey = (notebookId: string) => ["conversations", notebookId] as const;
export const messagesKey = (conversationId: string | null) => ["messages", conversationId] as const;

export function useConversations(notebookId: string) {
  return useQuery({
    queryKey: conversationsKey(notebookId),
    queryFn: () => api.get<Conversation[]>(`/notebooks/${notebookId}/conversations`),
  });
}

export function useMessages(conversationId: string | null) {
  return useQuery({
    queryKey: messagesKey(conversationId),
    queryFn: () => api.get<Message[]>(`/conversations/${conversationId}/messages`),
    enabled: !!conversationId,
  });
}

export function useCreateConversation(notebookId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<Conversation>(`/notebooks/${notebookId}/conversations`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: conversationsKey(notebookId) }),
  });
}

export function useDeleteConversation(notebookId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.delete(`/conversations/${id}`),
    onSuccess: (_d, id) => {
      qc.removeQueries({ queryKey: messagesKey(id) });
      return qc.invalidateQueries({ queryKey: conversationsKey(notebookId) });
    },
  });
}

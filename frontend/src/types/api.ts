export interface User {
  id: string;
  email: string;
  display_name: string;
}

export interface Notebook {
  id: string;
  title: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  source_count: number;
}

export type DocumentStatus = "UPLOADED" | "QUEUED" | "PROCESSING" | "COMPLETED" | "FAILED";

export interface SourceDocument {
  id: string;
  notebook_id: string;
  filename: string;
  mime_type: string;
  file_size: number;
  processing_status: DocumentStatus;
  processing_error: string | null;
  page_count: number | null;
  created_at: string;
  updated_at: string;
}

export interface PreviewChunk {
  id: string;
  chunk_index: number;
  page_number: number | null;
  section_title: string | null;
  content: string;
}

export interface DocumentPreview {
  document: SourceDocument;
  chunks: PreviewChunk[];
}

export interface Conversation {
  id: string;
  notebook_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  id: string;
  label: number;
  document_id: string;
  document_name: string;
  chunk_id: string | null;
  page_number: number | null;
  quoted_text: string;
  source_position: number | null;
}

export type MessageStatus = "streaming" | "completed" | "failed";

export interface Message {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  status: MessageStatus;
  error: string | null;
  created_at: string;
  citations: Citation[];
}

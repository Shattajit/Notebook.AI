/** Shapes of the pipeline-inspector data produced by the backend (see backend ... domain/trace.py). */

export interface PublicConfig {
  pipeline_inspector_enabled: boolean;
}

export interface IngestionChunk {
  index: number;
  page: number | null;
  section: string | null;
  tokens: number;
  text: string;
  vector_preview: number[];
}

export interface IngestionTrace {
  version: number;
  extract: { page_count: number | null; blocks: number; characters: number; ms: number };
  chunking: { max_tokens: number; overlap_tokens: number; count: number; ms: number };
  embedding: { model: string; dimensions: number; batch_size: number; batches: number; ms: number };
  chunks: IngestionChunk[];
  chunks_total: number;
  store: { rows: number; ms: number };
}

interface Located {
  document: string;
  page: number | null;
  snippet: string;
}

export interface VectorHit extends Located {
  rank: number;
  similarity: number;
}

export interface KeywordHit extends Located {
  rank: number;
}

export interface FusionRow extends Located {
  rank: number;
  score: number;
  vector_rank: number | null;
  keyword_rank: number | null;
  similarity: number | null;
  kept: boolean;
}

export interface PromptSource {
  number: number;
  document: string;
  page: number | null;
  text: string;
  removed_instructions: boolean;
  tokens: number;
}

export interface CitationLink {
  number: number;
  document: string;
  page: number | null;
  answer_sentence: string;
  quote: string;
  shared_terms: string[];
}

export type TraceEvent =
  | { stage: "embed_question"; model: string; dimensions: number; preview: number[]; ms: number }
  | { stage: "vector_search"; items: VectorHit[]; candidates: number }
  | { stage: "keyword_search"; terms: string[]; total_hits: number; hits: KeywordHit[] }
  | { stage: "fusion"; k: number; kept: number; ranking: FusionRow[] }
  | { stage: "threshold"; best_similarity: number; minimum: number; passed: boolean }
  | {
      stage: "prompt";
      model: string;
      system: string;
      history_count: number;
      sources: PromptSource[];
      user_message: string;
      source_tokens: number;
      context_max_tokens: number;
      num_ctx: number;
    }
  | { stage: "first_token"; ms: number }
  | { stage: "generation_done"; ms: number; characters: number }
  | { stage: "citations"; written: number[]; removed: number[]; links: CitationLink[] };

export interface AskRun {
  id: number;
  question: string;
  events: TraceEvent[];
  answer: string;
  done: boolean;
}

export interface IngestRun {
  id: number;
  documentId: string;
  filename: string;
}

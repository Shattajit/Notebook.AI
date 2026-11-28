"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, FileText, Loader2, TriangleAlert } from "lucide-react";
import { ApiError, api } from "@/lib/api/client";
import type { SourceDocument } from "@/types/api";
import { useInspector } from "./context";
import { Chip, Connector, Controls, Done, NumberStrip, Stage, STEP_MS, usePaced } from "./primitives";
import type { IngestionTrace } from "./types";

const IN_PROGRESS = new Set(["UPLOADED", "QUEUED", "PROCESSING"]);
const SHOWN_CHUNKS = 10;
const SHOWN_EMBEDDINGS = 5;
const SHOWN_ROWS = 8;

function Status({ doc }: { doc: SourceDocument | undefined }) {
  if (!doc) return <Chip>checking…</Chip>;
  switch (doc.processing_status) {
    case "COMPLETED":
      return (
        <Chip tone="good">
          <CheckCircle2 className="h-3 w-3" aria-hidden /> done
        </Chip>
      );
    case "FAILED":
      return (
        <Chip tone="bad">
          <TriangleAlert className="h-3 w-3" aria-hidden /> failed
        </Chip>
      );
    case "PROCESSING":
      return (
        <Chip tone="warn">
          <Loader2 className="h-3 w-3 animate-spin" aria-hidden /> the worker is processing it
        </Chip>
      );
    default:
      return (
        <Chip>
          <Loader2 className="h-3 w-3 animate-spin" aria-hidden /> waiting in the queue
        </Chip>
      );
  }
}

function Steps({ trace, filename }: { trace: IngestionTrace; filename: string }) {
  const { speed, replayKey } = useInspector();
  const visible = usePaced(4, STEP_MS / speed, replayKey);
  const pages = trace.extract.page_count;
  const shownChunks = trace.chunks.slice(0, SHOWN_CHUNKS);
  const embedded = trace.chunks.slice(0, SHOWN_EMBEDDINGS);
  const rows = trace.chunks.slice(0, SHOWN_ROWS);

  return (
    <>
      {visible >= 1 && (
        <div key={`read-${replayKey}`}>
          <Connector />
          <Stage
            n={2}
            title="Reading the text"
            plain="The worker pulls the text out of the file and remembers which page each part came from. No AI is involved yet."
          >
            {pages ? (
              <div className="mb-2 flex flex-wrap gap-1" aria-label={`${pages} pages`}>
                {Array.from({ length: Math.min(pages, 40) }, (_, i) => (
                  <span key={i} className="anim-pop flex h-8 w-6 items-center justify-center rounded-sm border border-border bg-bg text-[9px] text-muted" style={{ ["--d" as string]: `${i * 60}ms` }}>
                    {i + 1}
                  </span>
                ))}
                {pages > 40 && <span className="self-center text-[11px] text-muted">+{pages - 40} more</span>}
              </div>
            ) : (
              <p className="mb-2 flex items-center gap-1.5 text-xs text-muted">
                <FileText className="h-3.5 w-3.5" aria-hidden /> {filename} has no pages, only text.
              </p>
            )}
            <p className="text-xs text-muted">
              {trace.extract.characters.toLocaleString()} characters in {trace.extract.blocks} paragraph blocks · {trace.extract.ms} ms
            </p>
          </Stage>
        </div>
      )}
      {visible >= 2 && (
        <div key={`cut-${replayKey}`}>
          <Connector />
          <Stage
            n={3}
            title="Cutting it into chunks"
            plain={`AI can only read a little at a time, so the text is cut into passages of up to ${trace.chunking.max_tokens} tokens (a token is about three quarters of a word). Neighbouring chunks overlap by ${trace.chunking.overlap_tokens} tokens so a sentence on a boundary is not lost.`}
          >
            <ul className="space-y-2">
              {shownChunks.map((chunk, i) => (
                <li key={chunk.index} className="anim-pop rounded-lg border border-border bg-bg p-2.5 text-xs" style={{ ["--d" as string]: `${i * 140}ms` }}>
                  <div className="mb-1 flex flex-wrap items-center gap-1.5">
                    <span className="rounded-full bg-accent-soft px-2 py-0.5 font-semibold text-accent">chunk {chunk.index + 1}</span>
                    {chunk.page && <Chip>page {chunk.page}</Chip>}
                    <Chip>{chunk.tokens} tokens</Chip>
                  </div>
                  <p className="line-clamp-3 text-muted">{chunk.text}</p>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-muted">
              {trace.chunks_total} chunk{trace.chunks_total === 1 ? "" : "s"} in total
              {trace.chunks_total > SHOWN_CHUNKS ? `, first ${SHOWN_CHUNKS} shown` : ""} · {trace.chunking.ms} ms
            </p>
          </Stage>
        </div>
      )}
      {visible >= 3 && (
        <div key={`embed-${replayKey}`}>
          <Connector />
          <Stage
            n={4}
            title="Turning each chunk into numbers"
            plain={`Now the embedding model (a small model, not the chatbot) reads each chunk and writes ${trace.embedding.dimensions} numbers that capture its meaning. Similar meaning gives similar numbers. This is what makes searching by meaning possible.`}
          >
            <ul className="space-y-3">
              {embedded.map((chunk, i) => (
                <li key={chunk.index} className="text-xs">
                  <p className="mb-1 line-clamp-1 font-medium" style={{ animationDelay: `${i * 300}ms` }}>
                    chunk {chunk.index + 1}: <span className="font-normal text-muted">{chunk.text}</span>
                  </p>
                  <NumberStrip values={chunk.vector_preview} total={trace.embedding.dimensions} label={`Numbers for chunk ${chunk.index + 1}`} />
                </li>
              ))}
            </ul>
            <p className="mt-2 text-[11px] text-muted">
              {trace.embedding.model} · {trace.embedding.batches} batch{trace.embedding.batches === 1 ? "" : "es"} of up to {trace.embedding.batch_size} · {trace.embedding.ms} ms
              {trace.chunks_total > SHOWN_EMBEDDINGS ? ` · first ${SHOWN_EMBEDDINGS} shown` : ""}
            </p>
          </Stage>
        </div>
      )}
      {visible >= 4 && (
        <div key={`store-${replayKey}`}>
          <Connector />
          <Stage
            n={5}
            title="Saved in the database"
            plain="Each chunk is stored with its text, page and numbers, plus a word index for exact-word search. Only then does the file become Ready, so half-processed data is never searched."
            tone="good"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-muted">
                  <tr>
                    <th className="pb-1 pr-2 font-medium">#</th>
                    <th className="pb-1 pr-2 font-medium">page</th>
                    <th className="pb-1 pr-2 font-medium">text</th>
                    <th className="pb-1 font-medium">numbers</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((chunk, i) => (
                    <tr key={chunk.index} className="anim-pop border-t border-border" style={{ ["--d" as string]: `${i * 120}ms` }}>
                      <td className="py-1.5 pr-2 font-mono">{chunk.index + 1}</td>
                      <td className="py-1.5 pr-2">{chunk.page ?? "—"}</td>
                      <td className="max-w-[14rem] truncate py-1.5 pr-2 text-muted">{chunk.text}</td>
                      <td className="py-1.5 font-mono text-muted">{trace.embedding.dimensions}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Done>
              {trace.store.rows} row{trace.store.rows === 1 ? "" : "s"} saved. The file is Ready.
            </Done>
          </Stage>
        </div>
      )}
    </>
  );
}

export function IngestView() {
  const { ingestRun } = useInspector();
  const id = ingestRun?.documentId ?? "";
  const doc = useQuery({
    queryKey: ["source", id],
    queryFn: () => api.get<SourceDocument>(`/sources/${id}`),
    enabled: !!id,
    refetchInterval: (query) => {
      const status = query.state.data?.processing_status;
      return status && !IN_PROGRESS.has(status) ? false : 1500;
    },
  });
  const completed = doc.data?.processing_status === "COMPLETED";
  const trace = useQuery({
    queryKey: ["trace", id],
    queryFn: () => api.get<IngestionTrace>(`/sources/${id}/trace`),
    enabled: completed,
    retry: false,
  });
  if (!ingestRun) return null;
  const missing = trace.error instanceof ApiError && trace.error.status === 404;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <Controls label={`Upload: ${ingestRun.filename}`} />
      <div className="min-h-0 flex-1 overflow-y-auto p-4" aria-live="polite">
        <div className="mx-auto max-w-2xl">
          <Stage
            n={1}
            title="File received"
            plain="The API checked the file (type, size, contents) and saved it. A separate background worker then picks it up from a queue, so uploading never freezes the page."
          >
            <Status doc={doc.data} />
            {doc.data?.processing_status === "FAILED" && doc.data.processing_error && (
              <p className="mt-2 text-xs text-danger">{doc.data.processing_error}</p>
            )}
          </Stage>
          {completed && trace.data && <Steps key={ingestRun.id} trace={trace.data} filename={ingestRun.filename} />}
          {completed && missing && (
            <>
              <Connector />
              <Stage
                n={2}
                title="No recording for this file"
                plain="It was processed before the inspector was switched on. Upload the file again to watch every step."
                tone="warn"
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

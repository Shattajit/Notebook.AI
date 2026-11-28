"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, FileText, Loader2, TriangleAlert } from "lucide-react";
import { ApiError, api } from "@/lib/api/client";
import type { SourceDocument } from "@/types/api";
import { useInspector } from "./context";
import { Chip, Done, NumberStrip, Stage } from "./primitives";
import { clip, TreeView, type TreeData, type TreeNode } from "./tree";
import type { IngestionChunk, IngestionTrace } from "./types";

const IN_PROGRESS = new Set(["UPLOADED", "QUEUED", "PROCESSING"]);
const SHOWN_CHUNKS = 6;
const SHOWN_ROWS = 8;

function statusText(doc: SourceDocument | undefined): string {
  switch (doc?.processing_status) {
    case "COMPLETED":
      return "done";
    case "FAILED":
      return "failed";
    case "PROCESSING":
      return "worker is processing";
    case undefined:
      return "checking…";
    default:
      return "waiting in the queue";
  }
}

function StatusChip({ doc }: { doc: SourceDocument | undefined }) {
  if (!doc) return <Chip>checking…</Chip>;
  if (doc.processing_status === "COMPLETED")
    return (
      <Chip tone="good">
        <CheckCircle2 className="h-3 w-3" aria-hidden /> done
      </Chip>
    );
  if (doc.processing_status === "FAILED")
    return (
      <Chip tone="bad">
        <TriangleAlert className="h-3 w-3" aria-hidden /> failed
      </Chip>
    );
  return (
    <Chip tone="warn">
      <Loader2 className="h-3 w-3 animate-spin" aria-hidden /> {statusText(doc)}
    </Chip>
  );
}

function ReceivedStage({ doc }: { doc: SourceDocument | undefined }) {
  return (
    <Stage
      n={1}
      title="File received"
      plain="The API checked the file (type, size, contents) and saved it. A separate background worker then picks it up from a queue, so uploading never freezes the page."
    >
      <StatusChip doc={doc} />
      {doc?.processing_status === "FAILED" && doc.processing_error && <p className="mt-2 text-xs text-danger">{doc.processing_error}</p>}
    </Stage>
  );
}

function ReadStage({ trace, filename }: { trace: IngestionTrace; filename: string }) {
  const pages = trace.extract.page_count;
  return (
    <Stage
      n={2}
      title="Reading the text"
      plain="The worker pulls the text out of the file and remembers which page each part came from. No AI is involved yet."
    >
      {pages ? (
        <div className="mb-2 flex flex-wrap gap-1" aria-label={`${pages} pages`}>
          {Array.from({ length: Math.min(pages, 40) }, (_, i) => (
            <span key={i} className="flex h-8 w-6 items-center justify-center rounded-sm border border-border bg-bg text-[9px] text-muted">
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
  );
}

function ChunkCard({ chunk }: { chunk: IngestionChunk }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-2.5 text-xs">
      <div className="mb-1 flex flex-wrap items-center gap-1.5">
        <span className="rounded-full bg-accent-soft px-2 py-0.5 font-semibold text-accent">chunk {chunk.index + 1}</span>
        {chunk.page && <Chip>page {chunk.page}</Chip>}
        <Chip>{chunk.tokens} tokens</Chip>
      </div>
      <p className="text-muted">{chunk.text}</p>
    </div>
  );
}

function CutStage({ trace }: { trace: IngestionTrace }) {
  return (
    <Stage
      n={3}
      title="Cutting it into chunks"
      plain={`AI can only read a little at a time, so the text is cut into passages of up to ${trace.chunking.max_tokens} tokens (a token is about three quarters of a word). Neighbouring chunks overlap by ${trace.chunking.overlap_tokens} tokens so a sentence on a boundary is not lost.`}
    >
      <p className="text-xs text-muted">
        {trace.chunks_total} chunk{trace.chunks_total === 1 ? "" : "s"} in total · {trace.chunking.ms} ms. Click a chunk in the tree to read it.
      </p>
    </Stage>
  );
}

function EmbedStage({ trace }: { trace: IngestionTrace }) {
  return (
    <Stage
      n={4}
      title="Turning each chunk into numbers"
      plain={`Now the embedding model (a small model, not the chatbot) reads each chunk and writes ${trace.embedding.dimensions} numbers that capture its meaning. Similar meaning gives similar numbers. This is what makes searching by meaning possible.`}
    >
      <p className="text-xs text-muted">
        {trace.embedding.model} · {trace.embedding.batches} batch{trace.embedding.batches === 1 ? "" : "es"} of up to {trace.embedding.batch_size} ·{" "}
        {trace.embedding.ms} ms. Click a numbers box in the tree to see its values.
      </p>
    </Stage>
  );
}

function StoreStage({ trace }: { trace: IngestionTrace }) {
  const rows = trace.chunks.slice(0, SHOWN_ROWS);
  return (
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
            {rows.map((chunk) => (
              <tr key={chunk.index} className="border-t border-border">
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
  );
}

function buildIngestTree(filename: string, doc: SourceDocument | undefined, trace: IngestionTrace | undefined): TreeData {
  const levels: TreeNode[][] = [
    [
      {
        id: "file",
        x: 0.5,
        label: clip(filename, 17),
        sub: statusText(doc),
        tone: doc?.processing_status === "FAILED" ? "bad" : "accent",
        detail: () => <ReceivedStage doc={doc} />,
      },
    ],
  ];
  const edges: [string, string][] = [];
  if (!trace) return { levels, edges };

  levels.push([
    {
      id: "read",
      x: 0.5,
      label: "Read the text",
      sub: trace.extract.page_count ? `${trace.extract.page_count} pages · ${trace.extract.characters} chars` : `${trace.extract.characters} characters`,
      detail: () => <ReadStage trace={trace} filename={filename} />,
    },
  ]);
  edges.push(["file", "read"]);

  const shown = trace.chunks.slice(0, SHOWN_CHUNKS);
  const more = trace.chunks_total - shown.length;
  const count = shown.length + (more > 0 ? 1 : 0);
  const xs = Array.from({ length: count }, (_, i) => (count === 1 ? 0.5 : 0.09 + (i * 0.82) / (count - 1)));

  const chunkNodes: TreeNode[] = shown.map((chunk, i) => ({
    id: `c${chunk.index}`,
    x: xs[i],
    label: `chunk ${chunk.index + 1}`,
    sub: `${chunk.page ? `page ${chunk.page} · ` : ""}${chunk.tokens} tokens`,
    tone: "accent",
    detail: () => (
      <div className="space-y-2">
        <CutStage trace={trace} />
        <ChunkCard chunk={chunk} />
      </div>
    ),
  }));
  if (more > 0) {
    chunkNodes.push({
      id: "cmore",
      x: xs[xs.length - 1],
      label: `+${more} more`,
      sub: "same steps for each",
      detail: () => <CutStage trace={trace} />,
    });
  }
  levels.push(chunkNodes);
  chunkNodes.forEach((n) => edges.push(["read", n.id]));

  const numberNodes: TreeNode[] = shown.map((chunk, i) => ({
    id: `n${chunk.index}`,
    x: xs[i],
    label: `${trace.embedding.dimensions} numbers`,
    sub: chunk.vector_preview
      .slice(0, 2)
      .map((v) => v.toFixed(2))
      .join(" ") + " …",
    tone: "good",
    detail: () => (
      <div className="space-y-2">
        <EmbedStage trace={trace} />
        <p className="text-xs font-medium">Numbers for chunk {chunk.index + 1}</p>
        <NumberStrip values={chunk.vector_preview} total={trace.embedding.dimensions} label={`Numbers for chunk ${chunk.index + 1}`} />
      </div>
    ),
  }));
  if (more > 0) numberNodes.push({ id: "nmore", x: xs[xs.length - 1], label: "…", sub: "more numbers", tone: "good", detail: () => <EmbedStage trace={trace} /> });
  levels.push(numberNodes);
  chunkNodes.forEach((c, i) => edges.push([c.id, numberNodes[i].id]));

  levels.push([
    {
      id: "db",
      x: 0.5,
      label: "Database table",
      sub: `${trace.store.rows} row${trace.store.rows === 1 ? "" : "s"} saved`,
      tone: "good",
      detail: () => <StoreStage trace={trace} />,
    },
  ]);
  numberNodes.forEach((n) => edges.push([n.id, "db"]));

  levels.push([
    {
      id: "ready",
      x: 0.5,
      label: "Ready to ask",
      sub: "searchable now",
      tone: "good",
      detail: () => <StoreStage trace={trace} />,
    },
  ]);
  edges.push(["db", "ready"]);
  return { levels, edges };
}

export function IngestView() {
  const { ingestRun, replayKey } = useInspector();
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
  const data = buildIngestTree(ingestRun.filename, doc.data, trace.data);
  if (completed && missing) {
    data.levels[0][0] = {
      ...data.levels[0][0],
      sub: "no recording",
      tone: "warn",
      detail: () => (
        <Stage
          n={1}
          title="No recording for this file"
          plain="It was processed before the inspector was switched on. Upload the file again to watch every step."
          tone="warn"
        />
      ),
    };
  }
  return <TreeView title={`Upload: ${ingestRun.filename}`} data={data} restartKey={replayKey} />;
}

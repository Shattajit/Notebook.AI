"use client";

import { Fragment, type ReactNode } from "react";
import type { Citation } from "@/types/api";

/** Where a citation points: enough to open the document at the cited place. */
export interface CitationTarget {
  documentId: string;
  chunkId: string | null;
  page: number | null;
  quote: string;
  label?: number;
}

export function toTarget(c: Citation): CitationTarget {
  return {
    documentId: c.document_id,
    chunkId: c.chunk_id,
    page: c.page_number,
    quote: c.quoted_text,
    label: c.label,
  };
}

const MARKER = /\[(\d+(?:\s*,\s*\d+)*)\]/g;

export function CitationChip({ citation, onOpen }: { citation: Citation; onOpen: (t: CitationTarget) => void }) {
  const where = citation.page_number != null ? `, page ${citation.page_number}` : "";
  return (
    <button
      type="button"
      onClick={() => onOpen(toTarget(citation))}
      title={`${citation.document_name}${where}`}
      aria-label={`Open source ${citation.label}: ${citation.document_name}${where}`}
      className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-accent-soft px-1 align-baseline text-xs font-semibold text-accent hover:bg-accent hover:text-accent-fg"
    >
      {citation.label}
    </button>
  );
}

/** Turns "[1]" / "[1, 2]" markers in an answer into clickable chips for known citations. */
export function renderWithCitations(
  text: string,
  citations: Citation[],
  onOpen: (t: CitationTarget) => void,
): ReactNode[] {
  const byLabel = new Map(citations.map((c) => [c.label, c]));
  const nodes: ReactNode[] = [];
  let last = 0;
  let index = 0;
  for (const match of text.matchAll(MARKER)) {
    const start = match.index ?? 0;
    if (start > last) nodes.push(<Fragment key={`t${index}`}>{text.slice(last, start)}</Fragment>);
    const numbers = match[1].split(",").map((n) => Number(n.trim()));
    const known = numbers.map((n) => byLabel.get(n)).filter((c): c is Citation => !!c);
    if (known.length === 0) {
      nodes.push(<Fragment key={`m${index}`}>{match[0]}</Fragment>); // not a citation we know: leave as text
    } else {
      nodes.push(
        <Fragment key={`m${index}`}>
          {known.map((c) => (
            <CitationChip key={c.id} citation={c} onOpen={onOpen} />
          ))}
        </Fragment>,
      );
    }
    last = start + match[0].length;
    index += 1;
  }
  if (last < text.length) nodes.push(<Fragment key="tail">{text.slice(last)}</Fragment>);
  return nodes;
}

export function CitationList({ citations, onOpen }: { citations: Citation[]; onOpen: (t: CitationTarget) => void }) {
  if (citations.length === 0) return null;
  return (
    <ul aria-label="Sources used" className="mt-3 space-y-1.5 border-t border-border pt-3">
      {citations.map((c) => (
        <li key={c.id}>
          <button
            type="button"
            onClick={() => onOpen(toTarget(c))}
            className="group flex w-full items-start gap-2 rounded-lg p-1.5 text-left text-xs hover:bg-surface-2"
          >
            <span className="mt-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-accent-soft px-1 font-semibold text-accent">
              {c.label}
            </span>
            <span className="min-w-0">
              <span className="block truncate font-medium">
                {c.document_name}
                {c.page_number != null && <span className="font-normal text-muted"> · page {c.page_number}</span>}
              </span>
              <span className="line-clamp-2 text-muted">“{c.quoted_text}”</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

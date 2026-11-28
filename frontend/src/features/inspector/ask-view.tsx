"use client";

import { ArrowRight, Loader2 } from "lucide-react";
import { useMemo } from "react";
import { useInspector } from "./context";
import { Chip, Connector, Controls, Done, Highlight, Meter, NumberStrip, Stage, STEP_MS, usePaced } from "./primitives";
import type { AskRun, TraceEvent } from "./types";

type Card =
  | Exclude<TraceEvent, { stage: "first_token" } | { stage: "generation_done" }>
  | { stage: "generation" }
  | { stage: "refusal" };

function buildCards(events: TraceEvent[]): Card[] {
  const cards: Card[] = [];
  for (const event of events) {
    if (event.stage === "first_token" || event.stage === "generation_done") continue;
    cards.push(event);
    if (event.stage === "prompt") cards.push({ stage: "generation" });
    if (event.stage === "threshold" && !event.passed) cards.push({ stage: "refusal" });
  }
  return cards;
}

const where = (document: string, page: number | null) => (page ? `${document} · page ${page}` : document);

function Question({ run }: { run: AskRun }) {
  return <p className="rounded-xl bg-accent px-3 py-2 text-sm text-accent-fg">{run.question}</p>;
}

function Generation({ run }: { run: AskRun }) {
  const first = run.events.find((e) => e.stage === "first_token");
  const done = run.events.find((e) => e.stage === "generation_done");
  return (
    <div className="space-y-2">
      {!first && !run.answer && (
        <p role="status" className="flex items-center gap-2 text-xs text-muted">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> Reading the message… on a normal computer the first word can take a few seconds.
        </p>
      )}
      {first?.stage === "first_token" && <Chip tone="good">first word after {first.ms} ms</Chip>}
      {run.answer && (
        <p className="whitespace-pre-wrap rounded-xl border border-border bg-bg p-3 text-sm leading-relaxed" data-testid="inspector-answer">
          {run.answer}
          {!done && <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-accent align-middle" aria-hidden />}
        </p>
      )}
      {done?.stage === "generation_done" && <Done>Written in {(done.ms / 1000).toFixed(1)} s · {done.characters} characters</Done>}
    </div>
  );
}

function CardBody({ card, n, run }: { card: Card; n: number; run: AskRun }) {
  switch (card.stage) {
    case "embed_question":
      return (
        <Stage
          n={n}
          title="Your question becomes numbers"
          plain={`The same small model that read your files turns your question into ${card.dimensions} numbers that capture its meaning. Now the question can be compared with every saved chunk.`}
        >
          <div className="flex flex-wrap items-center gap-3">
            <div className="max-w-[16rem] flex-1">
              <Question run={run} />
            </div>
            <ArrowRight className="h-4 w-4 text-muted" aria-hidden />
            <div className="min-w-0 flex-[2]">
              <NumberStrip values={card.preview} total={card.dimensions} label="Question embedding" />
            </div>
          </div>
          <p className="mt-2 text-[11px] text-muted">
            {card.model} · {card.ms} ms
          </p>
        </Stage>
      );
    case "vector_search":
      return (
        <Stage
          n={n}
          title="Search 1: by meaning"
          plain={`The question's numbers are compared with the numbers of every saved chunk. The closer the meaning, the higher the score (0 to 1). The best ${card.items.length} of ${card.candidates} candidates are shown.`}
        >
          {card.items.length === 0 ? (
            <p className="text-xs text-muted">Nothing is saved in this notebook yet.</p>
          ) : (
            <ul className="space-y-2.5">
              {card.items.map((hit, i) => (
                <li key={hit.rank} className="anim-pop" style={{ ["--d" as string]: `${i * 120}ms` }}>
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-medium">
                      #{hit.rank} · {where(hit.document, hit.page)}
                    </span>
                    <span className="font-mono tabular-nums">{hit.similarity.toFixed(2)}</span>
                  </div>
                  <Meter value={hit.similarity} delay={i * 120} />
                  <p className="mt-1 line-clamp-2 text-xs text-muted">{hit.snippet}</p>
                </li>
              ))}
            </ul>
          )}
        </Stage>
      );
    case "keyword_search":
      return (
        <Stage
          n={n}
          title="Search 2: by exact words"
          plain="A classic word search runs too. It catches exact names and numbers that a meaning search can blur."
        >
          <div className="mb-2 flex flex-wrap gap-1.5">
            {card.terms.map((t, i) => (
              <span key={t} className="anim-pop rounded-full bg-accent-soft px-2 py-0.5 text-xs font-medium text-accent" style={{ ["--d" as string]: `${i * 90}ms` }}>
                {t}
              </span>
            ))}
          </div>
          {card.hits.length === 0 ? (
            <p className="text-xs text-muted">No chunk contains these words.</p>
          ) : (
            <ul className="space-y-2">
              {card.hits.map((hit, i) => (
                <li key={hit.rank} className="anim-pop text-xs" style={{ ["--d" as string]: `${300 + i * 120}ms` }}>
                  <span className="font-medium">
                    #{hit.rank} · {where(hit.document, hit.page)}
                  </span>
                  <p className="mt-0.5 line-clamp-2 text-muted">
                    <Highlight text={hit.snippet} terms={card.terms} />
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Stage>
      );
    case "fusion":
      return (
        <Stage
          n={n}
          title="Merge the two searches"
          plain={`Each search ranked the chunks its own way. Reciprocal rank fusion adds points for every good rank, so chunks that both searches liked rise to the top. The best ${card.kept} go forward.`}
        >
          <ul className="space-y-1.5">
            {card.ranking.map((row, i) => (
              <li
                key={row.rank}
                className={`anim-pop rounded-lg border px-2.5 py-2 text-xs ${row.kept ? "border-accent bg-accent-soft" : "border-border opacity-60"}`}
                style={{ ["--d" as string]: `${i * 110}ms` }}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium">
                    #{row.rank} · {where(row.document, row.page)}
                  </span>
                  <span className="flex flex-wrap items-center gap-1">
                    <Chip>{row.vector_rank ? `meaning #${row.vector_rank}` : "meaning —"}</Chip>
                    <Chip>{row.keyword_rank ? `words #${row.keyword_rank}` : "words —"}</Chip>
                    <Chip tone={row.kept ? "good" : "default"}>{row.kept ? "kept" : "cut"}</Chip>
                  </span>
                </div>
                <p className="mt-0.5 line-clamp-1 text-muted">{row.snippet}</p>
                <p className="mt-0.5 font-mono text-[11px] text-muted">score {row.score.toFixed(4)}</p>
              </li>
            ))}
          </ul>
        </Stage>
      );
    case "threshold":
      return (
        <Stage
          n={n}
          title="Is there enough evidence?"
          plain="If even the closest chunk is not close enough, the app refuses to answer instead of letting the AI guess."
          tone={card.passed ? "good" : "warn"}
        >
          <div className="mb-1 flex justify-between text-xs">
            <span>
              best match <b className="font-mono">{card.best_similarity.toFixed(2)}</b>
            </span>
            <span className="text-muted">minimum {card.minimum.toFixed(2)} (black line)</span>
          </div>
          <Meter value={card.best_similarity} marker={card.minimum} tone={card.passed ? "good" : "bad"} />
          <p className="mt-2">
            <Chip tone={card.passed ? "good" : "warn"}>{card.passed ? "Enough evidence, continue" : "Not enough evidence, stop"}</Chip>
          </p>
        </Stage>
      );
    case "refusal":
      return (
        <Stage
          n={n}
          title="No AI call is made"
          plain="The app answers with its fixed 'not enough information' message. The language model is never asked, so it cannot invent anything."
          tone="warn"
        >
          {run.answer && <p className="rounded-xl border border-border bg-bg p-3 text-sm">{run.answer}</p>}
        </Stage>
      );
    case "prompt":
      return (
        <Stage
          n={n}
          title="This is everything the AI receives"
          plain="The AI cannot open your files. It only sees this one message that we assemble: the rules, the chunks we picked (numbered), and your question."
        >
          <details className="mb-2 rounded-lg border border-border bg-bg p-2 text-xs">
            <summary className="cursor-pointer font-medium">Rules we give it (tap to read)</summary>
            <p className="mt-1.5 whitespace-pre-wrap text-muted">{card.system}</p>
          </details>
          <ul className="space-y-2">
            {card.sources.map((s, i) => (
              <li key={s.number} className="anim-pop rounded-lg border border-border bg-bg p-2.5 text-xs" style={{ ["--d" as string]: `${i * 120}ms` }}>
                <div className="mb-1 flex flex-wrap items-center gap-1.5">
                  <span className="rounded-full bg-accent-soft px-2 py-0.5 font-semibold text-accent">[{s.number}]</span>
                  <span className="font-medium">{where(s.document, s.page)}</span>
                  <span className="text-muted">{s.tokens} tokens</span>
                  {s.removed_instructions && <Chip tone="warn">instruction-like text removed</Chip>}
                </div>
                <p className="whitespace-pre-wrap text-muted">{s.text}</p>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">
            plus {card.history_count} earlier chat message{card.history_count === 1 ? "" : "s"}, then:
          </p>
          <p className="mt-1 rounded-lg bg-accent px-2.5 py-1.5 text-xs text-accent-fg">Question: {run.question}</p>
          <div className="mt-3">
            <div className="mb-1 flex justify-between text-[11px] text-muted">
              <span>source text sent</span>
              <span>
                {card.source_tokens} of {card.context_max_tokens} tokens allowed
              </span>
            </div>
            <Meter value={card.source_tokens / card.context_max_tokens} />
          </div>
        </Stage>
      );
    case "generation": {
      return (
        <Stage
          n={n}
          title="The AI writes the answer"
          plain="It reads the whole message above at once, then writes one word at a time, picking words that fit the sources. It does not search your files; it only reads what we sent."
        >
          <Generation run={run} />
        </Stage>
      );
    }
    case "citations":
      return (
        <Stage
          n={n}
          title="Checking the citations"
          plain="The backend checks that every [number] the AI wrote points to a chunk we really sent, then finds the sentence in that chunk that best matches the answer sentence. This is plain word matching, done after the AI finishes."
          tone="good"
        >
          {card.links.length === 0 && <p className="text-xs text-muted">The AI did not cite any source.</p>}
          <ul className="space-y-3">
            {card.links.map((link, i) => (
              <li key={link.number} className="anim-pop rounded-lg border border-border bg-bg p-2.5 text-xs" style={{ ["--d" as string]: `${i * 200}ms` }}>
                <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                  <span className="rounded-full bg-accent-soft px-2 py-0.5 font-semibold text-accent">[{link.number}]</span>
                  <span className="font-medium">{where(link.document, link.page)}</span>
                </div>
                <p className="text-muted">Answer said</p>
                <p className="mb-1.5">
                  <Highlight text={link.answer_sentence} terms={link.shared_terms} />
                </p>
                <p className="text-muted">Matched passage</p>
                <p>
                  <Highlight text={link.quote} terms={link.shared_terms} />
                </p>
              </li>
            ))}
          </ul>
          {card.removed.length > 0 && (
            <p className="mt-2 text-xs text-danger">
              Removed {card.removed.map((n) => `[${n}]`).join(", ")}: the AI cited a source number that does not exist.
            </p>
          )}
        </Stage>
      );
  }
}

export function AskView() {
  const { askRun, speed, replayKey } = useInspector();
  const cards = useMemo(() => (askRun ? buildCards(askRun.events) : []), [askRun]);
  const visible = usePaced(cards.length, STEP_MS / speed, replayKey);
  if (!askRun) return null;
  return (
    <div className="flex h-full min-h-0 flex-col">
      <Controls label={`Question: ${askRun.question}`} />
      <div className="min-h-0 flex-1 overflow-y-auto p-4" aria-live="polite">
        <div className="mx-auto max-w-2xl">
          {cards.length === 0 && (
            <p role="status" className="flex items-center gap-2 text-sm text-muted">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Waiting for the first step…
            </p>
          )}
          {cards.slice(0, visible).map((card, i) => (
            <div key={`${replayKey}-${card.stage}-${i}`}>
              {i > 0 && <Connector />}
              <CardBody card={card} n={i + 1} run={askRun} />
            </div>
          ))}
          {askRun.done && visible >= cards.length && cards.length > 0 && (
            <p className="mt-4 text-center text-xs text-muted">That is the whole journey. Use Replay to watch it again.</p>
          )}
        </div>
      </div>
    </div>
  );
}

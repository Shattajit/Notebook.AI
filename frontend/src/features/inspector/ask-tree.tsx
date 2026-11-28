"use client";

import { CardBody, Question } from "./ask-view";
import { useInspector } from "./context";
import { Chip, Highlight } from "./primitives";
import { clip, TreeView, type TreeData, type TreeNode } from "./tree";
import type { AskRun, TraceEvent } from "./types";

type Of<S extends TraceEvent["stage"]> = Extract<TraceEvent, { stage: S }>;

function find<S extends TraceEvent["stage"]>(events: TraceEvent[], stage: S): Of<S> | undefined {
  return events.find((e) => e.stage === stage) as Of<S> | undefined;
}

const short = (document: string, page: number | null) =>
  clip(document.replace(/\.[^.]+$/, ""), 12) + (page ? ` p${page}` : "");

/** Evenly spaced positions between two fractions of the width. */
const spread = (count: number, from = 0.08, to = 0.92) =>
  Array.from({ length: count }, (_, i) => (count === 1 ? 0.5 : from + (i * (to - from)) / (count - 1)));

/** Turns the events received so far into a tree: one level per pipeline step. */
export function buildAskTree(run: AskRun): TreeData {
  const ev = run.events;
  const embed = find(ev, "embed_question");
  const vec = find(ev, "vector_search");
  const kw = find(ev, "keyword_search");
  const fusion = find(ev, "fusion");
  const thr = find(ev, "threshold");
  const prompt = find(ev, "prompt");
  const first = find(ev, "first_token");
  const done = find(ev, "generation_done");
  const cites = find(ev, "citations");

  const levels: TreeNode[][] = [];
  const edges: [string, string][] = [];
  const link = (from: string[], to: string[]) => from.forEach((a) => to.forEach((b) => edges.push([a, b])));

  levels.push([
    {
      id: "q",
      x: 0.5,
      label: "Your question",
      sub: clip(run.question, 22),
      tone: "accent",
      detail: () => (
        <div>
          <Question run={run} />
          <p className="mt-2 text-xs text-muted">
            Everything below happens to this one question, step by step, from top to bottom. Click any box to see its real data.
          </p>
        </div>
      ),
    },
  ]);
  let prev = ["q"];

  if (embed) {
    levels.push([
      {
        id: "embed",
        x: 0.5,
        label: "Turn into numbers",
        sub: `${embed.dimensions} numbers · ${embed.ms} ms`,
        detail: () => <CardBody card={embed} n={1} run={run} />,
      },
    ]);
    link(prev, ["embed"]);
    prev = ["embed"];
  }

  if (vec || kw) {
    const searches: TreeNode[] = [];
    if (vec)
      searches.push({
        id: "vec",
        x: kw ? 0.27 : 0.5,
        label: "Search by meaning",
        sub: vec.items[0] ? `best ${vec.items[0].similarity.toFixed(2)}` : "nothing saved",
        tone: "accent",
        detail: () => <CardBody card={vec} n={2} run={run} />,
      });
    if (kw)
      searches.push({
        id: "kw",
        x: vec ? 0.73 : 0.5,
        label: "Search by words",
        sub: `${kw.terms.length} words · ${kw.total_hits} hits`,
        tone: "accent",
        detail: () => <CardBody card={kw} n={3} run={run} />,
      });
    levels.push(searches);
    link(prev, searches.map((n) => n.id));

    const hits: TreeNode[] = [];
    if (vec) {
      const items = vec.items.slice(0, 3);
      const xs = kw ? [0.1, 0.27, 0.44] : spread(items.length, 0.25, 0.75);
      items.forEach((hit, i) => {
        hits.push({
          id: `v${hit.rank}`,
          x: xs[i],
          label: short(hit.document, hit.page),
          sub: `similarity ${hit.similarity.toFixed(2)}`,
          detail: () => (
            <div className="text-sm">
              <p className="font-medium">
                {hit.document}
                {hit.page ? ` · page ${hit.page}` : ""} · rank #{hit.rank} by meaning
              </p>
              <p className="mt-1 text-xs text-muted">Similarity {hit.similarity.toFixed(3)} (0 = unrelated, 1 = identical meaning)</p>
              <p className="mt-2 rounded-lg border border-border bg-surface p-2 text-xs">{hit.snippet}</p>
            </div>
          ),
        });
        edges.push(["vec", `v${hit.rank}`]);
      });
    }
    if (kw) {
      const items = kw.hits.slice(0, 3);
      const xs = vec ? [0.56, 0.73, 0.9] : spread(items.length, 0.25, 0.75);
      items.forEach((hit, i) => {
        hits.push({
          id: `k${hit.rank}`,
          x: xs[i],
          label: short(hit.document, hit.page),
          sub: "contains the words",
          detail: () => (
            <div className="text-sm">
              <p className="font-medium">
                {hit.document}
                {hit.page ? ` · page ${hit.page}` : ""} · rank #{hit.rank} by words
              </p>
              <p className="mt-2 rounded-lg border border-border bg-surface p-2 text-xs">
                <Highlight text={hit.snippet} terms={kw.terms} />
              </p>
            </div>
          ),
        });
        edges.push(["kw", `k${hit.rank}`]);
      });
    }
    if (hits.length > 0) {
      levels.push(hits);
      prev = hits.map((n) => n.id);
    } else {
      prev = searches.map((n) => n.id);
    }
  }

  if (fusion) {
    const kept = fusion.ranking.filter((r) => r.kept);
    levels.push([
      {
        id: "merge",
        x: 0.5,
        label: "Merge the searches",
        sub: `${kept.length} kept · ${fusion.ranking.length - kept.length} cut`,
        tone: "accent",
        detail: () => <CardBody card={fusion} n={4} run={run} />,
      },
    ]);
    link(prev, ["merge"]);
    const top = kept.slice(0, 5);
    const xs = spread(top.length, 0.1, 0.9);
    const leaves: TreeNode[] = top.map((row, i) => ({
      id: `f${row.rank}`,
      x: xs[i],
      label: short(row.document, row.page),
      sub: `score ${row.score.toFixed(3)}`,
      tone: "good",
      detail: () => (
        <div className="text-sm">
          <p className="font-medium">
            {row.document}
            {row.page ? ` · page ${row.page}` : ""} · kept #{row.rank}
          </p>
          <p className="mt-1 flex flex-wrap gap-1.5 text-xs">
            <Chip>{row.vector_rank ? `meaning #${row.vector_rank}` : "meaning: none"}</Chip>
            <Chip>{row.keyword_rank ? `words #${row.keyword_rank}` : "words: none"}</Chip>
            <Chip tone="good">score {row.score.toFixed(4)}</Chip>
          </p>
          <p className="mt-2 rounded-lg border border-border bg-surface p-2 text-xs">{row.snippet}</p>
        </div>
      ),
    }));
    if (leaves.length > 0) {
      levels.push(leaves);
      link(["merge"], leaves.map((n) => n.id));
      prev = leaves.map((n) => n.id);
    } else {
      prev = ["merge"];
    }
  }

  if (thr) {
    levels.push([
      {
        id: "thr",
        x: 0.5,
        label: "Enough evidence?",
        sub: `${thr.best_similarity.toFixed(2)} vs min ${thr.minimum.toFixed(2)}`,
        tone: thr.passed ? "good" : "warn",
        detail: () => <CardBody card={thr} n={5} run={run} />,
      },
    ]);
    link(prev, ["thr"]);
    prev = ["thr"];
    if (!thr.passed) {
      levels.push([
        {
          id: "refuse",
          x: 0.5,
          label: "No AI call",
          sub: "fixed reply",
          tone: "warn",
          detail: () => <CardBody card={{ stage: "refusal" }} n={6} run={run} />,
        },
      ]);
      link(prev, ["refuse"]);
      return { levels, edges };
    }
  }

  if (prompt) {
    levels.push([
      {
        id: "prompt",
        x: 0.5,
        label: "Build the prompt",
        sub: `${prompt.sources.length} sources · ${prompt.source_tokens} tokens`,
        tone: "accent",
        detail: () => <CardBody card={prompt} n={6} run={run} />,
      },
    ]);
    link(prev, ["prompt"]);
    levels.push([
      {
        id: "ai",
        x: 0.5,
        label: "The AI writes",
        sub: done ? `${(done.ms / 1000).toFixed(1)} s` : first ? `first word ${first.ms} ms` : prompt.model,
        tone: "accent",
        detail: () => <CardBody card={{ stage: "generation" }} n={7} run={run} />,
      },
    ]);
    link(["prompt"], ["ai"]);
    prev = ["ai"];
    if (run.answer) {
      levels.push([
        {
          id: "answer",
          x: 0.5,
          label: "Answer",
          sub: clip(run.answer.replace(/\s+/g, " "), 22),
          tone: "good",
          detail: () => (
            <p className="whitespace-pre-wrap rounded-xl border border-border bg-surface p-3 text-sm leading-relaxed">{run.answer}</p>
          ),
        },
      ]);
      link(prev, ["answer"]);
      prev = ["answer"];
    }
  }

  if (cites) {
    const xs = spread(Math.max(1, cites.links.length), 0.15, 0.85);
    const nodes: TreeNode[] =
      cites.links.length === 0
        ? [
            {
              id: "c0",
              x: 0.5,
              label: "No citation",
              sub: "the AI cited nothing",
              tone: "warn",
              detail: () => <CardBody card={cites} n={8} run={run} />,
            },
          ]
        : cites.links.map((link_, i) => ({
            id: `c${link_.number}`,
            x: xs[i],
            label: `[${link_.number}] ${short(link_.document, link_.page)}`,
            sub: `${link_.shared_terms.length} shared words`,
            tone: "good" as const,
            detail: () => <CardBody card={{ ...cites, links: [link_], removed: [] }} n={8} run={run} />,
          }));
    levels.push(nodes);
    link(prev, nodes.map((n) => n.id));
  }

  return { levels, edges };
}

export function AskTree() {
  const { askRun, replayKey } = useInspector();
  if (!askRun) return null;
  return <TreeView title={`Question: ${askRun.question}`} data={buildAskTree(askRun)} restartKey={replayKey} />;
}

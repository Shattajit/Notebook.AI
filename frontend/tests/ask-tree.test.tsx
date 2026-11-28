import { describe, expect, it } from "vitest";
import { buildAskTree } from "@/features/inspector/ask-tree";
import type { AskRun, TraceEvent } from "@/features/inspector/types";

const hit = { document: "handbook.pdf", page: 3, snippet: "Expenses above 500 euros" };
const events: TraceEvent[] = [
  { stage: "embed_question", model: "bge", dimensions: 384, preview: [0.1], ms: 50 },
  { stage: "vector_search", candidates: 20, items: [{ rank: 1, similarity: 0.89, ...hit }] },
  { stage: "keyword_search", terms: ["travel"], total_hits: 1, hits: [{ rank: 1, ...hit }] },
  {
    stage: "fusion",
    k: 60,
    kept: 5,
    ranking: [{ rank: 1, score: 0.03, vector_rank: 1, keyword_rank: 1, similarity: 0.89, kept: true, ...hit }],
  },
  { stage: "threshold", best_similarity: 0.89, minimum: 0.4, passed: true },
];

function run(extra: TraceEvent[] = [], answer = ""): AskRun {
  return { id: 1, question: "Who approves travel?", events: [...events, ...extra], answer, done: false };
}

const ids = (levels: { id: string }[][]) => levels.map((l) => l.map((n) => n.id));

describe("buildAskTree", () => {
  it("starts with just the question and grows as events arrive", () => {
    expect(ids(buildAskTree({ ...run(), events: [] }).levels)).toEqual([["q"]]);
    const partial = buildAskTree({ ...run(), events: events.slice(0, 1) });
    expect(ids(partial.levels)).toEqual([["q"], ["embed"]]);
    expect(partial.edges).toEqual([["q", "embed"]]);
  });

  it("branches into two searches, merges, then checks the evidence", () => {
    const tree = buildAskTree(run());
    expect(ids(tree.levels)).toEqual([["q"], ["embed"], ["vec", "kw"], ["v1", "k1"], ["merge"], ["f1"], ["thr"]]);
    expect(tree.edges).toContainEqual(["embed", "vec"]);
    expect(tree.edges).toContainEqual(["embed", "kw"]);
    expect(tree.edges).toContainEqual(["v1", "merge"]);
    expect(tree.edges).toContainEqual(["f1", "thr"]);
  });

  it("every edge joins two nodes that exist", () => {
    const tree = buildAskTree(run());
    const known = new Set(tree.levels.flat().map((n) => n.id));
    for (const [a, b] of tree.edges) {
      expect(known.has(a) && known.has(b)).toBe(true);
    }
  });

  it("stops at a refusal node when the evidence is too weak", () => {
    const weak = run().events.map((e) => (e.stage === "threshold" ? { ...e, best_similarity: 0.2, passed: false } : e));
    const tree = buildAskTree({ ...run(), events: weak });
    expect(ids(tree.levels).at(-1)).toEqual(["refuse"]);
    expect(tree.levels.flat().some((n) => n.id === "prompt")).toBe(false);
  });

  it("continues through prompt, AI and answer to a citation node per source", () => {
    const tree = buildAskTree(
      run(
        [
          { stage: "prompt", model: "m", system: "s", history_count: 0, sources: [], user_message: "u", source_tokens: 10, context_max_tokens: 2200, num_ctx: 4096 },
          { stage: "generation_done", ms: 8000, characters: 40 },
          {
            stage: "citations",
            written: [1],
            removed: [],
            links: [{ number: 1, document: "handbook.pdf", page: 3, answer_sentence: "a", quote: "q", shared_terms: ["travel"] }],
          },
        ],
        "The finance director approves [1].",
      ),
    );
    expect(ids(tree.levels).slice(-4)).toEqual([["prompt"], ["ai"], ["answer"], ["c1"]]);
    expect(tree.levels.flat().find((n) => n.id === "ai")?.sub).toBe("8.0 s");
  });
});

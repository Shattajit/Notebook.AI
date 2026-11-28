"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { useInspector } from "./context";
import { Controls, STEP_MS, usePaced } from "./primitives";

export type Tone = "default" | "accent" | "good" | "warn" | "bad";

export interface TreeNode {
  id: string;
  /** Horizontal position as a fraction of the width, 0..1. */
  x: number;
  label: string;
  sub?: string;
  tone?: Tone;
  /** Real data behind the node, shown below the tree when the node is selected. */
  detail: () => ReactNode;
}

/** levels[i] is revealed as the i-th step; edges join two node ids. */
export interface TreeData {
  levels: TreeNode[][];
  edges: [string, string][];
}

const WIDTH = 880;
const NODE_W = 128;
const NODE_H = 54;
const ROW_H = 84;
const TOP = 12;

const FILL: Record<Tone, string> = {
  default: "var(--surface)",
  accent: "var(--accent-soft)",
  good: "var(--success-soft)",
  warn: "var(--warn-soft)",
  bad: "var(--danger-soft)",
};
const STROKE: Record<Tone, string> = {
  default: "var(--border)",
  accent: "var(--accent)",
  good: "var(--success)",
  warn: "var(--warn)",
  bad: "var(--danger)",
};

export const clip = (text: string, max: number) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);

interface Placed extends TreeNode {
  level: number;
  px: number;
  py: number;
}

function place(levels: TreeNode[][]): Map<string, Placed> {
  const placed = new Map<string, Placed>();
  levels.forEach((level, li) => {
    for (const node of level) {
      const px = Math.max(NODE_W / 2 + 4, Math.min(WIDTH - NODE_W / 2 - 4, node.x * WIDTH));
      placed.set(node.id, { ...node, level: li, px, py: TOP + li * ROW_H });
    }
  });
  return placed;
}

function Edge({ from, to, delay }: { from: Placed; to: Placed; delay: number }) {
  const x1 = from.px;
  const y1 = from.py + NODE_H;
  const x2 = to.px;
  const y2 = to.py;
  const mid = (y1 + y2) / 2;
  return (
    <path
      d={`M ${x1} ${y1} C ${x1} ${mid}, ${x2} ${mid}, ${x2} ${y2}`}
      pathLength={1}
      className="anim-draw"
      style={{ ["--d" as string]: `${delay}ms` }}
      fill="none"
      stroke="var(--muted)"
      strokeWidth={1.5}
      strokeOpacity={0.7}
    />
  );
}

function Node({ node, selected, onSelect, delay }: { node: Placed; selected: boolean; onSelect: () => void; delay: number }) {
  const tone = node.tone ?? "default";
  return (
    // The outer group only positions; the animation lives on the inner one, because a CSS
    // transform animation would otherwise replace the SVG translate() and drop every node at 0,0.
    <g transform={`translate(${node.px - NODE_W / 2} ${node.py})`}>
      <g
        className="anim-stage cursor-pointer"
        style={{ animationDelay: `${delay}ms` }}
        role="button"
        tabIndex={0}
        aria-label={`${node.label}${node.sub ? `, ${node.sub}` : ""}`}
        aria-pressed={selected}
        onClick={onSelect}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onSelect();
          }
        }}
      >
        <rect
          width={NODE_W}
          height={NODE_H}
          rx={10}
          fill={FILL[tone]}
          stroke={selected ? "var(--fg)" : STROKE[tone]}
          strokeWidth={selected ? 2.5 : 1.5}
        />
        <text x={NODE_W / 2} y={node.sub ? 22 : 31} textAnchor="middle" fontSize={12} fontWeight={600} fill="var(--fg)">
          {clip(node.label, 19)}
        </text>
        {node.sub && (
          <text x={NODE_W / 2} y={39} textAnchor="middle" fontSize={10.5} fill="var(--muted)">
            {clip(node.sub, 22)}
          </text>
        )}
      </g>
    </g>
  );
}

/**
 * A top-down tree that grows level by level. Clicking a node shows its real data underneath;
 * until a node is clicked the panel follows the newest level.
 */
export function TreeView({ title, data, restartKey }: { title: string; data: TreeData; restartKey: number }) {
  const { speed } = useInspector();
  const visibleLevels = usePaced(data.levels.length, STEP_MS / speed, restartKey);
  const placed = place(data.levels);
  const visibleIds = new Set(data.levels.slice(0, visibleLevels).flatMap((l) => l.map((n) => n.id)));
  const newest = data.levels[Math.max(0, visibleLevels - 1)]?.[0];

  const [pin, setPin] = useState<{ key: number; id: string } | null>(null);
  const pinned = pin && pin.key === restartKey && visibleIds.has(pin.id) ? pin.id : null;
  const selectedId = pinned ?? newest?.id ?? null;
  const selected = selectedId ? placed.get(selectedId) : undefined;

  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const bottom = TOP + visibleLevels * ROW_H;
    const scale = el.clientWidth / WIDTH;
    el.scrollTo({ top: Math.max(0, bottom * scale - el.clientHeight + 16), behavior: "smooth" });
  }, [visibleLevels]);

  const height = TOP + Math.max(1, data.levels.length) * ROW_H;
  return (
    <div className="flex h-full min-h-0 flex-col">
      <Controls label={title} />
      <div ref={scroller} className="min-h-0 flex-[5] overflow-y-auto overflow-x-hidden px-2 py-3" aria-live="polite">
        <svg viewBox={`0 0 ${WIDTH} ${height}`} className="mx-auto block w-full max-w-4xl" role="group" aria-label="Pipeline tree">
          {data.edges.map(([a, b]) => {
            const from = placed.get(a);
            const to = placed.get(b);
            if (!from || !to || !visibleIds.has(a) || !visibleIds.has(b)) return null;
            return <Edge key={`${a}>${b}`} from={from} to={to} delay={0} />;
          })}
          {[...placed.values()]
            .filter((n) => visibleIds.has(n.id))
            .map((node) => {
              const siblings = data.levels[node.level];
              return (
                <Node
                  key={`${restartKey}-${node.id}`}
                  node={node}
                  selected={node.id === selectedId}
                  delay={Math.min(siblings.indexOf(node), 6) * 90}
                  onSelect={() => setPin({ key: restartKey, id: node.id })}
                />
              );
            })}
        </svg>
      </div>
      <div className={cn("min-h-0 flex-[3] overflow-y-auto border-t border-border bg-bg p-4")} data-testid="inspector-detail">
        {selected ? (
          <div className="mx-auto max-w-2xl">
            <p className="mb-2 text-[11px] uppercase tracking-wide text-muted">
              {pinned ? "You selected" : "Now happening"}: {selected.label}
            </p>
            {selected.detail()}
          </div>
        ) : (
          <p className="text-sm text-muted">Waiting for the first step…</p>
        )}
      </div>
    </div>
  );
}

"use client";

import { Check, RotateCcw } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useInspector } from "./context";

/** Milliseconds between two pipeline stages appearing; "2x" halves it. */
export const STEP_MS = 1500;

/**
 * Reveals items one by one so a fast pipeline can be followed by eye. Live runs keep adding
 * items; the counter simply catches up. A new restartKey starts over from the first item.
 */
export function usePaced(total: number, stepMs: number, restartKey: number): number {
  const [state, setState] = useState({ key: restartKey, count: 1 });
  useEffect(() => {
    const id = setInterval(() => {
      setState((s) => {
        const base = s.key === restartKey ? s.count : 1;
        if (base < total) return { key: restartKey, count: base + 1 };
        return s.key === restartKey ? s : { key: restartKey, count: base };
      });
    }, stepMs);
    return () => clearInterval(id);
  }, [total, stepMs, restartKey]);
  const count = state.key === restartKey ? state.count : 1;
  return total === 0 ? 0 : Math.min(count, total);
}

export function Stage({
  n,
  title,
  plain,
  children,
  tone = "default",
}: {
  n: number;
  title: string;
  plain: string;
  children?: ReactNode;
  tone?: "default" | "good" | "warn";
}) {
  return (
    <section
      className={cn(
        "anim-stage rounded-2xl border bg-surface p-4",
        tone === "good" && "border-success",
        tone === "warn" && "border-warn",
        tone === "default" && "border-border",
      )}
    >
      <header className="flex items-start gap-3">
        <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-semibold text-accent-fg">
          {n}
        </span>
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">{title}</h3>
          <p className="mt-0.5 text-xs leading-relaxed text-muted">{plain}</p>
        </div>
      </header>
      {children && <div className="mt-3">{children}</div>}
    </section>
  );
}

export function Connector() {
  return (
    <div aria-hidden className="flex justify-center py-1">
      <div className="relative h-6 w-px bg-border">
        <span className="absolute -left-[3px] top-0 h-[7px] w-[7px] rounded-full bg-accent anim-flow" style={{ ["--dist" as string]: "0px" }} />
      </div>
    </div>
  );
}

/** A row of embedding numbers popping in one after another. Real values, shortened. */
export function NumberStrip({ values, total, label }: { values: number[]; total: number; label?: string }) {
  return (
    <div>
      <div className="flex flex-wrap gap-1" role="img" aria-label={label ?? "Embedding numbers"}>
        {values.map((v, i) => {
          const strength = Math.min(1, Math.abs(v) / 0.35);
          const colour = v >= 0 ? "var(--accent)" : "var(--warn)";
          return (
            <span
              key={i}
              className="anim-pop rounded-md border border-border px-1.5 py-1 font-mono text-[11px] tabular-nums"
              style={{
                ["--d" as string]: `${i * 70}ms`,
                background: `color-mix(in srgb, ${colour} ${Math.round(strength * 45)}%, var(--surface))`,
              }}
            >
              {v.toFixed(3)}
            </span>
          );
        })}
        <span className="px-1 py-1 text-[11px] text-muted">… {Math.max(0, total - values.length)} more</span>
      </div>
      <p className="mt-1 text-[11px] text-muted">
        <span className="text-accent">blue</span> = positive, <span className="text-warn">amber</span> = negative. {total} numbers in all.
      </p>
    </div>
  );
}

/** A 0..1 bar that grows from empty; an optional marker shows a threshold. */
export function Meter({
  value,
  marker,
  tone = "accent",
  delay = 0,
}: {
  value: number;
  marker?: number;
  tone?: "accent" | "good" | "bad";
  delay?: number;
}) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-surface-2">
      <div
        className={cn("anim-bar h-full rounded-full", tone === "accent" && "bg-accent", tone === "good" && "bg-success", tone === "bad" && "bg-danger")}
        style={{ ["--w" as string]: `${pct}%`, ["--d" as string]: `${delay}ms` }}
      />
      {marker !== undefined && (
        <div className="absolute top-0 h-full w-0.5 bg-fg" style={{ left: `${marker * 100}%` }} title={`threshold ${marker}`} />
      )}
    </div>
  );
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Wraps every occurrence of the given words in <mark>. */
export function Highlight({ text, terms }: { text: string; terms: string[] }) {
  const useful = terms.filter((t) => t.length > 1);
  if (useful.length === 0) return <>{text}</>;
  const pattern = new RegExp(`(${useful.map(escapeRegExp).join("|")})`, "gi");
  const lower = new Set(useful.map((t) => t.toLowerCase()));
  return (
    <>
      {text.split(pattern).map((part, i) =>
        lower.has(part.toLowerCase()) ? (
          <mark key={i} className="rounded bg-highlight px-0.5 text-fg">
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

export function Chip({ children, tone = "default" }: { children: ReactNode; tone?: "default" | "good" | "warn" | "bad" }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium",
        tone === "default" && "bg-surface-2 text-muted",
        tone === "good" && "bg-success-soft text-success",
        tone === "warn" && "bg-warn-soft text-warn",
        tone === "bad" && "bg-danger-soft text-danger",
      )}
    >
      {children}
    </span>
  );
}

export function Done({ children }: { children: ReactNode }) {
  return (
    <p className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-success">
      <Check className="h-3.5 w-3.5" aria-hidden /> {children}
    </p>
  );
}

export function Controls({ label }: { label: string }) {
  const { speed, setSpeed, replay } = useInspector();
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2.5">
      <p className="min-w-0 truncate text-sm font-semibold" title={label}>
        {label}
      </p>
      <div className="flex items-center gap-2">
        <div role="group" aria-label="Animation speed" className="flex overflow-hidden rounded-lg border border-border text-xs">
          {([1, 2] as const).map((s) => (
            <button
              key={s}
              type="button"
              aria-pressed={speed === s}
              onClick={() => setSpeed(s)}
              className={cn("px-2.5 py-1", speed === s ? "bg-accent text-accent-fg" : "bg-surface text-muted hover:text-fg")}
            >
              {s}×
            </button>
          ))}
        </div>
        <Button variant="secondary" size="sm" onClick={replay}>
          <RotateCcw className="h-3.5 w-3.5" aria-hidden /> Replay
        </Button>
      </div>
    </div>
  );
}

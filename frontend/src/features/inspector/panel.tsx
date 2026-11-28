"use client";

import { Workflow, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { AskView } from "./ask-view";
import { useInspector } from "./context";
import { IngestView } from "./ingest-view";

/** Header switch. Renders nothing unless the backend has the inspector enabled. */
export function InspectorToggle() {
  const { available, on, setOn, setShowing } = useInspector();
  if (!available) return null;
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      onClick={() => {
        setOn(!on);
        if (on) setShowing(false);
      }}
      className={cn(
        "ml-auto inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium transition-colors",
        on ? "border-accent bg-accent-soft text-accent" : "border-border text-muted hover:text-fg",
      )}
      title="Watch how your files are stored and how each answer is found"
    >
      <Workflow className="h-3.5 w-3.5" aria-hidden />
      How it works
      <span aria-hidden className={cn("relative h-4 w-7 rounded-full transition-colors", on ? "bg-accent" : "bg-border")}>
        <span className={cn("absolute top-0.5 h-3 w-3 rounded-full bg-white transition-all", on ? "left-3.5" : "left-0.5")} />
      </span>
    </button>
  );
}

export function InspectorPanel() {
  const { activity, setActivity, askRun, ingestRun, setShowing } = useInspector();
  const current = activity === "ingest" && ingestRun ? "ingest" : askRun ? "ask" : "ingest";
  return (
    <div className="flex h-full min-h-0 flex-col" data-testid="inspector-panel">
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-2">
        <div role="tablist" aria-label="What to watch" className="flex gap-1">
          {(
            [
              ["ask", "Answering a question", !!askRun],
              ["ingest", "Storing a file", !!ingestRun],
            ] as const
          ).map(([id, label, enabled]) => (
            <button
              key={id}
              role="tab"
              type="button"
              aria-selected={current === id}
              disabled={!enabled}
              onClick={() => setActivity(id)}
              className={cn(
                "rounded-lg px-3 py-1.5 text-xs font-medium disabled:opacity-40",
                current === id ? "bg-accent-soft text-accent" : "text-muted hover:text-fg",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <Button variant="ghost" size="icon" onClick={() => setShowing(false)} aria-label="Close the pipeline view">
          <X className="h-4 w-4" />
        </Button>
      </div>
      <div className="min-h-0 flex-1">{current === "ask" ? <AskView /> : <IngestView />}</div>
    </div>
  );
}

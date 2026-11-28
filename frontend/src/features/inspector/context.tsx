"use client";

import { useQuery } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import { api } from "@/lib/api/client";
import type { AskRun, IngestRun, PublicConfig, TraceEvent } from "./types";

const STORAGE_KEY = "notebook-ai:inspector";
const listeners = new Set<() => void>();

function readPreference(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false; // storage can be blocked; the view simply stays off
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function writePreference(on: boolean): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, on ? "1" : "0");
  } catch {
    /* ignore */
  }
  listeners.forEach((l) => l());
}

export type Activity = "ask" | "ingest";
export type Speed = 1 | 2;

export interface InspectorApi {
  /** The backend flag. When false nothing about the inspector is shown. */
  available: boolean;
  /** The user's own switch (only meaningful when available). */
  on: boolean;
  setOn: (on: boolean) => void;
  activity: Activity | null;
  setActivity: (a: Activity) => void;
  /** Whether the centre column shows the pipeline instead of the document viewer. */
  showing: boolean;
  setShowing: (show: boolean) => void;
  speed: Speed;
  setSpeed: (s: Speed) => void;
  askRun: AskRun | null;
  ingestRun: IngestRun | null;
  replayKey: number;
  replay: () => void;
  startAsk: (question: string) => void;
  pushTrace: (event: TraceEvent) => void;
  appendAnswer: (text: string) => void;
  finishAsk: () => void;
  startIngest: (documentId: string, filename: string) => void;
}

const NOOP: InspectorApi = {
  available: false,
  on: false,
  setOn: () => undefined,
  activity: null,
  setActivity: () => undefined,
  showing: false,
  setShowing: () => undefined,
  speed: 1,
  setSpeed: () => undefined,
  askRun: null,
  ingestRun: null,
  replayKey: 0,
  replay: () => undefined,
  startAsk: () => undefined,
  pushTrace: () => undefined,
  appendAnswer: () => undefined,
  finishAsk: () => undefined,
  startIngest: () => undefined,
};

const Context = createContext<InspectorApi>(NOOP);

export function usePublicConfig() {
  return useQuery({
    queryKey: ["public-config"],
    queryFn: () => api.get<PublicConfig>("/config"),
    staleTime: Infinity,
    retry: false,
  });
}

export function InspectorProvider({ children }: { children: ReactNode }) {
  const config = usePublicConfig();
  const available = config.data?.pipeline_inspector_enabled === true;
  const preference = useSyncExternalStore(subscribe, readPreference, () => false);
  const on = available && preference;

  const [activity, setActivity] = useState<Activity | null>(null);
  const [showing, setShowing] = useState(false);
  const [speed, setSpeed] = useState<Speed>(1);
  const [askRun, setAskRun] = useState<AskRun | null>(null);
  const [ingestRun, setIngestRun] = useState<IngestRun | null>(null);
  const [replayKey, setReplayKey] = useState(0);
  const [counter, setCounter] = useState(0);

  const startAsk = useCallback(
    (question: string) => {
      const id = counter + 1;
      setCounter(id);
      setAskRun({ id, question, events: [], answer: "", done: false });
      setActivity("ask");
      setShowing(true);
      setReplayKey((k) => k + 1);
    },
    [counter],
  );
  const pushTrace = useCallback(
    (event: TraceEvent) => setAskRun((r) => (r ? { ...r, events: [...r.events, event] } : r)),
    [],
  );
  const appendAnswer = useCallback(
    (text: string) => setAskRun((r) => (r ? { ...r, answer: r.answer + text } : r)),
    [],
  );
  const finishAsk = useCallback(() => setAskRun((r) => (r ? { ...r, done: true } : r)), []);
  const startIngest = useCallback(
    (documentId: string, filename: string) => {
      const id = counter + 1;
      setCounter(id);
      setIngestRun({ id, documentId, filename });
      setActivity("ingest");
      setShowing(true);
      setReplayKey((k) => k + 1);
    },
    [counter],
  );

  const value = useMemo<InspectorApi>(
    () => ({
      available,
      on,
      setOn: writePreference,
      activity,
      setActivity,
      showing,
      setShowing,
      speed,
      setSpeed,
      askRun,
      ingestRun,
      replayKey,
      replay: () => setReplayKey((k) => k + 1),
      startAsk,
      pushTrace,
      appendAnswer,
      finishAsk,
      startIngest,
    }),
    [available, on, activity, showing, speed, askRun, ingestRun, replayKey, startAsk, pushTrace, appendAnswer, finishAsk, startIngest],
  );

  return <Context.Provider value={value}>{children}</Context.Provider>;
}

/** Safe outside a provider: returns an inert inspector, so callers never need to check. */
export function useInspector(): InspectorApi {
  return useContext(Context);
}

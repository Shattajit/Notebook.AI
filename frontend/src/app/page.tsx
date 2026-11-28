import { Suspense } from "react";
import { connection } from "next/server";
import { loadConfig } from "@/config/env";
import { fetchReadiness } from "@/features/health/api";
import { createApiClient } from "@/lib/api/client";

async function BackendStatus() {
  await connection(); // live per-request data, never prerendered
  const readiness = await fetchReadiness(createApiClient(loadConfig().apiBaseUrl));
  const ok = readiness.status === "ok";
  return (
    <p role="status" className="text-sm">
      Backend: <strong>{ok ? "ready" : readiness.status}</strong> · Database:{" "}
      <strong>{readiness.database}</strong>
    </p>
  );
}

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col justify-center gap-4 px-4">
      <h1 className="text-3xl font-semibold tracking-tight">Notebook.AI</h1>
      <p className="text-zinc-600 dark:text-zinc-400">
        Source-grounded research workspace. Foundation phase.
      </p>
      <Suspense fallback={<p className="text-sm">Checking backend…</p>}>
        <BackendStatus />
      </Suspense>
    </main>
  );
}

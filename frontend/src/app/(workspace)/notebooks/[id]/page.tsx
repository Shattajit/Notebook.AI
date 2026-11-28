"use client";

import { useParams } from "next/navigation";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { InspectorProvider } from "@/features/inspector/context";
import { NotebookWorkspace } from "@/features/notebooks/workspace";

function Workspace() {
  const params = useParams<{ id: string }>();
  return (
    <InspectorProvider>
      <NotebookWorkspace id={params.id} />
    </InspectorProvider>
  );
}

export default function NotebookPage() {
  return (
    <Suspense fallback={<Skeleton className="m-6 h-96" />}>
      <Workspace />
    </Suspense>
  );
}

"use client";

import { useParams } from "next/navigation";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { NotebookWorkspace } from "@/features/notebooks/workspace";

function Workspace() {
  const params = useParams<{ id: string }>();
  return <NotebookWorkspace id={params.id} />;
}

export default function NotebookPage() {
  return (
    <Suspense fallback={<Skeleton className="m-6 h-96" />}>
      <Workspace />
    </Suspense>
  );
}

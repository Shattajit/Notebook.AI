"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { ErrorState, Skeleton } from "@/components/ui/skeleton";
import { ApiError, describeError } from "@/lib/api/client";
import { useMe } from "./hooks";

function FullPageSkeleton() {
  return (
    <div className="mx-auto max-w-5xl space-y-4 px-4 py-10" aria-busy="true" aria-label="Loading">
      <Skeleton className="h-8 w-48" />
      <Skeleton className="h-32 w-full" />
    </div>
  );
}

/** UX-only redirect: every API call is authorised by the backend regardless of this gate. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const router = useRouter();
  const me = useMe();
  const unauthenticated = me.error instanceof ApiError && me.error.status === 401;

  useEffect(() => {
    if (unauthenticated) router.replace("/login");
  }, [unauthenticated, router]);

  if (me.isPending || unauthenticated) return <FullPageSkeleton />;
  if (me.isError) return <ErrorState message={describeError(me.error)} onRetry={() => me.refetch()} />;
  return <>{children}</>;
}

export function RedirectIfAuthenticated({ children }: { children: ReactNode }) {
  const router = useRouter();
  const me = useMe();

  useEffect(() => {
    if (me.isSuccess) router.replace("/");
  }, [me.isSuccess, router]);

  if (me.isPending || me.isSuccess) return <FullPageSkeleton />;
  return <>{children}</>;
}

"use client";

import { BookOpenText, LogOut } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { useLogout, useMe } from "@/features/authentication/hooks";
import { describeError } from "@/lib/api/client";
import { ThemeToggle } from "./theme-toggle";

export function AppHeader() {
  const router = useRouter();
  const toast = useToast();
  const me = useMe();
  const logout = useLogout();

  async function signOut() {
    try {
      await logout.mutateAsync();
    } catch (error) {
      toast.error(describeError(error));
    }
    router.replace("/login");
  }

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-bg/90 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-[1600px] items-center justify-between gap-4 px-4">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <span className="rounded-lg bg-accent p-1.5 text-accent-fg">
            <BookOpenText className="h-4 w-4" aria-hidden />
          </span>
          Notebook.AI
        </Link>
        <div className="flex items-center gap-1">
          {me.data && (
            <span className="mr-2 hidden text-sm text-muted sm:inline" data-testid="user-name">
              {me.data.display_name}
            </span>
          )}
          <ThemeToggle />
          <Button variant="ghost" size="sm" onClick={signOut} loading={logout.isPending}>
            <LogOut className="h-4 w-4" aria-hidden />
            Sign out
          </Button>
        </div>
      </div>
    </header>
  );
}

import { BookOpenText } from "lucide-react";
import { RedirectIfAuthenticated } from "@/features/authentication/gates";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-4 py-10">
      <div className="mb-8 flex items-center gap-2.5">
        <span className="rounded-xl bg-accent p-2 text-accent-fg">
          <BookOpenText className="h-5 w-5" aria-hidden />
        </span>
        <span className="text-xl font-semibold tracking-tight">Notebook.AI</span>
      </div>
      <div className="rounded-2xl border border-border bg-surface p-6 shadow-sm">
        <RedirectIfAuthenticated>{children}</RedirectIfAuthenticated>
      </div>
      <p className="mt-6 text-center text-xs text-muted">
        Answers come only from the sources you upload, with citations you can check.
      </p>
    </main>
  );
}

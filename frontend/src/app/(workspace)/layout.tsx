import { AppHeader } from "@/components/layout/app-header";
import { RequireAuth } from "@/features/authentication/gates";

export default function WorkspaceLayout({ children }: LayoutProps<"/">) {
  return (
    <RequireAuth>
      <div className="flex min-h-screen flex-col">
        <AppHeader />
        <div className="flex-1">{children}</div>
      </div>
    </RequireAuth>
  );
}

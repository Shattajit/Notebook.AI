import type { Metadata } from "next";
import { Dashboard } from "@/features/notebooks/dashboard";

export const metadata: Metadata = { title: "Notebooks" };

export default function HomePage() {
  return <Dashboard />;
}

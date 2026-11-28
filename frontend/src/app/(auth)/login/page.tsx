import type { Metadata } from "next";
import { LoginForm } from "@/features/authentication/auth-forms";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <>
      <h1 className="mb-1 text-xl font-semibold">Welcome back</h1>
      <p className="mb-5 text-sm text-muted">Sign in to open your notebooks.</p>
      <LoginForm />
    </>
  );
}

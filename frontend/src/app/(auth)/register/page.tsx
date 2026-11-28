import type { Metadata } from "next";
import { RegisterForm } from "@/features/authentication/auth-forms";

export const metadata: Metadata = { title: "Create account" };

export default function RegisterPage() {
  return (
    <>
      <h1 className="mb-1 text-xl font-semibold">Create your account</h1>
      <p className="mb-5 text-sm text-muted">Start a notebook and ask questions about your documents.</p>
      <RegisterForm />
    </>
  );
}

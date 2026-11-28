import { z } from "zod";
import { config } from "@/config/env";

// These mirror the backend rules for instant feedback; the backend remains the authority.
const email = z.string().trim().min(1, "Enter your email").email("Enter a valid email address");

export const loginSchema = z.object({
  email,
  password: z.string().min(1, "Enter your password"),
});

export const registerSchema = z.object({
  display_name: z.string().trim().min(1, "Enter your name").max(80, "Keep your name under 80 characters"),
  email,
  password: z
    .string()
    .min(config.passwordMinLength, `Use at least ${config.passwordMinLength} characters`)
    .max(128, "Use at most 128 characters"),
});

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;

import { ApiError, type ApiClient } from "@/lib/api/client";

export interface Readiness {
  status: string;
  database: string;
}

/** Backend decides readiness; a 503 is a valid, reportable answer rather than a crash. */
export async function fetchReadiness(client: ApiClient): Promise<Readiness> {
  try {
    return await client.get<Readiness>("/health/ready");
  } catch (error) {
    if (error instanceof ApiError && error.status === 503) {
      return error.payload as Readiness;
    }
    return { status: "unreachable", database: "unknown" };
  }
}

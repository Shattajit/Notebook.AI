import { config } from "@/config/env";
import { ApiError, CSRF_HEADER, readCookie, CSRF_COOKIE, type ApiErrorBody } from "@/lib/api/client";
import { fileExtension } from "@/lib/utils";
import type { SourceDocument } from "@/types/api";

export function validateFile(file: File): string | null {
  const ext = fileExtension(file.name);
  if (!config.allowedExtensions.includes(ext)) {
    return `“${file.name}” is not a supported type. Use ${config.allowedExtensions.join(", ").toUpperCase()}.`;
  }
  if (file.size === 0) return `“${file.name}” is empty.`;
  if (file.size > config.maxUploadMb * 1024 * 1024) {
    return `“${file.name}” is larger than ${config.maxUploadMb} MB.`;
  }
  return null;
}

/** Uses XMLHttpRequest because fetch cannot report upload progress. */
export function uploadSource(
  notebookId: string,
  file: File,
  onProgress: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<SourceDocument> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${config.apiBaseUrl}/notebooks/${notebookId}/sources`);
    xhr.withCredentials = true;
    xhr.setRequestHeader("Accept", "application/json");
    const csrf = readCookie(CSRF_COOKIE);
    if (csrf) xhr.setRequestHeader(CSRF_HEADER, csrf);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(e.loaded / e.total);
    };
    xhr.onload = () => {
      let payload: unknown = null;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch {
        /* non-JSON error body */
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload as SourceDocument);
        return;
      }
      const error = (payload as { error?: ApiErrorBody } | null)?.error;
      reject(new ApiError(xhr.status, error ?? { code: "unknown", message: "Upload failed" }));
    };
    xhr.onerror = () => reject(new TypeError("Network error during upload"));
    xhr.onabort = () => reject(new DOMException("Upload cancelled", "AbortError"));
    signal?.addEventListener("abort", () => xhr.abort());

    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

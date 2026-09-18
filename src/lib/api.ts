import type {
  AnalyzeRequest,
  AnalyzeResponse,
  HealthResponse,
  LiteratureResult,
  LiteratureSearchRequest,
} from "./types";

/**
 * Base URL of the FastAPI backend.
 *
 * Empty string (the default) means "same origin" — on Vercel the rewrite in
 * `vercel.json` sends `/api/*` to the Python function. Set
 * NEXT_PUBLIC_API_BASE_URL when the backend runs somewhere else (e.g.
 * http://127.0.0.1:8000 during local development).
 */
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

/**
 * Absolute API base for fetches made on the server, where a relative URL has
 * no origin to resolve against. On Vercel we call our own deployment; locally
 * we fall back to the dev backend port.
 */
export function serverApiBaseUrl(): string {
  if (API_BASE_URL) return API_BASE_URL;
  const vercelUrl = process.env.VERCEL_URL;
  return vercelUrl ? `https://${vercelUrl}` : "http://127.0.0.1:8000";
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { "content-type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError(
      "Could not reach the BharatGenome API. Is the backend running?",
      0,
    );
  }
  if (!res.ok) {
    throw new ApiError(
      `${path} failed with ${res.status} ${res.statusText}`,
      res.status,
    );
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),

  analyze: (body: AnalyzeRequest) =>
    request<AnalyzeResponse>("/api/analyze", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  searchLiterature: (body: LiteratureSearchRequest) =>
    request<LiteratureResult>("/api/literature/search", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

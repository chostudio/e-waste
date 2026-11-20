// The JSON API (backend/README.md, "API"). Same origin: Vite proxies /api in development, Caddy in production.
import type { RecordedInput, StatusDocument } from "./status";

export class ApiError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function errorText(data: unknown): string | null {
  if (typeof data !== "object" || data === null) return null;
  const record = data as Record<string, unknown>;
  for (const key of ["error", "detail"]) {
    if (typeof record[key] === "string") return record[key];
  }
  return null;
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? { Accept: "application/json" } : { Accept: "application/json", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) throw new ApiError(errorText(data) ?? `The server answered ${response.status}.`, response.status);
  return data as T;
}

const jobPath = (id: string) => `/api/jobs/${encodeURIComponent(id)}`;

export const startDemoJob = () => call<StatusDocument>("POST", "/api/jobs/demo");
export const getJob = (id: string) => call<StatusDocument>("GET", jobPath(id));
export const deleteJob = (id: string) => call<void>("DELETE", jobPath(id));
/** Posts a recorded pause input exactly as recorded: the demo job refuses any other body. */
export const postInput = (id: string, input: RecordedInput) =>
  call<StatusDocument>("POST", `${jobPath(id)}${input.endpoint}`, input.body);

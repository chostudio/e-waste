// The JSON API (backend/README.md, "API"). Same origin: Vite proxies /api in development, Caddy in production.
import type { RecordedInput, StatusDocument } from "./status";

export class ApiError extends Error {
  readonly status: number;
  /** Seconds from a Retry-After header (a 429 carries one), or null. */
  readonly retryAfter: number | null;
  constructor(message: string, status: number, retryAfter: number | null = null) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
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

function retryAfterSeconds(header: string | null): number | null {
  const seconds = header === null ? NaN : Number(header);
  return Number.isFinite(seconds) && seconds >= 0 ? seconds : null;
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
  if (!response.ok) {
    const text = errorText(data) ?? `The server answered ${response.status}.`;
    throw new ApiError(text, response.status, retryAfterSeconds(response.headers.get("Retry-After")));
  }
  return data as T;
}

/** Where and how to send the video: `POST /api/jobs` answers with this beside the status document. */
export interface UploadTicket {
  method: string;
  /** A presigned S3 URL for the job's own key; only the host header is signed. */
  url: string;
  expires_in: number;
  max_bytes: number;
}

export type CreatedJob = StatusDocument & { upload: UploadTicket };

const jobPath = (id: string) => `/api/jobs/${encodeURIComponent(id)}`;

export const startDemoJob = () => call<StatusDocument>("POST", "/api/jobs/demo");

/** The sample videos the start screen offers (`GET /api/samples`); see samples/samples.ts. */
export const listSamples = () => call<unknown>("GET", "/api/samples");
/** Start the recorded replay of one sample video. */
export const startSampleJob = (sample: string) => call<StatusDocument>("POST", "/api/jobs", { sample });
/** A job for the user's own video, at `uploaded`, with the URL to PUT the video to. */
export const createJob = () => call<CreatedJob>("POST", "/api/jobs");
/** Tells the server the PUT finished; it checks the object's size and starts the pipeline. */
export const markUploaded = (id: string) => call<StatusDocument>("POST", `${jobPath(id)}/uploaded`, {});
export const getJob = (id: string) => call<StatusDocument>("GET", jobPath(id));
export const deleteJob = (id: string) => call<void>("DELETE", jobPath(id));
/** Posts a recorded pause input exactly as recorded: the demo job refuses any other body. */
export const postInput = (id: string, input: RecordedInput) =>
  call<StatusDocument>("POST", `${jobPath(id)}${input.endpoint}`, input.body);

import type { ApiError } from "../domain/types";

const DEFAULT_BASE_URL = "http://127.0.0.1:8000";

export const NETWORK_ERROR_CODE = "NETWORK_ERROR";

export function getBaseUrl(): string {
  const fromEnv = import.meta.env.VITE_API_BASE_URL;
  if (fromEnv === undefined || fromEnv === "") {
    return DEFAULT_BASE_URL;
  }
  return fromEnv.replace(/\/+$/, "");
}

export function getWsBaseUrl(): string {
  return getBaseUrl().replace(/^http/, "ws");
}

export class HttpRequestError extends Error {
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(apiError: ApiError) {
    super(apiError.message);
    this.name = "HttpRequestError";
    this.code = apiError.code;
    this.details = apiError.details;
  }
}

export async function httpRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${getBaseUrl()}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  let body: unknown = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    body = await response.json();
  }

  if (!response.ok) {
    throw parseError(body, response.status);
  }

  return body as T;
}

function parseError(body: unknown, status: number): HttpRequestError {
  const envelope = body as { error?: ApiError } | null;
  if (envelope?.error?.code) {
    return new HttpRequestError(envelope.error);
  }
  return new HttpRequestError({
    code: "HTTP_ERROR",
    message: `Request failed with status ${status}`,
    details: {},
  });
}

export async function httpRequestOrNetwork<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  try {
    return await httpRequest<T>(path, options);
  } catch (error) {
    if (error instanceof HttpRequestError) {
      throw error;
    }
    throw new HttpRequestError({
      code: NETWORK_ERROR_CODE,
      message: "Network request failed",
      details: {},
    });
  }
}
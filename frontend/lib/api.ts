const API_BASE = "/api";

function getCookie(name: string) {
  return document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${name}=`))
    ?.split("=")[1];
}

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

let csrfPromise: Promise<void> | null = null;

// Next serves every page, so Django never gets a normal page load to set this
// cookie via ensure_csrf_cookie - this is the only source
export async function ensureCsrfCookie() {
  if (getCookie("csrftoken")) return;

  // Dedupes concurrent callers (eg. a StrictMode double-fire) onto one request
  csrfPromise ??= fetch(`${API_BASE}/csrf/`, { credentials: "include" })
    .then(() => undefined)
    .finally(() => {
      csrfPromise = null;
    });

  await csrfPromise;
}

export class ApiError extends Error {
  status: number;
  body: unknown;

  constructor(status: number, body: unknown) {
    super(`API error ${status}`);
    this.status = status;
    this.body = body;
  }

  // DRF validation errors look like {field: [messages]} - grabs the first
  // message on the first field, messages are self-explanatory on their own
  firstFieldError(): string | null {
    if (typeof this.body !== "object" || this.body === null) {
      return null;
    }

    const [, messages] = Object.entries(this.body)[0] ?? [];
    if (!Array.isArray(messages) || typeof messages[0] !== "string") {
      return null;
    }

    return messages[0];
  }
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const method = options.method ?? "GET";

  if (!SAFE_METHODS.has(method)) {
    await ensureCsrfCookie();
  }

  const headers = new Headers(options.headers);

  if (!SAFE_METHODS.has(method)) {
    headers.set("X-CSRFToken", getCookie("csrftoken") ?? "");
  }
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, body);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json().catch(() => undefined as T);
}

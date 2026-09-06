import { isServer } from "./core";

export interface StreamEvent {
  event: string;
  data: unknown;
}

export interface ContentStreamOptions<TPayload> {
  path: string;
  payload: TPayload;
  signal?: AbortSignal;
  onEvent?: (event: StreamEvent) => void;
}

const contentBaseUrl = process.env.NEXT_PUBLIC_CONTENT_API_URL || "";

function buildUrl(path: string) {
  if (/^https?:\/\//i.test(path)) return path;
  return `${contentBaseUrl}${path}`;
}

function newTraceparent() {
  const traceId = crypto.getRandomValues(new Uint8Array(16));
  const spanId = crypto.getRandomValues(new Uint8Array(8));
  const hex = (bytes: Uint8Array) => Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
  return `00-${hex(traceId)}-${hex(spanId)}-01`;
}

function authHeaders() {
  const headers: Record<string, string> = {
    Accept: "text/event-stream",
    "Content-Type": "application/json",
    traceparent: newTraceparent(),
  };
  if (!isServer) {
    const token = localStorage.getItem("content_token");
    if (token && !token.startsWith("mock_")) {
      headers.Authorization = `Bearer ${token}`;
    }
  }
  return headers;
}

function handleUnauthorized() {
  if (isServer) return;
  localStorage.removeItem("content_token");
  if (window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
}

function parseEventBlock(block: string): StreamEvent | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("event:")) {
      event = line.slice("event:".length).trim() || "message";
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trimStart());
    }
  }
  if (!dataLines.length) return null;
  const raw = dataLines.join("\n");
  try {
    return { event, data: JSON.parse(raw) };
  } catch {
    return { event, data: raw };
  }
}

export async function contentApiStream<TPayload>({
  path,
  payload,
  signal,
  onEvent,
}: ContentStreamOptions<TPayload>): Promise<void> {
  const response = await fetch(buildUrl(path), {
    method: "POST",
    headers: authHeaders(),
    credentials: "include",
    body: JSON.stringify(payload),
    signal,
  });

  if (response.status === 401) {
    handleUnauthorized();
  }
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Stream request failed with ${response.status}`);
  }
  if (!response.body) {
    throw new Error("Streaming response body is unavailable");
  }

  const body: ReadableStream<Uint8Array> = response.body;
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      const parsed = parseEventBlock(block);
      if (parsed) onEvent?.(parsed);
    }
  }

  buffer += decoder.decode();
  const tail = buffer.trim();
  if (tail) {
    const parsed = parseEventBlock(tail);
    if (parsed) onEvent?.(parsed);
  }
}

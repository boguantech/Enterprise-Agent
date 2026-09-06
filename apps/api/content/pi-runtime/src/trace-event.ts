const TRACEPARENT = /^00-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$/i;
const SAFE_KEYS = new Set(["span", "component", "status", "duration_ms", "tool_name", "risk_group", "error_code", "operation", "model"]);

export function safeTraceEvent(traceparent: string | undefined, fields: Record<string, unknown>): Record<string, unknown> {
  const event: Record<string, unknown> = {};
  const match = TRACEPARENT.exec(String(traceparent ?? "").trim());
  if (match) event.trace_id = match[1].toLowerCase();
  for (const [key, value] of Object.entries(fields)) {
    if (SAFE_KEYS.has(key) && (value === null || ["string", "number", "boolean"].includes(typeof value))) event[key] = value;
  }
  return event;
}

export function emitTraceEvent(traceparent: string | undefined, fields: Record<string, unknown>): void {
  console.info(JSON.stringify({ event: "assistant.trace", ...safeTraceEvent(traceparent, fields) }));
}

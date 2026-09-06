export async function* streamModel(
  gatewayUrl: URL,
  payload: unknown,
  signal: AbortSignal,
  traceparent?: string,
): AsyncGenerator<Record<string, unknown>> {
  const headers: Record<string, string> = { "content-type": "application/json" };
  if (traceparent) headers.traceparent = traceparent;
  const response = await fetch(gatewayUrl, { method: "POST", headers, body: JSON.stringify(payload), signal });
  if (!response.ok || !response.body) throw new Error(`MODEL_GATEWAY_${response.status}`);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += value;
    for (;;) {
      const newline = buffer.indexOf("\n");
      if (newline < 0) break;
      const line = buffer.slice(0, newline).trim();
      buffer = buffer.slice(newline + 1);
      if (line) yield JSON.parse(line) as Record<string, unknown>;
    }
  }
}

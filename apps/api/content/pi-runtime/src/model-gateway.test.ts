import assert from "node:assert/strict";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import test from "node:test";

import { streamModel } from "./model-gateway.js";

async function withServer(
  handler: (request: IncomingMessage, response: ServerResponse) => void,
  run: (url: URL) => Promise<void>,
): Promise<void> {
  const server = createServer(handler);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  assert(address && typeof address === "object");
  try {
    await run(new URL(`http://127.0.0.1:${address.port}/model`));
  } finally {
    await new Promise<void>((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  }
}

test("model gateway parses NDJSON and propagates traceparent without credentials", async () => {
  const traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01";
  await withServer((request, response) => {
    assert.equal(request.headers.traceparent, traceparent);
    assert.equal(request.headers.authorization, undefined);
    response.writeHead(200, { "content-type": "application/x-ndjson" });
    response.end('{"type":"text","text":"hello"}\n{"type":"usage","usage":{"input_tokens":1}}\n');
  }, async (url) => {
    const events = [];
    for await (const event of streamModel(url, { messages: [] }, new AbortController().signal, traceparent)) events.push(event);
    assert.deepEqual(events, [
      { type: "text", text: "hello" },
      { type: "usage", usage: { input_tokens: 1 } },
    ]);
  });
});

test("model gateway fails closed on provider error", async () => {
  await withServer((_request, response) => {
    response.writeHead(502).end();
  }, async (url) => {
    await assert.rejects(
      async () => { for await (const _event of streamModel(url, {}, new AbortController().signal)) void _event; },
      /MODEL_GATEWAY_502/,
    );
  });
});

test("model gateway abort cancels the in-flight fetch", async () => {
  await withServer((_request, response) => {
    response.writeHead(200, { "content-type": "application/x-ndjson" });
    response.write('{"type":"thinking","text":"working"}\n');
  }, async (url) => {
    const controller = new AbortController();
    const consume = async () => {
      for await (const event of streamModel(url, {}, controller.signal)) {
        assert.equal(event.type, "thinking");
        controller.abort();
      }
    };
    await assert.rejects(consume, (error: unknown) => error instanceof Error && error.name === "AbortError");
  });
});

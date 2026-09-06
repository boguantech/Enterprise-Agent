import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

export type DiscoveredTool = {
  name: string;
  description?: string;
  inputSchema?: Record<string, unknown>;
  policy?: { group?: string; risk?: string; requires_confirmation?: boolean; assistant_visible?: boolean; assistantVisible?: boolean };
};

export class ScopedMcpClient {
  private readonly client = new Client({ name: "content-pi-runtime", version: "0.1.0" });

  constructor(private readonly url: URL, private readonly delegation: string, private readonly traceparent?: string) {}

  async connect(): Promise<void> {
    const headers: Record<string, string> = { authorization: `Bearer ${this.delegation}` };
    if (this.traceparent) headers.traceparent = this.traceparent;
    await this.client.connect(new StreamableHTTPClientTransport(this.url, { requestInit: { headers } }));
  }

  async listTools(): Promise<DiscoveredTool[]> {
    const result = await this.client.listTools();
    return result.tools.map((tool) => {
      const meta = (tool as { _meta?: Record<string, unknown> })._meta ?? {};
      const policy = (meta["x-policy"] ?? (tool as { annotations?: { x_policy?: unknown } }).annotations?.x_policy) as DiscoveredTool["policy"];
      return { name: tool.name, description: tool.description, inputSchema: tool.inputSchema as Record<string, unknown>, policy };
    });
  }

  async callTool(
    name: string,
    args: Record<string, unknown>,
    traceparent?: string,
    signal?: AbortSignal,
    onprogress?: (progress: unknown) => void,
  ): Promise<unknown> {
    // The transport carries the delegation; traceparent is included in the
    // request metadata when the SDK supports custom request headers.
    void traceparent;
    return this.client.callTool(
      { name, arguments: args },
      undefined,
      {
        signal,
        onprogress: onprogress as never,
      },
    );
  }

  async close(): Promise<void> { await this.client.close(); }
}

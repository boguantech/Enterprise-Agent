export type RuntimeMessage = { role: "system" | "user" | "assistant" | "tool"; content: unknown };

export type TurnRequest = {
  requestId: string;
  messages: RuntimeMessage[];
  delegation: string;
  traceparent?: string;
  config_id?: string;
  model_override?: string;
};

export type RuntimeEvent =
  | { type: "text" | "thinking"; text: string }
  | { type: "tool_start" | "tool_end"; name: string; id?: string; result?: unknown }
  | { type: "action_required"; action: { id: string; tool_name: string; args: unknown; summary: string } }
  | { type: "usage"; usage: unknown }
  | { type: "stop"; reason: string }
  | { type: "error"; code: string; message: string };

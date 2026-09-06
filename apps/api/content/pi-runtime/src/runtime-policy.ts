import type { DiscoveredTool } from "./mcp-client.js";

export function requiresConfirmation(tool: DiscoveredTool): boolean {
  return tool.policy?.requires_confirmation === true;
}

export function visibleToolsFromServer(tools: DiscoveredTool[]): DiscoveredTool[] {
  // MCP list_tools is already principal-filtered by Python. The Node adapter
  // must not grow a second business allowlist or infer authorization by name.
  return tools.filter((tool) => Boolean(tool.name) && Boolean(tool.policy));
}

export function safeActionEvent(toolName: string, id: string, summary?: string) {
  return {
    id,
    tool_name: toolName,
    summary: summary || `准备执行 ${toolName}`,
  };
}

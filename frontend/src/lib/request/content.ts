import { createApiInstance } from "./core";

const contentApi = createApiInstance(
  process.env.NEXT_PUBLIC_CONTENT_API_URL || "",
  "auth_token",
  { workspaceHeader: true }
);

export { contentApi };


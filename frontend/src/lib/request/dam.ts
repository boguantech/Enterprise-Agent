import { createApiInstance } from "./core";

const damApi = createApiInstance(
  process.env.NEXT_PUBLIC_DAM_API_URL || "http://localhost:8002",
  "auth_token"
);

export { damApi };


import { contentApi } from "./content";

// DAM browser traffic is proxied by Content.  The service HMAC remains
// server-side; this client only carries the Content HttpOnly cookie.
const damApi = contentApi;

export { damApi };


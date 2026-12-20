// Bud Premium website: /api/* goes to the backend, everything else is the static site in public/.
import { handle } from "./api.js";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/api/")) return handle(request, env);
    return env.ASSETS.fetch(request);
  },
};

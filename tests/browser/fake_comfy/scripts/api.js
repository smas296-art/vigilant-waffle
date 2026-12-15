// Stand-in for ComfyUI's /scripts/api.js shim. window.__apiFail = true makes every call return HTTP 500.
export const api = {
  calls: [],
  api_base: "",
  // ComfyApi.apiURL: the route under /api
  apiURL(route) { return this.api_base + "/api" + route; },
  async fetchApi(route) {
    this.calls.push(route);
    if (window.__apiFail) return new Response("server error", { status: 500 });
    const file = { "/h3pb/config": "/stub/config.json", "/embeddings": "/stub/embeddings.json" }[route];
    return file ? fetch(file) : new Response("not found", { status: 404 });
  },
};
window.__api = api;

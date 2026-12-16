// Stand-in for ComfyUI's /scripts/api.js shim. window.__apiFail = true makes every call return HTTP 500.
//
// User data, as read in the real sources on 15 December 2026 (frontend main, packages/api-client/src/ComfyApi.ts, which
// src/scripts/api.ts instantiates; ComfyUI master, app/user_manager.py):
//   getUserData(file, options)        -> fetchApi(`/userdata/${encodeURIComponent(file)}`, options): the Response as it is.
//                                        The server answers 404 for a file that is not there, 200 with the file's bytes
//                                        (Content-Disposition: attachment, X-Content-Type-Options: nosniff) otherwise.
//   storeUserData(file, data, options) -> POST `/userdata/{file}?overwrite=..&full_info=..`, body JSON.stringify(data) only
//                                        when options.stringify is set. Passing options replaces the defaults, so
//                                        {overwrite: true} alone sends `data` as it is. A status other than 200 throws
//                                        unless options.throwOnError === false. The server writes the body to the file
//                                        (409 when overwrite=false and it exists) and answers 200 with the relative path as JSON.
// window.__userData is the user's folder: {file name: text}. Tests read and fill it.
window.__userData ??= {};
export const api = {
  calls: [],
  api_base: "",
  // ComfyApi.apiURL: the route under /api
  apiURL(route) { return this.api_base + "/api" + route; },
  async fetchApi(route, options) {
    this.calls.push(route);
    if (window.__apiFail) return new Response("server error", { status: 500 });
    const ud = /^\/userdata\/([^/?]+)(?:\?(.*))?$/.exec(route);
    if (ud) {
      const file = decodeURIComponent(ud[1]), q = new URLSearchParams(ud[2] ?? ""), store = window.__userData;
      const method = (options?.method ?? "GET").toUpperCase();
      if (method === "GET") {
        if (!Object.hasOwn(store, file)) return new Response(null, { status: 404 });
        return new Response(store[file], { status: 200, headers: {
          "Content-Type": "application/json", "X-Content-Type-Options": "nosniff", "Content-Disposition": "attachment" } });
      }
      if (method === "POST") {
        if (q.get("overwrite") === "false" && Object.hasOwn(store, file)) return new Response("File already exists", { status: 409 });
        store[file] = typeof options.body === "string" ? options.body : await new Response(options.body).text();
        return new Response(JSON.stringify(file), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      return new Response(null, { status: 405 });
    }
    // the option packs: served when window.__packs is set (a server from before packs answers 404, as here otherwise)
    const pk = /^\/h3pb\/pack\/([^/]+)\/([^/]+)$/.exec(route);
    if (window.__packs && pk) {
      const file = decodeURIComponent(pk[2]).replace(/[^A-Za-z0-9_.-]+/g, "_") + ".json";
      const r = await fetch(`/stub/packs/${pk[1]}/${file}`);
      return r.ok ? r : new Response(JSON.stringify({ error: "no such pack or category" }), { status: 404 });
    }
    if (window.__packs && route === "/h3pb/packs") return fetch("/stub/packs/index.json");
    const file = { "/h3pb/config": "/stub/config.json", "/embeddings": "/stub/embeddings.json" }[route];
    return file ? fetch(file) : new Response("not found", { status: 404 });
  },
  async getUserData(file, options) {
    return this.fetchApi(`/userdata/${encodeURIComponent(file)}`, options);
  },
  async storeUserData(file, data, options = { overwrite: true, stringify: true, throwOnError: true, full_info: false }) {
    const overwrite = options.overwrite ?? true, fullInfo = options.full_info ?? false;
    const resp = await this.fetchApi(`/userdata/${encodeURIComponent(file)}?overwrite=${overwrite}&full_info=${fullInfo}`, {
      method: "POST",
      body: options.stringify ? JSON.stringify(data) : data,
      ...options,
    });
    if (resp.status !== 200 && options.throwOnError !== false) {
      throw new Error(`Error storing user data file '${file}': ${resp.status} ${resp.statusText}`);
    }
    return resp;
  },
};
window.__api = api;

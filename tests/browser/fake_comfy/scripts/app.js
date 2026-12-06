// Stand-in for ComfyUI's /scripts/app.js shim: just collects extensions.
export const app = { extensions: [], registerExtension(ext) { this.extensions.push(ext); } };

export async function api(path, options = {}) {
  let r;
  try { r = await fetch("/api" + path, { ...options, headers: { "X-Pramana": "1", ...options.headers } }); }
  catch { throw new Error("The Pramana server does not answer. Start it again with: python run.py"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : `The server answered with an error (${r.status}).`);
  return d;
}
export const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
export const enc = encodeURIComponent, go = (hash) => { location.hash = hash; };

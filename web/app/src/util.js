export const list = (x) => (Array.isArray(x) ? x : x === undefined || x === null || x === "" ? [] : [x]);
export const text = (x) => (typeof x === "object" && x !== null ? JSON.stringify(x) : String(x ?? ""));
export const cut = (x, n) => { const s = text(x); return s.length > n ? s.slice(0, n) + "…" : s; };
/* Whole sentences up to n characters, or whole words when the first sentence is longer. */
export const brief = (x, n) => {
  const s = text(x).trim(); if (s.length <= n) return s;
  let out = ""; for (const p of s.split(/(?<=[a-z0-9)'`"][.!?])\s+(?=[A-Z])/)) { if ((out + " " + p).length > n) break; out += (out && " ") + p; }
  return out || s.slice(0, n).replace(/\s+\S*$/, "") + "…";
};
export const clock = (s) => `${Math.floor((s || 0) / 60)}:${String(Math.floor((s || 0) % 60)).padStart(2, "0")}`;
export const num = (x) => Number(x || 0).toLocaleString("en-IN");
export const VERDICT = { incident: "Real incident", false_alarm: "False alarm", undetermined: "Not enough evidence" };
export const LEVEL = { HIGH: "High confidence", MEDIUM: "Medium confidence", LOW: "Low confidence", INSUFFICIENT: "Not proven" };
export const DECISION = { approve: "Approved", reject: "Rejected", request_investigation: "Sent back for more investigation", accepted: "Accepted", sent_back: "Sent back" };
export const ACTION = {
  code_change: "Code change", config_change: "Configuration change", infrastructure_change: "Infrastructure change", permission_change: "Permission change",
  data_correction: "Data correction", alert_rule_change: "Alert rule change", wait: "Wait and rerun", escalate: "Hand over to the owner", collect_evidence: "Collect evidence first", no_change: "No change needed",
};
const OPS = { "==": "exactly", "!=": "anything but", ">": "more than", ">=": "at least", "<": "less than", "<=": "at most" };
export const rule = (e) => !e ? "-" : e.op === "between" ? `${list(e.value)[0]} to ${list(e.value)[1]}` : `${OPS[e.op] || e.op} ${cut(e.value, 60)}`;
export const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export function span(minutes) {
  if (minutes === null || minutes === undefined) return null;
  if (minutes < 120) return `${minutes} minutes`;
  return minutes < 2880 ? `${Math.round(minutes / 60)} hours` : `${Math.round(minutes / 1440)} days`;
}

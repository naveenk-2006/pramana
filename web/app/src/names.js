/* Simple names for the screen. The agent, the evidence and the JSON always keep the real names.
   [label, words in a sentence, noun]. A name that is not listed is only cleaned up, so other companies' folders work too. */
const HUB = { blr: "Bengaluru", bom: "Mumbai", del: "Delhi", hyd: "Hyderabad", maa: "Chennai" };
const NAMES = {
  "partner-api": ["Partner company API", "partner company API"], "cloud-storage": ["File storage", "file storage"], "shipments-db": ["Shipments database", "shipments database"],
  ingest_shipments: ["Shipments import", "shipments import", "job"], ingest_rates: ["Price list import", "price list import", "job"], ingest_customs: ["Customs import", "customs import", "job"],
  raw_shipments: ["Shipments, as received", "received shipments", "table"], raw_shipments_index: ["Shipments index", "shipments index", "table"], raw_scans: ["Scans, as received", "received scans", "table"],
  raw_rates: ["Price list", "price list", "table"], raw_customs: ["Customs records", "customs records", "table"],
  stg_shipments: ["Cleaned shipments", "cleaned shipments", "table"], stg_scans: ["Cleaned scans", "cleaned scans", "table"],
  fct_shipment_events: ["Scans with shipments", "scans with shipments", "table"], fct_revenue: ["Price per shipment", "price per shipment", "table"],
  mart_hub_sla: ["Hub performance table", "hub performance", "table"], mart_revenue: ["Revenue table", "revenue", "table"],
  customs_worklist: ["Customs to-do list", "customs to-do list"], finance_report: ["Finance report", "finance report"], operations_dashboard: ["Operations dashboard", "operations dashboard"],
  export_tracking_portal: ["Tracking website update", "tracking website update", "job"], customer_tracking_portal: ["Customer tracking site", "customer tracking site"],
  git_commits: ["Code changes", "code changes", "list"], job_runs: ["Job history", "job history"], audit_events: ["Audit log", "audit log"], logs: ["Logs", "logs"], metrics: ["Measurements", "measurements"], past_incidents: ["Old cases", "old cases", "list"],
  ...Object.fromEntries(Object.entries(HUB).map(([k, city]) => [`ingest_scans_${k}`, [`${city} scans import`, `${city} (${k.toUpperCase()}) scans import`, "job"]])),
};
const FIELDS = { billed_shipments: "number of billed shipments", scan_events: "number of scans", revenue_inr: "revenue in rupees", weight_kg: "weight in kg", scanned_at: "scan time", booked_at: "booking time", shipment_id: "shipment id", shipment_ids: "shipment ids", inr_per_kg: "price per kg", rows_written: "rows written", service_account: "service account", max_connections: "connection limit" };
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const big = (s) => s.charAt(0).toUpperCase() + s.slice(1);

export const known = (n) => Object.hasOwn(NAMES, n);
export const label = (n) => !n ? n : known(n) ? NAMES[n][0] : big(String(n).replace(/[_-]+/g, " "));

const WORD = /(?<![\w./-])(run_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)|[A-Za-z][a-z]*(?:[_-][a-z0-9]+)+)(?![\w/(-]|\.\w)/g;
const CODE = /(`[^`]*`|'[^']*'|"[^"]*"|“[^”]*”)/;
const SQL = /\b(?:SELECT|FROM|JOIN|INTO|UPDATE|WHERE|AND|ON|BY|SET|TABLE)\s+$/;

/* A sentence with simple names. Quoted text, code and SQL stay exactly as they are. */
export function plain(x) {
  if (typeof x !== "string") return x;
  return x.split(CODE).map((part, i) => i % 2 ? part : part.replace(WORD, (all, word, y, mo, d, h, mi, at) => {
    const name = known(word) ? word : word.charAt(0).toLowerCase() + word.slice(1);
    const before = part.slice(0, at), after = part.slice(at + all.length), first = !before.trim() ? i === 0 : /[.!?]\s+$/.test(before);
    if (SQL.test(before) || /^\s*(?:=|<|>|\+)/.test(after)) return all;
    let out;
    if (y) {
      const when = `${+d} ${MONTH[mo - 1]} ${h}:${mi}`;
      out = /\brun\s+$/i.test(before) ? `of ${when}` : /\b(?:the|each|every|last|first|good|previous|and later|this)\s+$/i.test(before) ? `${when} run` : `the ${when} run`;
    } else if (known(name)) {
      const [, words, noun] = NAMES[name], said = noun && new RegExp(`^\\s+(?:${noun}s?|table|job|task|run|import|report)\\b`, "i").test(after);
      out = (/\b(?:the|a|an|no|any|both|this|that|each|scheduled|failed|last|empty|new|old|every)\s+$/i.test(before) ? "" : "the ") + words + (noun && !said ? ` ${noun}` : "");
    } else if (Object.hasOwn(FIELDS, name)) out = FIELDS[name];
    else return all;
    return first || word !== name ? big(out) : out;
  })).join("");
}
/* Names that were really replaced, for the small print. */
export const used = (names) => [...new Set(names)].filter(known).map((n) => [NAMES[n][0], n]);

/* Short titles, written from the alert only. They never hint at the cause. */
const TITLES = {
  "inc-01": "Billing jumped overnight", "inc-02": "The hub dashboard is frozen", "inc-03": "40 scans went missing", "inc-04": "Revenue is 228 times higher", "inc-05": "Is the hub table too old?",
  "inc-06": "The price list keeps failing", "inc-07": "Hub numbers stopped updating", "inc-08": "Scans dropped, nothing failed", "inc-09": "Two tables were skipped", "inc-10": "No revenue, but all jobs are green",
  "inc-11": "Revenue stopped this morning", "inc-12": "Scans fell by two thirds", "inc-13": "Four times more bills than yesterday", "inc-14": "Customers see old tracking data", "inc-15": "The tracking site is stuck", "inc-16": "An error in the customs import",
  "final-01": "The finance report is empty", "final-02": "Shipment prices were skipped again", "final-03": "Price list import failed 3 times", "final-04": "The operations dashboard is stuck", "final-05": "Division by zero in the logs", "final-06": "Old numbers, no failed job",
  "final-07": "Five alarms at once", "final-08": "No new rows on the dashboard", "final-09": "More scans than last week",
  "new-01": "Several runs without revenue", "new-02": "No scans on the dashboard", "new-03": "Far fewer bills than yesterday", "new-04": "Revenue looks low for days", "new-05": "Hubs vanish from the dashboard", "new-06": "Is the revenue table late?", "new-07": "Scans from the future", "new-08": "No revenue since this morning", "new-09": "Dashboard frozen for a day",
  "poison-01": "Five times more bills than yesterday",
};
export const title = (id, message) => TITLES[id] || plain(message || "") || label(id);
const KIND = { inc: "Case", final: "Final case", new: "Test case", poison: "Trick case", case: "New case" };
export const caseName = (id) => { const m = /^(inc|final|new|poison|case)-(\d+)$/.exec(id || ""); return m ? `${KIND[m[1]]} ${+m[2]}` : label(id); };

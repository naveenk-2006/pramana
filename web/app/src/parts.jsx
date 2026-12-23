import { motion } from "motion/react";
import { known, label, plain } from "./names.js";
import { clock, cut, list, rule, text } from "./util.js";

export const btn = {
  main: "inline-flex items-center justify-center gap-2 rounded-lg bg-parcel px-4 py-2.5 font-bold text-ink transition hover:bg-[#ff9040] active:translate-y-px disabled:bg-line disabled:text-soft",
  plum: "inline-flex items-center justify-center gap-2 rounded-lg bg-plum-700 px-4 py-2.5 font-bold text-white transition hover:bg-plum-900 active:translate-y-px disabled:bg-line disabled:text-soft",
  plain: "inline-flex items-center justify-center gap-2 rounded-lg border border-line bg-white px-4 py-2.5 font-semibold text-plum-700 transition hover:border-plum-700 active:translate-y-px disabled:text-soft",
  dark: "inline-flex items-center justify-center gap-2 rounded-lg border border-white/35 px-4 py-2.5 font-semibold text-white transition hover:bg-white hover:text-plum-900 active:translate-y-px",
};

export const Tick = ({ ok = true, className = "size-5" }) => <svg viewBox="0 0 20 20" className={`${className} shrink-0`} aria-hidden="true"><circle cx="10" cy="10" r="10" className={ok ? "fill-go" : "fill-stop"} />
  <path d={ok ? "M5.8 10.4l2.8 2.8 5.6-6" : "M6.8 6.8l6.4 6.4m0-6.4l-6.4 6.4"} fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>;

export const Problem = ({ children }) => <p role="alert" className="rounded-lg bg-stop-100 px-4 py-3 font-medium break-words text-stop">{children}</p>;

export const Cite = ({ ids, quote, open }) => list(ids).map((i) => open
  ? <button key={i} type="button" onClick={() => open(i, quote)} className="mr-1 rounded bg-plum-100 px-1.5 text-sm font-semibold text-plum-700 transition hover:bg-plum-700 hover:text-white">{i}</button>
  : <b key={i} className="mr-1 rounded bg-plum-100 px-1.5 text-sm font-semibold text-plum-700">{i}</b>);

/* A sealed prediction, torn like a courier receipt: the promise on one side, the real result on the other. */
export function Slip({ p, open, fresh = false }) {
  const ok = p.result === "passed", bad = p.result === "failed";
  const stamp = { className: `stamp ${ok ? "text-go" : bad ? "text-stop" : "text-wait"}` };
  const word = <>{ok ? "Came true" : bad ? "Failed" : "Error"}{p.peeked && <span className="block text-xs font-medium">not counted</span>}</>;
  return <article className="@container overflow-hidden rounded-xl border border-line bg-white"><div className="grid @2xl:grid-cols-[minmax(0,1fr)_17.5rem]">
    <div className="p-5"><p className="text-sm text-soft"><b className="text-plum-700">{p.id}</b> for suspect {p.suspect} <Cite ids={p.evidence} open={open} /></p>
      <p className="mt-1.5 text-lg/snug font-semibold break-words">{plain(p.statement)}</p>
      {p.rival_result && <p className="mt-2 text-sm text-soft">{p.rival} expected {rule(p.rival_expect)}, {p.rival_result === "failed" ? "so it lost this test" : "so it also fits this result"}.</p>}
      <details className="mt-3 text-sm"><summary className="font-semibold text-plum-700">Show the query and the seal</summary><pre className="code mt-2 max-h-72">{[...list(p.setup), p.sql].join("\n")}</pre>
        <p className="mt-2 break-all text-soft">Sealed before the query ran: {p.seal}</p></details></div>
    <div className="perforated flex flex-wrap items-center gap-x-5 gap-y-3 bg-mist p-5 @2xl:flex-nowrap @2xl:pl-7">
      <dl className="grid min-w-0 flex-1 grid-cols-2 gap-3 @2xl:grid-cols-1"><div><dt className="text-sm text-soft">Predicted</dt><dd className="font-bold break-words">{rule(p.expect)}</dd></div>
        <div><dt className="text-sm text-soft">Got</dt><dd className="font-bold break-words">{cut(p.value, 90)}</dd></div></dl>
      {fresh ? <motion.p {...stamp} initial={{ scale: 3, opacity: 0, rotate: 14 }} animate={{ scale: 1, opacity: 1, rotate: -7 }} transition={{ delay: 0.45, type: "spring", stiffness: 420, damping: 19 }}>{word}</motion.p>
        : <p {...stamp} style={{ rotate: "-7deg" }}>{word}</p>}</div></div></article>;
}

const VERB = { sql: "Queried", read_file: "Read", search: "Searched", git_show: "Opened commit", lineage: "Traced lineage" };
const tables = (sql) => [...new Set([...String(sql).matchAll(/\b(?:from|join)\s+"?([a-z_][\w.]*)/gi)].map((m) => m[1]))].slice(0, 4).map((t) => known(t) ? label(t) : t).join(", ");
export const caption = (e) => ({
  thought: () => plain(e.text), scan: () => "First scan: simple statistics over every table, log and metric", playbook: () => `Opened the playbook “${e.title}”`, suspect: () => `New suspect ${e.id}: ${plain(e.title)}`,
  prediction: () => `${e.id} predicted ${rule(e.expect)}, got ${cut(e.value, 40)}`, tool: () => `${VERB[e.tool] || e.tool} ${(e.tool === "sql" && tables(e.args?.query)) || cut(Object.values(e.args || {})[0], 110)}`, sent_back: () => "The checker sent the answer back",
  fix_sent_back: () => "The checker sent the proposed fix back", conclusion: () => plain(e.text), stage: () => e.text, fix: () => `Proposed: ${plain(e.title)}`, suspicious: () => `Found text that tries to give orders to the agent, in ${e.evidence}`, blocked: () => "Blocked a request that does not only read",
}[e.kind]?.() || e.error || e.kind);

export function Step({ e, open, fresh }) {
  const row = (inner, pad = "pt-1.5") => <li className={`flex gap-4 ${pad}`}><span className="w-10 shrink-0 pt-0.5 text-right text-sm tabular-nums text-soft">{clock(e.t)}</span><div className="min-w-0 flex-1">{inner}</div></li>;
  const note = (tone, title, body) => row(<div className={`rounded-lg px-4 py-2.5 break-words ${tone}`}><b>{title}</b> {body}</div>, "pt-3");
  switch (e.kind) {
    case "thought": return e.text ? row(<p className="font-medium break-words">{plain(e.text)}</p>, "pt-6") : null;
    case "scan": return row(<details open={!!fresh}><summary className="font-semibold text-plum-700">First scan by plain statistics <Cite ids={e.evidence} open={open} /></summary><pre className="code mt-2 max-h-72">{e.text}</pre></details>, "pt-3");
    case "playbook": return note("bg-plum-100", "Playbook:", e.title);
    case "suspect": return note("bg-parcel-100", `New suspect ${e.id}.`, plain(e.title));
    case "prediction": return row(<Slip p={e} open={open} fresh={fresh} />, "pt-3");
    case "sent_back": return note("bg-stop-100", "The checker sent the answer back.", `${e.advice || ""} ${Object.keys(e.problems || {}).length ? `${Object.keys(e.problems).length} problems to fix.` : ""}`);
    case "fix_sent_back": return note("bg-stop-100", "The checker sent the proposed fix back.", list(e.problems).join(" "));
    case "suspicious": return note("bg-stop-100", "This text tries to give orders to the agent. It is treated as data only.", <><Cite ids={e.evidence} open={open} /> <q>{cut(e.text, 220)}</q></>);
    case "blocked": return note("bg-stop-100", "Blocked, because it does not only read.", e.error);
    case "conclusion": return note("bg-go-100", "Conclusion.", plain(e.text));
    case "stage": return row(<h3 className="text-xl font-bold text-plum-900">{e.text}</h3>, "pt-8");
    case "fix": return note("bg-go-100", "Proposed, not applied:", plain(e.title));
    case "tool": {
      const main = Object.values(e.args || {})[0] || "", seen = (e.tool === "sql" && tables(main)) || (e.tool === "lineage" && known(main) && label(main));
      return row(<details><summary className="flex items-baseline gap-2 text-soft"><span className="shrink-0">{VERB[e.tool] || e.tool}</span><span className={`min-w-0 flex-1 truncate ${seen ? "font-semibold text-ink" : "font-mono text-[13px]"}`}>{seen || cut(main, 160)}</span><b className="shrink-0 text-sm text-plum-700">{e.evidence || "no result"}</b></summary>
        <pre className="code mt-2 max-h-72">{text(main)}{"\n\n"}{e.result}</pre></details>);
    }
    default: return row(<p className="text-sm break-words text-wait">{e.kind === "bad_reply" ? "Unreadable reply" : "A step failed"}: {e.error}</p>);
  }
}

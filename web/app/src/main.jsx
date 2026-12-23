import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { motion } from "motion/react";
import "./app.css";
import { api, enc, go, post } from "./api.js";
import { Floor } from "./Floor.jsx";
import { Home } from "./Home.jsx";
import { Live } from "./Live.jsx";
import { caseName, plain, title } from "./names.js";
import { btn, Problem } from "./parts.jsx";
import Report from "./Report.jsx";
import { DECISION, LEVEL, VERDICT } from "./util.js";

/* ---------- finished report ---------- */
function Decide({ path, review, done }) {
  const [note, setNote] = useState(""), [msg, setMsg] = useState(""), [busy, setBusy] = useState(false);
  if (review) return <><p className="text-lg font-bold">{DECISION[review.decision] || review.decision}</p><p className="text-sm text-soft">{review.at}. The agent has changed nothing.</p>{review.note && <p className="mt-2 break-words">{review.note}</p>}{review.next_run && <a className="mt-3 block font-semibold text-plum-700 underline underline-offset-2" href={`#/live/${enc(review.next_run)}`}>Open the follow-up investigation</a>}</>;
  const send = async (decision) => { setBusy(true); setMsg(""); try { const r = await post(`${path}/review`, { decision, note }); if (r.next_run) go(`#/live/${enc(r.next_run)}`); else done(r); } catch (e) { setMsg(e.message); setBusy(false); } };
  return <div><label className="font-bold" htmlFor="note">Your decision</label><textarea id="note" rows="2" maxLength="2000" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note, or a question for the agent" className="mt-2 w-full rounded-lg border border-line p-2.5" />
    <div className="mt-2 grid grid-cols-2 gap-2"><button type="button" disabled={busy} className={btn.plum} onClick={() => send("approve")}>Approve</button><button type="button" disabled={busy} className={btn.plain} onClick={() => send("reject")}>Reject</button><button type="button" disabled={busy} className={`${btn.plain} col-span-2`} onClick={() => send("request_investigation")}>Investigate more</button></div>
    <p role="alert" className="mt-2 text-sm font-semibold text-stop empty:hidden">{msg}</p><p className="mt-2 text-sm text-soft">Approving only records your decision. Nothing is applied.</p></div>;
}

function Finished({ kind, id }) {
  const path = `/reports/${kind}/${enc(id)}`, [d, setD] = useState(null), [err, setErr] = useState("");
  useEffect(() => { setD(null); api(path).then(setD).catch((e) => setErr(e.message)); }, [path]);
  if (!d) return <main className="mx-auto max-w-3xl px-5 py-16">{err ? <><Problem>{err}</Problem><a className={`${btn.plain} mt-6`} href="#/">Back to incidents</a></> : <p className="text-lg text-soft">Opening the report</p>}</main>;
  const files = [["report", "Report"], ["package", "Approval package (JSON)"], ["trace", "Trace"]];
  const panel = <>{kind === "run" ? <Decide path={path} review={d.review} done={(review) => setD({ ...d, review })} /> : <p className="text-soft">Recorded run. Start your own investigation to decide on it.</p>}<p className="mt-4 flex flex-wrap gap-x-4 gap-y-1 border-t border-line pt-4 text-sm">{files.map(([f, t]) => <a key={f} className="font-semibold text-plum-700 underline underline-offset-2" href={`/api${path}/download?file=${f}`}>{t}</a>)}</p></>;
  return <div className="in-app"><Report below={d.broke && <section aria-label="What you really broke" className="mt-4 rounded-2xl bg-parcel p-6 text-ink"><h2 className="font-bold">{d.broke.what === "Send a false alarm" ? "What really happened" : "What was really broken"}</h2><p className="mt-1.5 text-2xl/snug font-extrabold break-words">{plain(d.broke.text)}</p><p className="mt-2">{d.broke.since ? `${d.broke.where}, since ${d.broke.since}. ` : ""}The detective never saw this. Compare it with the answer above.</p></section>} r={d.result} trace={d.trace} Map={Floor} panel={panel} top={d.origin?.parent && <p className="mb-3"><a className="font-semibold text-parcel underline underline-offset-2" href={`#/report/run/${enc(d.origin.parent)}`}>Follow-up of an earlier run</a></p>} /></div>;
}

/* ---------- past runs and results ---------- */
function Past() {
  const [all, setAll] = useState(null), [err, setErr] = useState("");
  useEffect(() => { api("/runs").then(setAll).catch((e) => setErr(e.message)); }, []);
  return <main className="mx-auto max-w-6xl px-5 py-14"><h1 className="wide text-5xl font-extrabold tracking-tight text-plum-900">Your case files</h1>{err && <div className="mt-6"><Problem>{err}</Problem></div>}
    {all && (all.length ? <ul className="mt-8 divide-y divide-line border-y border-line">{all.map((r) => { const done = r.status === "done";
      return <li key={r.id}><a href={`#/${done ? "report/run" : "live"}/${enc(r.id)}`} className="grid gap-x-6 gap-y-1 px-2 py-5 transition hover:bg-mist md:grid-cols-[minmax(0,1fr)_15rem]"><span className="min-w-0"><span className="block text-lg/snug font-semibold break-words">{title(r.incident, r.message)}</span><span className="text-soft">{caseName(r.incident)}, {new Date(r.when * 1000).toLocaleString()}</span></span><span className="md:text-right"><b className="block">{done ? VERDICT[r.verdict] || r.verdict : { running: "Running now", stopped: "Stopped", failed: "Could not finish" }[r.status]}</b><span className="text-soft">{done && [LEVEL[r.confidence], r.review && DECISION[r.review.decision]].filter(Boolean).join(", ")}</span></span></a></li>; })}</ul>
      : <p className="mt-6 text-lg text-soft">No cases yet. <a className="font-semibold text-plum-700 underline" href="#/">Pick a case</a> to start one.</p>)}</main>;
}

const METHOD = { full: "Pramana", no_predictions: "Same agent, no sealed predictions", one_prompt: "One big prompt" }, TONE = { full: "bg-parcel", no_predictions: "bg-plum-500", one_prompt: "bg-plum-200" };
function Results() {
  const [d, setD] = useState(null), [err, setErr] = useState("");
  useEffect(() => { api("/evaluation").then(setD).catch((e) => setErr(e.message)); }, []);
  return <main className="mx-auto max-w-6xl px-5 py-14"><h1 className="wide text-5xl font-extrabold tracking-tight text-plum-900">How often is it right?</h1><p className="mt-4 max-w-2xl text-lg text-soft">Incidents made after the agent was frozen, and never run before. Every method uses the same model. “Wrong but sure” means a wrong answer given with high confidence.</p>{err && <div className="mt-6"><Problem>{err}</Problem></div>}
    {d?.models.map((m) => <section key={m.model} className="mt-12"><h2 className="text-2xl font-extrabold">{m.model}</h2><div className="mt-5 grid gap-6">{m.methods.map((x, i) => <div key={x.method}><p className="flex flex-wrap justify-between gap-x-6 text-lg"><b>{METHOD[x.method]}</b><span className="tabular-nums"><b>{x.right} of {x.runs}</b> right, {x.wrong_high} wrong but sure</span></p>
      <div className="mt-2 flex h-9 overflow-hidden rounded-md bg-mist"><motion.div initial={{ width: 0 }} animate={{ width: `${(100 * x.right) / x.runs}%` }} transition={{ delay: 0.1 + i * 0.12, duration: 0.7, ease: "easeOut" }} className={TONE[x.method]} /><motion.div initial={{ width: 0 }} animate={{ width: `${(100 * x.wrong_high) / x.runs}%` }} transition={{ delay: 0.7 + i * 0.12, duration: 0.3 }} className="ml-0.5 bg-stop" /></div></div>)}</div></section>)}
    {d && !d.models.length && <p className="mt-8 text-lg text-soft">No evaluation results in this copy. Run: python run.py eval</p>}
    {d?.cases.length > 0 && <section className="mt-16"><h2 className="text-2xl font-extrabold">Each incident, Pramana with every model above</h2><ul className="mt-4 divide-y divide-line border-y border-line">{d.cases.map((c) => <li key={c.incident} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-3.5"><span><b>{title(c.incident)}</b> <span className="text-soft">{caseName(c.incident)}, {c.fault.replaceAll("_", " ")}</span></span><span className="flex gap-1.5" role="img" aria-label={`${c.runs.filter(Boolean).length} of ${c.runs.length} right`}>{c.runs.map((ok, i) => <i key={i} className={`size-5 rounded ${ok ? "bg-go" : "bg-stop"}`} />)}</span></li>)}</ul></section>}</main>;
}

function App() {
  const [status, setStatus] = useState({ ready: false, why: "" }), [hash, setHash] = useState(location.hash);
  useEffect(() => { api("/status").then(setStatus).catch((e) => setStatus({ ready: false, why: e.message })); const f = () => { setHash(location.hash); scrollTo({ top: 0, behavior: "instant" }); }; addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  const [view, a, b] = hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  const link = (to, on, t) => <a href={to} aria-current={on ? "page" : undefined} className={`font-semibold whitespace-nowrap hover:text-white ${on ? "text-parcel" : "text-plum-200"}`}>{t}</a>;
  return <><nav className="sticky top-0 z-20 border-b border-white/15 bg-plum-900"><div className="flex h-16 items-center gap-3.5 px-4 sm:gap-7 sm:px-5"><a href="#/" className="wide flex items-center gap-2 text-lg sm:text-xl font-extrabold tracking-tight text-white"><svg viewBox="0 0 32 32" className="size-8" aria-hidden="true"><rect width="32" height="32" rx="7" className="fill-plum-700" /><path d="M8 16.5l5.5 5.5L24 11" fill="none" className="stroke-parcel" strokeWidth="4.5" strokeLinecap="round" strokeLinejoin="round" /></svg>Pramana</a>
    {link("#/", !view || view === "cases", "Cases")}{link("#/runs", view === "runs", "Case files")}{link("#/results", view === "results", "Results")}</div></nav>
    {view === "live" && a ? <Live key={a} id={a} /> : view === "report" && b ? <Finished key={a + b} kind={a} id={b} /> : view === "runs" ? <Past /> : view === "results" ? <Results /> : <Home status={status} mode={view} />}</>;
}
createRoot(document.getElementById("root")).render(<StrictMode><App /></StrictMode>);

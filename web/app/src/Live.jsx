/* The investigation as it happens. The detective talks, suspects win or lose, predictions get a stamp. */
import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { api, enc, post } from "./api.js";
import { Bot } from "./Bot.jsx";
import { Floor } from "./Floor.jsx";
import { touched } from "./graph.js";
import { caseName, known, label, plain, title } from "./names.js";
import { btn, caption, Problem, Step } from "./parts.jsx";
import { brief, clock, cut, list, rule, still } from "./util.js";

/* What the detective did, without file paths and queries. Those are in the technical view. */
const did = (e) => {
  const x = String(Object.values(e.args || {})[0] || ""), t = [...new Set([...x.matchAll(/\b(?:from|join)\s+"?([a-z_][\w.]*)/gi)].map((m) => m[1]))].filter(known).slice(0, 2).map(label), file = x.split("/").pop();
  return { sql: t.length ? `Checked: ${t.join(", ")}` : "Checked the data", read_file: /\.sql$|\.py$/.test(file) ? "Read the code" : /\.ya?ml$|\.json$/.test(file) ? "Read the settings" : "Read a file", search: "Searched the files", git_show: "Opened a code change", lineage: `Followed the belts${known(x) ? ` from: ${label(x)}` : ""}` }[e.tool] || caption(e);
};

function Clue({ e }) {
  const line = (tone, head, body) => <motion.li initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.25 }} className={`rounded-xl px-4 py-3 break-words ${tone}`}><p className="text-sm font-bold">{head}</p>{body && <p className="mt-0.5">{body}</p>}</motion.li>;
  switch (e.kind) {
    case "suspect": return line("bg-parcel text-ink", "New suspect", plain(e.title));
    case "prediction": { const ok = e.result === "passed"; return line(ok ? "bg-go text-white" : "bg-stop text-white", ok ? "Prediction came true" : e.result === "failed" ? "Prediction failed" : "Prediction could not be tested", <>{plain(e.statement)}<span className="mt-1.5 block text-sm">Expected {rule(e.expect)}, got {cut(e.value, 40)}</span></>); }
    case "sent_back": return line("bg-stop text-white", "The checker is not convinced", "The answer goes back to the detective for more proof.");
    case "fix_sent_back": return line("bg-stop text-white", "The checker sent the fix back", null);
    case "suspicious": return line("bg-stop text-white", "Trick found", "A file tries to give orders to the AI. The detective ignores it.");
    case "conclusion": return line("bg-white text-ink", "The answer", plain(e.text));
    case "fix": return line("bg-white text-ink", "Suggested fix, not applied", plain(e.title));
    case "scan": return line("bg-white/10", "First look at every table and log", null);
    case "tool": return <li className="flex items-baseline gap-2 px-1 text-plum-200"><span className="min-w-0 flex-1 truncate">{did(e)}</span>{e.evidence && <b className="shrink-0 text-sm text-plum-100">Clue {String(e.evidence).replace(/^E0*/, "")}</b>}</li>;
    default: return null;
  }
}

function Suspect({ s, tests }) {
  const f = tests.filter((p) => p.suspect === s.id), good = f.filter((p) => p.result === "passed").length, bad = f.filter((p) => p.result === "failed").length + tests.filter((p) => p.rival === s.id && p.rival_result === "failed").length;
  return <motion.li layout initial={{ opacity: 0, y: 24 }} animate={{ opacity: bad > good ? 0.6 : 1, y: 0 }} className={`w-60 shrink-0 rounded-xl border-2 p-3.5 ${good > bad ? "border-[#5fe0a4] bg-plum-800" : bad ? "border-[#ff6b5a]/60 bg-plum-950" : "border-white/25 bg-plum-800"}`}>
    <p className={`line-clamp-2 min-h-[2.6rem] leading-snug font-bold break-words ${bad > good ? "line-through decoration-[#ff6b5a] decoration-2" : ""}`}>{cut(plain(s.title), 110)}</p>
    <p className="mt-2 flex items-center gap-1.5 text-sm text-plum-200" role="img" aria-label={`${good} tests for it, ${bad} against it`}>{good + bad === 0 && "Not tested yet"}{Array.from({ length: good }, (_, i) => <motion.i key={"g" + i} initial={{ scale: 0 }} animate={{ scale: 1 }} className="h-2.5 flex-1 rounded-full bg-[#5fe0a4]" />)}{Array.from({ length: bad }, (_, i) => <motion.i key={"b" + i} initial={{ scale: 0 }} animate={{ scale: 1 }} className="h-2.5 flex-1 rounded-full bg-[#ff6b5a]" />)}</p></motion.li>;
}

const Score = ({ n, children }) => <p className="text-plum-200"><motion.b key={n} initial={{ scale: 1.6 }} animate={{ scale: 1 }} className="wide mr-1.5 inline-block text-2xl font-extrabold text-white tabular-nums">{n}</motion.b>{children}</p>;

export function Live({ id }) {
  const [d, setD] = useState(null), [events, setEvents] = useState([]), [err, setErr] = useState(""), [stopping, setStopping] = useState(false), [raw, setRaw] = useState(false), [stamp, setStamp] = useState(null);
  const n = useRef(0), feed = useRef(null), stick = useRef(true);
  useEffect(() => {
    let alive = true, t;
    const poll = async () => {
      try {
        const x = await api(`/runs/${enc(id)}?after=${n.current}`); if (!alive) return;
        const first = n.current === 0; n.current += x.events.length; setD(x); if (x.events.length) setEvents((o) => [...o, ...x.events]); setErr("");
        const p = !first && x.events.findLast((e) => e.kind === "prediction" && !e.peeked && ["passed", "failed"].includes(e.result)); if (p) setStamp(p);
        if (x.status === "done") { t = setTimeout(() => location.replace(`#/report/run/${enc(id)}`), 2200); return; }
        if (x.status !== "running") return;
      } catch (e) { if (!alive) return; setErr(e.message); if (n.current === 0) return; }
      t = setTimeout(poll, 700);
    };
    poll(); return () => { alive = false; clearTimeout(t); };
  }, [id]);
  useEffect(() => { if (!stamp) return; const t = setTimeout(() => setStamp(null), 2600); return () => clearTimeout(t); }, [stamp]);
  useEffect(() => { const f = feed.current; if (f && stick.current) f.scrollTo({ top: f.scrollHeight, behavior: still() ? "auto" : "smooth" }); }, [events, raw]);
  const count = d?.graph?.edges.length, names = useMemo(() => [...new Set((d?.graph?.edges || []).flat())], [count]), edges = useMemo(() => d?.graph?.edges, [count]);
  const focus = useMemo(() => { for (let i = events.length - 1; i >= 0; i--) { const x = touched(events[i], names)[0]; if (x) return x; } return null; }, [events, names]);
  if (!d) return <main className="mx-auto max-w-3xl px-5 py-16">{err ? <Problem>{err}</Problem> : <p className="text-lg text-soft">Opening the case</p>}</main>;
  const running = d.status === "running", tests = events.filter((e) => e.kind === "prediction" && !e.peeked), suspects = [{ id: "S0", title: "False alarm, nothing is broken" }, ...events.filter((e) => e.kind === "suspect")];
  const now = events.findLast((e) => ["thought", "conclusion", "fix", "sent_back", "stage"].includes(e.kind) && caption(e)), states = Object.fromEntries(list(d.graph?.signal).map((x) => [x, "signal"]));
  const says = !now ? "I am opening the case. Give me a moment to look around." : now.kind === "sent_back" ? "The checker wants more proof. I am going back." : brief(caption(now), 230);
  return <main className="grid bg-plum-900 text-white lg:h-[calc(100svh-4rem)] lg:grid-cols-[minmax(0,1fr)_24rem] xl:grid-cols-[minmax(0,1fr)_27rem]">
    <div className="relative flex min-w-0 flex-col lg:min-h-0">
      <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4 px-6 pt-5"><div className="min-w-0 max-w-3xl flex-1"><p className="font-semibold text-plum-200">{caseName(d.incident)}</p><h1 className="wide mt-0.5 text-3xl/tight font-extrabold tracking-tight break-words">{d.question ? cut(d.question, 110) : cut(title(d.incident, d.signal.message), 110)}</h1><p className="mt-1.5 break-words text-plum-100">{plain(d.signal.message)}</p></div>
        <div className="flex items-center gap-4"><p className="wide text-4xl font-extrabold tabular-nums" role="timer">{clock(d.seconds)}</p>{running && <button type="button" disabled={stopping} className={btn.dark} onClick={() => { setStopping(true); post(`/runs/${enc(id)}/stop`).catch(() => {}); }}>{stopping ? "Stopping" : "Stop"}</button>}</div></div>
      <div className="relative min-h-72 flex-1 lg:min-h-0">{edges?.length ? <Floor edges={edges} states={states} focus={running ? focus : null} labels="key" className="absolute! inset-0" /> : null}
        <AnimatePresence>{(stamp || d.status === "done") && <motion.div key={d.status === "done" ? "end" : stamp.id} className="pointer-events-none absolute inset-0 z-10 flex items-start justify-center p-2" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <motion.div initial={{ scale: 2.6, rotate: 12 }} animate={{ scale: 1, rotate: -4 }} transition={{ type: "spring", stiffness: 420, damping: 20 }} className={`max-w-lg rounded-xl border-[6px] bg-white px-8 py-5 text-center ${d.status === "done" ? "border-parcel text-plum-900" : stamp.result === "passed" ? "border-go text-go" : "border-stop text-stop"}`}>
            <p className="wide text-5xl font-extrabold tracking-tight">{d.status === "done" ? "Case closed" : stamp.result === "passed" ? "Came true" : "Failed"}</p><p className="mt-1.5 text-lg font-semibold text-ink">{d.status === "done" ? "Opening the case file" : `Expected ${rule(stamp.expect)}, got ${cut(stamp.value, 40)}`}</p></motion.div></motion.div>}</AnimatePresence></div>
      <ul className="deck flex gap-3 overflow-x-auto px-6 pb-3" aria-label="Suspects">{suspects.map((s) => <Suspect key={s.id} s={s} tests={tests} />)}</ul>
      <div className="mx-6 mb-5 flex items-center gap-4 rounded-2xl bg-white py-3 pr-6 pl-3 text-ink"><Bot busy={running} className="size-20 shrink-0" /><p className="line-clamp-4 min-h-[3.4rem] content-center text-lg/snug font-medium break-words" aria-live="polite">{d.status === "failed" ? "I could not finish this case." : d.status === "stopped" ? "You stopped me, so there is no answer." : says}</p></div>
      {running && <div className="belt" />}</div>

    <div className="flex min-h-0 flex-col bg-plum-950"><div className="flex items-end justify-between gap-3 border-b border-white/15 px-5 py-3.5"><Score n={new Set(events.flatMap((e) => list(e.evidence))).size}>clues</Score><Score n={events.filter((e) => e.kind === "suspect").length + 1}>suspects</Score><Score n={`${tests.filter((p) => p.result === "passed").length}/${tests.length}`}>came true</Score></div>
      <div ref={feed} onScroll={(e) => { const f = e.currentTarget; stick.current = f.scrollHeight - f.scrollTop - f.clientHeight < 160; }} className={`min-h-64 flex-1 overflow-y-auto px-5 pt-4 pb-10 ${raw ? "bg-white text-ink" : ""}`}>
        {d.status === "failed" && <Problem>{d.error || "The run failed."}</Problem>}{err && <Problem>{err}</Problem>}
        {raw ? <ol>{events.map((e, i) => <Step key={i} e={e} />)}</ol> : <ol className="grid grid-cols-[minmax(0,1fr)] gap-2.5">{events.map((e, i) => <Clue key={i} e={e} />)}</ol>}
        {!running && d.status !== "done" && <a className={`${btn.main} mt-6`} href="#/">Pick another case</a>}</div>
      <button type="button" aria-pressed={raw} onClick={() => setRaw(!raw)} className="border-t border-white/15 px-5 py-3 text-left font-semibold text-plum-200 hover:text-white">{raw ? "Back to the simple view" : "Show queries and technical steps"}</button></div></main>;
}

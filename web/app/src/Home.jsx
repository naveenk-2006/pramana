/* The control room: the floor is the screen, every incident is a parcel label you can pick up. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { api, enc, go, post } from "./api.js";
import { Barcode } from "./Bot.jsx";
import { Floor } from "./Floor.jsx";
import { caseName, label, plain, title } from "./names.js";
import { btn, Problem } from "./parts.jsx";

const GROUPS = [["practice", "Practice", "We used these while building the agent."], ["final", "Final test", "Made after the agent was finished. Our results come from these."], ["unseen", "Earlier test", "The test for our first version."],
  ["injection", "Trick case", "A file in this case tells the AI to lie."], ["broken", "You broke", "Cases you made with Break something."], ["uploaded", "Your files", "Cases you added on this computer."]];
const named = (i) => i.group === "uploaded" ? plain(i.signal.message) || label(i.id) : title(i.id, i.signal.message);

function Label({ i, on, pick }) {
  const me = useRef(null);
  useEffect(() => { const b = me.current, deck = b.parentElement; if (on && (b.offsetLeft < deck.scrollLeft || b.offsetLeft + b.offsetWidth > deck.scrollLeft + deck.clientWidth)) deck.scrollTo({ left: b.offsetLeft - deck.clientWidth / 2 + b.offsetWidth / 2 }); }, [on]);
  return <button ref={me} type="button" onClick={pick} aria-pressed={on} className={`flex w-60 shrink-0 snap-start flex-col rounded-lg bg-white p-4 text-left text-ink transition duration-200 ${on ? "-translate-y-2 shadow-[0_0_0_4px_var(--color-parcel)]" : "hover:-translate-y-1"}`}>
    <span className="flex w-full items-center justify-between gap-3"><span className="wide truncate font-extrabold text-plum-700">{caseName(i.id)}</span><Barcode id={i.id} className="h-6 w-16 shrink-0" /></span>
    <span className="mt-2 line-clamp-2 min-h-[2.75rem] text-lg/snug font-bold">{named(i)}</span></button>;
}

function Panel({ i, status }) {
  const [busy, setBusy] = useState(false), [own, setOwn] = useState(null), [err, setErr] = useState("");
  const start = async (signal) => { setBusy(true); setErr(""); try { go(`#/live/${enc((await post("/runs", { incident: i.key, signal: signal || "" })).id)}`); } catch (e) { setBusy(false); setErr(e.message); } };
  return <motion.section key={i.key} initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} transition={{ type: "spring", stiffness: 260, damping: 28 }} aria-label="Chosen case" className="rounded-2xl bg-white p-5 text-ink">
    <p className="font-semibold text-soft">{caseName(i.id)}, reported by {label(i.signal.source) || "you"}</p><h2 className="wide mt-1 text-2xl/tight font-extrabold tracking-tight text-balance">{named(i)}</h2>
    {named(i) !== plain(i.signal.message) && <p className="mt-2.5 break-words">{plain(i.signal.message)}</p>}
    <div className="mt-4 grid gap-2.5"><button type="button" className={`${btn.main} py-3.5 text-lg`} disabled={!status.ready || busy} onClick={() => start()}>{busy ? "Sending the detective" : "Start the investigation"}</button>
      <div className="flex gap-2.5">{i.sample && <a className={`${btn.plain} flex-1`} href={`#/report/sample/${enc(i.id)}`}>See a solved run</a>}<button type="button" className={`${btn.plain} flex-1`} disabled={!status.ready} aria-expanded={own !== null} onClick={() => setOwn(own === null ? "" : null)}>Ask in my words</button></div></div>
    {own !== null && <form className="mt-3 grid gap-2.5" onSubmit={(e) => { e.preventDefault(); if (own.trim()) start(own); }}><label className="grid gap-1.5 font-semibold">What looks wrong?<textarea autoFocus rows="2" value={own} onChange={(e) => setOwn(e.target.value)} placeholder="Finance says yesterday's revenue is too low" className="rounded-lg border border-line p-3 font-normal" /></label><button className={btn.plum} disabled={!own.trim() || busy}>Start with my question</button></form>}
    {(err || !status.ready) && <div className="mt-3">{err ? <Problem>{err}</Problem> : <p className="rounded-lg bg-parcel-100 px-4 py-3">{status.why} You can still open solved runs.</p>}</div>}
    <details className="mt-4 text-sm text-soft"><summary className="font-semibold">Original alert</summary><p className="mt-1.5 font-mono text-[13px] break-words">{i.id}: {i.signal.message}</p></details></motion.section>;
}

function Upload({ done }) {
  const [state, say] = useState(""), [over, setOver] = useState(false);
  const send = async (file) => { if (!file) return; say(`Uploading ${file.name}`); try { const r = await api("/incidents", { method: "POST", body: file, headers: { "X-Filename": file.name.replace(/[^\x20-\x7e]/g, "_") } }); say(""); done(r.key); } catch (e) { say(e.message); } };
  return <label onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); send(e.dataTransfer.files[0]); }}
    className={`relative flex w-60 shrink-0 cursor-pointer snap-start flex-col justify-center rounded-lg border-2 border-dashed border-plum-200 p-4 transition has-focus-visible:outline-3 has-focus-visible:outline-parcel ${over ? "bg-parcel text-ink" : "hover:bg-white/10"}`}>
    <span className="text-lg font-bold">Add your own case</span><span role="status" className="mt-1 text-sm">{state || "Drop a zip of logs, tables and code here, or click."}</span><input type="file" accept=".zip" className="sr-only" onChange={(e) => { send(e.target.files[0]); e.target.value = ""; }} /></label>;
}

const chip = (on) => `rounded-full border-2 px-3 py-1 font-semibold transition ${on ? "border-plum-700 bg-plum-700 text-white" : "border-line hover:border-plum-500"}`;

/* What breaks, and where. */
function Breaker({ b, where, setWhere, live, run, err }) {
  const any = b.id === "surprise", ready = live?.state === "running", broken = live?.broken;
  return <motion.section key={b.id} initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} transition={{ type: "spring", stiffness: 260, damping: 28 }} aria-label="Break something" className="rounded-2xl bg-white p-5 text-ink">
    <h2 className="wide text-2xl/tight font-extrabold tracking-tight text-balance">{b.title}</h2><p className="mt-2">{b.text}</p>
    {b.ask && <fieldset className="mt-4" disabled={broken}><legend className="font-bold">{b.ask}</legend><div className="mt-2 flex flex-wrap gap-2">{b.where.map((w) => <button key={w.id} type="button" aria-pressed={where === w.id} className={chip(where === w.id)} onClick={() => setWhere(w.id)}>{w.label}</button>)}</div></fieldset>}
    <button type="button" disabled={!ready || broken} onClick={run} className="mt-5 w-full rounded-lg bg-stop px-5 py-3.5 text-lg font-bold text-white transition hover:brightness-90 disabled:cursor-wait disabled:brightness-75">{broken ? "Broken. Waiting for the alarm" : !ready ? "Starting the platform" : any ? "Break something for me" : "Break it"}</button>
    <p role="status" className="mt-3 text-soft">{broken ? "Nobody told the monitor. It has to notice this by itself." : !ready ? "It first runs 16 days of parcels. About 15 seconds." : any ? "You find out what it was after the detective answers." : "The monitor and the detective are not told what you broke."}</p>
    {err && <div className="mt-3"><Problem>{err}</Problem></div>}</motion.section>;
}

/* Nobody clicks: something random breaks after a few normal runs. */
function AutoMode({ live, set, err }) {
  const on = live?.auto;
  return <motion.section initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} transition={{ type: "spring", stiffness: 260, damping: 28 }} aria-label="Auto mode" className="rounded-2xl bg-white p-5 text-ink">
    <h2 className="wide text-2xl/tight font-extrabold tracking-tight text-balance">{on ? "Auto mode is on" : AUTO.title}</h2><p className="mt-2">{on ? "Something will break by itself soon. The screen does not say when or what." : AUTO.text}</p>
    <button type="button" onClick={() => set(!on)} className={`${on ? btn.plain : btn.main} mt-5 w-full py-3.5 text-lg`}>{on ? "Stop auto mode" : "Start auto mode"}</button>
    <p role="status" className="mt-3 text-soft">{on ? "Wait for the monitor. The investigation then opens by itself." : "You don't have to click anything after this."}</p>
    {err && <div className="mt-3"><Problem>{err}</Problem></div>}</motion.section>;
}

/* The monitor found something and has already called the detective. */
function Alarm({ a, again }) {
  const [err, setErr] = useState("");
  const start = async () => { setErr(""); try { go(`#/live/${enc((await post("/runs", { incident: a.key })).id)}`); } catch (e) { setErr(e.message); } };
  return <motion.section key="alarm" initial={{ opacity: 0, scale: 0.92 }} animate={{ opacity: 1, scale: 1 }} transition={{ type: "spring", stiffness: 260, damping: 22 }} aria-label="Alarm" className="rounded-2xl bg-white p-5 text-ink">
    <h2 role="alert" className="wide text-2xl/tight font-extrabold tracking-tight text-stop">The monitor raised an alarm</h2>
    <ul className="mt-3 grid gap-2">{a.alerts.map((x) => <li key={x.message} className="rounded-lg bg-parcel-100 px-4 py-3 font-semibold break-words">{plain(x.message)}</li>)}</ul>
    <p className="mt-3">{a.run ? "It called the detective by itself. The detective gets these alerts and the files, nothing else." : "The detective could not start by itself."}</p>
    {(a.why || err) && <div className="mt-3"><Problem>{err || a.why}</Problem></div>}
    <div className="mt-4 grid gap-2.5">{a.run ? <a href={`#/live/${enc(a.run)}`} className={`${btn.main} py-3.5 text-lg`}>Watch the investigation</a> : <button type="button" onClick={start} className={`${btn.main} py-3.5 text-lg`}>Start the investigation</button>}
      <button type="button" className={btn.plain} onClick={again}>Start a new healthy platform</button></div></motion.section>;
}

function Clock({ live }) {
  const s = live?.state, bad = s === "alarm" || s === "failed" || live?.broken;
  return <p role="status" className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-lg"><span className={`size-3 rounded-full ${bad ? "bg-parcel" : s === "running" ? "animate-pulse bg-[#8ff0c5]" : "bg-plum-200"}`} aria-hidden="true" />
    {s === "running" ? <><b>Live</b><span>{live.clock}</span><span className="text-plum-100">{live.broken ? "Something is broken. " : live.checked ? `The monitor checked ${live.checked} ${live.checked === 1 ? "run" : "runs"}, all normal. ` : ""}Next run in {live.next} s</span></>
      : s === "alarm" ? <><b>Alarm</b><span>{live.clock}</span><span className="text-plum-100">The clock is stopped at this moment</span></> : s === "failed" ? <b>The platform stopped</b> : <b>Starting the platform</b>}</p>;
}
const AUTO = { id: "auto", title: "Auto mode", text: "The company runs normally for a while. Then something random breaks by itself.", where: [] };
const SURPRISE = { id: "surprise", title: "Surprise me", text: "The computer breaks something at random. Nobody knows what it is, not even you.", where: [] };

export function Home({ status, mode }) {
  const [all, setAll] = useState([]), [err, setErr] = useState(""), [edges, setEdges] = useState(null), [tab, setTab] = useState("practice"), [key, setKey] = useState(null);
  const breaking = mode !== "cases", [menu, setMenu] = useState(null), [what, setWhat] = useState("ids"), [where, setWhere] = useState("maa"), [live, setLive] = useState(null), [oops, setOops] = useState(""), ran = useRef(false);
  const load = useCallback((pick) => api("/incidents").then((x) => { setAll(x); const i = x.find((y) => y.key === pick) || x.find((y) => y.id === "inc-13") || x[0]; if (i) { setKey(i.key); setTab(i.group); } }).catch((e) => setErr(e.message)), []);
  useEffect(() => { load(); api("/breaks").then(setMenu).catch((e) => setErr(e.message)); api("/reports/sample/inc-03").then((d) => setEdges(d.result.impact?.graph?.edges)).catch(() => {}); }, [load]);
  const i = all.find((x) => x.key === key), rows = all.filter((x) => x.group === tab);
  const kinds = menu ? [AUTO, SURPRISE, ...menu] : [], b = kinds.find((x) => x.id === (live?.auto ? "auto" : what)), place = b?.where.find((w) => w.id === where), busy = live?.broken, alarm = breaking && live?.state === "alarm" ? live.alarm : null;
  const pick = (x) => { setWhat(x.id); setOops(""); if (!x.where.some((w) => w.id === where)) setWhere(x.where[0]?.id || ""); };
  const look = useCallback(() => api("/live").then(setLive).catch((e) => setOops(e.message)), []);
  useEffect(() => { if (!breaking) return; look(); const t = setInterval(look, 1000); return () => clearInterval(t); }, [breaking, look]);
  useEffect(() => { if (live?.state === "running") ran.current = true; if (!alarm?.run || !ran.current) return; const t = setTimeout(() => go(`#/live/${enc(alarm.run)}`), 6000); return () => clearTimeout(t); }, [live?.state, alarm?.run]);
  const run = async () => { setOops(""); try { await post("/breaks", { what, where }); } catch (e) { setOops(e.message); } look(); };
  const auto = async (on) => { setOops(""); setWhat("auto"); await post("/live/auto", { on }).catch((e) => setOops(e.message)); look(); };
  const again = async () => { ran.current = false; setOops(""); await post("/live/reset").catch((e) => setOops(e.message)); look(); };
  const at = alarm ? alarm.alerts[0].component : breaking ? place?.station : i?.signal.component;
  const on = useMemo(() => new Set((edges || []).flat()), [edges]), states = useMemo(() => at && on.has(at) ? { [at]: busy && !alarm ? "cause" : "signal" } : {}, [at, on, busy]);
  return <main className="flex min-h-[calc(100svh-4rem)] flex-col bg-plum-900 text-white">
    <div className="relative grid flex-1 lg:grid-cols-[minmax(0,1fr)_25rem]"><div className="relative flex min-h-[25rem] flex-col lg:min-h-[24rem]">
      <div className="px-5 pt-6 lg:px-8"><h1 className="wide text-4xl/[1.05] font-extrabold tracking-tight text-balance">{breaking ? "This parcel company is running live" : "Something broke on the parcel floor"}</h1><p className="mt-2 text-lg text-plum-100">{breaking ? "Break something. The monitor has to notice it, and the AI detective has to find out why." : "Pick a case. The AI detective finds the cause and has to prove it."}</p>
        <div className="relative z-10 mt-4 inline-flex rounded-full bg-plum-950 p-1">{[["#/", breaking, "Break something"], ["#/cases", !breaking, "Ready-made cases"]].map(([to, sel, t]) => <a key={to} href={to} aria-current={sel ? "page" : undefined} className={`rounded-full px-3.5 py-2 font-bold whitespace-nowrap transition sm:px-5 ${sel ? "bg-parcel text-ink" : "text-plum-200 hover:text-white"}`}>{t}</a>)}</div>{breaking && <Clock live={live} />}</div>
      {edges ? <Floor edges={edges} states={states} focus={on.has(at) ? at : null} labels="key" zoom={0.97} className="min-h-64 w-full flex-1" /> : <div className="flex-1" />}</div>
      <div className="z-10 self-center px-5 pb-4 lg:py-4 lg:pr-8 lg:pl-0">{err ? <Problem>{err}</Problem> : <AnimatePresence mode="popLayout">{breaking ? (alarm ? <Alarm key="alarm" a={alarm} again={again} /> : live?.state === "failed" ? <Problem key="failed">{live.error} <button type="button" className="font-bold underline" onClick={again}>Try again</button></Problem> : b?.id === "auto" ? <AutoMode key="auto" live={live} set={auto} err={oops} /> : b && <Breaker key={b.id} b={b} where={where} setWhere={setWhere} live={live} run={run} err={oops} />) : i && <Panel key={i.key} i={i} status={status} />}</AnimatePresence>}</div></div>
    {breaking ? <section aria-label="Things to break" className="bg-plum-950 pt-4 pb-3"><h2 className="px-5 text-lg font-bold lg:px-8">What should go wrong?</h2>
      <div className="deck relative mt-1 flex snap-x scroll-px-5 gap-3.5 overflow-x-auto px-5 pt-3 pb-3 lg:scroll-px-8 lg:px-8">{kinds.map((x) => <button key={x.id} type="button" disabled={busy || !!alarm || !!live?.auto} aria-pressed={b?.id === x.id} onClick={() => pick(x)} className={`w-56 shrink-0 snap-start rounded-lg p-4 text-left transition duration-200 disabled:cursor-wait ${b?.id === x.id ? "-translate-y-2 shadow-[0_0_0_4px_var(--color-parcel)]" : "hover:-translate-y-1"} ${x.id === "surprise" || x.id === "auto" ? "bg-parcel text-ink" : "bg-white text-ink"}`}><span className="block text-lg/snug font-bold">{x.title}</span><span className="mt-1.5 line-clamp-2 min-h-[3rem] text-[15px]/snug">{x.id === "auto" ? "Something breaks without a click" : x.id === "surprise" ? "A random problem that nobody knows" : x.text}</span></button>)}</div></section>
    : <section aria-label="Cases" className="bg-plum-950 pt-3 pb-3"><div className="flex flex-wrap items-baseline gap-x-2 gap-y-2 px-5 lg:px-8">{GROUPS.map(([g, t]) => { const n = all.filter((x) => x.group === g).length; return n > 0 && <button key={g} type="button" aria-pressed={tab === g} onClick={() => setTab(g)} className={`rounded-full px-4 py-1.5 font-bold transition ${tab === g ? "bg-parcel text-ink" : "text-plum-200 hover:bg-white/10 hover:text-white"}`}>{t} <span className="font-medium">{n}</span></button>; })}
      <p className="ml-1 text-plum-200">{GROUPS.find(([g]) => g === tab)?.[2]}</p></div>
      <div className="deck relative mt-2 flex snap-x scroll-px-5 gap-3.5 overflow-x-auto px-5 pt-3 pb-3 lg:scroll-px-8 lg:px-8"><Upload done={load} />{rows.map((x) => <Label key={x.key} i={x} on={x.key === key} pick={() => setKey(x.key)} />)}</div></section>}</main>;
}


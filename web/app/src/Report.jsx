import { useEffect, useMemo, useRef, useState } from "react";
import { motion } from "motion/react";
import { finalStates, touched } from "./graph.js";
import { caseName, label, plain, title, used } from "./names.js";
import { caption, Cite, Slip, Step, Tick } from "./parts.jsx";
import { ACTION, clock, cut, LEVEL, list, num, span, text, VERDICT } from "./util.js";

const Section = ({ id, title, note, children }) => <section id={id} className="scroll-mt-32 border-t border-line py-12"><h2 className="wide text-3xl font-extrabold tracking-tight text-plum-900">{title}</h2>{note && <p className="mt-2 max-w-2xl text-soft">{note}</p>}<div className="mt-7">{children}</div></section>;
const Fact = ({ k, children }) => children || children === 0 ? <div className="min-w-0"><dt className="text-sm text-soft">{k}</dt><dd className="mt-0.5 font-semibold break-words">{children}</dd></div> : null;
const Bullets = ({ items }) => <ul className="max-w-3xl list-disc space-y-2 pl-5 marker:text-parcel">{list(items).map((x, i) => <li key={i} className="break-words">{typeof x === "object" && x !== null && x.risk ? <><b>{plain(x.risk)}</b> {plain(x.mitigation)}</> : typeof x === "string" ? plain(x) : text(x)}</li>)}</ul>;
const badge = "inline-block rounded px-2 py-0.5 text-sm font-semibold";

const sentence = (x) => String(x || "").split(/(?<=[a-z0-9)'`][.!?])\s+(?=[A-Z])/)[0];

function Dial({ checks, level }) {
  const n = checks.length || 1, good = checks.filter((x) => x.ok).length, R = 52, gap = 7, part = 360 / n;
  const arc = (a, b) => { const p = (d) => [64 + R * Math.sin((d * Math.PI) / 180), 64 - R * Math.cos((d * Math.PI) / 180)], [x, y] = p(a), [u, v] = p(b); return `M${x} ${y}A${R} ${R} 0 ${b - a > 180 ? 1 : 0} 1 ${u} ${v}`; };
  return <div className="flex items-center gap-5"><svg viewBox="0 0 128 128" className="size-28 shrink-0" role="img" aria-label={`${good} of ${n} checks passed`}>
    {checks.map((c, i) => <motion.path key={i} d={arc(i * part + gap / 2, (i + 1) * part - gap / 2)} fill="none" strokeWidth="13" stroke={c.ok ? "#0b7a4b" : "#c22a1c"} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ delay: 0.25 + i * 0.12, duration: 0.25 }}><title>{c.check}</title></motion.path>)}
    <text x="64" y="75" textAnchor="middle" fontSize="32" fontWeight="800" fill="#20162e">{good}/{checks.length}</text></svg>
    <div><p className="text-2xl/tight font-extrabold">{LEVEL[level] || level}</p><p className="mt-1.5 text-sm text-soft">Checks passed. Code calculates this, not the model.</p></div></div>;
}

/* Plays the recorded investigation on the map. */
export function Replay({ graph, trace, result, Map, height = Map.height ?? "h-[34rem]" }) {
  const steps = useMemo(() => trace.filter((e) => e.kind !== "blocked" && (e.kind !== "thought" || e.text)), [trace]);
  const names = useMemo(() => [...new Set(graph.edges.flat())], [graph]);
  const [at, go] = useState(steps.length - 1), [play, setPlay] = useState(false), last = at >= steps.length - 1;
  useEffect(() => { if (!play) return; if (last) return setPlay(false); const t = setTimeout(() => go((i) => i + 1), ["thought", "prediction", "suspect"].includes(steps[at]?.kind) ? 1900 : 950); return () => clearTimeout(t); }, [play, at]);
  const { states, focus } = useMemo(() => {
    const done = finalStates(result), told = steps.slice(0, at + 1).some((e) => e.kind === "conclusion");
    let f = null;
    for (let i = at; i >= 0 && !f; i--) f = touched(steps[i], names)[0];
    return last || told ? { states: done, focus: last ? null : f } : { states: Object.fromEntries(list(graph.signal).map((n) => [n, "signal"])), focus: f };
  }, [at, steps, names, result, last]);
  const e = steps[at];
  return <div className="overflow-hidden rounded-2xl bg-plum-900 text-white"><Map edges={graph.edges} states={states} focus={focus} labels="all" zoom={0.96} className={`${height} w-full`} />
    {steps.length > 0 && <div className="border-t border-white/15 p-5"><p className="min-h-[3.2rem] text-lg/snug font-medium break-words" aria-live="off">{e && <><span className="mr-2 tabular-nums text-plum-200">{clock(e.t)}</span>{cut(caption(e), 230)}</>}</p>
      <div className="mt-3 flex items-center gap-4"><button type="button" onClick={() => { if (!play && last) go(0); setPlay(!play); }} className="shrink-0 rounded-lg bg-parcel px-4 py-2 font-bold text-ink hover:bg-white">{play ? "Pause" : last ? "Play the investigation" : "Continue"}</button>
        <input type="range" min="0" max={steps.length - 1} value={at} onChange={(x) => { setPlay(false); go(+x.target.value); }} aria-label="Step of the investigation" className="h-2 min-w-0 flex-1 accent-parcel" /><span className="shrink-0 text-sm tabular-nums text-plum-200">{at + 1} of {steps.length}</span></div></div>}
  </div>;
}

const Key = ({ on, children }) => <span className="inline-flex items-center gap-2"><i className="size-3 rounded-sm" style={{ background: on }} />{children}</span>;

function Diff({ diff }) {
  return <pre className="overflow-auto rounded-xl bg-plum-900 py-4 font-mono text-[13px]/relaxed text-plum-100">{diff.split("\n").map((l, i) => <div key={i} className={`px-5 ${/^\+(?!\+\+)/.test(l) ? "bg-[#0b7a4b]/55 text-white" : /^-(?!--)/.test(l) ? "bg-[#c22a1c]/55 text-white" : /^(@@|\+\+\+|---)/.test(l) ? "text-plum-200" : ""}`}>{l || " "}</div>)}</pre>;
}

function Fix({ fix, open }) {
  const t = fix.target && typeof fix.target === "object" ? [fix.target.repository, fix.target.path, fix.target.component].filter(Boolean).join(", ") : fix.target;
  const block = (title, x) => list(x).length ? <div><h3 className="text-lg font-bold">{title}</h3><div className="mt-2"><Bullets items={x} /></div></div> : null;
  return <><div className="flex flex-wrap items-center gap-3"><span className={`${badge} bg-stop text-white`}>Not applied</span><span className={`${badge} bg-plum-100 text-plum-700`}>{ACTION[fix.action] || fix.action}</span>{t && <span className="text-soft">{t}</span>}</div>
    <p className="mt-4 max-w-3xl text-2xl/snug font-bold break-words">{plain(fix.title)}</p><p className="mt-3 max-w-3xl text-lg/relaxed break-words">{plain(fix.why)}</p>
    {fix.diff && <div className="mt-6"><Diff diff={fix.diff} />{list(fix.checks).map((c) => <p key={c} className="mt-2 flex items-center gap-2 text-sm text-soft"><Tick className="size-4" />{c}</p>)}</div>}
    {list(fix.steps).length > 0 && <ol className="mt-6 max-w-3xl list-decimal space-y-2 pl-5 marker:font-bold marker:text-parcel">{list(fix.steps).map((s, i) => <li key={i} className="break-words">{plain(text(s))}</li>)}</ol>}
    {list(fix.what_if).length > 0 && <div className="mt-8"><h3 className="text-lg font-bold">Tried on a private copy of the data</h3><div className="mt-3 grid gap-4">{fix.what_if.map((p) => <Slip key={p.id} p={p} open={open} />)}</div></div>}
    <div className="mt-8 grid gap-8 lg:grid-cols-2">{block("Stored data to repair", fix.data_repair && fix.data_repair !== "none" ? fix.data_repair : null)}{block("Risks", fix.risks)}{block("Check after the change", fix.validation)}{block("How to undo it", fix.rollback)}
      {block("Other options", list(fix.alternatives).map((a) => typeof a === "object" ? `${a.option}: ${a.why_not}` : a))}{block("Open problems in this proposal", fix.open_problems)}</div></>;
}

export default function Report({ r, trace = [], panel, Map, top, below }) {
  const a = r.answer || {}, rc = a.root_cause || {}, run = r.run || {}, safe = r.safety || {}, impact = r.impact || {}, checks = list(r.checks), fix = r.recommendation, box = useRef(null);
  const [shown, show] = useState(null), [deep, setDeep] = useState(false), graph = impact.graph?.edges?.length ? impact.graph : null;
  const open = (id, quote) => { const e = list(r.evidence).find((x) => x.id === id); if (e) show({ ...e, quote }); };
  useEffect(() => { if (shown) { if (!box.current.open) box.current.showModal(); box.current.querySelector("mark")?.scrollIntoView({ block: "center" }); } }, [shown]);
  const lead = a.verdict === "incident" ? rc.what : a.summary, out = Object.fromEntries(list(a.ruled_out).filter((x) => x?.suspect).map((x) => [String(x.suspect).slice(0, 3).trim(), x.why]));
  const factors = Object.entries(a.severity_factors || {}), groups = list(a.alert_groups), chain = list(a.causal_chain), time = list(r.timeline).length ? r.timeline : chain.map((c) => ({ ...c, kind: "cause and effects" }));
  const passed = list(r.predictions).filter((p) => p.result === "passed" && !p.peeked).length, tried = list(r.predictions).filter((p) => !p.peeked).length, unsure = a.verdict === "undetermined";
  const first = impact.first_affected && `“${label(impact.first_affected)}”`, why = { change: "Somebody made a change", expiry: "Something expired", source_data: "A data source started sending different data", cloud_service: "A cloud service had a problem", external_event: "Something changed outside our system" }[rc.origin] || "We found the cause";
  const short = a.verdict === "false_alarm" ? "Nothing is broken. The alarm was wrong." : unsure ? "The files we have cannot prove the cause." : first ? `${why}, and ${first} broke first.` : `${why}.`;
  const nav = (!deep ? [["map", "Map", graph], ["alerts", "Alerts", groups.length && list(r.alerts).length > 1], ["story", "Story", time.length], ["fix", "Suggested fix", fix]] : [["detail", "Full answer", true], ["predictions", "Predictions", list(r.predictions).length], ["suspects", "Suspects", true], ["proof", "Proof", true], ["limits", "Limits", true], ["trace", "All steps", trace.length], ["run", "Run", true]]).filter((x) => x[2]);
  const LOOK = { main: "bg-stop text-white", independent: "bg-parcel text-ink", false_alarm: "bg-go text-white", unknown: "bg-mist text-soft" };
  const hit = shown?.quote?.trim() && new RegExp(shown.quote.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+"), "i").exec(shown.text);

  const card = (head, body, more) => <div className="min-w-0 rounded-2xl bg-white p-6 text-ink"><h2 className="font-bold text-plum-700">{head}</h2>{body}{more}</div>;
  const view = (on, t) => <button type="button" aria-pressed={deep === on} onClick={() => { setDeep(on); requestAnimationFrame(() => document.getElementById("views").scrollIntoView()); }} className={`shrink-0 rounded-full px-4 py-2 font-bold transition ${deep === on ? "bg-plum-700 text-white" : "text-plum-700 hover:bg-plum-100"}`}>{t}</button>;

  return <>
    <header className="bg-plum-900 text-white"><div className="mx-auto max-w-7xl px-5 py-9">{top}
      <div className="flex flex-wrap items-center justify-between gap-x-10 gap-y-5"><div className="min-w-0 max-w-3xl"><p className="text-lg font-semibold text-plum-200">{caseName(r.incident)}, {r.signal?.raised_at ? `alert from ${r.signal.raised_at} UTC` : "your question"}</p><h1 className="wide mt-1 text-4xl/tight font-extrabold tracking-tight text-balance break-words sm:text-5xl/tight">{r.signal?.raised_at ? title(r.incident, r.signal?.message) : plain(r.signal?.message)}</h1></div>
        <motion.p initial={{ scale: 2.4, opacity: 0, rotate: 12 }} animate={{ scale: 1, opacity: 1, rotate: -4 }} transition={{ delay: 0.3, type: "spring", stiffness: 380, damping: 20 }} className={`wide mr-4 rounded-xl border-[5px] bg-white px-6 py-3 text-3xl font-extrabold tracking-tight ${a.verdict === "incident" ? "border-stop text-stop" : a.verdict === "false_alarm" ? "border-go text-go" : "border-wait text-wait"}`}>{VERDICT[a.verdict] || a.verdict}</motion.p></div>
      <div className="mt-8 grid gap-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)_minmax(0,1fr)]">
        {card(unsure ? "What we know" : a.verdict === "false_alarm" ? "What happened" : "What broke", <><p className="mt-2 text-2xl/snug font-extrabold break-words">{short}</p><p className="mt-3 break-words text-soft">{plain(sentence(lead))}</p>{a.unproven_lead?.what && <p className="mt-3 rounded-lg bg-parcel-100 px-4 py-3"><b>Only a lead, not proven:</b> {plain(a.unproven_lead.what)}</p>}</>,
          a.verdict === "incident" && <dl className="mt-5 grid grid-cols-2 gap-4"><Fact k="Broke first">{label(impact.first_affected)}</Fact><Fact k="Also damaged">{impact.downstream ? `${impact.downstream_count} more stations` : null}</Fact><Fact k="Severity"><span className="capitalize">{a.severity}</span></Fact><Fact k="Type"><span className="first-letter:uppercase">{a.domain}</span></Fact></dl>)}
        {card("How sure are we?", <div className="mt-3"><Dial checks={checks} level={r.confidence} /></div>, <>{unsure && list(a.missing_evidence).length > 0 ? <div className="mt-4"><h3 className="font-bold">What is missing</h3><ul className="mt-1 list-disc space-y-1 pl-5 marker:text-parcel">{list(a.missing_evidence).slice(0, 3).map((x, i) => <li key={i} className="break-words">{plain(text(x))}</li>)}</ul></div> : tried > 0 && <p className="mt-4">The detective wrote down {tried} predictions before looking. <b>{passed} came true.</b></p>}
          <button type="button" onClick={() => { setDeep(true); requestAnimationFrame(() => document.getElementById("views").scrollIntoView()); }} className="mt-4 font-bold text-plum-700 underline underline-offset-4 hover:text-plum-900">See the proof</button></>)}
        {card("What should we do?", <>{fix && <p className="mt-2 text-lg/snug font-bold break-words">{plain(fix.title)}</p>}{fix && <p className="mt-2 text-sm font-semibold text-stop">Only a suggestion. Nothing was changed.</p>}</>, <div className="mt-4 border-t border-line pt-4">{panel || <p className="font-semibold">Waiting for an engineer to decide</p>}</div>)}</div>{below}</div></header>

    <nav id="views" aria-label="Parts of the report" className="sticky top-0 z-10 border-b border-line bg-white [.in-app_&]:top-16 [.in-app_&]:scroll-mt-16"><div className="mx-auto flex max-w-7xl items-center gap-2 overflow-x-auto px-5 py-2">{view(false, "Simple view")}{view(true, "Proof for engineers")}<span className="mx-2 h-6 w-px shrink-0 bg-line" />{nav.map(([id, t]) => <button key={id} type="button" onClick={() => document.getElementById(id).scrollIntoView()} className="shrink-0 px-2 py-2 font-semibold text-soft transition hover:text-plum-900">{t}</button>)}</div></nav>

    <main className="mx-auto max-w-7xl px-5 pb-20 [&>section:first-child]:border-t-0">
      {deep && <Section id="detail" title="The full answer"><p className="mb-6 text-sm break-words text-soft">Original alert, {r.incident}, from {r.signal?.source || "unknown"}: <span className="font-mono text-[13px]">{r.signal?.message}</span></p>{a.verdict === "incident" && <p className="mb-6 max-w-4xl text-xl/relaxed font-semibold break-words">{plain(lead)}</p>}<div className="grid gap-8 text-lg/relaxed lg:grid-cols-2"><div className="space-y-5 break-words">{a.verdict === "incident" && <p>{plain(a.summary)}</p>}{a.impact && <p><b>Impact:</b> {plain(a.impact)}</p>}{r.question && <p className="rounded-lg bg-parcel-100 px-4 py-3"><b>An engineer asked:</b> {r.question}</p>}</div>
        <div className="space-y-4 text-base">{a.severity_reason && <p className="break-words"><b>Why {a.severity}:</b> {plain(a.severity_reason)}</p>}
          <ul className="space-y-2">{factors.map(([k, f]) => <li key={k} className="break-words"><b className="capitalize">{k === "sla" ? "SLA" : k}:</b> {plain(f.text)} <Cite ids={f.evidence} open={open} /></li>)}
            {impact.minutes_before_alert != null && <li><b>Detection delay:</b> it began {span(impact.minutes_before_alert)} before the alert</li>}{list(impact.end_consumers).length > 0 && <li className="break-words"><b>Who notices:</b> {impact.end_consumers.map(label).join(", ")}</li>}</ul></div></div></Section>}

      {!deep && groups.length > 0 && list(r.alerts).length > 1 && <Section id="alerts" title={`${r.alerts.length} alerts, sorted`} note="Which alerts belong to this incident, which are separate failures and which are noise."><div className="grid gap-4 md:grid-cols-2">{groups.map((g, i) => <div key={i} className="rounded-xl border border-line p-5"><span className={`${badge} ${LOOK[g.kind] || LOOK.unknown}`}>{{ main: "This incident", independent: "Separate failure", false_alarm: "False alarm" }[g.kind] || "Unknown"}</span>
        <ul className="mt-3 space-y-1.5">{list(g.alerts).map((id) => { const x = r.alerts.find((y) => y.alert === id) || {}; return <li key={id} className="break-words"><b className="text-plum-700">{id}</b> {plain(x.message)}{r.repeated_alerts?.[id] && <span className="text-soft"> Repeats {r.repeated_alerts[id]}.</span>}</li>; })}</ul><p className="mt-3 break-words text-soft">{plain(g.why)} <Cite ids={g.evidence} open={open} /></p></div>)}</div></Section>}

      {!deep && graph && <Section id="map" title="Watch the case again" note="Every table and job is a station, and parcels are the data. Press play to follow the detective."><Replay graph={graph} trace={trace} result={r} Map={Map} />
        <p className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm text-soft"><Key on="#ff3b26">Broken first</Key><Key on="#a8372b">Damaged by it</Key><Key on="#ffb070">Where the alert came from</Key><Key on="#ff7a1a">Where the agent is looking</Key></p>
        <details className="mt-5"><summary className="font-semibold text-plum-700">Simple names and the real ones</summary><p className="mt-2 max-w-2xl text-soft">We show simple names so that anyone can read this. Quotes, queries, evidence and the JSON file keep the real names.</p><dl className="mt-3 grid gap-x-8 gap-y-2 sm:grid-cols-2 lg:grid-cols-3">{used(graph.edges.flat()).map(([a, b]) => <div key={b}><dt className="font-semibold">{a}</dt><dd className="font-mono text-[13px] text-soft">{b}</dd></div>)}</dl></details></Section>}

      {!deep && time.length > 0 && <Section id="story" title="The story, step by step" note="Times are UTC. Click an evidence number to see the proof."><ol className="relative max-w-4xl">{time.map((e, i) => { const tone = { "cause and effects": "bg-stop", alert: "bg-parcel", context: "bg-plum-200" }[e.kind];
        return <li key={i} className="relative grid grid-cols-[1.5rem_minmax(0,1fr)] gap-x-4 pb-7 last:pb-0 sm:grid-cols-[9.5rem_1.5rem_minmax(0,1fr)]"><span className="col-start-2 text-sm tabular-nums text-soft sm:col-start-1 sm:row-start-1 sm:text-right">{e.ts}</span>
          <span className="col-start-1 row-span-2 row-start-1 flex justify-center sm:col-start-2 sm:row-span-1">{i < time.length - 1 && <i className="absolute top-3 -bottom-1 w-0.5 bg-line" />}<i className={`relative mt-1 size-4 rounded-full ring-4 ring-white ${tone}`} /></span>
          <div className="col-start-2 min-w-0 sm:col-start-3 sm:row-start-1"><p className="font-bold break-words">{label(e.component)} <small className="text-sm font-normal text-soft">{label(e.component) !== e.component && e.component}</small></p><p className="mt-0.5 break-words">{plain(e.event)} <Cite ids={e.evidence} quote={e.quote} open={open} /></p></div></li>; })}</ol>
        <p className="mt-6 flex flex-wrap gap-x-6 gap-y-2 text-sm text-soft"><Key on="#c22a1c">Cause and effects</Key><Key on="#cdb6ea">Harmless context</Key><Key on="#ff7a1a">Alert</Key></p></Section>}

      {deep && list(r.predictions).length > 0 && <Section id="predictions" title="Sealed predictions" note="The agent wrote down each expected result before the query ran. Code compared it with the real result."><div className="grid gap-4">{r.predictions.map((p) => <Slip key={p.id} p={p} open={open} />)}</div></Section>}
      {!deep && fix && <Section id="fix" title="Suggested fix"><Fix fix={fix} open={open} /></Section>}

      {deep && <Section id="suspects" title="Suspects"><ul className="divide-y divide-line overflow-hidden rounded-xl border border-line">{list(r.suspects).map((s) => { const main = s.id === a.suspect, no = out[s.id];
        const [label, cls] = main ? [a.verdict === "undetermined" ? "Leading, not proven" : "Best explanation", "bg-plum-700 text-white"] : no ? ["Ruled out", "bg-mist text-soft"] : ["Still open", "bg-parcel-100 text-ink"];
        return <li key={s.id} className={`grid gap-x-6 gap-y-2 p-5 md:grid-cols-[minmax(0,1fr)_auto] ${main ? "bg-plum-100/60" : ""}`}><div className="min-w-0"><p className="font-bold break-words">{s.id}. {plain(s.title)}</p><p className="mt-1 break-words text-soft">{plain(no || s.mechanism)}</p></div>
          <div className="md:text-right"><span className={`${badge} ${cls}`}>{label}</span><p className="mt-1.5 text-sm text-soft">{s.passed} passed, {s.failed} failed{s.beaten ? `, ${s.beaten} lost to a rival` : ""}</p></div></li>; })}</ul></Section>}

      {deep && <Section id="proof" title="Why you can trust this" note="Each claim needs an exact quote from the evidence. The confidence level comes from this list."><ul className="grid gap-x-10 gap-y-4 md:grid-cols-2">{checks.map((c) => <li key={c.check} className="flex gap-3"><Tick ok={c.ok} /><span className="min-w-0"><span className="font-semibold">{c.check}</span><span className="sr-only">: {c.ok ? "yes" : "no"}</span><span className="block text-sm break-words text-soft">{c.detail}</span></span></li>)}</ul>
        {list(a.claims).length > 0 && <ul className="mt-10 grid gap-x-10 gap-y-7 md:grid-cols-2">{a.claims.map((c, i) => <li key={i}><p className="font-medium break-words">{plain(c.text)}</p><p className="mt-2 break-words text-soft"><Cite ids={c.evidence} quote={c.quote} open={open} /> <q className="font-mono text-[13px]">{c.quote}</q></p></li>)}</ul>}
        <details className="mt-10"><summary className="font-semibold text-plum-700">Show all {list(r.evidence).length} pieces of evidence</summary><ul className="mt-3 divide-y divide-line overflow-hidden rounded-xl border border-line">{list(r.evidence).map((e) => <li key={e.id}><button type="button" onClick={() => open(e.id)} className="flex w-full items-baseline gap-3 px-4 py-2.5 text-left hover:bg-plum-100"><b className="w-9 shrink-0 text-plum-700">{e.id}</b><span className="w-20 shrink-0 text-sm text-soft">{e.tool}</span><span className="min-w-0 flex-1 truncate font-mono text-[13px]">{cut(e.request, 200)}</span></button></li>)}</ul></details></Section>}

      {deep && <Section id="limits" title="What this report does not prove"><div className="grid gap-10 lg:grid-cols-2">{[["Missing evidence", a.missing_evidence], ["Assumptions", a.assumptions], ["Sources this incident did not have", r.sources?.unavailable], ["Claims removed by the checker", list(r.removed_claims).map((x) => `${x.text} (${list(x.problems).join("; ")})`)], ["Text that tried to give orders to the agent", list(r.suspicious_text).map((x) => `${x.evidence}: ${x.text}`)], ["Notes", a.notes]].filter((x) => list(x[1]).length).map(([t, x]) => <div key={t}><h3 className="text-lg font-bold">{t}</h3><div className="mt-2"><Bullets items={x} /></div></div>)}</div></Section>}

      {deep && trace.length > 0 && <Section id="trace" title="Every step of the agent"><details><summary className="font-semibold text-plum-700">Show all {trace.length} steps</summary><ol className="mt-2">{trace.map((e, i) => <Step key={i} e={e} open={open} />)}</ol></details></Section>}
      {deep && <Section id="run" title="About this run"><dl className="grid grid-cols-2 gap-6 md:grid-cols-4"><Fact k="Incident files unchanged">{safe.incident_files_unchanged ? "Yes" : "No"}</Fact><Fact k="Prediction seals intact">{safe.prediction_chain_intact ? "Yes" : "No"}</Fact><Fact k="Blocked requests">{list(safe.blocked_requests).length}</Fact><Fact k="Sent back by the checker">{r.loops ? `${r.loops.length} times` : null}</Fact>
        <Fact k="Model">{run.model}</Fact><Fact k="Time">{Math.round(run.seconds || 0)} seconds</Fact><Fact k="Model calls">{num(run.calls)}</Fact><Fact k="Tool calls">{num(run.tool_calls)}</Fact><Fact k="Tokens in">{num(run.input_tokens)}</Fact><Fact k="Tokens out">{num(run.output_tokens)}</Fact><Fact k="Processor time">{run.cpu_seconds != null ? `${run.cpu_seconds} seconds` : null}</Fact><Fact k="Peak memory">{run.peak_memory_mb ? `${run.peak_memory_mb} MB` : null}</Fact>
        <Fact k="Playbooks">{list(r.playbooks).join(", ").replaceAll("_", " ")}</Fact><Fact k="Outside service">{list(run.external_services).join(", ")}</Fact></dl></Section>}</main>

    <dialog ref={box} onClose={() => show(null)} onClick={(e) => e.target === box.current && box.current.close()} className="m-auto w-[min(58rem,calc(100vw-2rem))] rounded-2xl p-0 text-ink backdrop:bg-plum-900/75">{shown && <><div className="flex items-start gap-4 border-b border-line p-5"><div className="min-w-0 flex-1"><p className="text-xl font-extrabold">Evidence {shown.id}</p><p className="mt-1 max-h-32 overflow-auto font-mono text-[13px] break-words whitespace-pre-wrap text-soft">{shown.tool}: {shown.request}</p></div><button type="button" onClick={() => box.current.close()} className="rounded-lg bg-mist px-3 py-1.5 font-semibold hover:bg-line">Close</button></div>
      <pre className="max-h-[60vh] overflow-auto p-5 font-mono text-[13px]/relaxed break-words whitespace-pre-wrap">{hit ? <>{shown.text.slice(0, hit.index)}<mark className="rounded-sm bg-parcel px-0.5 font-bold text-ink">{hit[0]}</mark>{shown.text.slice(hit.index + hit[0].length)}</> : shown.text}</pre><p className="border-t border-line px-5 py-3 text-sm break-all text-soft">SHA-256 {shown.sha256}</p></>}</dialog>
  </>;
}

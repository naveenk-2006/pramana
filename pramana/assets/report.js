/* Draws a diagnosis. Used by the web app and by the standalone report.html, so both always look the same.
   Everything that comes from an incident goes through esc() because logs can contain anything. */
(() => {
  const esc = (x) => String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const list = (x) => (Array.isArray(x) ? x : x ? [x] : []);
  const cut = (x, n) => { const s = typeof x === "object" && x !== null ? JSON.stringify(x) : String(x ?? ""); return s.length > n ? s.slice(0, n) + "…" : s; };
  const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const VERDICT = { incident: "Real incident", false_alarm: "False alarm", undetermined: "Not enough evidence" };
  const LEVEL = { HIGH: "High confidence", MEDIUM: "Medium confidence", LOW: "Low confidence", INSUFFICIENT: "Not proven" };
  const OPS = { "==": "exactly", "!=": "anything but", ">": "more than", ">=": "at least", "<": "less than", "<=": "at most" };
  const rule = (e) => !e ? "-" : e.op === "between" ? `${list(e.value)[0]} to ${list(e.value)[1]}` : `${OPS[e.op] || e.op} ${cut(e.value, 60)}`;

  const tick = `<svg viewBox="0 0 20 20" class="size-5 shrink-0" aria-hidden="true"><circle cx="10" cy="10" r="10" class="fill-go"/><path d="M5.8 10.4l2.8 2.8 5.6-6" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const cross = `<svg viewBox="0 0 20 20" class="size-5 shrink-0" aria-hidden="true"><circle cx="10" cy="10" r="10" class="fill-stop"/><path d="M6.8 6.8l6.4 6.4m0-6.4l-6.4 6.4" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/></svg>`;

  const cite = (ids, quote) => list(ids).map((i) =>
    `<button type="button" data-ev="${esc(i)}" data-quote="${esc(quote || "")}" class="mr-1 inline-block cursor-pointer rounded bg-plum-100 px-1.5 text-sm font-semibold text-plum-700 underline-offset-2 hover:bg-plum-700 hover:text-white">${esc(i)}</button>`).join("");

  const section = (id, title, body, note = "") => !body ? "" :
    `<section id="${id}" class="scroll-mt-20 border-t border-line py-10"><h2 class="text-2xl font-bold tracking-tight text-plum-900">${title}</h2>${note ? `<p class="mt-1 max-w-2xl text-soft">${note}</p>` : ""}<div class="mt-6">${body}</div></section>`;

  // the sealed slip: torn like a courier receipt, prediction on one side and the real result on the other
  function slip(p) {
    const ok = p.result === "passed", bad = p.result === "failed";
    const rival = p.rival_result ? `<p class="mt-2 text-sm text-soft">${esc(p.rival)} expected ${esc(rule(p.rival_expect))}, ${p.rival_result === "failed" ? "so it lost this test" : "so it also fits this result"}.</p>` : "";
    return `<article class="slip grid overflow-hidden rounded-lg border border-line bg-white md:grid-cols-[minmax(0,1fr)_17rem]">
      <div class="p-5"><p class="text-sm text-soft"><b class="text-plum-700">${esc(p.id)}</b> for suspect ${esc(p.suspect)} ${cite(p.evidence)}</p>
        <p class="mt-1.5 text-lg/snug font-medium break-words">${esc(p.statement)}</p>${rival}
        <details class="mt-3 text-sm"><summary class="cursor-pointer font-medium text-plum-700">Show the query and the seal</summary>
          <pre class="mt-2 max-h-72 overflow-auto rounded bg-mist p-3 font-mono text-[13px] whitespace-pre-wrap break-words">${esc([...list(p.setup), p.sql].join("\n"))}</pre>
          <p class="mt-2 break-all text-soft">Sealed before the query ran: ${esc(p.seal)}</p></details></div>
      <div class="slip-stub relative flex flex-wrap items-center gap-x-6 gap-y-3 border-t-2 border-dashed border-line bg-mist p-5 md:flex-nowrap md:border-t-0 md:border-l-2">
        <dl class="grid min-w-0 flex-1 grid-cols-2 gap-3 md:grid-cols-1"><div><dt class="text-sm text-soft">Predicted</dt><dd class="font-semibold break-words">${esc(rule(p.expect))}</dd></div>
        <div><dt class="text-sm text-soft">Got</dt><dd class="font-semibold break-words">${esc(cut(p.value, 90))}</dd></div></dl>
        <p class="stamp ${ok ? "text-go" : bad ? "text-stop" : "text-wait"}">${ok ? "Came true" : bad ? "Failed" : "Error"}${p.peeked ? `<span class="block text-xs font-medium">not counted</span>` : ""}</p></div></article>`;
  }

  // one step of the investigation, for the live page and for the replay
  function step(e) {
    const at = `<span class="w-10 shrink-0 pt-0.5 text-right text-sm tabular-nums text-soft">${clock(e.t)}</span>`;
    const row = (inner, cls = "") => `<li class="flex gap-4 ${cls}">${at}<div class="min-w-0 flex-1">${inner}</div></li>`;
    if (e.kind === "thought") return row(`<p class="font-medium break-words">${esc(e.text)}</p>`, "pt-5");
    if (e.kind === "suspect") return row(`<p class="rounded-md bg-parcel-100 px-3 py-2 break-words"><b>New suspect ${esc(e.id)}.</b> ${esc(e.title)}</p>`, "pt-2");
    if (e.kind === "prediction") return row(slip(e), "pt-3");
    if (e.kind === "sent_back") return row(`<div class="rounded-md bg-stop/10 px-3 py-2 break-words"><b>The checker sent the answer back.</b> ${esc(e.advice || "")}${list(e.problems).length ? ` ${list(e.problems).length} claim problems to fix.` : ""}</div>`, "pt-3");
    if (e.kind === "tool") {
      const what = e.args || {}, verb = { sql: "Queried", read_file: "Read", search: "Searched", git_show: "Opened commit", lineage: "Traced lineage" }[e.tool] || e.tool;
      const main = what.query || what.path || what.pattern || what.commit || what.table || Object.values(what)[0] || "";
      return row(`<details class="group"><summary class="flex cursor-pointer items-baseline gap-2 text-soft"><span class="shrink-0">${esc(verb)}</span><span class="min-w-0 flex-1 truncate font-mono text-[13px]">${esc(cut(main, 160))}</span><b class="shrink-0 text-sm text-plum-700">${esc(e.evidence || "no result")}</b></summary>
        <pre class="mt-2 max-h-72 overflow-auto rounded bg-mist p-3 font-mono text-[13px] whitespace-pre-wrap break-words">${esc(typeof main === "string" ? main : JSON.stringify(main))}\n\n${esc(e.result)}</pre></details>`, "pt-1.5");
    }
    return row(`<p class="text-sm break-words text-wait">${e.kind === "tool_error" ? "A step failed" : "Unreadable reply"}: ${esc(e.error)}</p>`, "pt-1.5");
  }

  function render(r, extra = {}) {
    const a = r.answer || {}, rc = a.root_cause || {}, run = r.run || {}, safe = r.safety || {}, checks = list(r.checks), chain = list(a.causal_chain);
    const passed = checks.filter((c) => c.ok).length;
    const headline = a.verdict === "incident" ? rc.what : a.summary;

    const hero = `<header class="bg-plum-900 text-white"><div class="mx-auto grid max-w-6xl gap-10 px-5 py-12 lg:grid-cols-[minmax(0,1fr)_20rem] lg:py-16">
      <div><p class="text-plum-200">${esc(r.incident)}, reported by ${esc(r.signal?.source || "unknown")}: ${esc(r.signal?.message)}</p>
        <h1 class="mt-5 text-5xl font-extrabold tracking-tight sm:text-6xl">${esc(VERDICT[a.verdict] || a.verdict)}</h1>
        <p class="mt-5 max-w-3xl text-xl/relaxed break-words text-plum-100">${esc(headline)}</p></div>
      <div class="self-start rounded-xl bg-white p-6 text-ink"><p class="text-2xl font-bold">${esc(LEVEL[r.confidence] || r.confidence)}</p>
        <div class="mt-4 flex gap-1" aria-hidden="true">${checks.map((c) => `<span class="h-3 flex-1 rounded-sm ${c.ok ? "bg-go" : "bg-stop"}"></span>`).join("")}</div>
        <p class="mt-3 text-soft">${passed} of ${checks.length} checks passed. Code calculates this, not the model.</p>
        ${extra.panel || `<p class="mt-4 border-t border-line pt-4 font-medium">Waiting for an engineer to decide</p>`}</div></div></header>`;

    const fact = (k, v) => v ? `<div><dt class="text-sm text-soft">${k}</dt><dd class="mt-0.5 font-semibold break-words">${esc(v)}</dd></div>` : "";
    const about = `<div class="grid gap-8 py-10 lg:grid-cols-[minmax(0,1fr)_20rem]"><div class="max-w-3xl space-y-5 text-lg/relaxed break-words">
        ${a.verdict === "incident" ? `<p>${esc(a.summary)}</p>` : ""}
        ${a.unproven_lead ? `<p><b>Lead, not proven:</b> ${esc(a.unproven_lead.what)}</p>` : ""}
        ${a.impact ? `<p><b>Impact:</b> ${esc(a.impact)}</p>` : ""}</div>
      <dl class="grid grid-cols-2 content-start gap-5">${fact("Severity", a.severity)}${fact("Type", a.domain)}${a.verdict === "incident" ? fact("Where it began", rc.component) + fact("When (UTC)", rc.when) : fact("Raised at (UTC)", r.signal?.raised_at)}</dl></div>`;

    const journey = chain.length ? `<ol class="journey" style="--n:${Math.min(chain.length, 6)}">${chain.map((c) =>
      `<li><p class="text-sm tabular-nums text-soft">${esc(c.ts)}</p><p class="mt-1 font-bold break-words">${esc(c.component)}</p><p class="mt-1 text-[15px]/snug break-words">${esc(c.event)}</p><p class="mt-2">${cite(c.evidence, c.quote)}</p></li>`).join("")}</ol>` : "";

    const why = checks.length ? `<ul class="grid gap-x-10 gap-y-4 md:grid-cols-2">${checks.map((c) => `<li class="flex gap-3">${c.ok ? tick : cross}<span class="min-w-0"><span class="font-medium">${esc(c.check)}</span><span class="sr-only">: ${c.ok ? "yes" : "no"}</span><span class="block text-sm break-words text-soft">${esc(c.detail)}</span></span></li>`).join("")}</ul>` : "";

    const out = new Map(list(a.ruled_out).filter((x) => x && typeof x === "object").map((x) => [String(x.suspect ?? "").slice(0, 3).trim(), x]));
    const suspects = `<ul class="divide-y divide-line overflow-hidden rounded-lg border border-line bg-white">${list(r.suspects).map((s) => {
      const main = s.id === a.suspect, no = out.get(s.id); out.delete(s.id);
      const [label, cls] = main ? [a.verdict === "undetermined" ? "Leading, not proven" : "Best explanation", "bg-plum-700 text-white"] : no ? ["Ruled out", "bg-mist text-soft"] : ["Still open", "bg-parcel-100 text-ink"];
      return `<li class="grid gap-x-6 gap-y-2 p-5 md:grid-cols-[minmax(0,1fr)_auto] ${main ? "bg-plum-100/60" : ""}"><div class="min-w-0"><p class="font-semibold break-words">${esc(s.id)}. ${esc(s.title)}</p>${no ? `<p class="mt-1 break-words text-soft">${esc(no.why)}</p>` : s.mechanism ? `<p class="mt-1 break-words text-soft">${esc(s.mechanism)}</p>` : ""}</div>
        <div class="md:text-right"><span class="inline-block rounded px-2 py-0.5 text-sm font-semibold ${cls}">${label}</span><p class="mt-1.5 text-sm text-soft">${s.passed} passed, ${s.failed} failed${s.beaten ? `, ${s.beaten} lost to a rival` : ""}</p></div></li>`; }).join("")}
      ${[...out.values()].map((x) => `<li class="p-5"><p class="font-semibold break-words">${esc(x.suspect)}</p><p class="mt-1 break-words text-soft">${esc(x.why)}</p></li>`).join("")}</ul>`;

    const claims = list(a.claims).length ? `<ul class="grid gap-x-10 gap-y-7 md:grid-cols-2">${list(a.claims).map((c) => `<li><p class="break-words">${esc(c.text)}</p><p class="mt-2 break-words text-soft">${cite(c.evidence, c.quote)} <q class="font-mono text-[13px]">${esc(c.quote)}</q></p></li>`).join("")}</ul>` : "";
    const bullets = (xs) => xs.length ? `<ul class="max-w-3xl list-disc space-y-2 pl-5 marker:text-parcel">${xs.map((x) => `<li class="break-words">${x}</li>`).join("")}</ul>` : "";
    const removed = bullets(list(r.removed_claims).map((x) => `${esc(x.text)} <span class="text-soft">(${esc(list(x.problems).join("; "))})</span>`));
    const evidence = `<ul class="divide-y divide-line overflow-hidden rounded-lg border border-line bg-white">${list(r.evidence).map((e) => `<li><button type="button" data-ev="${esc(e.id)}" class="flex w-full cursor-pointer items-baseline gap-3 px-4 py-2.5 text-left hover:bg-plum-100"><b class="w-9 shrink-0 text-plum-700">${esc(e.id)}</b><span class="w-20 shrink-0 text-sm text-soft">${esc(e.tool)}</span><span class="min-w-0 flex-1 truncate font-mono text-[13px]">${esc(cut(e.request, 200))}</span></button></li>`).join("")}</ul>`;
    const n = (x) => Number(x || 0).toLocaleString("en-IN");
    const facts = `<dl class="grid grid-cols-2 gap-6 md:grid-cols-4">${fact("Incident files unchanged", safe.incident_files_unchanged ? "Yes" : "No")}${fact("Prediction seals intact", safe.prediction_chain_intact ? "Yes" : "No")}${fact("Model", run.model)}${fact("Time", `${Math.round(run.seconds || 0)} seconds`)}${fact("Model calls", n(run.calls))}${fact("Tool calls", n(run.tool_calls))}${fact("Tokens in", n(run.input_tokens))}${fact("Tokens out", n(run.output_tokens))}</dl>`;
    const replay = list(extra.trace).length ? `<details><summary class="cursor-pointer font-semibold text-plum-700">Show all ${extra.trace.length} steps</summary><ol class="mt-2">${extra.trace.map(step).join("")}</ol></details>` : "";

    return `${hero}<main class="mx-auto max-w-6xl px-5 pb-16">${about}
      ${section("journey", "How the problem travelled", journey, "From the first cause to the reported signal. Click an evidence number to see the proof.")}
      ${section("predictions", "Sealed predictions", list(r.predictions).length ? `<div class="grid gap-4">${r.predictions.map(slip).join("")}</div>` : "", "The agent wrote down each expected result before the query ran. Code compared it with the real result.")}
      ${section("checks", "Why this confidence", why)}${section("suspects", "Suspects", suspects)}
      ${section("claims", "Claims and their proof", claims, "Each claim needs an exact quote from the evidence.")}
      ${section("missing", "What is still missing", bullets(list(a.missing_evidence).map(esc)))}
      ${section("removed", "Claims removed by the checker", removed)}${section("replay", "The full investigation", replay)}
      ${section("evidence", "All evidence", evidence)}${section("run", "About this run", facts)}</main>
      <dialog class="m-auto w-[min(56rem,calc(100vw-2rem))] rounded-xl p-0 text-ink backdrop:bg-plum-900/70"><div class="flex items-start gap-4 border-b border-line p-5"><div class="min-w-0 flex-1"><p class="text-xl font-bold" data-title></p><p class="mt-1 max-h-32 overflow-auto font-mono text-[13px] break-words whitespace-pre-wrap text-soft" data-request></p></div><button type="button" data-close class="cursor-pointer rounded-md bg-mist px-3 py-1.5 font-semibold hover:bg-line">Close</button></div>
        <pre class="max-h-[60vh] overflow-auto p-5 font-mono text-[13px]/relaxed break-words whitespace-pre-wrap" data-text></pre><p class="border-t border-line px-5 py-3 text-sm break-all text-soft" data-hash></p></dialog>`;
  }

  // evidence window, with the quoted words marked
  function bind(root, r) {
    const box = root.querySelector("dialog"), get = (n) => box.querySelector(`[data-${n}]`);
    root.addEventListener("click", (ev) => {
      if (ev.target === box || ev.target.closest("[data-close]")) return box.close();
      const b = ev.target.closest("[data-ev]"), e = b && list(r.evidence).find((x) => x.id === b.dataset.ev);
      if (!e) return;
      get("title").textContent = `Evidence ${e.id}`;
      get("request").textContent = `${e.tool}: ${e.request}`;
      get("hash").textContent = `SHA-256 ${e.sha256}`;
      const pre = get("text"), q = (b.dataset.quote || "").trim(), words = q.split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
      const hit = q && new RegExp(words.join("\\s+"), "i").exec(e.text);
      pre.textContent = e.text;
      if (hit) {
        const mark = document.createElement("mark");
        mark.textContent = hit[0]; mark.className = "rounded-sm bg-parcel px-0.5 font-bold text-ink";
        pre.replaceChildren(e.text.slice(0, hit.index), mark, e.text.slice(hit.index + hit[0].length));
      }
      if (!box.open) box.showModal();
      pre.scrollTop = 0;
      if (hit) pre.querySelector("mark").scrollIntoView({ block: "center" });
    });
  }

  window.Pramana = { render, bind, step, slip, esc, clock, VERDICT, LEVEL };
})();

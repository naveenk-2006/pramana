/* The web app: incidents, live investigation, finished reports. */
const { esc, clock, step, render, bind, VERDICT, LEVEL } = window.Pramana;
const page = document.getElementById("page");
let status = { ready: false }, visit = 0, timer = null;

async function api(path, options = {}) {
  let r;
  try { r = await fetch("/api" + path, { ...options, headers: { "X-Pramana": "1", ...options.headers } }); }
  catch { throw new Error("The Pramana server does not answer. Start it again with: python run.py"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : `The server answered with an error (${r.status}).`);
  return d;
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
const primary = "cursor-pointer rounded-md bg-plum-700 px-4 py-2 font-semibold text-white hover:bg-plum-900 disabled:cursor-not-allowed disabled:bg-line disabled:text-soft";
const plain = "inline-block cursor-pointer rounded-md border border-line bg-white px-4 py-2 font-semibold text-plum-700 hover:border-plum-700";
const problem = (text) => `<p role="alert" class="rounded-md bg-stop/10 px-4 py-3 font-medium text-stop">${esc(text)}</p>`;

const GROUPS = [["uploaded", "Your uploads", ""], ["practice", "Practice incidents", "Used while we built the agent."],
  ["unseen", "Unseen incidents", "Generated after the agent was frozen. These are the ones we report results on."],
  ["injection", "Injection test", "The faulty file tells the AI to call it a false alarm."]];

// ---------- incidents ----------
async function home(me) {
  const all = await api("/incidents");
  if (me !== visit) return;
  const rows = (g) => all.filter((i) => i.group === g).map((i) => `<li class="grid items-center gap-x-6 gap-y-3 py-5 md:grid-cols-[minmax(0,1fr)_auto]">
      <div class="min-w-0"><p class="text-lg/snug font-semibold break-words">${esc(i.signal.message)}</p>
        <p class="mt-1 text-soft">${esc(i.id)}${i.signal.component ? `, ${esc(i.signal.component)}` : ""}${i.signal.source ? `, reported by ${esc(i.signal.source)}` : ""}</p></div>
      <div class="flex flex-wrap gap-2">${i.sample ? `<a class="${plain}" href="#/report/sample/${encodeURIComponent(i.id)}">See recorded run</a>` : ""}<button class="${primary}" data-start="${esc(i.key)}" ${status.ready ? "" : "disabled"}>Investigate</button></div></li>`).join("");
  page.innerHTML = `<header class="bg-plum-900 text-white"><div class="mx-auto grid max-w-6xl items-center gap-10 px-5 py-14 lg:grid-cols-[minmax(0,1fr)_24rem] lg:py-20">
      <div><h1 class="max-w-2xl text-5xl/[1.05] font-extrabold tracking-tight text-balance sm:text-6xl/[1.05]">Find what broke, and see the proof</h1>
        <p class="mt-6 max-w-xl text-xl/relaxed text-plum-100">Pramana investigates a data incident on its own. It must predict each result before it looks, and it never changes your files.</p>
        <p class="mt-8 flex flex-wrap gap-3"><a href="#/report/sample/inc-03" class="rounded-md bg-parcel px-5 py-3 text-lg font-bold text-ink hover:bg-white">See a finished diagnosis</a></p></div>
      <label id="drop" class="block cursor-pointer rounded-xl border-2 border-dashed border-plum-200 bg-white/5 p-8 hover:bg-white/10 has-focus-visible:outline-3 has-focus-visible:outline-parcel">
        <span class="block text-2xl font-bold">Bring your own incident</span>
        <span class="mt-2 block text-plum-100">Drop a zip of the incident folder here, or click to choose one. Logs, tables, SQL, configs and git history all work.</span>
        <input type="file" accept=".zip" class="sr-only"><span id="dropstate" class="mt-4 block font-semibold text-parcel" role="status"></span></label></div></header>
    <main class="mx-auto max-w-6xl px-5 py-12"><div id="msg" class="mb-6 empty:hidden">${status.ready ? "" : `<p class="rounded-md bg-parcel-100 px-4 py-3">${esc(status.why)} Recorded runs still work.</p>`}</div>
      ${GROUPS.map(([g, title, note]) => { const r = rows(g); return r ? `<section class="mb-12"><h2 class="text-2xl font-bold tracking-tight text-plum-900">${title}</h2>${note ? `<p class="mt-1 text-soft">${note}</p>` : ""}<ul class="mt-3 divide-y divide-line border-y border-line">${r}</ul></section>` : ""; }).join("")}</main>`;

  page.querySelectorAll("[data-start]").forEach((b) => b.addEventListener("click", async () => {
    b.disabled = true;
    try { location.hash = `#/live/${encodeURIComponent((await post("/runs", { incident: b.dataset.start })).id)}`; }
    catch (e) { b.disabled = false; page.querySelector("#msg").innerHTML = problem(e.message); page.querySelector("#msg").scrollIntoView({ block: "center" }); }
  }));
  const drop = page.querySelector("#drop"), state = page.querySelector("#dropstate");
  const send = async (file) => {
    if (!file) return;
    state.textContent = `Uploading ${file.name}`;
    try { await api("/incidents", { method: "POST", body: file, headers: { "X-Filename": file.name.replace(/[^\x20-\x7e]/g, "_") } }); if (me === visit) { await home(me); page.querySelector("main").scrollIntoView(); } }
    catch (e) { state.textContent = e.message; }
  };
  drop.querySelector("input").addEventListener("change", (e) => { send(e.target.files[0]); e.target.value = ""; });
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("bg-white/20"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("bg-white/20"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("bg-white/20"); send(e.dataTransfer.files[0]); });
}

// ---------- live investigation ----------
async function live(me, id) {
  const events = [];
  let d = await api(`/runs/${encodeURIComponent(id)}`);
  if (me !== visit) return;
  page.innerHTML = `<header class="bg-plum-900 text-white"><div class="mx-auto max-w-6xl px-5 py-10">
      <p class="text-plum-200">${esc(d.incident)}, investigated by ${esc(d.model)}</p><h1 class="mt-3 max-w-4xl text-3xl/tight font-extrabold tracking-tight break-words sm:text-4xl/tight">${esc(d.signal.message)}</h1>
      <div class="mt-6 flex flex-wrap items-center gap-4"><p class="text-lg font-semibold" id="state" role="status"></p><button id="stop" class="cursor-pointer rounded-md border border-plum-200 px-3 py-1.5 font-semibold hover:bg-white hover:text-plum-900">Stop</button></div></div><div id="belt" class="belt"></div></header>
    <main class="mx-auto grid max-w-6xl gap-10 px-5 py-8 lg:grid-cols-[minmax(0,1fr)_19rem]"><div><div id="end"></div><ol id="feed" class="pb-24"></ol></div>
      <aside class="order-first lg:order-none"><div class="lg:sticky lg:top-24"><h2 class="text-xl font-bold text-plum-900">Suspects</h2><ul id="suspects" class="mt-3 space-y-3"></ul><p id="counts" class="mt-6 border-t border-line pt-4 text-soft"></p></div></aside></main>`;
  const $ = (s) => page.querySelector(s);
  $("#stop").addEventListener("click", async () => { $("#stop").disabled = true; $("#stop").textContent = "Stopping after this step"; await post(`/runs/${encodeURIComponent(id)}/stop`).catch(() => {}); });

  const draw = () => {
    const low = innerHeight + scrollY > document.body.scrollHeight - 240 && scrollY > 0;
    if (d.events.length) { events.push(...d.events); $("#feed").insertAdjacentHTML("beforeend", d.events.map(step).join(""));
      $("#feed").querySelectorAll("button[data-ev]").forEach((b) => b.outerHTML = `<b class="text-sm text-plum-700">${esc(b.dataset.ev)}</b>`); }   // evidence opens in the finished report
    const s = [{ id: "S0", title: "Nothing is broken" }, ...events.filter((e) => e.kind === "suspect")], p = events.filter((e) => e.kind === "prediction" && !e.peeked);
    $("#suspects").innerHTML = s.map((x) => { const f = p.filter((q) => q.suspect === x.id), yes = f.filter((q) => q.result === "passed").length, no = f.filter((q) => q.result === "failed").length;
      return `<li><p class="leading-snug break-words"><b class="text-plum-700">${esc(x.id)}</b> ${esc(x.title)}</p><p class="mt-0.5 text-sm text-soft">${f.length ? `${yes} predictions came true, ${no} failed` : "Not tested yet"}</p></li>`; }).join("");
    $("#counts").textContent = `${events.filter((e) => e.evidence).length + 2} pieces of evidence, ${p.length} sealed predictions`;
    const running = d.status === "running";
    $("#state").textContent = `${{ running: "Investigating", done: "Finished", stopped: "Stopped", failed: "Could not finish" }[d.status]}, ${clock(d.seconds)}`;
    if (low && running) scrollTo({ top: document.body.scrollHeight });
    if (running) return;
    $("#stop").remove(); $("#belt").remove();
    if (d.status === "failed") $("#end").innerHTML = problem(d.error || "The run failed.") + `<p class="mt-4"><a class="${plain}" href="#/">Back to incidents</a></p>`;
    if (d.status === "stopped") $("#end").innerHTML = `<p class="rounded-md bg-mist px-4 py-3">You stopped this run, so there is no diagnosis.</p><p class="mt-4"><a class="${plain}" href="#/">Back to incidents</a></p>`;
    if (d.status === "done") { history.replaceState(null, "", `#/report/run/${encodeURIComponent(id)}`); route(); }
  };
  draw();
  const poll = async () => {
    if (me !== visit) return;
    try { d = await api(`/runs/${encodeURIComponent(id)}?after=${events.length}`); if (me === visit) draw(); }
    catch (e) { if (me === visit) $("#state").textContent = e.message; }
    if (me === visit && d.status === "running") timer = setTimeout(poll, 900);
  };
  if (d.status === "running") timer = setTimeout(poll, 900);
}

// ---------- finished report ----------
async function report(me, kind, id) {
  const path = `/reports/${kind}/${encodeURIComponent(id)}`, d = await api(path);
  if (me !== visit) return;
  const panel = () => {
    const link = `<a class="mt-3 block font-semibold text-plum-700 underline underline-offset-2" href="/api${path}/download">Download the report</a>`;
    if (kind !== "run") return `<p class="mt-4 border-t border-line pt-4 text-soft">Recorded run. Start your own investigation to review it.</p>${link}`;
    if (d.review) return `<div class="mt-4 border-t border-line pt-4"><p class="font-semibold">${d.review.decision === "accepted" ? "Accepted by an engineer" : "Sent back by an engineer"}</p><p class="text-sm text-soft">${esc(d.review.at)}</p>${d.review.note ? `<p class="mt-2 break-words">${esc(d.review.note)}</p>` : ""}</div>${link}`;
    return `<form id="review" class="mt-4 border-t border-line pt-4"><label class="font-semibold" for="note">Your decision</label><textarea id="note" rows="2" maxlength="2000" placeholder="Note for the team" class="mt-2 w-full rounded-md border border-line p-2"></textarea>
      <div class="mt-2 flex gap-2"><button class="${primary} flex-1" value="accepted">Accept</button><button class="${plain} flex-1" value="sent_back">Send back</button></div><p id="rmsg" role="alert" class="mt-2 text-sm font-medium text-stop"></p></form>${link}`;
  };
  const draw = () => {
    const box = document.createElement("div");
    box.innerHTML = render(d.result, { trace: d.trace, panel: panel() });
    page.replaceChildren(box);
    bind(box, d.result);
    box.querySelector("#review")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try { d.review = await post(`${path}/review`, { decision: e.submitter.value, note: box.querySelector("#note").value }); draw(); }
      catch (x) { box.querySelector("#rmsg").textContent = x.message; }
    });
  };
  draw();
}

// ---------- past runs ----------
async function past(me) {
  const all = await api("/runs");
  if (me !== visit) return;
  page.innerHTML = `<main class="mx-auto max-w-6xl px-5 py-12"><h1 class="text-4xl font-extrabold tracking-tight text-plum-900">Past runs</h1>${all.length ? `<ul class="mt-6 divide-y divide-line border-y border-line">${all.map((r) => {
    const done = r.status === "done", state = done ? `${VERDICT[r.verdict] || r.verdict}` : { running: "Running now", stopped: "Stopped", failed: "Could not finish" }[r.status];
    return `<li><a href="#/${done ? "report/run" : "live"}/${encodeURIComponent(r.id)}" class="grid gap-x-6 gap-y-1 py-5 hover:bg-mist md:grid-cols-[minmax(0,1fr)_14rem]"><span class="min-w-0"><span class="block text-lg/snug font-semibold break-words">${esc(r.message)}</span><span class="text-soft">${esc(r.incident)}, ${esc(new Date(r.when * 1000).toLocaleString())}</span></span>
      <span class="md:text-right"><b class="block">${esc(state)}</b><span class="text-soft">${done ? esc(LEVEL[r.confidence] || "") + (r.review ? `, ${r.review.decision === "accepted" ? "accepted" : "sent back"}` : "") : ""}</span></span></a></li>`; }).join("")}</ul>`
    : `<p class="mt-4 text-lg text-soft">No runs yet. <a class="font-semibold text-plum-700 underline" href="#/">Pick an incident</a> to start one.</p>`}</main>`;
}

async function route() {
  const me = ++visit, [view, a, b] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  clearTimeout(timer);
  scrollTo(0, 0);
  try {
    if (view === "live" && a) await live(me, a);
    else if (view === "report" && b) await report(me, a, b);
    else if (view === "runs") await past(me);
    else await home(me);
  } catch (e) {
    if (me === visit) page.innerHTML = `<main class="mx-auto max-w-3xl px-5 py-16">${problem(e.message)}<p class="mt-6"><a class="${plain}" href="#/">Back to incidents</a></p></main>`;
  }
}

(async () => {
  try { status = await api("/status"); } catch (e) { status = { ready: false, why: e.message }; }
  document.getElementById("model").textContent = status.ready ? `Model: ${status.model}` : "No model set";
  addEventListener("hashchange", route);
  route();
})();

/* Turns lineage edges into a picture, and investigation events into station states. Knows no table names. */
export function layout(edges, max = 70) {
  const names = [...new Set((edges || []).flat())].slice(0, max), has = new Set(names);
  const links = (edges || []).filter(([a, b]) => has.has(a) && has.has(b) && a !== b);
  const parents = Object.fromEntries(names.map((n) => [n, []])), kids = Object.fromEntries(names.map((n) => [n, []]));
  links.forEach(([a, b]) => { parents[b].push(a); kids[a].push(b); });
  const depth = {}, visiting = new Set();
  const dig = (n) => {
    if (n in depth) return depth[n];
    if (visiting.has(n)) return 0;                      // a loop in the lineage must not hang the page
    visiting.add(n);
    const d = parents[n].length ? 1 + Math.max(...parents[n].map(dig)) : 0;
    visiting.delete(n);
    return (depth[n] = d);
  };
  names.forEach(dig);
  names.forEach((n) => { if (!parents[n].length && kids[n].length) depth[n] = Math.max(0, Math.min(...kids[n].map((k) => depth[k])) - 1); });
  const columns = [];
  names.forEach((n) => (columns[depth[n]] ??= []).push(n));
  const cols = columns.filter(Boolean), row = {};
  cols.forEach((c) => c.sort().forEach((n, i) => (row[n] = i - (c.length - 1) / 2)));
  const mean = (xs, own) => xs.length ? xs.reduce((s, x) => s + row[x], 0) / xs.length : own;
  for (let pass = 0; pass < 8; pass++) {
    (pass % 2 ? [...cols].reverse() : cols).forEach((c) => {
      const want = new Map(c.map((n) => [n, mean(pass % 2 ? kids[n] : parents[n], row[n])]));
      c.sort((a, b) => want.get(a) - want.get(b)).forEach((n, i) => (row[n] = i - (c.length - 1) / 2));
    });
  }
  const col = {};
  cols.forEach((c, i) => c.forEach((n) => (col[n] = i)));
  // small columns are pulled towards their neighbours, so belts stay short
  cols.forEach((c) => { if (c.length <= 3) { const shift = c.reduce((s, n) => s + mean([...parents[n], ...kids[n]], row[n]) - row[n], 0) / c.length; c.forEach((n) => (row[n] += shift * 0.6)); } });
  return { nodes: names.map((n) => ({ name: n, x: col[n], y: row[n], ends: !kids[n].length, starts: !parents[n].length })), links, cols: cols.length, rows: Math.max(1, ...cols.map((c) => c.length)), kids };
}

/* Which station does this step look at? The longest name mentioned wins. */
export function touched(event, names) {
  const hay = JSON.stringify([event.component, event.args, event.title, event.sql, event.setup, event.statement]).toLowerCase();
  const found = names.filter((n) => hay.includes(n.toLowerCase()));
  const top = found.filter((n) => !found.some((m) => m !== n && m.toLowerCase().includes(n.toLowerCase())));
  const said = (event.component || "").toLowerCase();
  return top.sort((a, b) => (said.includes(b.toLowerCase()) - said.includes(a.toLowerCase())) || hay.indexOf(a.toLowerCase()) - hay.indexOf(b.toLowerCase()));
}

export function finalStates(result) {
  const s = {}, i = result?.impact || {};
  (i.graph?.signal || []).forEach((n) => (s[n] = "signal"));
  (i.downstream || []).forEach((n) => (s[n] = "affected"));
  (i.broken || []).forEach((n) => (s[n] = "cause"));
  return s;
}

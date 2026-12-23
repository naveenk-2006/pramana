/* The same map without WebGL. Used in the downloaded report and when the browser has no 3D. */
import { useMemo } from "react";
import { layout } from "./graph.js";
import { label } from "./names.js";

const FILL = { ok: "#7d4cc4", signal: "#d97a2e", affected: "#a8372b", cause: "#ff3b26" };

Floor2D.height = "";     // it is as tall as it needs to be
export default function Floor2D({ edges, states = {}, focus, className = "" }) {
  const g = useMemo(() => layout(edges), [edges]);
  const DX = 205, DY = 58, W = g.cols * DX, H = Math.max(g.rows * DY + 30, 160);
  const at = Object.fromEntries(g.nodes.map((n) => [n.name, [n.x * DX + DX / 2, H / 2 + n.y * DY]]));
  return <div className={`overflow-auto ${className}`}><svg viewBox={`0 0 ${W} ${H}`} style={{ minWidth: Math.min(W, 860), width: "100%", maxHeight: "100%", display: "block" }} role="img" aria-label="Map of the data platform. The broken part is red.">
    {g.links.map(([a, b]) => { const [x, y] = at[a], [u, v] = at[b], bad = ["cause", "affected"].includes(states[a]);
      return <path key={a + ">" + b} d={`M${x + 84} ${y} C${(x + u) / 2 + 40} ${y} ${(x + u) / 2 - 40} ${v} ${u - 84} ${v}`} fill="none" stroke={bad ? "#ff3b26" : "#ff9a4a"} strokeOpacity={bad ? 1 : 0.65} strokeWidth="3" strokeLinecap="round" className="dash" />; })}
    {g.nodes.map((n) => { const [x, y] = at[n.name], st = states[n.name] || "ok";
      return <g key={n.name}>{(st === "cause" || focus === n.name) && <rect x={x - 84} y={y - 15} width="168" height="30" rx="7" fill="none" stroke={st === "cause" ? "#ff3b26" : "#ff9a4a"} strokeWidth="2" className="ring" />}
        <rect x={x - 84} y={y - 15} width="168" height="30" rx="7" fill={focus === n.name && st !== "cause" ? "#ff7a1a" : FILL[st]} /><text x={x} y={y + 4.5} textAnchor="middle" fontSize="12.5" fontWeight="600" fill="#fff">{label(n.name).length > 25 ? label(n.name).slice(0, 24) + "…" : label(n.name)}<title>{n.name}</title></text></g>; })}
  </svg></div>;
}

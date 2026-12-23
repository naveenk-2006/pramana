/* The detective: a parcel with one big lens. */
export const Bot = ({ className = "size-20", busy }) => <svg viewBox="0 0 96 96" className={className} aria-hidden="true">
  <g className={busy ? "bob" : undefined}><path d="M20 20h22M54 20h22" stroke="#cdb6ea" strokeWidth="5" strokeLinecap="round" className={busy ? "rotor" : undefined} /><path d="M31 21v11M65 21v11" stroke="#8a4be0" strokeWidth="4" />
    <rect x="17" y="31" width="62" height="50" rx="9" fill="#e9a566" /><path d="M42 31h12v50H42z" fill="#ff7a1a" /><path d="M17 40a9 9 0 0 1 9-9h44a9 9 0 0 1 9 9v3H17z" fill="#fff" opacity=".22" />
    <circle cx="48" cy="56" r="18" fill="#2f0b57" /><circle cx="48" cy="56" r="18" fill="none" stroke="#fff" strokeWidth="5" /><circle cx="48" cy="56" r="8" fill="#5fe0a4" className={busy ? "eye" : undefined} /><circle cx="45" cy="52.500" r="2.600" fill="#fff" />
    <path d="M61.500 69.500l11 11" stroke="#fff" strokeWidth="6.500" strokeLinecap="round" /></g></svg>;

export function Barcode({ id, className = "h-8 w-20" }) {
  let x = 0; const bars = [];
  for (const [i, c] of [...`${id}*${id}`].entries()) { const n = c.charCodeAt(0); const w = 1 + (n % 3), gap = 1 + ((n >> 2) % 2) + (i % 2); bars.push(<rect key={i} x={x} width={w} height="20" />); x += w + gap; }
  return <svg viewBox={`0 0 ${x} 20`} preserveAspectRatio="none" className={className} fill="currentColor" aria-hidden="true">{bars}</svg>;
}

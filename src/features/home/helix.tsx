import type { CSSProperties } from "react";

/**
 * Decorative double-helix / base-pair ladder.
 *
 * Two sine strands (phase-shifted by π) with connecting rungs. The drawn
 * pattern repeats every 64px, which is exactly what `.anim-helix` translates
 * by, so the drift reads as an endless ladder rather than a loop.
 */

const HEIGHT = 480;
const OVERDRAW = 64; // one full period, so the drift never exposes an edge
const PERIOD = 64;
const CX = 130;
const AMP = 72;

function strand(phase: number): string {
  const pts: string[] = [];
  for (let y = -8; y <= HEIGHT + OVERDRAW; y += 4) {
    const x = CX + AMP * Math.sin((y / PERIOD) * Math.PI * 2 + phase);
    pts.push(`${y === -8 ? "M" : "L"}${x.toFixed(1)} ${y}`);
  }
  return pts.join(" ");
}

const RUNGS = Array.from(
  { length: Math.floor((HEIGHT + OVERDRAW) / 8) + 1 },
  (_, i) => {
    const y = i * 8;
    const t = (y / PERIOD) * Math.PI * 2;
    const x1 = CX + AMP * Math.sin(t);
    const x2 = CX + AMP * Math.sin(t + Math.PI);
    // Rungs read as "in front" near the crossing points; fade the far ones.
    const depth = Math.abs(Math.cos(t));
    return { y, x1, x2, depth };
  },
);

export function HelixFigure({ className = "" }: { className?: string }) {
  return (
    <svg
      aria-hidden
      viewBox={`0 0 260 ${HEIGHT}`}
      className={`h-auto w-full ${className}`}
      role="presentation"
    >
      <defs>
        <linearGradient id="bg-helix-a" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.15" />
          <stop offset="35%" stopColor="var(--accent)" stopOpacity="1" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.2" />
        </linearGradient>
        <linearGradient id="bg-helix-b" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--global)" stopOpacity="0.15" />
          <stop offset="45%" stopColor="var(--global)" stopOpacity="1" />
          <stop offset="100%" stopColor="var(--global)" stopOpacity="0.2" />
        </linearGradient>
        <mask id="bg-helix-fade">
          <rect x="0" y="0" width="260" height={HEIGHT} fill="url(#bg-helix-mask)" />
        </mask>
        <linearGradient id="bg-helix-mask" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#000" />
          <stop offset="12%" stopColor="#fff" />
          <stop offset="82%" stopColor="#fff" />
          <stop offset="100%" stopColor="#000" />
        </linearGradient>
      </defs>

      <g mask="url(#bg-helix-fade)">
        <g className="anim-helix">
          {RUNGS.map((r) => (
            <g key={r.y}>
              <line
                x1={r.x1}
                y1={r.y}
                x2={r.x2}
                y2={r.y}
                stroke="var(--fg)"
                strokeOpacity={0.06 + 0.16 * r.depth}
                strokeWidth={1.25}
                strokeLinecap="round"
              />
              <circle cx={r.x1} cy={r.y} r={1.6 + 1.1 * r.depth} fill="var(--accent)" fillOpacity={0.35 + 0.5 * r.depth} />
              <circle cx={r.x2} cy={r.y} r={1.6 + 1.1 * r.depth} fill="var(--global)" fillOpacity={0.35 + 0.5 * r.depth} />
            </g>
          ))}
          <path
            d={strand(0)}
            fill="none"
            stroke="url(#bg-helix-a)"
            strokeWidth={2.5}
            strokeLinecap="round"
            className="anim-trace"
            style={{ "--len": 2200 } as CSSProperties}
          />
          <path
            d={strand(Math.PI)}
            fill="none"
            stroke="url(#bg-helix-b)"
            strokeWidth={2.5}
            strokeLinecap="round"
            className="anim-trace"
            style={{ "--len": 2200 } as CSSProperties}
          />
        </g>
      </g>
    </svg>
  );
}

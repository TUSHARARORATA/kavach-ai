import type { RiskLevel } from "@/lib/types";

export const LEVEL_COLOR: Record<RiskLevel, string> = {
  safe: "#22c55e",
  caution: "#f59e0b",
  danger: "#ef4444",
};

export const LEVEL_WORDS: Record<RiskLevel, string> = {
  safe: "Looks safe",
  caution: "Be careful",
  danger: "Scam in progress",
};

const ARC_LENGTH = Math.PI * 80;

/** Half-circle risk meter. `score` is 0-100. */
export function Gauge({ score, level, pending }: { score: number; level: RiskLevel; pending?: boolean }) {
  const color = LEVEL_COLOR[level];
  return (
    <div className="relative mx-auto w-full max-w-[340px]" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={score} aria-label="Scam risk">
      <svg viewBox="0 0 200 118" className="w-full">
        <path d="M 20 100 A 80 80 0 0 1 180 100" fill="none" stroke="#1f2937" strokeWidth="16" strokeLinecap="round" />
        <path
          d="M 20 100 A 80 80 0 0 1 180 100"
          fill="none"
          stroke={color}
          strokeWidth="16"
          strokeLinecap="round"
          strokeDasharray={ARC_LENGTH}
          strokeDashoffset={ARC_LENGTH * (1 - score / 100)}
          style={{ transition: "stroke-dashoffset 700ms cubic-bezier(.2,.8,.2,1), stroke 400ms", filter: `drop-shadow(0 0 8px ${color}88)` }}
        />
        <text x="100" y="84" textAnchor="middle" fontSize="38" fontWeight="800" fill="#fff">
          {score}
        </text>
        <text x="100" y="104" textAnchor="middle" fontSize="10" fill="#9ca3af" letterSpacing="1.5">
          RISK / 100
        </text>
      </svg>
      <div className="-mt-1 text-center">
        <div className="text-xl font-bold" style={{ color }}>
          {LEVEL_WORDS[level]}
        </div>
        <div className="mt-1 h-5 text-xs text-gray-400">{pending ? "Gemini is thinking…" : "\u00a0"}</div>
      </div>
    </div>
  );
}

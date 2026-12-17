import type { RiskScore } from "../types/routing";
import { getRiskStyle } from "../utils/risk";

interface RiskBadgeProps {
  score: RiskScore;
  compact?: boolean;
}

export function RiskBadge({ score, compact = false }: RiskBadgeProps) {
  const style = getRiskStyle(score);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border font-semibold tracking-wide ${
        style.bgClass
      } ${style.textClass} ${style.borderClass} ${
        compact ? "px-1.5 py-0.5 text-[10px]" : "px-2 py-0.5 text-xs"
      }`}
    >
      <span
        className="h-1.5 w-1.5 rounded-full shrink-0"
        style={{ backgroundColor: style.hexColor }}
        aria-hidden="true"
      />
      {style.badgeText}
    </span>
  );
}

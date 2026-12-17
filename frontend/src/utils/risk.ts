import type { RiskScore } from "../types/routing";

export interface RiskStyle {
  badgeText: string;
  bgClass: string;
  textClass: string;
  borderClass: string;
  hexColor: string;
}

export const RISK_STYLES: Record<RiskScore, RiskStyle> = {
  1: {
    badgeText: "LOW",
    bgClass: "bg-emerald-950/90",
    textClass: "text-emerald-300",
    borderClass: "border-emerald-600/60",
    hexColor: "#10b981",
  },
  2: {
    badgeText: "MODERATE",
    bgClass: "bg-amber-950/90",
    textClass: "text-amber-300",
    borderClass: "border-amber-500/60",
    hexColor: "#f59e0b",
  },
  3: {
    badgeText: "HIGH",
    bgClass: "bg-orange-950/90",
    textClass: "text-orange-300",
    borderClass: "border-orange-500/70",
    hexColor: "#f97316",
  },
  4: {
    badgeText: "SEVERE",
    bgClass: "bg-rose-950/95",
    textClass: "text-rose-200",
    borderClass: "border-rose-500/80",
    hexColor: "#f43f5e",
  },
  5: {
    badgeText: "NO TRAVEL",
    bgClass: "bg-fuchsia-950/95",
    textClass: "text-fuchsia-200",
    borderClass: "border-fuchsia-400/80",
    hexColor: "#d946ef",
  },
};

export function getRiskStyle(score: RiskScore): RiskStyle {
  return RISK_STYLES[score] ?? RISK_STYLES[1];
}

export function formatDurationMinutes(minutes: number): string {
  const total = Math.max(0, Math.round(minutes));
  const hrs = Math.floor(total / 60);
  const mins = total % 60;
  if (hrs === 0) {
    return `${mins}m`;
  }
  return `${hrs}h ${mins}m`;
}

export function formatEta(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return isoString;
  }
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatUtcHour(isoString: string, offsetHours = 0): string {
  const base = new Date(isoString);
  if (Number.isNaN(base.getTime())) {
    return isoString;
  }
  const shifted = new Date(base.getTime() + offsetHours * 3600 * 1000);
  return shifted.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

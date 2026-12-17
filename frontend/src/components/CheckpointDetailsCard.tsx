import type { RouteCheckpoint } from "../types/routing";
import { formatEta } from "../utils/risk";
import { RiskBadge } from "./RiskBadge";

interface CheckpointDetailsCardProps {
  checkpoint: RouteCheckpoint;
  compact?: boolean;
}

function formatMiles(miles: number): string {
  return `${Number(miles.toFixed(2))} mi`;
}

export function CheckpointDetailsCard({
  checkpoint,
  compact = false,
}: CheckpointDetailsCardProps) {
  return (
    <div className={compact ? "space-y-2 text-xs" : "space-y-2.5 text-xs"}>
      <div className="flex items-center justify-between gap-2 border-b border-slate-700/80 pb-1.5">
        <div>
          <p className="font-semibold text-slate-100">
            Checkpoint #{checkpoint.sequence + 1} — {formatMiles(checkpoint.distance_from_start_miles)}
          </p>
          <p className="text-[11px] text-slate-400">
            ETA — {formatEta(checkpoint.estimated_arrival_time)}
          </p>
        </div>
        <RiskBadge score={checkpoint.final_risk} compact />
      </div>

      <div className="grid grid-cols-3 gap-1.5 rounded-md bg-slate-950/85 p-2 text-[11px]">
        <div>
          <span className="block text-slate-400">Wind</span>
          <span className="font-semibold text-slate-100">
            {checkpoint.wind_speed_mph.toFixed(2)} mph
          </span>
        </div>
        <div>
          <span className="block text-slate-400">Rain</span>
          <span className="font-semibold text-slate-100">
            {checkpoint.rain_rate_in_hr.toFixed(2)} in/hr
          </span>
        </div>
        <div>
          <span className="block text-slate-400">Snow</span>
          <span className="font-semibold text-slate-100">
            {checkpoint.snow_rate_in_hr.toFixed(2)} in/hr
          </span>
        </div>
      </div>

      <div className="space-y-1 text-[11px]">
        <div className="flex items-center justify-between gap-2">
          <span className="text-slate-400">Risk —</span>
          <RiskBadge score={checkpoint.final_risk} compact />
        </div>
        <div className="flex items-center justify-between gap-2 text-[10px] text-slate-400">
          <span>Weather: {checkpoint.weather_risk_label}</span>
          <span>Load-adjusted: {checkpoint.load_adjusted_risk_label}</span>
        </div>
      </div>

      <p className="rounded bg-slate-800/80 px-2 py-1 text-[11px] text-slate-200">
        <span className="font-semibold text-slate-400">Reason — </span>
        {checkpoint.risk_reason}
      </p>
    </div>
  );
}

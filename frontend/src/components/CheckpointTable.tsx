import { memo, useMemo, useState } from "react";
import { ArrowUpDown, Filter, MapPin } from "lucide-react";
import type { AnalyzedRoute, RouteCheckpoint } from "../types/routing";
import { formatEta } from "../utils/risk";
import { RiskBadge } from "./RiskBadge";

type RiskFilter = "ALL" | "HIGH_PLUS" | "SEVERE_PLUS" | "NO_TRAVEL";
type SortField =
  | "distance"
  | "eta"
  | "wind"
  | "rain"
  | "snow"
  | "final_risk";

interface CheckpointRowItem {
  checkpoint: RouteCheckpoint;
  routeName: string;
}

interface CheckpointTableProps {
  routes: AnalyzedRoute[];
  selectedRouteId: string | null;
  selectedCheckpointId: string | null;
  onSelectCheckpoint: (checkpoint: RouteCheckpoint) => void;
}

export const CheckpointTable = memo(function CheckpointTable({
  routes,
  selectedRouteId,
  selectedCheckpointId,
  onSelectCheckpoint,
}: CheckpointTableProps) {
  const [riskFilter, setRiskFilter] = useState<RiskFilter>("ALL");
  const [onlySelectedRoute, setOnlySelectedRoute] = useState<boolean>(true);
  const [sortField, setSortField] = useState<SortField>("distance");
  const [sortAsc, setSortAsc] = useState<boolean>(true);

  const allCheckpoints = useMemo<CheckpointRowItem[]>(() => {
    const list: CheckpointRowItem[] = [];
    for (const route of routes) {
      if (onlySelectedRoute && selectedRouteId && route.route_id !== selectedRouteId) {
        continue;
      }
      for (const cp of route.checkpoints) {
        list.push({ checkpoint: cp, routeName: route.route_name });
      }
    }
    return list;
  }, [routes, onlySelectedRoute, selectedRouteId]);

  const filteredAndSorted = useMemo(() => {
    const filtered = allCheckpoints.filter(({ checkpoint: cp }) => {
      if (riskFilter === "HIGH_PLUS") return cp.final_risk >= 3;
      if (riskFilter === "SEVERE_PLUS") return cp.final_risk >= 4;
      if (riskFilter === "NO_TRAVEL") return cp.final_risk === 5;
      return true;
    });

    const sorted = [...filtered].sort((a, b) => {
      const ca = a.checkpoint;
      const cb = b.checkpoint;
      let cmp = 0;
      switch (sortField) {
        case "distance":
          cmp = ca.distance_from_start_miles - cb.distance_from_start_miles;
          break;
        case "eta":
          cmp =
            new Date(ca.estimated_arrival_time).getTime() -
            new Date(cb.estimated_arrival_time).getTime();
          break;
        case "wind":
          cmp = ca.wind_speed_mph - cb.wind_speed_mph;
          break;
        case "rain":
          cmp = ca.rain_rate_in_hr - cb.rain_rate_in_hr;
          break;
        case "snow":
          cmp = ca.snow_rate_in_hr - cb.snow_rate_in_hr;
          break;
        case "final_risk":
          cmp = ca.final_risk - cb.final_risk;
          break;
      }
      return sortAsc ? cmp : -cmp;
    });

    return sorted;
  }, [allCheckpoints, riskFilter, sortField, sortAsc]);

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortAsc((prev) => !prev);
    } else {
      setSortField(field);
      setSortAsc(field === "distance" || field === "eta");
    }
  };

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/90 p-4 shadow-lg">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
            Checkpoint Weather & Risk Breakdown
          </h2>
          <p className="text-xs text-slate-400">
            Click any checkpoint row to center the map and inspect full rule telemetry.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setOnlySelectedRoute((prev) => !prev)}
            className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
              onlySelectedRoute
                ? "border-sky-500/60 bg-sky-500/15 text-sky-200"
                : "border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-600"
            }`}
          >
            {onlySelectedRoute ? "Showing: Selected Route" : "Showing: All Routes"}
          </button>

          <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-slate-950 p-1">
            <Filter className="ml-1.5 h-3.5 w-3.5 text-slate-400" />
            {(
              [
                ["ALL", "All"],
                ["HIGH_PLUS", "High+"],
                ["SEVERE_PLUS", "Severe"],
                ["NO_TRAVEL", "No Travel"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setRiskFilter(key)}
                className={`rounded-md px-2 py-0.5 text-xs font-medium transition ${
                  riskFilter === key
                    ? "bg-slate-800 text-slate-100"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="max-h-80 overflow-auto rounded-lg border border-slate-800">
        <table className="min-w-full divide-y divide-slate-800 text-left text-xs">
          <thead className="sticky top-0 z-10 bg-slate-950 text-[11px] uppercase tracking-wider text-slate-400">
            <tr>
              <th className="px-3 py-2.5">Route</th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("distance")}
                  className="inline-flex items-center gap-1 hover:text-slate-200"
                >
                  Distance <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("eta")}
                  className="inline-flex items-center gap-1 hover:text-slate-200"
                >
                  ETA <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("wind")}
                  className="inline-flex items-center gap-1 hover:text-slate-200"
                >
                  Wind <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("rain")}
                  className="inline-flex items-center gap-1 hover:text-slate-200"
                >
                  Rain <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("snow")}
                  className="inline-flex items-center gap-1 hover:text-slate-200"
                >
                  Snow <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">Weather Risk</th>
              <th className="px-3 py-2.5">Load Risk</th>
              <th className="px-3 py-2.5">
                <button
                  type="button"
                  onClick={() => toggleSort("final_risk")}
                  className="inline-flex items-center gap-1 hover:text-slate-200"
                >
                  Final Risk <ArrowUpDown className="h-3 w-3" />
                </button>
              </th>
              <th className="px-3 py-2.5">Reason</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70 bg-slate-900/50">
            {filteredAndSorted.length === 0 ? (
              <tr>
                <td colSpan={10} className="px-3 py-6 text-center text-slate-400">
                  No checkpoints match the current filter.
                </td>
              </tr>
            ) : (
              filteredAndSorted.map(({ checkpoint: cp, routeName }) => {
                const isSelected = cp.checkpoint_id === selectedCheckpointId;
                return (
                  <tr
                    key={cp.checkpoint_id}
                    onClick={() => onSelectCheckpoint(cp)}
                    className={`cursor-pointer transition ${
                      isSelected
                        ? "bg-sky-500/15"
                        : "hover:bg-slate-800/60"
                    }`}
                  >
                    <td className="whitespace-nowrap px-3 py-2 font-medium text-slate-200">
                      <span className="inline-flex items-center gap-1.5">
                        <MapPin className="h-3 w-3 text-slate-400" />
                        {routeName.split(" (")[0]}
                        {cp.is_origin && (
                          <span className="rounded bg-slate-800 px-1 py-0.5 text-[10px] text-sky-300">
                            Start
                          </span>
                        )}
                        {cp.is_destination && (
                          <span className="rounded bg-slate-800 px-1 py-0.5 text-[10px] text-emerald-300">
                            End
                          </span>
                        )}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-300">
                      {cp.distance_from_start_miles.toFixed(1)} mi
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-300">
                      {formatEta(cp.estimated_arrival_time)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-200">
                      {cp.wind_speed_mph.toFixed(2)} mph
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-200">
                      {cp.rain_rate_in_hr.toFixed(2)} in/hr
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-200">
                      {cp.snow_rate_in_hr.toFixed(2)} in/hr
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <RiskBadge score={cp.weather_risk} compact />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <RiskBadge score={cp.load_adjusted_risk} compact />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <RiskBadge score={cp.final_risk} compact />
                    </td>
                    <td className="max-w-xs px-3 py-2 text-slate-300">
                      {cp.risk_reason}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
});

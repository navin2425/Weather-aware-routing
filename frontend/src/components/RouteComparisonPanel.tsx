import { memo } from "react";
import { AlertTriangle, Award, CheckCircle2, Clock, Info, Route as RouteIcon } from "lucide-react";
import type { AnalyzedRoute } from "../types/routing";
import { formatDurationMinutes, RISK_STYLES } from "../utils/risk";
import { RiskBadge } from "./RiskBadge";
import { RouteRiskChart } from "./RouteRiskChart";

interface RouteComparisonPanelProps {
  routes: AnalyzedRoute[];
  selectedRouteId: string | null;
  recommendationReason: string;
  fewerAlternativesNotice: string | null;
  onSelectRoute: (routeId: string) => void;
}

export const RouteComparisonPanel = memo(function RouteComparisonPanel({
  routes,
  selectedRouteId,
  recommendationReason,
  fewerAlternativesNotice: _fewerAlternativesNotice,
  onSelectRoute,
}: RouteComparisonPanelProps) {
  const recommendedRoute = routes.find((r) => r.is_recommended) ?? routes[0];
  const selectedRoute =
    routes.find((r) => r.route_id === selectedRouteId) ?? recommendedRoute;
  const routeCountMessage = `${routes.length} driving ${
    routes.length === 1 ? "route" : "routes"
  } available for this corridor.`;

  return (
    <aside className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/90 p-4 shadow-lg">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <RouteIcon className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
            Route Comparison
          </h2>
        </div>
        <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] font-medium text-slate-300">
          {routes.length} {routes.length === 1 ? "route" : "routes"}
        </span>
      </div>

      {recommendedRoute && (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-950/35 p-3">
          <div className="mb-1 flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-emerald-300">
              <Award className="h-4 w-4 text-emerald-400" />
              RECOMMENDED ROUTE
            </span>
            <RiskBadge score={recommendedRoute.summary.max_risk} compact />
          </div>
          <p className="text-sm font-semibold text-slate-100">
            {recommendedRoute.route_name}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-emerald-200/90">
            {recommendationReason}
          </p>
          {recommendedRoute.summary.no_travel_checkpoint_count > 0 && (
            <div className="mt-2 flex items-center gap-1.5 rounded border border-fuchsia-500/50 bg-fuchsia-950/60 px-2 py-1 text-[11px] text-fuchsia-200">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-fuchsia-300" />
              <span>
                Warning: Even the safest alternative contains{" "}
                {recommendedRoute.summary.miles_no_travel} mi rated No Travel.
              </span>
            </div>
          )}
        </div>
      )}

      <div className="flex items-start gap-2 rounded-lg border border-sky-500/30 bg-sky-950/35 px-3 py-2 text-xs text-sky-200">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
        <span>{routeCountMessage}</span>
      </div>

      <div className="flex flex-col gap-2.5">
        {routes.map((route) => {
          const isSelected = route.route_id === selectedRoute?.route_id;
          const { summary } = route;
          const totalMiles = Math.max(summary.total_distance_miles, 0.01);

          return (
            <button
              key={route.route_id}
              type="button"
              onClick={() => onSelectRoute(route.route_id)}
              className={`w-full rounded-lg border p-3 text-left transition ${
                isSelected
                  ? "border-sky-400 bg-slate-800/90 ring-1 ring-sky-400/50"
                  : "border-slate-800 bg-slate-950/70 hover:border-slate-700"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs font-bold text-slate-400">
                      #{route.rank}
                    </span>
                    <span className="text-sm font-semibold text-slate-100">
                      {route.route_name}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-300">
                    <span>{route.distance_miles.toFixed(1)} mi</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3 text-slate-400" />
                      {formatDurationMinutes(route.duration_minutes)}
                    </span>
                  </div>
                </div>

                <div className="flex flex-col items-end gap-1">
                  {route.is_recommended ? (
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-500/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-300">
                      <CheckCircle2 className="h-3 w-3" />
                      Recommended
                    </span>
                  ) : (
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-400">
                      Alternative
                    </span>
                  )}
                  <RiskBadge score={summary.max_risk} compact />
                </div>
              </div>

              <div className="mt-2.5 grid grid-cols-3 gap-1.5 rounded-md bg-slate-900/90 p-2 text-[11px]">
                <div>
                  <span className="block text-slate-400">Severe mi</span>
                  <span className="font-semibold text-rose-300">
                    {summary.miles_severe.toFixed(1)} mi
                  </span>
                </div>
                <div>
                  <span className="block text-slate-400">High mi</span>
                  <span className="font-semibold text-orange-300">
                    {summary.miles_high.toFixed(1)} mi
                  </span>
                </div>
                <div>
                  <span className="block text-slate-400">Avg Risk</span>
                  <span className="font-semibold text-slate-100">
                    {summary.average_risk_score.toFixed(2)}
                  </span>
                </div>
              </div>

              {summary.miles_no_travel > 0 && (
                <div className="mt-1.5 text-[11px] font-medium text-fuchsia-300">
                  No Travel corridor: {summary.miles_no_travel.toFixed(1)} mi (
                  {summary.no_travel_checkpoint_count} checkpoint
                  {summary.no_travel_checkpoint_count === 1 ? "" : "s"})
                </div>
              )}

              {/* Segmented risk distribution bar */}
              <div
                className="mt-2.5 flex h-2 w-full overflow-hidden rounded-full bg-slate-800"
                aria-label="Route mileage breakdown by risk"
              >
                {(
                  [
                    [1, summary.miles_low],
                    [2, summary.miles_moderate],
                    [3, summary.miles_high],
                    [4, summary.miles_severe],
                    [5, summary.miles_no_travel],
                  ] as const
                ).map(([score, miles]) => {
                  if (miles <= 0) return null;
                  const pct = (miles / totalMiles) * 100;
                  return (
                    <div
                      key={score}
                      style={{
                        width: `${pct}%`,
                        backgroundColor: RISK_STYLES[score].hexColor,
                      }}
                      title={`${RISK_STYLES[score].badgeText}: ${miles.toFixed(1)} mi`}
                    />
                  );
                })}
              </div>
            </button>
          );
        })}
      </div>

      {selectedRoute && <RouteRiskChart route={selectedRoute} />}
    </aside>
  );
});

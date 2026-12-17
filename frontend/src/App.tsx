import { useCallback, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { AlertCircle, CloudLightning, Compass, Loader2, ShieldCheck } from "lucide-react";
import { analyzeRoutes } from "./api/routingApi";
import { CheckpointTable } from "./components/CheckpointTable";
import { RouteComparisonPanel } from "./components/RouteComparisonPanel";
import { RouteForm } from "./components/RouteForm";
import { RouteMap } from "./components/RouteMap";
import type {
  RouteAnalyzeRequest,
  RouteAnalyzeResponse,
  RouteCheckpoint,
} from "./types/routing";

export function App() {
  const [analysis, setAnalysis] = useState<RouteAnalyzeResponse | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [selectedCheckpoint, setSelectedCheckpoint] =
    useState<RouteCheckpoint | null>(null);

  const mutation = useMutation({
    mutationFn: (payload: RouteAnalyzeRequest) => analyzeRoutes(payload),
    onSuccess: (data) => {
      setAnalysis(data);
      setSelectedRouteId(data.recommended_route_id);
      setSelectedCheckpoint(null);
    },
  });

  const handleSelectRoute = useCallback((routeId: string) => {
    setSelectedRouteId(routeId);
    setSelectedCheckpoint(null);
  }, []);

  const handleSelectCheckpoint = useCallback((cp: RouteCheckpoint | null) => {
    if (cp) {
      setSelectedRouteId(cp.route_id);
    }
    setSelectedCheckpoint(cp);
  }, []);

  const errorMessage =
    mutation.error instanceof Error ? mutation.error.message : null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* TOP HEADER */}
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-500/15 ring-1 ring-sky-500/40">
              <CloudLightning className="h-5 w-5 text-sky-400" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white sm:text-xl">
                Weather-Aware Truck Routing
              </h1>
              <p className="text-xs text-slate-400">
                Evaluate up to 3 driving alternatives with ETA-aligned Open-Meteo forecasts,
                commercial truck load wind rules, and a 0–48h weather risk corridor.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-400">
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
            <span>Mapbox Directions + Open-Meteo Hourly Forecasts</span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] space-y-4 px-4 py-4 sm:px-6">
        {/* Global API Error Banner */}
        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-xl border border-rose-500/50 bg-rose-950/70 px-4 py-3 text-sm text-rose-100 shadow"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
            <div>
              <p className="font-semibold">Route Analysis Could Not Be Completed</p>
              <p className="mt-0.5 text-xs text-rose-200">{errorMessage}</p>
            </div>
          </div>
        )}

        {/* Loading Progress Banner */}
        {mutation.isPending && (
          <div
            role="status"
            className="flex items-center gap-3 rounded-xl border border-sky-500/40 bg-sky-950/50 px-4 py-3 text-sm text-sky-100"
          >
            <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
            <div>
              <p className="font-semibold">Calculating safest truck routes...</p>
              <p className="text-xs text-sky-200/80">
                Geocoding endpoints, sampling route checkpoints, retrieving ETA-based
                weather forecasts, and applying load-weight risk rules.
              </p>
            </div>
          </div>
        )}

        {/* MAIN DESKTOP 3-COLUMN WORKSPACE: LEFT FORM | CENTER MAP | RIGHT COMPARISON */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-3">
            <RouteForm
              onSubmit={(payload) => mutation.mutate(payload)}
              isLoading={mutation.isPending}
            />
          </div>

          <div className="lg:col-span-6">
            <RouteMap
              routes={analysis?.routes ?? []}
              originResolved={analysis?.request.origin_resolved ?? null}
              destinationResolved={analysis?.request.destination_resolved ?? null}
              heatmap={analysis?.heatmap ?? null}
              selectedRouteId={selectedRouteId}
              selectedCheckpoint={selectedCheckpoint}
              onSelectRoute={handleSelectRoute}
              onSelectCheckpoint={handleSelectCheckpoint}
            />
          </div>

          <div className="lg:col-span-3">
            {analysis ? (
              <RouteComparisonPanel
                routes={analysis.routes}
                selectedRouteId={selectedRouteId}
                recommendationReason={analysis.recommendation_reason}
                fewerAlternativesNotice={analysis.metadata.fewer_alternatives_notice}
                onSelectRoute={handleSelectRoute}
              />
            ) : (
              <aside className="flex h-full min-h-[320px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-900/50 p-6 text-center">
                <Compass className="mb-3 h-8 w-8 text-slate-500" />
                <h2 className="text-sm font-semibold text-slate-200">
                  Ready to Analyze Routes
                </h2>
                <p className="mt-1.5 max-w-xs text-xs leading-relaxed text-slate-400">
                  Enter an origin, destination, departure time, and load weight, then click{" "}
                  <span className="font-semibold text-sky-300">Find Safest Routes</span>{" "}
                  to rank alternatives and inspect weather checkpoints.
                </p>
              </aside>
            )}
          </div>
        </div>

        {/* BOTTOM: CHECKPOINT WEATHER TABLE */}
        {analysis && (
          <CheckpointTable
            routes={analysis.routes}
            selectedRouteId={selectedRouteId}
            selectedCheckpointId={selectedCheckpoint?.checkpoint_id ?? null}
            onSelectCheckpoint={handleSelectCheckpoint}
          />
        )}
      </main>
    </div>
  );
}

export default App;

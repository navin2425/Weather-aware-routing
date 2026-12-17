import { memo, useEffect, useMemo, useRef, useState } from "react";
import Map, {
  Layer,
  Marker,
  NavigationControl,
  Popup,
  Source,
  type LayerProps,
  type MapLayerMouseEvent,
  type MapRef,
} from "react-map-gl";
import { AlertTriangle, Eye, EyeOff, Flame, Info, Minus, Plus, X } from "lucide-react";
import type {
  AnalyzedRoute,
  CorridorHeatmap,
  ResolvedLocation,
  RouteCheckpoint,
} from "../types/routing";
import { formatUtcHour, getRiskStyle, RISK_STYLES } from "../utils/risk";
import { CheckpointDetailsCard } from "./CheckpointDetailsCard";

interface RouteMapProps {
  routes: AnalyzedRoute[];
  originResolved: ResolvedLocation | null;
  destinationResolved: ResolvedLocation | null;
  heatmap: CorridorHeatmap | null;
  selectedRouteId: string | null;
  selectedCheckpoint: RouteCheckpoint | null;
  onSelectRoute: (routeId: string) => void;
  onSelectCheckpoint: (checkpoint: RouteCheckpoint | null) => void;
}

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_ACCESS_TOKEN?.toString().trim() || "";

const HEATMAP_LAYER: LayerProps = {
  id: "corridor-heatmap-layer",
  type: "heatmap",
  paint: {
    "heatmap-weight": [
      "interpolate",
      ["linear"],
      ["get", "risk"],
      1,
      0.18,
      2,
      0.4,
      3,
      0.65,
      4,
      0.85,
      5,
      1.0,
    ],
    "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 3, 0.9, 9, 1.5],
    "heatmap-color": [
      "interpolate",
      ["linear"],
      ["heatmap-density"],
      0,
      "rgba(0,0,0,0)",
      0.2,
      "rgba(16, 185, 129, 0.45)",
      0.42,
      "rgba(245, 158, 11, 0.65)",
      0.65,
      "rgba(249, 115, 22, 0.78)",
      0.84,
      "rgba(244, 63, 94, 0.88)",
      1.0,
      "rgba(217, 70, 239, 0.95)",
    ],
    "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 18, 7, 28, 11, 42],
    "heatmap-opacity": 0.75,
  },
};

const ROUTE_CASING_LAYER: LayerProps = {
  id: "routes-casing-layer",
  type: "line",
  layout: { "line-join": "round", "line-cap": "round" },
  paint: {
    "line-color": "#020617",
    "line-width": ["case", ["get", "is_selected"], 9, 6],
    "line-opacity": 0.8,
  },
};

const ROUTE_LINE_LAYER: LayerProps = {
  id: "routes-line-layer",
  type: "line",
  layout: { "line-join": "round", "line-cap": "round" },
  paint: {
    "line-color": [
      "case",
      ["all", ["get", "is_selected"], ["get", "is_recommended"]],
      "#10b981",
      ["get", "is_selected"],
      "#38bdf8",
      ["get", "is_recommended"],
      "#059669",
      "#64748b",
    ],
    "line-width": ["case", ["get", "is_selected"], 5, 3],
    "line-opacity": ["case", ["get", "is_selected"], 0.95, 0.65],
    "line-dasharray": ["case", ["get", "is_selected"], ["literal", [1, 0]], ["literal", [2, 1.5]]],
  },
};

const ROUTE_HIT_LAYER: LayerProps = {
  id: "routes-hit-layer",
  type: "line",
  paint: {
    "line-color": "#000000",
    "line-opacity": 0,
    "line-width": 16,
  },
};

function computeBounds(coords: [number, number][]): [[number, number], [number, number]] | null {
  if (coords.length === 0) return null;
  let minLon = coords[0][0];
  let maxLon = coords[0][0];
  let minLat = coords[0][1];
  let maxLat = coords[0][1];

  for (const [lon, lat] of coords) {
    if (lon < minLon) minLon = lon;
    if (lon > maxLon) maxLon = lon;
    if (lat < minLat) minLat = lat;
    if (lat > maxLat) maxLat = lat;
  }

  // Prevent zero-area bounds when origin and destination are very close
  if (Math.abs(maxLon - minLon) < 0.05) {
    minLon -= 0.05;
    maxLon += 0.05;
  }
  if (Math.abs(maxLat - minLat) < 0.05) {
    minLat -= 0.05;
    maxLat += 0.05;
  }

  return [
    [minLon, minLat],
    [maxLon, maxLat],
  ];
}

export const RouteMap = memo(function RouteMap({
  routes,
  originResolved,
  destinationResolved,
  heatmap,
  selectedRouteId,
  selectedCheckpoint,
  onSelectRoute,
  onSelectCheckpoint,
}: RouteMapProps) {
  const mapRef = useRef<MapRef | null>(null);
  const [forecastHour, setForecastHour] = useState<number>(0);
  const [showHeatmap, setShowHeatmap] = useState<boolean>(true);
  const [mapLoaded, setMapLoaded] = useState<boolean>(false);

  const selectedRoute = useMemo(
    () => routes.find((r) => r.route_id === selectedRouteId) ?? routes[0] ?? null,
    [routes, selectedRouteId],
  );

  // Reset slider to 0 when a new heatmap payload arrives
  useEffect(() => {
    setForecastHour(0);
  }, [heatmap?.base_datetime]);

  // Fit map bounds automatically to the complete selected route
  useEffect(() => {
    if (!mapLoaded || !selectedRoute || !mapRef.current) return;
    const bounds = computeBounds(selectedRoute.geometry.coordinates);
    if (!bounds) return;
    mapRef.current.fitBounds(bounds, {
      padding: { top: 56, bottom: 88, left: 56, right: 56 },
      duration: 650,
    });
  }, [mapLoaded, selectedRoute?.route_id, selectedRoute?.geometry]);

  // Focus map when a checkpoint is selected from table or map
  useEffect(() => {
    if (!mapLoaded || !selectedCheckpoint || !mapRef.current) return;
    const currentZoom = mapRef.current.getZoom();
    mapRef.current.flyTo({
      center: [selectedCheckpoint.longitude, selectedCheckpoint.latitude],
      zoom: Math.max(currentZoom, 8.2),
      duration: 550,
    });
  }, [mapLoaded, selectedCheckpoint?.checkpoint_id]);

  // Sort features so selected route renders last (on top)
  const routesGeoJson = useMemo(() => {
    const ordered = [...routes].sort((a, b) => {
      if (a.route_id === selectedRoute?.route_id) return 1;
      if (b.route_id === selectedRoute?.route_id) return -1;
      return b.rank - a.rank;
    });

    return {
      type: "FeatureCollection" as const,
      features: ordered.map((route) => ({
        type: "Feature" as const,
        properties: {
          route_id: route.route_id,
          is_recommended: route.is_recommended,
          is_selected: route.route_id === selectedRoute?.route_id,
        },
        geometry: route.geometry,
      })),
    };
  }, [routes, selectedRoute?.route_id]);

  // Memoize heatmap GeoJSON strictly for the active slider hour so dragging is instantaneous
  const heatmapGeoJson = useMemo(() => {
    if (!showHeatmap || !heatmap || heatmap.points.length === 0) {
      return {
        type: "FeatureCollection" as const,
        features: [],
      };
    }

    const clampedHour = Math.min(forecastHour, Math.max(0, heatmap.available_hours - 1));
    return {
      type: "FeatureCollection" as const,
      features: heatmap.points.map((pt) => ({
        type: "Feature" as const,
        properties: {
          risk: pt.hourly_risks[clampedHour] ?? 1,
        },
        geometry: {
          type: "Point" as const,
          coordinates: [pt.lon, pt.lat],
        },
      })),
    };
  }, [heatmap, forecastHour, showHeatmap]);

  const handleMapClick = (event: MapLayerMouseEvent) => {
    const clickedRouteFeature = event.features?.find(
      (f) => f.layer?.id === "routes-hit-layer",
    );
    const clickedRouteId = clickedRouteFeature?.properties?.route_id;
    if (typeof clickedRouteId === "string" && clickedRouteId !== selectedRoute?.route_id) {
      onSelectRoute(clickedRouteId);
      onSelectCheckpoint(null);
    }
  };

  if (!MAPBOX_TOKEN) {
    return (
      <div className="flex h-[540px] flex-col items-center justify-center rounded-xl border border-amber-500/40 bg-slate-900 p-6 text-center">
        <AlertTriangle className="mb-3 h-8 w-8 text-amber-400" />
        <h3 className="text-base font-semibold text-slate-100">
          Mapbox Token Not Configured
        </h3>
        <p className="mt-1 max-w-md text-xs text-slate-400">
          Set <code className="rounded bg-slate-800 px-1.5 py-0.5 text-amber-300">VITE_MAPBOX_ACCESS_TOKEN</code>{" "}
          in <code className="rounded bg-slate-800 px-1.5 py-0.5 text-slate-300">frontend/.env</code>{" "}
          to render the interactive Mapbox map and route corridors.
        </p>
      </div>
    );
  }

  const maxOffset = heatmap?.max_hour_offset ?? 48;

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/90 p-3 shadow-lg">
      <div className="relative h-[500px] w-full overflow-hidden rounded-lg border border-slate-800 bg-slate-950">
        <Map
          ref={mapRef}
          mapboxAccessToken={MAPBOX_TOKEN}
          initialViewState={{
            longitude: -95.7129,
            latitude: 38.5,
            zoom: 3.7,
          }}
          mapStyle="mapbox://styles/mapbox/dark-v11"
          interactiveLayerIds={routes.length > 0 ? ["routes-hit-layer"] : []}
          onLoad={() => setMapLoaded(true)}
          onClick={handleMapClick}
          cursor={routes.length > 0 ? "pointer" : "grab"}
        >
          <NavigationControl position="top-right" />

          {/* Forecast weather risk corridor heatmap */}
          <Source id="corridor-heatmap" type="geojson" data={heatmapGeoJson}>
            <Layer {...HEATMAP_LAYER} />
          </Source>

          {/* Route geometries */}
          {routes.length > 0 && (
            <Source id="routes-source" type="geojson" data={routesGeoJson}>
              <Layer {...ROUTE_CASING_LAYER} />
              <Layer {...ROUTE_LINE_LAYER} />
              <Layer {...ROUTE_HIT_LAYER} />
            </Source>
          )}

          {/* Origin marker */}
          {originResolved && (
            <Marker
              longitude={originResolved.longitude}
              latitude={originResolved.latitude}
              anchor="bottom"
            >
              <div
                className="flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-sky-500 text-xs font-bold text-slate-950 shadow-lg"
                title={`Origin: ${originResolved.place_name}`}
              >
                O
              </div>
            </Marker>
          )}

          {/* Destination marker */}
          {destinationResolved && (
            <Marker
              longitude={destinationResolved.longitude}
              latitude={destinationResolved.latitude}
              anchor="bottom"
            >
              <div
                className="flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-emerald-500 text-xs font-bold text-slate-950 shadow-lg"
                title={`Destination: ${destinationResolved.place_name}`}
              >
                D
              </div>
            </Marker>
          )}

          {/* Checkpoint markers for selected route */}
          {selectedRoute?.checkpoints.map((cp) => {
            const style = getRiskStyle(cp.final_risk);
            const isActive = selectedCheckpoint?.checkpoint_id === cp.checkpoint_id;
            return (
              <Marker
                key={cp.checkpoint_id}
                longitude={cp.longitude}
                latitude={cp.latitude}
                anchor="center"
                onClick={(e) => {
                  e.originalEvent.stopPropagation();
                  onSelectCheckpoint(cp);
                }}
              >
                <button
                  type="button"
                  aria-label={`Checkpoint ${cp.sequence + 1} at ${cp.distance_from_start_miles} miles, ${style.badgeText}`}
                  className={`flex items-center justify-center rounded-full border-2 border-slate-950 font-bold text-slate-950 shadow transition-transform hover:scale-125 ${
                    isActive ? "h-5 w-5 ring-2 ring-white scale-125" : "h-3.5 w-3.5"
                  }`}
                  style={{ backgroundColor: style.hexColor }}
                />
              </Marker>
            );
          })}

          {/* Checkpoint detail popup */}
          {selectedCheckpoint && (
            <Popup
              longitude={selectedCheckpoint.longitude}
              latitude={selectedCheckpoint.latitude}
              anchor="top"
              closeOnClick={false}
              onClose={() => onSelectCheckpoint(null)}
              maxWidth="310px"
            >
              <CheckpointDetailsCard checkpoint={selectedCheckpoint} compact />
            </Popup>
          )}
        </Map>

        {/* Map Legend Overlay */}
        <div className="pointer-events-auto absolute left-3 top-3 rounded-lg border border-slate-700/80 bg-slate-950/85 px-3 py-2 text-[11px] backdrop-blur-sm">
          <p className="mb-1.5 font-semibold text-slate-200">
            {heatmap ? heatmap.label : "Risk Severity Legend"}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            {([1, 2, 3, 4, 5] as const).map((score) => (
              <span key={score} className="inline-flex items-center gap-1 text-slate-300">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: RISK_STYLES[score].hexColor }}
                />
                {RISK_STYLES[score].badgeText}
              </span>
            ))}
          </div>
          {routes.length > 0 && (
            <div className="mt-1.5 flex items-center gap-3 border-t border-slate-800 pt-1.5 text-[10px] text-slate-400">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-4 bg-emerald-500" /> Recommended
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-4 bg-sky-400" /> Selected Alt
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-4 border-t border-dashed border-slate-400" /> Click route to switch
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Compact Selected Checkpoint Weather Details Panel */}
      {selectedCheckpoint && (
        <div className="relative rounded-lg border border-sky-500/40 bg-slate-950/85 p-3">
          <button
            type="button"
            onClick={() => onSelectCheckpoint(null)}
            aria-label="Close checkpoint details"
            className="absolute right-2.5 top-2.5 rounded p-0.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
          >
            <X className="h-3.5 w-3.5" />
          </button>
          <div className="pr-6">
            <CheckpointDetailsCard checkpoint={selectedCheckpoint} />
          </div>
        </div>
      )}

      {/* 0–48 Hour Forecast Heatmap Slider Controls */}
      <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Flame className="h-4 w-4 text-orange-400" />
            <span className="text-xs font-semibold text-slate-100">
              Forecast weather risk corridor (0–{maxOffset}h)
            </span>
          </div>

          <div className="flex items-center gap-2">
            {heatmap && (
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs font-medium text-sky-300">
                +{forecastHour}h • {formatUtcHour(heatmap.base_datetime, forecastHour)}
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowHeatmap((prev) => !prev)}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-medium text-slate-200 hover:border-slate-600"
            >
              {showHeatmap ? (
                <>
                  <Eye className="h-3.5 w-3.5 text-emerald-400" /> Heatmap On
                </>
              ) : (
                <>
                  <EyeOff className="h-3.5 w-3.5 text-slate-400" /> Heatmap Off
                </>
              )}
            </button>
          </div>
        </div>

        <div className="mt-2.5 flex items-center gap-2">
          <button
            type="button"
            disabled={!heatmap || forecastHour <= 0}
            onClick={() => setForecastHour((h) => Math.max(0, h - 1))}
            aria-label="Previous forecast hour"
            className="rounded border border-slate-700 bg-slate-900 p-1 text-slate-300 hover:border-slate-500 disabled:opacity-40"
          >
            <Minus className="h-3.5 w-3.5" />
          </button>

          <input
            type="range"
            min={0}
            max={maxOffset}
            step={1}
            disabled={!heatmap}
            value={forecastHour}
            onChange={(e) => setForecastHour(Number(e.target.value))}
            aria-label="Forecast hour offset slider"
            className="h-2 w-full cursor-pointer accent-sky-400 disabled:cursor-not-allowed disabled:opacity-50"
          />

          <button
            type="button"
            disabled={!heatmap || forecastHour >= maxOffset}
            onClick={() => setForecastHour((h) => Math.min(maxOffset, h + 1))}
            aria-label="Next forecast hour"
            className="rounded border border-slate-700 bg-slate-900 p-1 text-slate-300 hover:border-slate-500 disabled:opacity-40"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
          <span>Departure (+0h)</span>
          <span className="inline-flex items-center gap-1 text-slate-400">
            <Info className="h-3 w-3 shrink-0" />
            Modeled corridor interpolation from Open-Meteo hourly grid forecasts
          </span>
          <span>+{maxOffset}h</span>
        </div>
      </div>
    </div>
  );
});

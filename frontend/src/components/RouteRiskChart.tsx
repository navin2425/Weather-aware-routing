import { memo, useMemo } from "react";
import {
  Area,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AnalyzedRoute } from "../types/routing";

interface RouteRiskChartProps {
  route: AnalyzedRoute;
}

export const RouteRiskChart = memo(function RouteRiskChart({
  route,
}: RouteRiskChartProps) {
  const data = useMemo(
    () =>
      route.checkpoints.map((cp) => ({
        mile: Math.round(cp.distance_from_start_miles),
        risk: cp.final_risk,
        wind: Number(cp.wind_speed_mph.toFixed(1)),
        riskLabel: cp.final_risk_label,
      })),
    [route.checkpoints],
  );

  if (data.length < 2) {
    return null;
  }

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-3">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
          Selected Route Profile
        </h3>
        <span className="text-[11px] text-slate-400">Wind & Risk vs Mile</span>
      </div>
      <div className="h-36 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart
            data={data}
            margin={{ top: 4, right: 6, left: -22, bottom: 0 }}
          >
            <XAxis
              dataKey="mile"
              tick={{ fill: "#94a3b8", fontSize: 10 }}
              tickFormatter={(v) => `${v}m`}
            />
            <YAxis
              yAxisId="risk"
              domain={[1, 5]}
              ticks={[1, 2, 3, 4, 5]}
              tick={{ fill: "#94a3b8", fontSize: 10 }}
            />
            <YAxis
              yAxisId="wind"
              orientation="right"
              hide
              domain={[0, "dataMax + 10"]}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "#0f172a",
                border: "1px solid #334155",
                borderRadius: "0.5rem",
                fontSize: "11px",
                color: "#f8fafc",
              }}
              formatter={(value: number, name: string) =>
                name === "risk"
                  ? [`${value} / 5`, "Final Risk"]
                  : [`${value} mph`, "Wind Speed"]
              }
              labelFormatter={(label) => `Mile ${label}`}
            />
            <Area
              yAxisId="risk"
              type="monotone"
              dataKey="risk"
              stroke="#f97316"
              fill="#f97316"
              fillOpacity={0.2}
              strokeWidth={2}
            />
            <Line
              yAxisId="wind"
              type="monotone"
              dataKey="wind"
              stroke="#38bdf8"
              strokeWidth={1.75}
              dot={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
});

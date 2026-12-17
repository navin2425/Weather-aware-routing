import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { RouteForm } from "../RouteForm";
import { RouteComparisonPanel } from "../RouteComparisonPanel";
import { CheckpointTable } from "../CheckpointTable";
import { CheckpointDetailsCard } from "../CheckpointDetailsCard";
import type { AnalyzedRoute } from "../../types/routing";

const SAMPLE_ROUTES: AnalyzedRoute[] = [
  {
    route_id: "route-1",
    route_name: "Route A (via I-80 W)",
    rank: 1,
    is_recommended: true,
    distance_miles: 125,
    duration_minutes: 132,
    geometry: {
      type: "LineString",
      coordinates: [
        [-87.62, 41.88],
        [-93.62, 41.58],
      ],
    },
    legs: [{ summary: "I-80 W", distance_miles: 125, duration_minutes: 132 }],
    summary: {
      total_distance_miles: 125,
      total_travel_time_minutes: 132,
      checkpoint_count: 2,
      miles_low: 100,
      miles_moderate: 25,
      miles_high: 0,
      miles_severe: 0,
      miles_no_travel: 0,
      average_risk_score: 1.5,
      max_risk: 2,
      max_risk_label: "Moderate",
      severe_checkpoint_count: 0,
      no_travel_checkpoint_count: 0,
    },
    checkpoints: [
      {
        checkpoint_id: "route-1-cp-0",
        route_id: "route-1",
        sequence: 0,
        is_origin: true,
        is_destination: false,
        distance_from_start_miles: 0,
        elapsed_minutes: 0,
        latitude: 41.88,
        longitude: -87.62,
        estimated_arrival_time: "2026-12-16T10:00:00Z",
        forecast_hour_utc: "2026-12-16T10:00:00Z",
        wind_speed_mph: 15,
        rain_rate_in_hr: 0,
        snow_rate_in_hr: 0,
        wind_risk: 1,
        wind_risk_label: "Low",
        rain_risk: 1,
        rain_risk_label: "Low",
        snow_risk: 1,
        snow_risk_label: "Low",
        weather_risk: 1,
        weather_risk_label: "Low",
        load_adjusted_risk: 1,
        load_adjusted_risk_label: "Low",
        final_risk: 1,
        final_risk_label: "Low",
        risk_reason: "Clear / Low weather risk",
      },
      {
        checkpoint_id: "route-1-cp-1",
        route_id: "route-1",
        sequence: 1,
        is_origin: false,
        is_destination: true,
        distance_from_start_miles: 125,
        elapsed_minutes: 132,
        latitude: 41.58,
        longitude: -93.62,
        estimated_arrival_time: "2026-12-16T12:12:00Z",
        forecast_hour_utc: "2026-12-16T12:00:00Z",
        wind_speed_mph: 28,
        rain_rate_in_hr: 0,
        snow_rate_in_hr: 0,
        wind_risk: 2,
        wind_risk_label: "Moderate",
        rain_risk: 1,
        rain_risk_label: "Low",
        snow_risk: 1,
        snow_risk_label: "Low",
        weather_risk: 2,
        weather_risk_label: "Moderate",
        load_adjusted_risk: 2,
        load_adjusted_risk_label: "Moderate",
        final_risk: 2,
        final_risk_label: "Moderate",
        risk_reason: "Wind 25–34 mph",
      },
    ],
  },
  {
    route_id: "route-2",
    route_name: "Route B (via US-30)",
    rank: 2,
    is_recommended: false,
    distance_miles: 132,
    duration_minutes: 140,
    geometry: {
      type: "LineString",
      coordinates: [
        [-87.62, 41.88],
        [-93.62, 41.58],
      ],
    },
    legs: [{ summary: "US-30", distance_miles: 132, duration_minutes: 140 }],
    summary: {
      total_distance_miles: 132,
      total_travel_time_minutes: 140,
      checkpoint_count: 1,
      miles_low: 0,
      miles_moderate: 0,
      miles_high: 0,
      miles_severe: 132,
      miles_no_travel: 0,
      average_risk_score: 4.0,
      max_risk: 4,
      max_risk_label: "Severe",
      severe_checkpoint_count: 1,
      no_travel_checkpoint_count: 0,
    },
    checkpoints: [
      {
        checkpoint_id: "route-2-cp-0",
        route_id: "route-2",
        sequence: 0,
        is_origin: true,
        is_destination: true,
        distance_from_start_miles: 0,
        elapsed_minutes: 0,
        latitude: 41.88,
        longitude: -87.62,
        estimated_arrival_time: "2026-12-16T10:00:00Z",
        forecast_hour_utc: "2026-12-16T10:00:00Z",
        wind_speed_mph: 42,
        rain_rate_in_hr: 0,
        snow_rate_in_hr: 0,
        wind_risk: 3,
        wind_risk_label: "High",
        rain_risk: 1,
        rain_risk_label: "Low",
        snow_risk: 1,
        snow_risk_label: "Low",
        weather_risk: 3,
        weather_risk_label: "High",
        load_adjusted_risk: 4,
        load_adjusted_risk_label: "Severe",
        final_risk: 4,
        final_risk_label: "Severe",
        risk_reason: "Wind 35–44 mph with load > 40,000 lb",
      },
    ],
  },
];

describe("RouteForm validation", () => {
  it("rejects empty origin and negative load weight", () => {
    const onSubmit = vi.fn();
    render(<RouteForm onSubmit={onSubmit} isLoading={false} />);

    fireEvent.change(screen.getByLabelText(/origin/i), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: /find safest routes/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/origin is required/i);
    expect(onSubmit).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/origin/i), { target: { value: "Chicago, IL" } });
    fireEvent.change(screen.getByLabelText(/load weight/i), { target: { value: "-100" } });
    fireEvent.click(screen.getByRole("button", { name: /find safest routes/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/greater than or equal to 0/i);
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("submits valid trip parameters with selected checkpoint interval", () => {
    const onSubmit = vi.fn();
    render(<RouteForm onSubmit={onSubmit} isLoading={false} />);

    fireEvent.click(screen.getByRole("button", { name: "10 mi" }));
    fireEvent.click(screen.getByRole("button", { name: /find safest routes/i }));

    expect(onSubmit).toHaveBeenCalledTimes(1);
    expect(onSubmit.mock.calls[0][0]).toMatchObject({
      origin: "Chicago, IL",
      destination: "Des Moines, IA",
      load_weight_lbs: 42000,
      checkpoint_interval_miles: 10,
    });
  });
});

describe("RouteComparisonPanel & CheckpointTable", () => {
  it("displays recommended route banner and lets user switch routes", () => {
    const onSelectRoute = vi.fn();
    render(
      <RouteComparisonPanel
        routes={SAMPLE_ROUTES}
        selectedRouteId="route-1"
        recommendationReason="Recommended because it has the fewest severe-risk miles, followed by fewer high-risk miles and lower average risk."
        fewerAlternativesNotice="Mapbox Directions returned 2 driving route alternative(s)."
        onSelectRoute={onSelectRoute}
      />,
    );

    expect(screen.getByText(/RECOMMENDED ROUTE/i)).toBeInTheDocument();
    expect(
      screen.getByText("2 driving routes available for this corridor."),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Route B \(via US-30\)/i));
    expect(onSelectRoute).toHaveBeenCalledWith("route-2");
  });

  it("uses singular wording when only 1 driving route is returned", () => {
    render(
      <RouteComparisonPanel
        routes={[SAMPLE_ROUTES[0]]}
        selectedRouteId="route-1"
        recommendationReason="Recommended because it has the fewest severe-risk miles, followed by fewer high-risk miles and lower average risk."
        fewerAlternativesNotice="Mapbox Directions returned 1 driving route alternative(s) for this corridor (up to 3 requested)."
        onSelectRoute={vi.fn()}
      />,
    );

    expect(
      screen.getByText("1 driving route available for this corridor."),
    ).toBeInTheDocument();
  });

  it("filters checkpoints by Severe and invokes selection callback on row click", () => {
    const onSelectCheckpoint = vi.fn();
    render(
      <CheckpointTable
        routes={SAMPLE_ROUTES}
        selectedRouteId="route-1"
        selectedCheckpointId={null}
        onSelectCheckpoint={onSelectCheckpoint}
      />,
    );

    // Switch to All Routes so Route B's Severe checkpoint is included
    fireEvent.click(screen.getByRole("button", { name: /Showing: Selected Route/i }));
    fireEvent.click(screen.getByRole("button", { name: "Severe" }));

    const reasonCell = screen.getByText(/Wind 35–44 mph with load > 40,000 lb/i);
    expect(reasonCell).toBeInTheDocument();
    fireEvent.click(reasonCell);
    expect(onSelectCheckpoint).toHaveBeenCalledWith(SAMPLE_ROUTES[1].checkpoints[0]);
  });

  it("displays exact real checkpoint weather measurements in CheckpointDetailsCard", () => {
    render(<CheckpointDetailsCard checkpoint={SAMPLE_ROUTES[0].checkpoints[1]} />);

    expect(screen.getByText(/Checkpoint #2 — 125 mi/i)).toBeInTheDocument();
    expect(screen.getByText("28.00 mph")).toBeInTheDocument();
    expect(screen.getAllByText("0.00 in/hr")).toHaveLength(2);
    expect(screen.getByText(/Wind 25–34 mph/i)).toBeInTheDocument();
    expect(screen.getAllByText("MODERATE").length).toBeGreaterThan(0);
  });
});

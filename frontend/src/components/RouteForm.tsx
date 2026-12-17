import { useState, type FormEvent } from "react";
import { AlertCircle, Loader2, Navigation, Truck } from "lucide-react";
import type { CheckpointInterval, RouteAnalyzeRequest } from "../types/routing";

interface RouteFormProps {
  onSubmit: (payload: RouteAnalyzeRequest) => void;
  isLoading: boolean;
}

const INTERVAL_OPTIONS: CheckpointInterval[] = [10, 25, 50];

function getDefaultDateAndTime(): { date: string; time: string } {
  const target = new Date(Date.now() + 60 * 60 * 1000);
  const yyyy = target.getFullYear();
  const mm = String(target.getMonth() + 1).padStart(2, "0");
  const dd = String(target.getDate()).padStart(2, "0");
  const hh = String(target.getHours()).padStart(2, "0");
  return { date: `${yyyy}-${mm}-${dd}`, time: `${hh}:00` };
}

export function RouteForm({ onSubmit, isLoading }: RouteFormProps) {
  const defaults = getDefaultDateAndTime();
  const [origin, setOrigin] = useState("Chicago, IL");
  const [destination, setDestination] = useState("Des Moines, IA");
  const [departureDate, setDepartureDate] = useState(defaults.date);
  const [departureTime, setDepartureTime] = useState(defaults.time);
  const [loadWeight, setLoadWeight] = useState("42000");
  const [interval, setInterval] = useState<CheckpointInterval>(25);
  const [validationError, setValidationError] = useState<string | null>(null);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    const trimmedOrigin = origin.trim();
    const trimmedDestination = destination.trim();

    if (!trimmedOrigin) {
      setValidationError("Origin is required.");
      return;
    }
    if (!trimmedDestination) {
      setValidationError("Destination is required.");
      return;
    }
    if (trimmedOrigin.toLowerCase() === trimmedDestination.toLowerCase()) {
      setValidationError("Origin and destination must be different locations.");
      return;
    }
    if (!departureDate || !departureTime) {
      setValidationError("Departure date and time are required.");
      return;
    }

    const parsedDate = new Date(`${departureDate}T${departureTime}:00`);
    if (Number.isNaN(parsedDate.getTime())) {
      setValidationError("Please enter a valid departure date and time.");
      return;
    }

    const numericWeight = Number(loadWeight);
    if (loadWeight.trim() === "" || Number.isNaN(numericWeight) || numericWeight < 0) {
      setValidationError("Load weight must be a number greater than or equal to 0 lbs.");
      return;
    }

    if (!INTERVAL_OPTIONS.includes(interval)) {
      setValidationError("Checkpoint interval must be 10, 25, or 50 miles.");
      return;
    }

    onSubmit({
      origin: trimmedOrigin,
      destination: trimmedDestination,
      departure_datetime: parsedDate.toISOString(),
      load_weight_lbs: numericWeight,
      checkpoint_interval_miles: interval,
    });
  };

  const applyPreset = (orig: string, dest: string, weight: string) => {
    const next = getDefaultDateAndTime();
    setOrigin(orig);
    setDestination(dest);
    setDepartureDate(next.date);
    setDepartureTime(next.time);
    setLoadWeight(weight);
    setValidationError(null);
  };

  return (
    <aside className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/90 p-4 shadow-lg">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Truck className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
            Trip Parameters
          </h2>
        </div>
        <span className="text-[11px] text-slate-400">Live APIs</span>
      </div>

      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-3.5">
        <div>
          <label
            htmlFor="origin-input"
            className="mb-1 block text-xs font-medium text-slate-300"
          >
            Origin
          </label>
          <input
            id="origin-input"
            type="text"
            value={origin}
            onChange={(e) => setOrigin(e.target.value)}
            placeholder="e.g., Chicago, IL"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
          />
        </div>

        <div>
          <label
            htmlFor="destination-input"
            className="mb-1 block text-xs font-medium text-slate-300"
          >
            Destination
          </label>
          <input
            id="destination-input"
            type="text"
            value={destination}
            onChange={(e) => setDestination(e.target.value)}
            placeholder="e.g., Des Moines, IA"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
          />
        </div>

        <div className="grid grid-cols-2 gap-2.5">
          <div>
            <label
              htmlFor="departure-date"
              className="mb-1 block text-xs font-medium text-slate-300"
            >
              Departure Date
            </label>
            <input
              id="departure-date"
              type="date"
              value={departureDate}
              onChange={(e) => setDepartureDate(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-sm text-slate-100 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
            />
          </div>
          <div>
            <label
              htmlFor="departure-time"
              className="mb-1 block text-xs font-medium text-slate-300"
            >
              Departure Time
            </label>
            <input
              id="departure-time"
              type="time"
              value={departureTime}
              onChange={(e) => setDepartureTime(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-sm text-slate-100 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="load-weight"
            className="mb-1 block text-xs font-medium text-slate-300"
          >
            Load Weight (lbs)
          </label>
          <input
            id="load-weight"
            type="number"
            min={0}
            step={500}
            value={loadWeight}
            onChange={(e) => setLoadWeight(e.target.value)}
            placeholder="e.g., 42000"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
          />
        </div>

        <div>
          <span className="mb-1.5 block text-xs font-medium text-slate-300">
            Checkpoint Interval
          </span>
          <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Checkpoint interval">
            {INTERVAL_OPTIONS.map((opt) => {
              const active = interval === opt;
              return (
                <button
                  key={opt}
                  type="button"
                  onClick={() => setInterval(opt)}
                  aria-pressed={active}
                  className={`rounded-lg border px-2 py-1.5 text-xs font-medium transition ${
                    active
                      ? "border-sky-500 bg-sky-500/20 text-sky-200"
                      : "border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-600"
                  }`}
                >
                  {opt} mi
                </button>
              );
            })}
          </div>
        </div>

        {validationError && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-rose-500/50 bg-rose-950/60 px-3 py-2 text-xs text-rose-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
            <span>{validationError}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={isLoading}
          className="mt-1 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 shadow transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isLoading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Analyzing Routes & Weather...
            </>
          ) : (
            <>
              <Navigation className="h-4 w-4" />
              Find Safest Routes
            </>
          )}
        </button>
      </form>

      <div className="border-t border-slate-800 pt-3">
        <p className="mb-2 text-[11px] font-medium uppercase tracking-wider text-slate-400">
          Quick Corridor Presets
        </p>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => applyPreset("Chicago, IL", "Des Moines, IA", "42000")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-300 hover:border-sky-500/50 hover:text-sky-200"
          >
            Chicago → Des Moines
          </button>
          <button
            type="button"
            onClick={() => applyPreset("Denver, CO", "Cheyenne, WY", "35000")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-300 hover:border-sky-500/50 hover:text-sky-200"
          >
            Denver → Cheyenne
          </button>
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-[11px] leading-relaxed text-slate-400">
        <p className="mb-1 font-semibold text-slate-200">Truck Load Wind Rules</p>
        <ul className="space-y-0.5">
          <li>• Wind ≥ 55 mph → No Travel (any load)</li>
          <li>• Wind 45–54 mph &gt; 30,000 lb → No Travel</li>
          <li>• Wind 35–44 mph &gt; 40,000 lb → Severe</li>
        </ul>
      </div>
    </aside>
  );
}

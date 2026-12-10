import { CalendarClock, Loader2, Navigation, Weight } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import type { LocationOption } from '../types/routing';
import { LocationAutocomplete } from './LocationAutocomplete';

interface TripFormProps {
  origin: LocationOption | null;
  destination: LocationOption | null;
  departureLocal: string;
  loadWeight: string;
  intervalMiles: 10 | 25 | 50;
  isSubmitting: boolean;
  onOriginChange: (loc: LocationOption | null) => void;
  onDestinationChange: (loc: LocationOption | null) => void;
  onDepartureLocalChange: (val: string) => void;
  onLoadWeightChange: (val: string) => void;
  onIntervalChange: (val: 10 | 25 | 50) => void;
  onSubmit: () => void;
}

function toLocalDatetimeInputValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function TripForm({
  origin,
  destination,
  departureLocal,
  loadWeight,
  intervalMiles,
  isSubmitting,
  onOriginChange,
  onDestinationChange,
  onDepartureLocalChange,
  onLoadWeightChange,
  onIntervalChange,
  onSubmit,
}: TripFormProps) {
  const [{ minDate, maxDate }] = useState(() => {
    const now = Date.now();
    const min = new Date(now - 30 * 60 * 1000);
    const max = new Date(now + 48 * 60 * 60 * 1000);
    return {
      minDate: toLocalDatetimeInputValue(min),
      maxDate: toLocalDatetimeInputValue(max),
    };
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    onSubmit();
  };

  const canSubmit = Boolean(origin && destination && !isSubmitting);

  return (
    <form onSubmit={handleSubmit} className="space-y-3.5">
      <LocationAutocomplete
        id="origin-input"
        label="Origin"
        placeholder="Search city or address (e.g. Chicago, IL)"
        value={origin}
        onChange={onOriginChange}
        dotColorClass="bg-emerald-500"
        enableCurrentLocation
      />

      <LocationAutocomplete
        id="destination-input"
        label="Destination"
        placeholder="Search city or address (e.g. Minneapolis, MN)"
        value={destination}
        onChange={onDestinationChange}
        dotColorClass="bg-rose-500"
      />

      <div>
        <label
          htmlFor="departure-input"
          className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600"
        >
          <CalendarClock className="h-3.5 w-3.5 text-slate-400" />
          Departure (Next 48h)
        </label>
        <input
          id="departure-input"
          type="datetime-local"
          value={departureLocal}
          min={minDate}
          max={maxDate}
          onChange={(e) => onDepartureLocalChange(e.target.value)}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-xs focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label
            htmlFor="load-weight-input"
            className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600"
          >
            <Weight className="h-3.5 w-3.5 text-slate-400" />
            Load (lbs)
          </label>
          <input
            id="load-weight-input"
            type="number"
            min={0}
            max={160000}
            step={500}
            value={loadWeight}
            onChange={(e) => onLoadWeightChange(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-xs focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          />
        </div>

        <div>
          <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600">
            Checkpoint Interval
          </span>
          <div className="grid grid-cols-3 rounded-lg border border-slate-300 bg-slate-100 p-0.5">
            {([10, 25, 50] as const).map((val) => {
              const active = intervalMiles === val;
              return (
                <button
                  key={val}
                  type="button"
                  onClick={() => onIntervalChange(val)}
                  className={`rounded-md py-1.5 text-xs font-semibold transition ${
                    active
                      ? 'bg-white text-blue-700 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {val} mi
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <button
        type="submit"
        disabled={!canSubmit}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500"
      >
        {isSubmitting ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Analyzing Routes & Weather...
          </>
        ) : (
          <>
            <Navigation className="h-4 w-4" />
            Find Safest Route
          </>
        )}
      </button>
    </form>
  );
}

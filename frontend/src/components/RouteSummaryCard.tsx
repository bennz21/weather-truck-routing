import { AlertTriangle, CheckCircle2, Clock, Route as RouteIcon } from 'lucide-react';
import type { RouteOption } from '../types/routing';
import { formatDateTimeShort, formatDuration, RISK_META } from '../utils/riskColors';

interface RouteSummaryCardProps {
  route: RouteOption;
  isSelected: boolean;
  onSelect: (index: number) => void;
}

export function RouteSummaryCard({ route, isSelected, onSelect }: RouteSummaryCardProps) {
  const { metrics } = route;
  const totalMiles = Math.max(route.distance_miles, 0.01);

  const segments = [
    { level: 4 as const, miles: metrics.no_travel_miles },
    { level: 3 as const, miles: metrics.severe_miles },
    { level: 2 as const, miles: metrics.high_miles },
    { level: 1 as const, miles: metrics.moderate_miles },
    { level: 0 as const, miles: metrics.low_miles },
  ];

  const finalCheckpoint = route.checkpoints[route.checkpoints.length - 1];
  const etaText = finalCheckpoint ? formatDateTimeShort(finalCheckpoint.eta) : null;

  return (
    <button
      type="button"
      onClick={() => onSelect(route.index)}
      className={`w-full rounded-xl border p-3.5 text-left transition ${
        isSelected
          ? 'border-blue-600 bg-blue-50/50 ring-2 ring-blue-600/20'
          : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50/60'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-sm font-bold text-slate-900">{route.name}</span>
            {route.is_recommended && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                <CheckCircle2 className="h-3 w-3" />
                Recommended
              </span>
            )}
            {metrics.no_travel_miles > 0 && (
              <span className="inline-flex items-center gap-1 rounded-full bg-purple-100 px-2 py-0.5 text-[11px] font-semibold text-purple-800">
                <AlertTriangle className="h-3 w-3" />
                No Travel
              </span>
            )}
          </div>
          <p className="mt-0.5 truncate text-xs text-slate-500" title={route.summary}>
            {route.summary}
          </p>
        </div>

        <div className="shrink-0 text-right">
          <div className="text-sm font-bold text-slate-900">
            {route.distance_miles.toFixed(1)} mi
          </div>
          <div className="flex items-center justify-end gap-1 text-xs text-slate-500">
            <Clock className="h-3 w-3" />
            {formatDuration(route.duration_seconds)}
          </div>
        </div>
      </div>

      {/* Risk-mile breakdown bar */}
      <div className="mt-2.5 flex h-2 w-full overflow-hidden rounded-full bg-slate-100">
        {segments.map(({ level, miles }) => {
          if (miles <= 0) return null;
          const pct = (miles / totalMiles) * 100;
          return (
            <div
              key={level}
              style={{ width: `${pct}%`, backgroundColor: RISK_META[level].color }}
              title={`${RISK_META[level].label}: ${miles.toFixed(1)} mi`}
            />
          );
        })}
      </div>

      <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11px] text-slate-600">
        <div className="flex flex-wrap items-center gap-2">
          {segments
            .filter((s) => s.miles > 0)
            .map(({ level, miles }) => (
              <span key={level} className="inline-flex items-center gap-1">
                <span
                  className="inline-block h-2 w-2 rounded-full"
                  style={{ backgroundColor: RISK_META[level].color }}
                />
                {RISK_META[level].label}: {miles.toFixed(1)}m
              </span>
            ))}
        </div>
        {etaText && (
          <span className="inline-flex items-center gap-1 text-slate-500">
            <RouteIcon className="h-3 w-3" />
            ETA {etaText}
          </span>
        )}
      </div>

      {route.is_recommended && route.recommendation_reason && (
        <p className="mt-2 rounded-lg bg-emerald-50 px-2.5 py-1.5 text-xs font-medium text-emerald-900">
          {route.recommendation_reason}
        </p>
      )}
    </button>
  );
}

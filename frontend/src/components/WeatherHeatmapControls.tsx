import { Pause, Play } from 'lucide-react';
import { formatDateTimeShort, RISK_META } from '../utils/riskColors';

interface WeatherHeatmapControlsProps {
  hours: string[];
  hourIndex: number;
  isPlaying: boolean;
  onHourChange: (index: number) => void;
  onTogglePlay: () => void;
}

export function WeatherHeatmapControls({
  hours,
  hourIndex,
  isPlaying,
  onHourChange,
  onTogglePlay,
}: WeatherHeatmapControlsProps) {
  const maxIndex = Math.max(0, hours.length - 1);
  const currentIso = hours[hourIndex] ?? '';

  return (
    <div className="pointer-events-auto flex flex-col gap-2.5 rounded-2xl border border-slate-200/90 bg-white/95 p-3.5 shadow-xl backdrop-blur-md">
      {hours.length > 0 && (
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onTogglePlay}
            aria-label={isPlaying ? 'Pause forecast animation' : 'Play forecast animation'}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-600 text-white shadow-xs transition hover:bg-blue-700"
          >
            {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4 translate-x-0.5" />}
          </button>

          <div className="min-w-0 flex-1">
            <div className="mb-1 flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-800">
                Corridor Weather Forecast (+{hourIndex}h)
              </span>
              <span className="font-medium text-slate-600">
                {formatDateTimeShort(currentIso)}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={maxIndex}
              value={hourIndex}
              onChange={(e) => onHourChange(Number(e.target.value))}
              className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-blue-600"
            />
          </div>
        </div>
      )}

      {/* Legend */}
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 border-t border-slate-100 pt-2 text-[11px] text-slate-600">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="font-semibold text-slate-700">Risk:</span>
          {([0, 1, 2, 3, 4] as const).map((lvl) => (
            <span key={lvl} className="inline-flex items-center gap-1">
              <span
                className="inline-block h-2.5 w-2.5 rounded-full border border-white shadow-xs"
                style={{ backgroundColor: RISK_META[lvl].color }}
              />
              {RISK_META[lvl].label}
            </span>
          ))}
        </div>

        <div className="flex items-center gap-1.5">
          <span className="font-semibold text-slate-700">Weather Intensity:</span>
          <span>Calm</span>
          <span
            className="h-2 w-20 rounded-full"
            style={{
              background:
                'linear-gradient(90deg, rgba(59,130,246,0.25) 0%, #f59e0b 50%, #ef4444 80%, #7e22ce 100%)',
            }}
          />
          <span>Severe</span>
        </div>
      </div>
    </div>
  );
}

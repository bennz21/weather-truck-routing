import { AlertCircle, AlertTriangle, Truck } from 'lucide-react';
import { useEffect, useState } from 'react';
import { planTruckRoutes } from './api/client';
import { RouteSummaryCard } from './components/RouteSummaryCard';
import { RoutingMap } from './components/RoutingMap';
import { TripForm } from './components/TripForm';
import { WeatherHeatmapControls } from './components/WeatherHeatmapControls';
import type { LocationOption, RoutePlanResponse } from './types/routing';

function defaultLocalDatetime(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

export function App() {
  const [origin, setOrigin] = useState<LocationOption | null>(null);
  const [destination, setDestination] = useState<LocationOption | null>(null);
  const [departureLocal, setDepartureLocal] = useState<string>(defaultLocalDatetime);
  const [loadWeight, setLoadWeight] = useState<string>('35000');
  const [intervalMiles, setIntervalMiles] = useState<10 | 25 | 50>(25);

  const [plan, setPlan] = useState<RoutePlanResponse | null>(null);
  const [selectedRouteIndex, setSelectedRouteIndex] = useState<number | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [hourIndex, setHourIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  // Animate 0-48h forecast slider when playing
  useEffect(() => {
    if (!isPlaying || !plan?.heatmap?.hours?.length) return;
    const totalHours = plan.heatmap.hours.length;
    const id = window.setInterval(() => {
      setHourIndex((prev) => (prev + 1) % totalHours);
    }, 450);
    return () => window.clearInterval(id);
  }, [isPlaying, plan?.heatmap?.hours?.length]);

  const handlePlanRoutes = async () => {
    if (!origin || !destination) {
      setErrorMsg('Please select both an origin and a destination from the suggestions.');
      return;
    }
    const parsedWeight = Number(loadWeight);
    if (Number.isNaN(parsedWeight) || parsedWeight < 0) {
      setErrorMsg('Please enter a valid load weight in lbs.');
      return;
    }

    setIsSubmitting(true);
    setErrorMsg(null);
    setIsPlaying(false);

    try {
      const departureIso = departureLocal
        ? new Date(departureLocal).toISOString()
        : new Date().toISOString();

      const res = await planTruckRoutes({
        origin,
        destination,
        departure_time: departureIso,
        load_weight: parsedWeight,
        interval_miles: intervalMiles,
      });

      setPlan(res);
      setSelectedRouteIndex(
        res.recommendation.recommended_route_index ?? res.routes[0]?.index ?? null,
      );
      setHourIndex(0);
    } catch (err) {
      setErrorMsg((err as Error).message || 'Unable to compute weather-aware routes.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-slate-50 text-slate-900 md:flex-row">
      {/* Sidebar */}
      <aside className="flex w-full shrink-0 flex-col border-b border-slate-200 bg-white md:h-full md:w-[400px] md:border-b-0 md:border-r lg:w-[420px]">
        <header className="flex items-center gap-2.5 border-b border-slate-200 px-5 py-3.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white shadow-xs">
            <Truck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-bold leading-tight text-slate-900">
              Weather-Aware Truck Routing
            </h1>
            <p className="text-xs text-slate-500">
              48-hour forecast & load-adjusted risk scoring
            </p>
          </div>
        </header>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          <TripForm
            origin={origin}
            destination={destination}
            departureLocal={departureLocal}
            loadWeight={loadWeight}
            intervalMiles={intervalMiles}
            isSubmitting={isSubmitting}
            onOriginChange={setOrigin}
            onDestinationChange={setDestination}
            onDepartureLocalChange={setDepartureLocal}
            onLoadWeightChange={setLoadWeight}
            onIntervalChange={setIntervalMiles}
            onSubmit={handlePlanRoutes}
          />

          {errorMsg && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          {plan?.recommendation.all_routes_no_travel && plan.recommendation.warning && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-purple-300 bg-purple-50 p-3 text-xs font-medium text-purple-900"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-purple-700" />
              <span>{plan.recommendation.warning}</span>
            </div>
          )}

          {plan && (
            <section className="space-y-2.5 pt-1">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Route Options ({plan.routes.length})
                </h2>
                <span className="text-[11px] text-slate-400">
                  Click a route to inspect
                </span>
              </div>

              <div className="space-y-2.5">
                {plan.routes.map((route) => (
                  <RouteSummaryCard
                    key={route.index}
                    route={route}
                    isSelected={selectedRouteIndex === route.index}
                    onSelect={(idx) => setSelectedRouteIndex(idx)}
                  />
                ))}
              </div>
            </section>
          )}
        </div>
      </aside>

      {/* Main Map Area */}
      <main className="relative flex-1 min-h-[380px]">
        <RoutingMap
          origin={origin}
          destination={destination}
          routes={plan?.routes ?? []}
          selectedRouteIndex={selectedRouteIndex}
          heatmap={plan?.heatmap ?? null}
          hourIndex={hourIndex}
        />

        <div className="pointer-events-none absolute inset-x-4 bottom-4 z-10 mx-auto max-w-2xl">
          <WeatherHeatmapControls
            hours={plan?.heatmap?.hours ?? []}
            intensities={plan?.heatmap?.intensities}
            hourIndex={hourIndex}
            isPlaying={isPlaying}
            onHourChange={(idx) => {
              setIsPlaying(false);
              setHourIndex(idx);
            }}
            onTogglePlay={() => setIsPlaying((p) => !p)}
          />
        </div>
      </main>
    </div>
  );
}

export default App;

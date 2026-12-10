import * as maplibregl from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import { useEffect, useRef, useState } from 'react';
import type {
  CorridorHeatmap,
  GeoJsonFeatureCollection,
  GeoJsonLineString,
  LocationOption,
  RiskLevel,
  RouteOption,
} from '../types/routing';
import { formatDateTimeShort, RISK_META } from '../utils/riskColors';

maplibregl.setWorkerUrl(workerUrl);

interface GeoJsonPoint {
  type: 'Point';
  coordinates: [number, number];
}

interface RoutingMapProps {
  origin: LocationOption | null;
  destination: LocationOption | null;
  routes: RouteOption[];
  selectedRouteIndex: number | null;
  heatmap: CorridorHeatmap | null;
  hourIndex: number;
}

const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/positron';

const FALLBACK_OSM_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: 'raster',
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      attribution: '&copy; OpenStreetMap contributors',
    },
  },
  layers: [
    {
      id: 'osm-tiles',
      type: 'raster',
      source: 'osm',
    },
  ],
};

function escapeHtml(text: string): string {
  return text
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function buildHeatmapFeatureCollection(
  heatmap: CorridorHeatmap | null,
  hourIndex: number,
): GeoJsonFeatureCollection<GeoJsonPoint, { intensity: number }> {
  if (!heatmap || heatmap.points.length === 0) {
    return { type: 'FeatureCollection', features: [] };
  }
  const row = heatmap.intensities[hourIndex] ?? [];
  return {
    type: 'FeatureCollection',
    features: heatmap.points.map(([lat, lon], idx) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [lon, lat] },
      properties: { intensity: row[idx] ?? 0 },
    })),
  };
}

function buildRoutesFeatureCollection(
  routes: RouteOption[],
  selectedRouteIndex: number | null,
): GeoJsonFeatureCollection<
  GeoJsonLineString,
  { index: number; isSelected: boolean; isRecommended: boolean }
> {
  // Sort so selected route renders last (on top)
  const ordered = [...routes].sort((a, b) => {
    if (a.index === selectedRouteIndex) return 1;
    if (b.index === selectedRouteIndex) return -1;
    return a.index - b.index;
  });

  return {
    type: 'FeatureCollection',
    features: ordered.map((r) => ({
      type: 'Feature',
      geometry: r.geometry,
      properties: {
        index: r.index,
        isSelected: r.index === selectedRouteIndex,
        isRecommended: r.is_recommended,
      },
    })),
  };
}

function buildCheckpointsFeatureCollection(
  routes: RouteOption[],
  selectedRouteIndex: number | null,
): GeoJsonFeatureCollection<GeoJsonPoint, Record<string, unknown>> {
  const activeRoute =
    routes.find((r) => r.index === selectedRouteIndex) ?? routes[0];
  if (!activeRoute) {
    return { type: 'FeatureCollection', features: [] };
  }

  return {
    type: 'FeatureCollection',
    features: activeRoute.checkpoints.map((cp) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [cp.lon, cp.lat] },
      properties: {
        index: cp.index,
        distance_miles: cp.distance_miles,
        eta: cp.eta,
        wind_mph: cp.wind_mph,
        rain_in_hr: cp.rain_in_hr,
        snow_in_hr: cp.snow_in_hr,
        risk_level: cp.risk_level,
        risk_label: cp.risk_label,
        load_rule_triggered: cp.load_rule_triggered ?? '',
        reason: cp.reason,
      },
    })),
  };
}

function buildPopupHtml(props: Record<string, unknown>): string {
  const level = Number(props.risk_level ?? 0) as RiskLevel;
  const meta = RISK_META[level] ?? RISK_META[0];
  const etaStr = formatDateTimeShort(String(props.eta ?? ''));
  const dist = Number(props.distance_miles ?? 0).toFixed(1);
  const wind = Number(props.wind_mph ?? 0).toFixed(1);
  const rain = Number(props.rain_in_hr ?? 0).toFixed(2);
  const snow = Number(props.snow_in_hr ?? 0).toFixed(2);
  const loadRule = String(props.load_rule_triggered ?? '');

  return `
    <div style="min-width:220px;font-family:system-ui,sans-serif;font-size:12px;color:#0f172a;">
      <div style="background:${meta.color};color:#fff;padding:6px 10px;font-weight:700;display:flex;justify-content:space-between;align-items:center;">
        <span>${escapeHtml(meta.label)} Risk</span>
        <span style="font-weight:500;opacity:0.9;">Mile ${dist}</span>
      </div>
      <div style="padding:8px 10px;display:flex;flex-direction:column;gap:4px;">
        <div><strong>ETA:</strong> ${escapeHtml(etaStr)}</div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;margin-top:2px;padding:4px 6px;background:#f8fafc;border-radius:6px;">
          <div><div style="color:#64748b;font-size:10px;">WIND</div><strong>${wind} mph</strong></div>
          <div><div style="color:#64748b;font-size:10px;">RAIN</div><strong>${rain} in/h</strong></div>
          <div><div style="color:#64748b;font-size:10px;">SNOW</div><strong>${snow} in/h</strong></div>
        </div>
        ${
          loadRule
            ? `<div style="margin-top:4px;padding:5px 7px;background:#fef2f2;border:1px solid #fecaca;border-radius:6px;color:#991b1b;font-size:11px;font-weight:600;">${escapeHtml(loadRule)}</div>`
            : ''
        }
      </div>
    </div>
  `;
}

export function RoutingMap({
  origin,
  destination,
  routes,
  selectedRouteIndex,
  heatmap,
  hourIndex,
}: RoutingMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const isLoadedRef = useRef(false);
  const usedFallbackRef = useRef(false);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const originMarkerRef = useRef<maplibregl.Marker | null>(null);
  const destMarkerRef = useRef<maplibregl.Marker | null>(null);
  const [mapError, setMapError] = useState<string | null>(null);
  const latestPropsRef = useRef({ routes, selectedRouteIndex, heatmap, hourIndex });
  useEffect(() => {
    latestPropsRef.current = { routes, selectedRouteIndex, heatmap, hourIndex };
  }, [routes, selectedRouteIndex, heatmap, hourIndex]);
  const heatmapGeoJsonRef = useRef<
    GeoJsonFeatureCollection<GeoJsonPoint, { intensity: number }>
  >({
    type: 'FeatureCollection',
    features: [],
  });

  // Initialize MapLibre once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: containerRef.current,
        style: MAP_STYLE_URL,
        center: [-95.7129, 37.0902], // Continental US default
        zoom: 3.8,
      });
    } catch (err) {
      const msg = (err as Error).message || 'Unable to initialize WebGL map.';
      queueMicrotask(() => setMapError(msg));
      return;
    }

    map.addControl(new maplibregl.NavigationControl(), 'top-right');

    map.on('error', (e) => {
      if (!isLoadedRef.current && !usedFallbackRef.current) {
        usedFallbackRef.current = true;
        map.setStyle(FALLBACK_OSM_STYLE);
        return;
      }
      if (!isLoadedRef.current && e?.error) {
        setMapError(e.error.message || 'Map failed to load.');
      }
    });

    map.on('load', () => {
      isLoadedRef.current = true;
      setMapError(null);

      const current = latestPropsRef.current;
      const initialHeatmap = buildHeatmapFeatureCollection(
        current.heatmap,
        current.hourIndex,
      );
      heatmapGeoJsonRef.current = initialHeatmap;

      map.addSource('corridor-heatmap', {
        type: 'geojson',
        data: initialHeatmap as Parameters<maplibregl.GeoJSONSource['setData']>[0],
      });

      map.addLayer({
        id: 'corridor-heatmap-layer',
        type: 'heatmap',
        source: 'corridor-heatmap',
        paint: {
          'heatmap-weight': [
            'interpolate',
            ['linear'],
            ['get', 'intensity'],
            0,
            0,
            1,
            1,
          ],
          'heatmap-intensity': [
            'interpolate',
            ['linear'],
            ['zoom'],
            2,
            1.6,
            8,
            3.0,
          ],
          'heatmap-color': [
            'interpolate',
            ['linear'],
            ['heatmap-density'],
            0,
            'rgba(59, 130, 246, 0)',
            0.06,
            'rgba(56, 189, 248, 0.35)',
            0.2,
            'rgba(34, 197, 94, 0.5)',
            0.42,
            'rgba(245, 158, 11, 0.68)',
            0.68,
            'rgba(239, 68, 68, 0.82)',
            0.95,
            'rgba(126, 34, 206, 0.9)',
          ],
          'heatmap-radius': [
            'interpolate',
            ['linear'],
            ['zoom'],
            3,
            36,
            7,
            80,
            11,
            130,
          ],
          'heatmap-opacity': 0.82,
        },
      });

      map.addSource('routes', {
        type: 'geojson',
        data: buildRoutesFeatureCollection(
          current.routes,
          current.selectedRouteIndex,
        ),
      });

      map.addLayer({
        id: 'routes-casing',
        type: 'line',
        source: 'routes',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': '#ffffff',
          'line-width': ['case', ['get', 'isSelected'], 9, 6],
          'line-opacity': ['case', ['get', 'isSelected'], 0.95, 0.6],
        },
      });

      map.addLayer({
        id: 'routes-line',
        type: 'line',
        source: 'routes',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': [
            'case',
            ['get', 'isSelected'],
            '#2563eb',
            ['get', 'isRecommended'],
            '#10b981',
            '#64748b',
          ],
          'line-width': ['case', ['get', 'isSelected'], 5.5, 3.5],
          'line-opacity': ['case', ['get', 'isSelected'], 0.95, 0.6],
        },
      });

      map.addSource('checkpoints', {
        type: 'geojson',
        data: buildCheckpointsFeatureCollection(
          current.routes,
          current.selectedRouteIndex,
        ),
      });

      map.addLayer({
        id: 'checkpoints-circle',
        type: 'circle',
        source: 'checkpoints',
        paint: {
          'circle-radius': [
            'interpolate',
            ['linear'],
            ['zoom'],
            4,
            5,
            9,
            8,
          ],
          'circle-color': [
            'match',
            ['get', 'risk_level'],
            0,
            RISK_META[0].color,
            1,
            RISK_META[1].color,
            2,
            RISK_META[2].color,
            3,
            RISK_META[3].color,
            4,
            RISK_META[4].color,
            RISK_META[0].color,
          ],
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 2,
        },
      });

      const showPopup = (e: maplibregl.MapLayerMouseEvent) => {
        const feature = e.features?.[0];
        if (!feature || feature.geometry.type !== 'Point') return;
        const coords = feature.geometry.coordinates as [number, number];
        const props = (feature.properties ?? {}) as Record<string, unknown>;

        if (popupRef.current) {
          popupRef.current.remove();
        }
        popupRef.current = new maplibregl.Popup({
          closeButton: true,
          closeOnClick: false,
          offset: 12,
        })
          .setLngLat(coords)
          .setHTML(buildPopupHtml(props))
          .addTo(map);
      };

      map.on('mouseenter', 'checkpoints-circle', (e: maplibregl.MapLayerMouseEvent) => {
        map.getCanvas().style.cursor = 'pointer';
        showPopup(e);
      });

      map.on('mouseleave', 'checkpoints-circle', () => {
        map.getCanvas().style.cursor = '';
      });

      map.on('click', 'checkpoints-circle', showPopup);
    });

    mapRef.current = map;

    return () => {
      popupRef.current?.remove();
      originMarkerRef.current?.remove();
      originMarkerRef.current = null;
      destMarkerRef.current?.remove();
      destMarkerRef.current = null;
      map.remove();
      mapRef.current = null;
      isLoadedRef.current = false;
      usedFallbackRef.current = false;
    };
  }, []);

  // Show origin marker and fly map to captured/selected origin location
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    originMarkerRef.current?.remove();
    originMarkerRef.current = null;

    if (!origin) return;

    originMarkerRef.current = new maplibregl.Marker({ color: '#10b981' })
      .setLngLat([origin.lon, origin.lat])
      .addTo(map);

    map.flyTo({
      center: [origin.lon, origin.lat],
      zoom: 13,
      duration: 900,
    });
  }, [origin]);

  // Show destination marker when selected
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    destMarkerRef.current?.remove();
    destMarkerRef.current = null;

    if (!destination) return;

    destMarkerRef.current = new maplibregl.Marker({ color: '#f43f5e' })
      .setLngLat([destination.lon, destination.lat])
      .addTo(map);
  }, [destination]);

  // Update routes and checkpoints when routes or selectedRouteIndex change
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !isLoadedRef.current) return;

    const routesSource = map.getSource('routes') as maplibregl.GeoJSONSource | undefined;
    const cpSource = map.getSource('checkpoints') as maplibregl.GeoJSONSource | undefined;

    routesSource?.setData(buildRoutesFeatureCollection(routes, selectedRouteIndex));
    cpSource?.setData(buildCheckpointsFeatureCollection(routes, selectedRouteIndex));
  }, [routes, selectedRouteIndex]);

  // Fit bounds when a new set of routes arrives
  useEffect(() => {
    const map = mapRef.current;
    if (!map || routes.length === 0) return;

    const bounds = new maplibregl.LngLatBounds();
    for (const r of routes) {
      for (const [lon, lat] of r.geometry.coordinates) {
        bounds.extend([lon, lat]);
      }
    }
    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, { padding: 64, duration: 700 });
    }
  }, [routes]);

  // Pre-build heatmap GeoJSON once whenever `heatmap` changes
  useEffect(() => {
    heatmapGeoJsonRef.current = buildHeatmapFeatureCollection(heatmap, 0);
    const map = mapRef.current;
    if (!map || !isLoadedRef.current) return;
    const hmSource = map.getSource('corridor-heatmap') as
      | maplibregl.GeoJSONSource
      | undefined;
    hmSource?.setData(
      heatmapGeoJsonRef.current as Parameters<maplibregl.GeoJSONSource['setData']>[0],
    );
  }, [heatmap]);

  // Mutate weights in place and call setData() smoothly on slider change
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !isLoadedRef.current || !heatmap) return;
    const row = heatmap.intensities[hourIndex];
    if (!row) return;

    const features = heatmapGeoJsonRef.current.features;
    for (let i = 0; i < features.length; i++) {
      if (features[i].properties) {
        features[i].properties.intensity = row[i] ?? 0;
      }
    }
    const hmSource = map.getSource('corridor-heatmap') as
      | maplibregl.GeoJSONSource
      | undefined;
    hmSource?.setData(
      heatmapGeoJsonRef.current as Parameters<maplibregl.GeoJSONSource['setData']>[0],
    );
  }, [hourIndex, heatmap]);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full" />
      {mapError && (
        <div
          role="alert"
          className="absolute inset-x-4 top-4 z-20 mx-auto max-w-md rounded-xl border border-red-200 bg-white/95 px-4 py-3 text-xs text-red-700 shadow-lg backdrop-blur-sm"
        >
          <strong className="font-semibold">Map failed to load:</strong> {mapError}
        </div>
      )}
    </div>
  );
}

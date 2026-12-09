import type { RiskLevel } from '../types/routing';

export const RISK_META: Record<
  RiskLevel,
  { label: string; color: string; bgClass: string; textClass: string; borderClass: string }
> = {
  0: {
    label: 'Low',
    color: '#10b981', // emerald-500
    bgClass: 'bg-emerald-500',
    textClass: 'text-emerald-700',
    borderClass: 'border-emerald-300',
  },
  1: {
    label: 'Moderate',
    color: '#f59e0b', // amber-500
    bgClass: 'bg-amber-500',
    textClass: 'text-amber-700',
    borderClass: 'border-amber-300',
  },
  2: {
    label: 'High',
    color: '#f97316', // orange-500
    bgClass: 'bg-orange-500',
    textClass: 'text-orange-700',
    borderClass: 'border-orange-300',
  },
  3: {
    label: 'Severe',
    color: '#ef4444', // red-500
    bgClass: 'bg-red-500',
    textClass: 'text-red-700',
    borderClass: 'border-red-300',
  },
  4: {
    label: 'No Travel',
    color: '#7e22ce', // purple-700
    bgClass: 'bg-purple-700',
    textClass: 'text-purple-800',
    borderClass: 'border-purple-400',
  },
};

export function formatDuration(seconds: number): string {
  const totalMins = Math.round(seconds / 60);
  const hrs = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  if (hrs > 0) {
    return `${hrs}h ${mins}m`;
  }
  return `${mins}m`;
}

export function formatDateTimeShort(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

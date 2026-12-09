import { Loader2, MapPin, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { geocodeLocations } from '../api/client';
import type { LocationOption } from '../types/routing';

interface LocationAutocompleteProps {
  id: string;
  label: string;
  placeholder: string;
  value: LocationOption | null;
  onChange: (loc: LocationOption | null) => void;
  dotColorClass: string;
}

export function LocationAutocomplete({
  id,
  label,
  placeholder,
  value,
  onChange,
  dotColorClass,
}: LocationAutocompleteProps) {
  const [query, setQuery] = useState(value?.label ?? '');
  const [suggestions, setSuggestions] = useState<LocationOption[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [lookupError, setLookupError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const displayValue = value ? value.label : query;

  useEffect(() => {
    function handleOutsideClick(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, []);

  useEffect(() => {
    if (value && displayValue === value.label) {
      return;
    }
    const trimmed = displayValue.trim();
    if (trimmed.length < 2) {
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setIsLoading(true);
      setLookupError(null);
      try {
        const results = await geocodeLocations(trimmed, controller.signal);
        setSuggestions(results);
        setIsOpen(true);
      } catch (err) {
        if ((err as Error).name !== 'AbortError') {
          setLookupError((err as Error).message || 'Location lookup failed');
          setSuggestions([]);
        }
      } finally {
        setIsLoading(false);
      }
    }, 300);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [displayValue, value]);

  const handleSelect = (loc: LocationOption) => {
    onChange(loc);
    setQuery(loc.label);
    setIsOpen(false);
    setSuggestions([]);
  };

  const handleClear = () => {
    onChange(null);
    setQuery('');
    setSuggestions([]);
    setIsOpen(false);
  };

  return (
    <div ref={containerRef} className="relative">
      <label
        htmlFor={id}
        className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600"
      >
        <span className={`inline-block h-2 w-2 rounded-full ${dotColorClass}`} />
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type="text"
          value={displayValue}
          onChange={(e) => {
            const next = e.target.value;
            setQuery(next);
            if (value) onChange(null);
            if (next.trim().length < 2) {
              setSuggestions([]);
              setLookupError(null);
            }
          }}
          onFocus={() => {
            if (suggestions.length > 0) setIsOpen(true);
          }}
          placeholder={placeholder}
          autoComplete="off"
          className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-3 pr-8 text-sm text-slate-900 placeholder-slate-400 shadow-xs transition focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
        />
        <div className="absolute inset-y-0 right-2 flex items-center">
          {isLoading ? (
            <Loader2 className="h-4 w-4 animate-spin text-slate-400" />
          ) : displayValue ? (
            <button
              type="button"
              onClick={handleClear}
              aria-label={`Clear ${label}`}
              className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>
      </div>

      {lookupError && (
        <p className="mt-1 text-xs text-red-600">{lookupError}</p>
      )}

      {isOpen && suggestions.length > 0 && (
        <ul className="absolute z-30 mt-1 max-h-56 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
          {suggestions.map((loc, idx) => (
            <li key={`${loc.lat}-${loc.lon}-${idx}`}>
              <button
                type="button"
                onClick={() => handleSelect(loc)}
                className="flex w-full items-start gap-2 px-3 py-2 text-left text-xs text-slate-700 hover:bg-blue-50 hover:text-blue-900"
              >
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
                <span className="line-clamp-2">{loc.label}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";

export interface City {
  id: string;
  name: string;
  state: string;
  slug: string;
}

const STORAGE_KEY = "selected_city";

export function getStoredCitySlug(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(STORAGE_KEY);
}

export function setStoredCitySlug(slug: string): void {
  localStorage.setItem(STORAGE_KEY, slug);
}

interface CitySelectorProps {
  cities: City[];
  currentSlug: string | null;
  onCityChange?: (slug: string) => void;
}

export default function CitySelector({
  cities,
  currentSlug,
  onCityChange,
}: CitySelectorProps) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const router = useRouter();

  const selected = cities.find((c) => c.slug === currentSlug) || cities[0];

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  function handleSelect(city: City) {
    setStoredCitySlug(city.slug);
    setOpen(false);
    if (onCityChange) {
      onCityChange(city.slug);
    }
  }

  if (!selected) return null;

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-1.5 rounded-lg border border-gray-200 bg-gray-50 px-3 py-1.5 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-100"
        aria-label="Selecionar cidade"
        aria-expanded={open}
      >
        <svg
          className="h-4 w-4 text-gray-400"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"
          />
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"
          />
        </svg>
        <span className="hidden sm:inline">{selected.name}</span>
        <span className="sm:hidden">{selected.name.split(" ")[0]}</span>
        <svg
          className={`h-3.5 w-3.5 text-gray-400 transition-transform ${
            open ? "rotate-180" : ""
          }`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M19 9l-7 7-7-7"
          />
        </svg>
      </button>

      {open && (
        <div className="absolute right-0 top-full z-50 mt-1 w-56 rounded-xl border border-gray-200 bg-white py-1 shadow-lg">
          <div className="px-3 py-2 text-xs font-semibold text-gray-400 uppercase tracking-wide">
            Cidade
          </div>
          {cities.map((city) => (
            <button
              key={city.slug}
              onClick={() => handleSelect(city)}
              className={`flex w-full items-center gap-3 px-3 py-2.5 text-sm transition-colors ${
                city.slug === currentSlug
                  ? "bg-brand-50 text-brand-700 font-medium"
                  : "text-gray-700 hover:bg-gray-50"
              }`}
            >
              <svg
                className={`h-4 w-4 shrink-0 ${
                  city.slug === currentSlug
                    ? "text-brand-600"
                    : "text-gray-400"
                }`}
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"
                />
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"
                />
              </svg>
              <div className="flex flex-col items-start">
                <span>{city.name}</span>
                <span className="text-xs text-gray-400">{city.state}</span>
              </div>
              {city.slug === currentSlug && (
                <svg
                  className="ml-auto h-4 w-4 text-brand-600"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M5 13l4 4L19 7"
                  />
                </svg>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

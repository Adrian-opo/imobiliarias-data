"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { Facets, Filters, Paginated, PropertyListItem, Source } from "@/types";
import { BUSINESS_LABELS, SORT_OPTIONS, TYPE_LABELS, api } from "@/services/api";
import PropertyCard, { PropertyCardSkeleton } from "@/components/PropertyCard";
import FilterPanel from "@/components/FilterPanel";
import AlertButton from "@/components/AlertButton";
import Pagination from "@/components/Pagination";
import { EmptyState, ErrorState } from "@/components/States";
import { CloseIcon, FilterIcon } from "@/components/Icons";

const KEYS: (keyof Filters)[] = [
  "business_type", "property_type", "neighborhood", "city", "min_price", "max_price", "min_area",
  "bedrooms", "bathrooms", "garage_spaces", "source_id", "search", "is_new", "with_price", "with_photos",
  "ordering", "page",
];

function readFilters(sp: URLSearchParams): Filters {
  const f: Filters = {};
  KEYS.forEach((k) => { const v = sp.get(k); if (v) f[k] = v; });
  return f;
}

function chipsOf(f: Filters, sources: Source[]): { key: keyof Filters; label: string; value?: string }[] {
  const chips: { key: keyof Filters; label: string; value?: string }[] = [];
  if (f.business_type) chips.push({ key: "business_type", label: BUSINESS_LABELS[f.business_type] || f.business_type });
  f.property_type?.split(",").forEach((t) => chips.push({ key: "property_type", label: TYPE_LABELS[t] || t, value: t }));
  f.neighborhood?.split(",").forEach((n) => chips.push({ key: "neighborhood", label: n, value: n }));
  if (f.city) chips.push({ key: "city", label: f.city });
  if (f.min_price || f.max_price) chips.push({ key: "min_price", label: `R$ ${f.min_price ? Number(f.min_price).toLocaleString("pt-BR") : "0"} – ${f.max_price ? Number(f.max_price).toLocaleString("pt-BR") : "∞"}` });
  if (f.bedrooms) chips.push({ key: "bedrooms", label: `${f.bedrooms}+ quartos` });
  if (f.bathrooms) chips.push({ key: "bathrooms", label: `${f.bathrooms}+ banheiros` });
  if (f.garage_spaces) chips.push({ key: "garage_spaces", label: `${f.garage_spaces}+ vagas` });
  if (f.min_area) chips.push({ key: "min_area", label: `${f.min_area}+ m²` });
  if (f.source_id) chips.push({ key: "source_id", label: sources.find((s) => s.id === f.source_id)?.name || "Imobiliária" });
  if (f.search) chips.push({ key: "search", label: `“${f.search}”` });
  if (f.is_new) chips.push({ key: "is_new", label: "Novidades" });
  if (f.with_price) chips.push({ key: "with_price", label: "Com preço" });
  if (f.with_photos) chips.push({ key: "with_photos", label: "Com fotos" });
  return chips;
}

function Listing() {
  const sp = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const filters = useMemo(() => readFilters(new URLSearchParams(sp.toString())), [sp]);
  const page = Number(filters.page || 1);

  const [data, setData] = useState<Paginated<PropertyListItem> | null>(null);
  const [facets, setFacets] = useState<Facets | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [drawer, setDrawer] = useState(false);

  const update = useCallback((patch: Partial<Filters>, keepPage = false) => {
    const next: Filters = { ...filters, ...patch };
    if (!keepPage) delete next.page;
    const params = new URLSearchParams();
    Object.entries(next).forEach(([k, v]) => v && params.set(k, v));
    router.push(`${pathname}${params.toString() ? `?${params}` : ""}`, { scroll: keepPage });
  }, [filters, pathname, router]);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    api.properties(filters)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
    api.facets(filters).then(setFacets).catch(() => undefined);
  }, [filters]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { api.sources().then(setSources).catch(() => undefined); }, []);
  useEffect(() => { document.body.style.overflow = drawer ? "hidden" : ""; }, [drawer]);

  const chips = chipsOf(filters, sources);
  const heading = filters.business_type === "rent" ? "Imóveis para alugar" : filters.business_type === "sale" ? "Imóveis à venda" : "Todos os imóveis";

  const panel = (
    <FilterPanel filters={filters} facets={facets} sources={sources}
      onChange={(p) => update(p)} onClear={() => router.push(pathname)} />
  );

  return (
    <div className="container-page py-8">
      <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 md:text-3xl">{heading}</h1>
          <p className="mt-1 text-sm text-slate-500">
            {data ? <><strong className="text-slate-800">{data.total.toLocaleString("pt-BR")}</strong> imóveis encontrados em Ji-Paraná e região</> : "Carregando…"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <AlertButton filters={filters} summary={chips.filter((c) => c.key !== "is_new").map((c) => c.label)} />
          <button onClick={() => setDrawer(true)} className="btn-secondary gap-2 px-4 py-2.5 lg:hidden">
            <FilterIcon /> Filtros {chips.length > 0 && <span className="rounded-full bg-slate-900 px-1.5 text-xs text-white">{chips.length}</span>}
          </button>
          <label className="sr-only" htmlFor="sort">Ordenar</label>
          <select id="sort" value={filters.ordering || "relevance"} onChange={(e) => update({ ordering: e.target.value === "relevance" ? undefined : e.target.value })}
            className="input w-auto py-2.5 pr-8 font-medium">
            {SORT_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </div>
      </div>

      {chips.length > 0 && (
        <div className="mb-6 flex flex-wrap items-center gap-2">
          {chips.map((c, i) => (
            <button key={`${c.key}-${i}`} onClick={() => {
              if (c.value && (c.key === "property_type" || c.key === "neighborhood")) {
                const rest = (filters[c.key] || "").split(",").filter((x) => x !== c.value).join(",");
                update({ [c.key]: rest || undefined });
              } else if (c.key === "min_price") update({ min_price: undefined, max_price: undefined });
              else update({ [c.key]: undefined });
            }} className="flex items-center gap-1.5 rounded-full bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700">
              {c.label} <CloseIcon className="h-3.5 w-3.5" />
            </button>
          ))}
          <button onClick={() => router.push(pathname)} className="text-xs font-semibold text-slate-500 hover:text-slate-800">Limpar tudo</button>
        </div>
      )}

      <div className="grid gap-8 lg:grid-cols-[290px_1fr]">
        <aside className="hidden lg:block">
          <div className="sticky top-24 max-h-[calc(100vh-7rem)] overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">{panel}</div>
        </aside>

        <div className="min-w-0">
          {error ? (
            <ErrorState message={error} onRetry={load} />
          ) : loading && !data ? (
            <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 9 }).map((_, i) => <PropertyCardSkeleton key={i} />)}</div>
          ) : data && data.items.length === 0 ? (
            <EmptyState title="Nenhum imóvel com esses filtros" message="Tente remover alguns filtros ou ampliar a faixa de preço." />
          ) : data ? (
            <>
              <div className={`grid gap-5 sm:grid-cols-2 xl:grid-cols-3 transition-opacity ${loading ? "opacity-50" : ""}`}>
                {data.items.map((p) => <PropertyCard key={p.id} p={p} />)}
              </div>
              <Pagination page={page} totalPages={data.total_pages} onChange={(n) => { update({ page: `${n}` }, true); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
            </>
          ) : null}
        </div>
      </div>

      {drawer && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setDrawer(false)} />
          <div className="absolute inset-y-0 right-0 flex w-full max-w-sm flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <p className="text-base font-bold">Filtros</p>
              <button onClick={() => setDrawer(false)} className="rounded-lg p-1.5 hover:bg-slate-100" aria-label="Fechar"><CloseIcon className="h-5 w-5" /></button>
            </div>
            <div className="flex-1 overflow-y-auto px-5 py-5">{panel}</div>
            <div className="border-t border-slate-100 p-4">
              <button onClick={() => setDrawer(false)} className="btn-primary w-full">
                Ver {data ? data.total.toLocaleString("pt-BR") : ""} imóveis
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ImoveisClient() {
  return (
    <Suspense fallback={<div className="container-page py-8 text-slate-500">Carregando…</div>}>
      <Listing />
    </Suspense>
  );
}

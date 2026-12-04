"use client";

import { useEffect, useMemo, useState } from "react";
import type { Facets, Filters, Source } from "@/types";
import { PRICE_PRESETS, TYPE_LABELS, formatCompactPrice } from "@/services/api";
import { SearchIcon } from "./Icons";

type Props = {
  filters: Filters;
  facets: Facets | null;
  sources: Source[];
  onChange: (patch: Partial<Filters>) => void;
  onClear: () => void;
  /** Editando um alerta: esconde opções que não fazem sentido nele (ex.: "somente novidades"). */
  forAlert?: boolean;
};

const csv = (v?: string) => (v ? v.split(",").filter(Boolean) : []);

function Section({ title, children, right }: { title: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <section className="border-b border-slate-100 py-5 first:pt-0 last:border-0">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">{title}</h3>
        {right}
      </div>
      {children}
    </section>
  );
}

function Pills({ options, value, onSelect }: { options: { v: string; l: string }[]; value?: string; onSelect: (v?: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {options.map((o) => {
        const active = (value || "") === o.v;
        return (
          <button key={o.v || "any"} type="button" onClick={() => onSelect(o.v || undefined)}
            className={`rounded-full border px-3 py-1.5 text-sm font-medium transition ${
              active ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-white text-slate-700 hover:border-slate-400"}`}>
            {o.l}
          </button>
        );
      })}
    </div>
  );
}

const MIN_OPTS = (max: number) => [{ v: "", l: "Qualquer" }, ...Array.from({ length: max }, (_, i) => ({ v: `${i + 1}`, l: `${i + 1}+` }))];

export default function FilterPanel({ filters, facets, sources, onChange, onClear, forAlert }: Props) {
  const [search, setSearch] = useState(filters.search || "");
  const [minPrice, setMinPrice] = useState(filters.min_price || "");
  const [maxPrice, setMaxPrice] = useState(filters.max_price || "");
  const [hoodQuery, setHoodQuery] = useState("");

  useEffect(() => setSearch(filters.search || ""), [filters.search]);
  useEffect(() => { setMinPrice(filters.min_price || ""); setMaxPrice(filters.max_price || ""); }, [filters.min_price, filters.max_price]);

  const types = csv(filters.property_type);
  const hoods = csv(filters.neighborhood);
  const presets = PRICE_PRESETS[filters.business_type === "rent" ? "rent" : "sale"];

  const typeOptions = useMemo(() => {
    const counts = facets?.types || {};
    const keys = Object.keys(TYPE_LABELS).filter((k) => counts[k] || types.includes(k));
    return keys.sort((a, b) => (counts[b] || 0) - (counts[a] || 0));
  }, [facets, types]);

  const hoodOptions = useMemo(() => {
    const list = facets?.neighborhoods || [];
    const q = hoodQuery.trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const filtered = q
      ? list.filter((n) => n.name.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").includes(q))
      : list;
    const selected = hoods.map((h) => list.find((n) => n.name.toLowerCase() === h.toLowerCase()) || { name: h, count: 0 });
    const rest = filtered.filter((n) => !hoods.some((h) => h.toLowerCase() === n.name.toLowerCase()));
    return [...selected, ...rest].slice(0, 80);
  }, [facets, hoodQuery, hoods]);

  const toggle = (list: string[], v: string) =>
    (list.some((x) => x.toLowerCase() === v.toLowerCase()) ? list.filter((x) => x.toLowerCase() !== v.toLowerCase()) : [...list, v]).join(",") || undefined;

  const applyPrice = () => onChange({ min_price: minPrice || undefined, max_price: maxPrice || undefined });

  const cities = Object.entries(facets?.cities || {});

  return (
    <div className="text-sm">
      <Section title="Buscar">
        <form onSubmit={(e) => { e.preventDefault(); onChange({ search: search || undefined }); }} className="relative">
          <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} onBlur={() => search !== (filters.search || "") && onChange({ search: search || undefined })}
            placeholder="Bairro, rua, código, palavra…" className="input pl-9" />
        </form>
      </Section>

      <Section title="Finalidade">
        <Pills value={filters.business_type} onSelect={(v) => onChange({ business_type: v, min_price: undefined, max_price: undefined })}
          options={[{ v: "", l: "Todos" }, { v: "sale", l: "Comprar" }, { v: "rent", l: "Alugar" }]} />
      </Section>

      <Section title="Tipo de imóvel" right={types.length ? <button className="text-xs font-medium text-brand-700" onClick={() => onChange({ property_type: undefined })}>limpar</button> : null}>
        <div className="flex flex-wrap gap-1.5">
          {typeOptions.map((t) => {
            const active = types.includes(t);
            return (
              <button key={t} type="button" onClick={() => onChange({ property_type: toggle(types, t) })}
                className={`rounded-full border px-3 py-1.5 font-medium transition ${
                  active ? "border-brand-600 bg-brand-50 text-brand-800" : "border-slate-200 text-slate-700 hover:border-slate-400"}`}>
                {TYPE_LABELS[t]} <span className="text-xs text-slate-400">{facets?.types[t] ?? ""}</span>
              </button>
            );
          })}
        </div>
      </Section>

      <Section title="Preço">
        <div className="mb-3 flex flex-wrap gap-1.5">
          {presets.map((p) => {
            const active = (filters.min_price || "") === (p.min ? `${p.min}` : "") && (filters.max_price || "") === (p.max ? `${p.max}` : "");
            return (
              <button key={p.label} type="button"
                onClick={() => onChange(active ? { min_price: undefined, max_price: undefined } : { min_price: p.min ? `${p.min}` : undefined, max_price: p.max ? `${p.max}` : undefined })}
                className={`rounded-full border px-3 py-1.5 font-medium transition ${active ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 text-slate-700 hover:border-slate-400"}`}>
                {p.label}
              </button>
            );
          })}
        </div>
        <div className="flex items-center gap-2">
          <input inputMode="numeric" value={minPrice} onChange={(e) => setMinPrice(e.target.value.replace(/\D/g, ""))} onBlur={applyPrice}
            onKeyDown={(e) => e.key === "Enter" && applyPrice()} placeholder="Mín. R$" className="input" />
          <span className="text-slate-400">–</span>
          <input inputMode="numeric" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value.replace(/\D/g, ""))} onBlur={applyPrice}
            onKeyDown={(e) => e.key === "Enter" && applyPrice()} placeholder="Máx. R$" className="input" />
        </div>
        {facets?.price_min != null && facets.price_max != null && (
          <p className="mt-2 text-xs text-slate-400">Faixa atual: {formatCompactPrice(facets.price_min)} – {formatCompactPrice(facets.price_max)}</p>
        )}
      </Section>

      <Section title="Quartos">
        <Pills value={filters.bedrooms} onSelect={(v) => onChange({ bedrooms: v })} options={MIN_OPTS(4)} />
      </Section>
      <Section title="Banheiros">
        <Pills value={filters.bathrooms} onSelect={(v) => onChange({ bathrooms: v })} options={MIN_OPTS(3)} />
      </Section>
      <Section title="Vagas de garagem">
        <Pills value={filters.garage_spaces} onSelect={(v) => onChange({ garage_spaces: v })} options={MIN_OPTS(3)} />
      </Section>

      <Section title="Bairros" right={hoods.length ? <button className="text-xs font-medium text-brand-700" onClick={() => onChange({ neighborhood: undefined })}>limpar ({hoods.length})</button> : null}>
        <input value={hoodQuery} onChange={(e) => setHoodQuery(e.target.value)} placeholder="Filtrar bairros…" className="input mb-2" />
        <div className="max-h-60 space-y-0.5 overflow-y-auto pr-1">
          {hoodOptions.map((n) => {
            const checked = hoods.some((h) => h.toLowerCase() === n.name.toLowerCase());
            return (
              <label key={n.name} className="flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2 py-1.5 hover:bg-slate-50">
                <span className="flex items-center gap-2">
                  <input type="checkbox" checked={checked} onChange={() => onChange({ neighborhood: toggle(hoods, n.name) })}
                    className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500" />
                  <span className="text-slate-700">{n.name}</span>
                </span>
                <span className="text-xs text-slate-400">{n.count || ""}</span>
              </label>
            );
          })}
          {!hoodOptions.length && <p className="px-2 py-2 text-xs text-slate-400">Nenhum bairro encontrado.</p>}
        </div>
      </Section>

      {cities.length > 1 && (
        <Section title="Cidade">
          <select value={filters.city || ""} onChange={(e) => onChange({ city: e.target.value || undefined, neighborhood: undefined })} className="input">
            <option value="">Todas as cidades</option>
            {cities.map(([c, n]) => <option key={c} value={c}>{c} ({n})</option>)}
          </select>
        </Section>
      )}

      <Section title="Área mínima">
        <div className="flex flex-wrap gap-1.5">
          {["", "100", "200", "300", "500", "1000"].map((a) => (
            <button key={a || "any"} type="button" onClick={() => onChange({ min_area: a || undefined })}
              className={`rounded-full border px-3 py-1.5 font-medium transition ${(filters.min_area || "") === a ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 text-slate-700 hover:border-slate-400"}`}>
              {a ? `${a} m²+` : "Qualquer"}
            </button>
          ))}
        </div>
      </Section>

      {sources.length > 0 && (
        <Section title="Imobiliária">
          <select value={filters.source_id || ""} onChange={(e) => onChange({ source_id: e.target.value || undefined })} className="input">
            <option value="">Todas</option>
            {sources.filter((s) => s.property_count > 0).map((s) => <option key={s.id} value={s.id}>{s.name} ({s.property_count})</option>)}
          </select>
        </Section>
      )}

      <Section title="Mais opções">
        {([
          ["with_price", "Somente com preço informado"],
          ["with_photos", "Somente com fotos"],
          ["is_new", "Somente novidades"],
        ] as const).filter(([k]) => !(forAlert && k === "is_new")).map(([k, label]) => (
          <label key={k} className="flex cursor-pointer items-center gap-2 py-1">
            <input type="checkbox" checked={filters[k] === "true"} onChange={(e) => onChange({ [k]: e.target.checked ? "true" : undefined })}
              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500" />
            <span className="text-slate-700">{label}</span>
          </label>
        ))}
      </Section>

      <button type="button" onClick={onClear} className="btn-secondary mt-2 w-full">Limpar todos os filtros</button>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { PropertyListItem, Source, Stats } from "@/types";
import { TYPE_LABELS, api, hostOf, timeAgo } from "@/services/api";
import PropertyCard, { PropertyCardSkeleton } from "@/components/PropertyCard";
import { BuildingIcon, SearchIcon, SparkIcon } from "@/components/Icons";

export default function HomeClient() {
  const router = useRouter();
  const [stats, setStats] = useState<Stats | null>(null);
  const [latest, setLatest] = useState<PropertyListItem[] | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [business, setBusiness] = useState<"sale" | "rent">("sale");
  const [type, setType] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    api.stats().then(setStats).catch((e) => setError(e.message));
    api.properties({ ordering: "relevance", with_photos: "true", with_price: "true", is_new: "true" }, 8).then((r) => setLatest(r.items)).catch(() => setLatest([]));
    api.sources().then(setSources).catch(() => undefined);
  }, []);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const params = new URLSearchParams({ business_type: business });
    if (type) params.set("property_type", type);
    if (query.trim()) params.set("search", query.trim());
    router.push(`/imoveis?${params}`);
  };

  const activeSources = sources.filter((s) => s.is_active && s.property_count > 0).sort((a, b) => b.property_count - a.property_count);
  const types = Object.entries(stats?.by_type || {}).filter(([k]) => k !== "outro").sort((a, b) => b[1] - a[1]).slice(0, 8);

  return (
    <>
      {/* HERO */}
      <section className="relative overflow-hidden bg-slate-950">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,rgba(16,185,129,.35),transparent_55%),radial-gradient(ellipse_at_bottom_left,rgba(59,130,246,.25),transparent_50%)]" />
        <div className="container-page relative py-16 md:py-24">
          <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-emerald-200">
            <SparkIcon className="h-3.5 w-3.5" />
            {stats ? `${stats.new_last_24h} imóveis novos nas últimas 24h` : "Atualizado várias vezes por dia"}
          </p>
          <h1 className="max-w-3xl text-4xl font-extrabold tracking-tight text-white md:text-6xl">
            Todos os imóveis de <span className="bg-gradient-to-r from-emerald-300 to-sky-300 bg-clip-text text-transparent">Ji-Paraná</span> em um só lugar
          </h1>
          <p className="mt-5 max-w-2xl text-base text-slate-300 md:text-lg">
            Juntamos os anúncios de {stats?.total_sources ?? "várias"} imobiliárias da cidade. Filtre por preço, bairro, tipo e quartos — e vá direto ao anúncio original.
          </p>

          <form onSubmit={submit} className="mt-8 max-w-4xl rounded-2xl bg-white p-2 shadow-2xl md:p-2.5">
            <div className="flex flex-col gap-2 md:flex-row">
              <div className="flex rounded-xl bg-slate-100 p-1">
                {(["sale", "rent"] as const).map((b) => (
                  <button key={b} type="button" onClick={() => setBusiness(b)}
                    className={`flex-1 rounded-lg px-4 py-2.5 text-sm font-semibold transition md:flex-none ${business === b ? "bg-white text-slate-900 shadow" : "text-slate-500"}`}>
                    {b === "sale" ? "Comprar" : "Alugar"}
                  </button>
                ))}
              </div>
              <select value={type} onChange={(e) => setType(e.target.value)} className="input border-0 bg-slate-50 py-3 shadow-none md:w-48">
                <option value="">Todos os tipos</option>
                {Object.entries(TYPE_LABELS).filter(([k]) => k !== "outro").map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
              <div className="relative flex-1">
                <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
                <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Bairro, rua ou palavra-chave"
                  className="input border-0 bg-slate-50 py-3 pl-10 shadow-none" />
              </div>
              <button className="btn-primary rounded-xl px-8 py-3">Buscar</button>
            </div>
          </form>

          <dl className="mt-10 grid max-w-3xl grid-cols-2 gap-6 md:grid-cols-4">
            {[
              ["Imóveis ativos", stats?.total_properties],
              ["À venda", stats?.by_business_type?.sale],
              ["Para alugar", stats?.by_business_type?.rent],
              ["Imobiliárias", stats?.total_sources],
            ].map(([label, value]) => (
              <div key={label as string}>
                <dt className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</dt>
                <dd className="mt-1 text-2xl font-bold text-white md:text-3xl">{value != null ? Number(value).toLocaleString("pt-BR") : "—"}</dd>
              </div>
            ))}
          </dl>
          {error && <p className="mt-6 rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-200">⚠ {error}</p>}
        </div>
      </section>

      {/* TIPOS */}
      {types.length > 0 && (
        <section className="container-page pt-12">
          <div className="flex gap-3 overflow-x-auto pb-2">
            {types.map(([t, n]) => (
              <Link key={t} href={`/imoveis?property_type=${t}`}
                className="flex shrink-0 items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-brand-500 hover:text-brand-700">
                {TYPE_LABELS[t] || t} <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500">{n}</span>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* NOVIDADES */}
      <section className="container-page pt-10">
        <div className="mb-6 flex items-end justify-between">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-slate-900">Acabaram de chegar</h2>
            <p className="text-sm text-slate-500">Os anúncios mais recentes encontrados nas imobiliárias.</p>
          </div>
          <Link href="/imoveis?ordering=newest" className="text-sm font-semibold text-brand-700 hover:underline">Ver todos →</Link>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {latest === null
            ? Array.from({ length: 8 }).map((_, i) => <PropertyCardSkeleton key={i} />)
            : latest.map((p) => <PropertyCard key={p.id} p={p} />)}
        </div>
      </section>

      {/* IMOBILIÁRIAS */}
      {activeSources.length > 0 && (
        <section className="container-page pt-14">
          <div className="mb-6 flex items-end justify-between">
            <div>
              <h2 className="text-2xl font-bold tracking-tight text-slate-900">Imobiliárias acompanhadas</h2>
              <p className="text-sm text-slate-500">Clique para ver apenas os imóveis de uma delas.</p>
            </div>
            <Link href="/imobiliarias" className="text-sm font-semibold text-brand-700 hover:underline">Detalhes →</Link>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {activeSources.map((s) => (
              <Link key={s.id} href={`/imoveis?source_id=${s.id}`}
                className="group flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-brand-500">
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-500 group-hover:bg-brand-50 group-hover:text-brand-700">
                  <BuildingIcon className="h-5 w-5" />
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold text-slate-800">{s.name}</span>
                  <span className="block truncate text-xs text-slate-500">
                    {s.property_count} imóveis · {hostOf(s.base_url)}{s.last_scraped_at ? ` · ${timeAgo(s.last_scraped_at)}` : ""}
                  </span>
                </span>
              </Link>
            ))}
          </div>
        </section>
      )}
    </>
  );
}

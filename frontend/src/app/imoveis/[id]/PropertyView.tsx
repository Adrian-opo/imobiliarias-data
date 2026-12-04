"use client";

import Link from "next/link";
import SupportButton from "@/components/SupportButton";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import type { PropertyDetail } from "@/types";
import { BUSINESS_LABELS, TYPE_LABELS, api, formatArea, formatPrice, hostOf, timeAgo } from "@/services/api";
import PropertyImage from "@/components/PropertyImage";
import { ErrorState } from "@/components/States";
import { AreaIcon, BathIcon, BedIcon, CarIcon, ChevronLeft, ChevronRight, CloseIcon, ExternalIcon, PinIcon } from "@/components/Icons";

function Gallery({ images, title }: { images: string[]; title: string }) {
  const [i, setI] = useState(0);
  const [full, setFull] = useState(false);
  const n = images.length;
  const go = useCallback((d: number) => setI((x) => (x + d + n) % n), [n]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight") go(1);
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "Escape") setFull(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  if (!n) return <PropertyImage src={null} alt={title} className="aspect-[16/9] w-full rounded-2xl" />;

  const arrows = (big = false) => n > 1 && (
    <>
      <button onClick={() => go(-1)} aria-label="Foto anterior"
        className={`absolute left-3 top-1/2 -translate-y-1/2 rounded-full bg-white/90 p-2 text-slate-800 shadow hover:bg-white ${big ? "p-3" : ""}`}><ChevronLeft className="h-5 w-5" /></button>
      <button onClick={() => go(1)} aria-label="Próxima foto"
        className={`absolute right-3 top-1/2 -translate-y-1/2 rounded-full bg-white/90 p-2 text-slate-800 shadow hover:bg-white ${big ? "p-3" : ""}`}><ChevronRight className="h-5 w-5" /></button>
    </>
  );

  return (
    <div>
      <div className="relative overflow-hidden rounded-2xl bg-slate-100">
        <button className="block w-full" onClick={() => setFull(true)} aria-label="Ampliar foto">
          <PropertyImage src={images[i]} alt={`${title} — foto ${i + 1}`} eager className="aspect-[16/10] w-full md:aspect-[16/9]" />
        </button>
        {arrows()}
        <span className="absolute bottom-3 right-3 rounded-full bg-black/60 px-2.5 py-1 text-xs font-medium text-white">{i + 1} / {n}</span>
      </div>
      {n > 1 && (
        <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
          {images.map((src, k) => (
            <button key={src + k} onClick={() => setI(k)}
              className={`h-16 w-24 shrink-0 overflow-hidden rounded-lg ring-2 transition ${k === i ? "ring-brand-500" : "ring-transparent opacity-70 hover:opacity-100"}`}>
              <PropertyImage src={src} alt="" className="h-full w-full" />
            </button>
          ))}
        </div>
      )}
      {full && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4" onClick={() => setFull(false)}>
          <div className="relative max-h-full max-w-6xl" onClick={(e) => e.stopPropagation()}>
            <PropertyImage src={images[i]} alt={title} eager className="max-h-[85vh] w-auto rounded-lg object-contain" />
            {arrows(true)}
          </div>
          <button className="absolute right-4 top-4 rounded-full bg-white/10 p-2 text-white hover:bg-white/20" aria-label="Fechar"><CloseIcon className="h-6 w-6" /></button>
        </div>
      )}
    </div>
  );
}

export default function PropertyPage() {
  const { id } = useParams<{ id: string }>();
  const [p, setP] = useState<PropertyDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api.property(id).then(setP).catch((e) => setError(e.message));
  }, [id]);
  useEffect(load, [load]);

  if (error) return <div className="container-page py-10"><ErrorState message={error} onRetry={load} /></div>;
  if (!p) return (
    <div className="container-page animate-pulse py-10">
      <div className="aspect-[16/9] rounded-2xl bg-slate-200" />
      <div className="mt-6 h-8 w-1/2 rounded bg-slate-200" />
    </div>
  );

  const images = p.images.map((im) => im.url);
  const place = [p.neighborhood, p.city].filter(Boolean).join(", ");
  const area = formatArea(p);
  const mapQuery = encodeURIComponent([p.address_text, p.neighborhood, p.city, p.state].filter(Boolean).join(", "));
  const features = [
    p.bedrooms ? { icon: <BedIcon className="h-5 w-5" />, label: "Quartos", value: `${p.bedrooms}${p.suites ? ` (${p.suites} suíte${p.suites > 1 ? "s" : ""})` : ""}` } : null,
    p.bathrooms ? { icon: <BathIcon className="h-5 w-5" />, label: "Banheiros", value: p.bathrooms } : null,
    p.garage_spaces ? { icon: <CarIcon className="h-5 w-5" />, label: "Vagas", value: p.garage_spaces } : null,
    p.built_area ? { icon: <AreaIcon className="h-5 w-5" />, label: "Área construída", value: `${p.built_area.toLocaleString("pt-BR")} m²` } : null,
    p.land_area ? { icon: <AreaIcon className="h-5 w-5" />, label: "Terreno", value: formatArea({ land_area: p.land_area }) } : null,
    !p.built_area && !p.land_area && area ? { icon: <AreaIcon className="h-5 w-5" />, label: "Área", value: area } : null,
  ].filter(Boolean) as { icon: React.ReactNode; label: string; value: React.ReactNode }[];

  return (
    <div className="container-page py-6 md:py-10">
      <nav className="mb-4 flex items-center gap-1 text-sm text-slate-500">
        <Link href="/imoveis" className="hover:text-slate-800">Imóveis</Link>
        <span>/</span>
        <Link href={`/imoveis?business_type=${p.business_type}`} className="hover:text-slate-800">{BUSINESS_LABELS[p.business_type]}</Link>
        <span>/</span>
        <Link href={`/imoveis?business_type=${p.business_type}&property_type=${p.property_type}`} className="hover:text-slate-800">{TYPE_LABELS[p.property_type]}</Link>
      </nav>

      <div className="grid gap-8 lg:grid-cols-[1fr_360px]">
        <div className="min-w-0">
          <Gallery images={images} title={p.title || "Imóvel"} />

          <div className="mt-6 flex flex-wrap items-center gap-2">
            <span className={`rounded-full px-3 py-1 text-xs font-semibold ${p.business_type === "rent" ? "bg-amber-100 text-amber-900" : "bg-sky-100 text-sky-900"}`}>{BUSINESS_LABELS[p.business_type]}</span>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">{TYPE_LABELS[p.property_type]}</span>
            {p.is_new && <span className="rounded-full bg-brand-100 px-3 py-1 text-xs font-semibold text-brand-800">Novo</span>}
            <span className="text-xs text-slate-400">Cód. {p.source_property_id}</span>
          </div>
          <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 md:text-3xl">{p.title}</h1>
          {place && <p className="mt-2 flex items-center gap-1.5 text-slate-600"><PinIcon className="h-4 w-4" /> {place}{p.address_text ? ` — ${p.address_text}` : ""}</p>}

          {features.length > 0 && (
            <dl className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
              {features.map((f) => (
                <div key={f.label} className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3">
                  <span className="text-brand-600">{f.icon}</span>
                  <div><dt className="text-xs text-slate-500">{f.label}</dt><dd className="font-semibold text-slate-800">{f.value}</dd></div>
                </div>
              ))}
            </dl>
          )}

          {p.description && (
            <section className="mt-8">
              <h2 className="mb-3 text-lg font-bold text-slate-900">Descrição</h2>
              <div className="whitespace-pre-line rounded-2xl border border-slate-200 bg-white p-5 text-[15px] leading-relaxed text-slate-700">{p.description}</div>
            </section>
          )}
        </div>

        <aside>
          <div className="sticky top-24 space-y-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <p className="text-sm text-slate-500">{p.business_type === "rent" ? "Aluguel" : "Valor de venda"}</p>
              <p className="mt-1 text-3xl font-extrabold tracking-tight text-slate-900">{formatPrice(p.price, p.business_type)}</p>
              {(p.condominium_fee || p.iptu) && (
                <div className="mt-3 space-y-1 text-sm text-slate-600">
                  {p.condominium_fee ? <p className="flex justify-between"><span>Condomínio</span><span>{formatPrice(p.condominium_fee)}</span></p> : null}
                  {p.iptu ? <p className="flex justify-between"><span>IPTU</span><span>{formatPrice(p.iptu)}</span></p> : null}
                </div>
              )}
              {p.source?.platform === "Direto" ? (
                <a href={p.source_url} target="_blank" rel="noopener noreferrer" className="btn-primary mt-5 w-full gap-2 bg-[#25D366] hover:bg-[#1ebe5b]">
                  Falar com o proprietário no WhatsApp <ExternalIcon />
                </a>
              ) : (
                <a href={p.source_url} target="_blank" rel="noopener noreferrer" className="btn-primary mt-5 w-full gap-2">
                  Ver anúncio original <ExternalIcon />
                </a>
              )}
              <a href={`https://www.google.com/maps/search/?api=1&query=${mapQuery}`} target="_blank" rel="noopener noreferrer" className="btn-secondary mt-2 w-full gap-2">
                <PinIcon /> Ver região no mapa
              </a>
            </div>
            {p.source && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 text-sm">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Anunciado por</p>
                <p className="mt-1 text-base font-semibold text-slate-900">{p.source.name}</p>
                {p.source.platform === "Direto" ? (
                  <Link href="/anunciar" className="text-brand-700 hover:underline">Anuncie o seu também, de graça →</Link>
                ) : (
                  <>
                    <a href={p.source.base_url} target="_blank" rel="noopener noreferrer" className="text-brand-700 hover:underline">{hostOf(p.source.base_url)}</a>
                    <Link href={`/imoveis?source_id=${p.source.id}`} className="mt-3 block font-semibold text-slate-700 hover:text-brand-700">Ver outros imóveis desta imobiliária →</Link>
                  </>
                )}
                <p className="mt-3 text-xs text-slate-400">Visto pela primeira vez {timeAgo(p.first_seen_at)} · atualizado {timeAgo(p.last_seen_at)}</p>
              </div>
            )}
            <SupportButton variant="card" />
          </div>
        </aside>
      </div>
    </div>
  );
}

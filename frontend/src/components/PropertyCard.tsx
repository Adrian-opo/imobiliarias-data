import Link from "next/link";
import type { PropertyListItem } from "@/types";
import { BUSINESS_LABELS, TYPE_LABELS, formatArea, formatPrice, timeAgo } from "@/services/api";
import { AreaIcon, BathIcon, BedIcon, CameraIcon, CarIcon, ExternalIcon, PinIcon } from "./Icons";
import PropertyImage from "./PropertyImage";

export default function PropertyCard({ p }: { p: PropertyListItem }) {
  const area = formatArea(p);
  const place = [p.neighborhood, p.city].filter(Boolean).join(" · ");
  const hasPrice = !!p.price && p.price > 0;
  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-lg">
      <Link href={`/imoveis/${p.id}`} className="relative block aspect-[4/3] overflow-hidden bg-slate-100">
        <PropertyImage src={p.thumbnail_url} alt={p.title || "Imóvel"}
          className="h-full w-full transition duration-500 group-hover:scale-105" />
        <div className="absolute left-3 top-3 flex gap-1.5">
          <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold shadow-sm ${
            p.business_type === "rent" ? "bg-amber-400 text-amber-950" : "bg-white/95 text-slate-800"}`}>
            {BUSINESS_LABELS[p.business_type] || p.business_type}
          </span>
          {p.is_new && <span className="rounded-full bg-brand-500 px-2.5 py-1 text-[11px] font-semibold text-white shadow-sm">Novo</span>}
        </div>
        {p.images_count > 1 && (
          <span className="absolute bottom-3 right-3 flex items-center gap-1 rounded-full bg-black/55 px-2 py-0.5 text-[11px] font-medium text-white">
            <CameraIcon className="h-3.5 w-3.5" /> {p.images_count}
          </span>
        )}
      </Link>

      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="flex items-center justify-between gap-2 text-xs font-medium text-slate-500">
          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-700">{TYPE_LABELS[p.property_type] || "Imóvel"}</span>
          <span title={new Date(p.first_seen_at).toLocaleString("pt-BR")}>{timeAgo(p.first_seen_at)}</span>
        </div>
        <p className={`text-xl font-bold tracking-tight ${hasPrice ? "text-slate-900" : "text-slate-500 text-base"}`}>
          {formatPrice(p.price, p.business_type)}
        </p>
        <Link href={`/imoveis/${p.id}`} className="line-clamp-2 min-h-[2.5rem] text-sm font-medium text-slate-700 hover:text-brand-700">
          {p.title || `${TYPE_LABELS[p.property_type]} em ${place}`}
        </Link>
        {place && (
          <p className="flex items-center gap-1 truncate text-sm text-slate-500">
            <PinIcon className="h-4 w-4 shrink-0 text-slate-400" /> <span className="truncate">{place}</span>
          </p>
        )}
        <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-600">
          {!!p.bedrooms && <li className="flex items-center gap-1"><BedIcon /> {p.bedrooms} {p.bedrooms === 1 ? "quarto" : "quartos"}</li>}
          {!!p.bathrooms && <li className="flex items-center gap-1"><BathIcon /> {p.bathrooms}</li>}
          {!!p.garage_spaces && <li className="flex items-center gap-1"><CarIcon /> {p.garage_spaces}</li>}
          {area && <li className="flex items-center gap-1"><AreaIcon /> {area}</li>}
        </ul>
        <div className="mt-auto flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <span className="truncate text-xs font-medium text-slate-500" title={p.source?.name}>{p.source?.name}</span>
          <a href={p.source_url} target="_blank" rel="noopener noreferrer"
            className="flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-xs font-semibold text-brand-700 hover:bg-brand-50">
            Anúncio original <ExternalIcon className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </article>
  );
}

export function PropertyCardSkeleton() {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-slate-200 bg-white">
      <div className="aspect-[4/3] bg-slate-200" />
      <div className="space-y-3 p-4">
        <div className="h-3 w-1/3 rounded bg-slate-200" />
        <div className="h-6 w-1/2 rounded bg-slate-200" />
        <div className="h-3 w-full rounded bg-slate-200" />
        <div className="h-3 w-2/3 rounded bg-slate-200" />
      </div>
    </div>
  );
}

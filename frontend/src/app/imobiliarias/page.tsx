"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { Source } from "@/types";
import { api, hostOf, timeAgo } from "@/services/api";
import { ErrorState } from "@/components/States";
import { BuildingIcon, ExternalIcon } from "@/components/Icons";

const STATUS: Record<string, string> = { success: "OK", partial: "Parcial", failed: "Falhou", running: "Coletando" };

export default function SourcesPage() {
  const [sources, setSources] = useState<Source[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.sources().then(setSources).catch((e) => setError(e.message)); }, []);
  const list = (sources || []).filter((s) => s.is_active).sort((a, b) => b.property_count - a.property_count);
  const total = list.reduce((acc, s) => acc + s.property_count, 0);

  return (
    <div className="container-page py-10">
      <h1 className="text-3xl font-bold tracking-tight text-slate-900">Imobiliárias acompanhadas</h1>
      <p className="mt-2 max-w-2xl text-slate-600">
        Os anúncios abaixo são lidos das páginas públicas de cada imobiliária, respeitando o robots.txt e com intervalo entre as requisições.
        {sources && <> Hoje são <strong>{total.toLocaleString("pt-BR")}</strong> imóveis ativos em <strong>{list.length}</strong> imobiliárias.</>}
      </p>
      {error && <div className="mt-6"><ErrorState message={error} /></div>}
      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {list.map((s) => (
          <div key={s.id} className="flex flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-start gap-3">
              <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700"><BuildingIcon className="h-5 w-5" /></span>
              <div className="min-w-0">
                <p className="truncate font-semibold text-slate-900">{s.name}</p>
                <a href={s.base_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-sm text-slate-500 hover:text-brand-700">
                  {hostOf(s.base_url)} <ExternalIcon className="h-3.5 w-3.5" />
                </a>
              </div>
            </div>
            <dl className="mt-4 grid grid-cols-3 gap-2 text-center text-sm">
              <div className="rounded-xl bg-slate-50 p-2"><dt className="text-xs text-slate-500">Imóveis</dt><dd className="font-bold text-slate-900">{s.property_count}</dd></div>
              <div className="rounded-xl bg-slate-50 p-2"><dt className="text-xs text-slate-500">Plataforma</dt><dd className="truncate font-semibold text-slate-700">{s.platform}</dd></div>
              <div className="rounded-xl bg-slate-50 p-2"><dt className="text-xs text-slate-500">Última coleta</dt><dd className="font-semibold text-slate-700">{s.last_run_status ? STATUS[s.last_run_status] || s.last_run_status : "—"}</dd></div>
            </dl>
            <p className="mt-3 text-xs text-slate-400">{s.last_scraped_at ? `Atualizado ${timeAgo(s.last_scraped_at)}` : "Ainda não coletado"}</p>
            <Link href={`/imoveis?source_id=${s.id}`} className="btn-secondary mt-4 py-2">Ver imóveis</Link>
          </div>
        ))}
      </div>
    </div>
  );
}

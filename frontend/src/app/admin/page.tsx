"use client";

import { useCallback, useEffect, useState } from "react";
import { api, formatPrice, TYPE_LABELS, BUSINESS_LABELS, type OwnerListing } from "@/services/api";

const KEY = "imoveis-admin-token";
const TABS = [
  { v: "pending", l: "Pendentes" }, { v: "approved", l: "Aprovados" },
  { v: "rejected", l: "Recusados" }, { v: "unpublished", l: "Despublicados" }, { v: "all", l: "Todos" },
];

export default function AdminPage() {
  const [token, setToken] = useState("");
  const [input, setInput] = useState("");
  const [tab, setTab] = useState("pending");
  const [items, setItems] = useState<OwnerListing[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => { setToken(localStorage.getItem(KEY) || ""); }, []);

  const load = useCallback(() => {
    if (!token) return;
    setError("");
    api.adminListings(token, tab).then(setItems).catch((e) => {
      setError(e.message);
      if (e.status === 401) { localStorage.removeItem(KEY); setToken(""); }
    });
  }, [token, tab]);
  useEffect(() => { load(); }, [load]);

  const act = async (id: string, action: "approve" | "reject" | "unpublish") => {
    let note: string | undefined;
    if (action === "reject") note = window.prompt("Motivo (opcional, só para você):") ?? undefined;
    setBusy(id);
    try { await api.adminAction(token, id, action, note); load(); } catch (e) { setError((e as Error).message); }
    setBusy(null);
  };

  if (!token) {
    return (
      <div className="container-page max-w-md py-16">
        <h1 className="text-xl font-bold text-slate-900">Moderação de anúncios</h1>
        <form className="mt-6 space-y-3" onSubmit={(e) => { e.preventDefault(); localStorage.setItem(KEY, input); setToken(input); }}>
          <input type="password" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Token de admin" className="input" required />
          <button className="btn-primary w-full">Entrar</button>
        </form>
      </div>
    );
  }

  return (
    <div className="container-page py-10">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold text-slate-900">Anúncios diretos</h1>
        <button onClick={() => { localStorage.removeItem(KEY); setToken(""); }} className="btn-ghost">Sair</button>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button key={t.v} onClick={() => setTab(t.v)}
            className={`rounded-full px-3.5 py-1.5 text-sm font-medium ${tab === t.v ? "bg-slate-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"}`}>{t.l}</button>
        ))}
      </div>
      {error && <p className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {items && items.length === 0 && <p className="mt-8 text-slate-500">Nada por aqui.</p>}
      <div className="mt-6 space-y-4">
        {items?.map((o) => (
          <div key={o.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  {BUSINESS_LABELS[o.business_type]} · {TYPE_LABELS[o.property_type]} · {o.status} · {new Date(o.created_at).toLocaleString("pt-BR")}
                </p>
                <h2 className="mt-1 text-lg font-semibold text-slate-900">{o.title}</h2>
                <p className="font-bold text-brand-700">{formatPrice(o.price, o.business_type)}</p>
                <p className="mt-1 text-sm text-slate-600">
                  {[o.neighborhood, o.city, o.address_text].filter(Boolean).join(" · ")}
                  {" — "}{[o.bedrooms && `${o.bedrooms} qts`, o.suites && `${o.suites} suítes`, o.bathrooms && `${o.bathrooms} banh.`,
                    o.garage_spaces && `${o.garage_spaces} vagas`, o.built_area && `${o.built_area} m² constr.`, o.land_area && `${o.land_area} m² terreno`].filter(Boolean).join(", ")}
                </p>
                <p className="mt-1 text-sm text-slate-600">Contato: {o.contact_name} · {o.contact_phone}{o.contact_email ? ` · ${o.contact_email}` : ""}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {o.status !== "approved" && <button disabled={busy === o.id} onClick={() => act(o.id, "approve")} className="btn-primary px-4 py-2">Aprovar</button>}
                {o.status === "pending" && <button disabled={busy === o.id} onClick={() => act(o.id, "reject")} className="btn-secondary px-4 py-2">Recusar</button>}
                {o.status === "approved" && <>
                  {o.property_id && <a href={`/imoveis/${o.property_id}`} target="_blank" className="btn-secondary px-4 py-2">Ver no site</a>}
                  <button disabled={busy === o.id} onClick={() => act(o.id, "unpublish")} className="btn-secondary px-4 py-2">Despublicar</button>
                </>}
              </div>
            </div>
            {o.description && <p className="mt-3 whitespace-pre-line text-sm text-slate-700">{o.description}</p>}
            {o.images.length > 0 && (
              <div className="mt-3 flex gap-2 overflow-x-auto">
                {o.images.map((u) => (
                  // eslint-disable-next-line @next/next/no-img-element
                  <a key={u} href={u} target="_blank" rel="noreferrer"><img src={u} alt="" className="h-28 w-40 rounded-lg object-cover" /></a>
                ))}
              </div>
            )}
            {o.review_note && <p className="mt-2 text-xs text-slate-400">Nota: {o.review_note}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}

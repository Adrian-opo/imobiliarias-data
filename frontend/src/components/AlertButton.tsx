"use client";

import { useState } from "react";
import type { Filters } from "@/types";
import { api } from "@/services/api";
import { useSiteConfig } from "@/hooks/useSiteConfig";
import { CloseIcon } from "./Icons";

const ALERT_KEYS: (keyof Filters)[] = [
  "business_type", "property_type", "neighborhood", "city", "min_price", "max_price", "min_area",
  "bedrooms", "bathrooms", "garage_spaces", "source_id", "search", "with_price", "with_photos",
];

/** "Me avise de novos imóveis": salva os filtros atuais + e-mail (confirmação por e-mail). */
export default function AlertButton({ filters, summary }: { filters: Filters; summary: string[] }) {
  const cfg = useSiteConfig();
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [hp, setHp] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "done" | "error">("idle");
  const [msg, setMsg] = useState("");
  if (!cfg?.alerts_enabled) return null;

  const picked: Record<string, string> = {};
  ALERT_KEYS.forEach((k) => { if (filters[k]) picked[k] = filters[k] as string; });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setState("sending");
    try {
      await api.createAlert(email, picked, hp);
      setState("done");
    } catch (err) {
      setState("error");
      setMsg((err as Error).message);
    }
  };

  return (
    <>
      <button onClick={() => { setOpen(true); setState("idle"); }} className="btn-secondary gap-2 px-4 py-2.5">
        🔔 Me avise de novos
      </button>
      {open && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/40 p-4 sm:items-center" onClick={() => setOpen(false)}>
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-4">
              <h2 className="text-lg font-bold text-slate-900">Alerta de imóveis novos</h2>
              <button onClick={() => setOpen(false)} aria-label="Fechar" className="rounded p-1 text-slate-500 hover:bg-slate-100"><CloseIcon className="h-5 w-5" /></button>
            </div>
            {state === "done" ? (
              <p className="mt-4 text-sm text-slate-700">
                Pronto! Enviamos um link de confirmação para <strong>{email}</strong>. Confirme por lá para começar a receber
                os imóveis novos desta busca (veja também a caixa de spam).
              </p>
            ) : (
              <form onSubmit={submit} className="mt-4 space-y-4">
                <div className="rounded-xl bg-slate-50 p-3 text-sm text-slate-600">
                  <p className="font-semibold text-slate-800">Sua busca</p>
                  <p className="mt-1">{summary.length ? summary.join(" · ") : "Todos os imóveis (sem filtros)"}</p>
                </div>
                <label className="block text-sm font-medium text-slate-700">
                  Seu e-mail
                  <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
                    className="input mt-1" placeholder="voce@exemplo.com" />
                </label>
                <input type="text" tabIndex={-1} autoComplete="off" value={hp} onChange={(e) => setHp(e.target.value)}
                  className="hidden" aria-hidden="true" name="website" />
                {state === "error" && <p className="text-sm text-red-600">{msg}</p>}
                <button type="submit" disabled={state === "sending"} className="btn-primary w-full">
                  {state === "sending" ? "Enviando…" : "Criar alerta"}
                </button>
                <p className="text-xs text-slate-400">Você pode cancelar a qualquer momento pelo link em cada e-mail.</p>
              </form>
            )}
          </div>
        </div>
      )}
    </>
  );
}

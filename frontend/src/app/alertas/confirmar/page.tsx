"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/services/api";

function Confirm() {
  const token = useSearchParams().get("token") || "";
  const [state, setState] = useState<{ ok?: boolean; msg: string; manage?: string }>({ msg: "Confirmando…" });
  useEffect(() => {
    api.confirmAlert(token)
      .then((r) => setState({ ok: true, msg: `Alerta confirmado! Você vai receber em ${r.email} os imóveis novos de: ${r.label}.`, manage: r.manage_token }))
      .catch((e) => setState({ ok: false, msg: e.message }));
  }, [token]);
  return (
    <div className="container-page max-w-xl py-16 text-center">
      <p className="text-5xl">{state.ok === false ? "⚠️" : "🔔"}</p>
      <p className="mt-4 text-slate-700">{state.msg}</p>
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <Link href="/imoveis" className="btn-primary">Ver imóveis</Link>
        <Link href={state.manage ? `/alertas/gerenciar?token=${encodeURIComponent(state.manage)}` : "/alertas/gerenciar"} className="btn-secondary">
          Gerenciar meus alertas
        </Link>
      </div>
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={null}><Confirm /></Suspense>;
}

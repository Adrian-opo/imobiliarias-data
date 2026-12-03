"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/services/api";

function Confirm() {
  const token = useSearchParams().get("token") || "";
  const [state, setState] = useState<{ ok?: boolean; msg: string }>({ msg: "Confirmando…" });
  useEffect(() => {
    api.confirmAlert(token)
      .then((r) => setState({ ok: true, msg: `Alerta confirmado! Você vai receber em ${r.email} os imóveis novos de: ${r.label}.` }))
      .catch((e) => setState({ ok: false, msg: e.message }));
  }, [token]);
  return (
    <div className="container-page max-w-xl py-16 text-center">
      <p className="text-5xl">{state.ok === false ? "⚠️" : "🔔"}</p>
      <p className="mt-4 text-slate-700">{state.msg}</p>
      <Link href="/imoveis" className="btn-primary mt-8">Ver imóveis</Link>
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={null}><Confirm /></Suspense>;
}

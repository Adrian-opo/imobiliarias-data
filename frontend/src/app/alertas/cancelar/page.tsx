"use client";

import Link from "next/link";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/services/api";

function Cancel() {
  const token = useSearchParams().get("token") || "";
  const [state, setState] = useState<"idle" | "busy" | "done" | "error">("idle");
  const [msg, setMsg] = useState("");
  const go = () => {
    setState("busy");
    api.unsubscribeAlert(token)
      .then((r) => { setState("done"); setMsg(`Pronto, o alerta “${r.label}” foi cancelado. Você não vai mais receber e-mails dele.`); })
      .catch((e) => { setState("error"); setMsg(e.message); });
  };
  return (
    <div className="container-page max-w-xl py-16 text-center">
      <h1 className="text-xl font-bold text-slate-900">Cancelar alerta</h1>
      {state === "done" || state === "error" ? (
        <p className="mt-4 text-slate-700">{msg}</p>
      ) : (
        <>
          <p className="mt-4 text-slate-600">Quer parar de receber os e-mails deste alerta?</p>
          <button onClick={go} disabled={state === "busy"} className="btn-primary mt-6">Sim, cancelar alerta</button>
        </>
      )}
      <div><Link href="/imoveis" className="btn-ghost mt-6">Voltar aos imóveis</Link></div>
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={null}><Cancel /></Suspense>;
}

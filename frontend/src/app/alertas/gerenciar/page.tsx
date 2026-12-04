"use client";

import Link from "next/link";
import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import type { Facets, Filters, Source } from "@/types";
import FilterPanel from "@/components/FilterPanel";
import { CloseIcon } from "@/components/Icons";
import { ApiError, alertFilters, api, toQuery, type ManageData, type ManagedAlert } from "@/services/api";

/** Filtros salvos no alerta (podem vir como número/booleano) → formato da busca (strings). */
function toFilters(raw: ManagedAlert["filters"]): Filters {
  const f: Filters = {};
  Object.entries(raw || {}).forEach(([k, v]) => {
    if (v !== null && v !== undefined && `${v}` !== "") (f as Record<string, string>)[k] = `${v}`;
  });
  return f;
}

function statusOf(a: ManagedAlert): { label: string; cls: string } {
  if (!a.active) return { label: "Pausado", cls: "bg-slate-100 text-slate-600" };
  if (!a.confirmed) return { label: "Aguardando confirmação", cls: "bg-amber-100 text-amber-800" };
  return { label: "Ativo", cls: "bg-emerald-100 text-emerald-800" };
}

// ---------------------------------------------------------------- pedir o link por e-mail
function RequestLink({ intro }: { intro?: string }) {
  const [email, setEmail] = useState("");
  const [hp, setHp] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "done" | "error">("idle");
  const [msg, setMsg] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setState("sending");
    try {
      await api.manageLink(email, hp);
      setState("done");
    } catch (err) {
      setState("error");
      setMsg((err as Error).message);
    }
  };
  return (
    <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 text-left shadow-sm">
      <h2 className="text-lg font-bold text-slate-900">Me mande o link de gerenciar</h2>
      <p className="mt-1 text-sm text-slate-600">
        {intro || "Não precisa de senha: informe o e-mail dos seus alertas e mandamos um link para você ver, editar, pausar ou excluir todos eles."}
      </p>
      {state === "done" ? (
        <p className="mt-4 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-900">
          Se <strong>{email}</strong> tiver alertas, o link chega em instantes. Veja também a caixa de spam.
        </p>
      ) : (
        <form onSubmit={submit} className="mt-4 space-y-3">
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
            className="input" placeholder="voce@exemplo.com" aria-label="Seu e-mail" />
          <input type="text" tabIndex={-1} autoComplete="off" value={hp} onChange={(e) => setHp(e.target.value)}
            className="hidden" aria-hidden="true" name="website" />
          {state === "error" && <p className="text-sm text-red-600">{msg}</p>}
          <button type="submit" disabled={state === "sending"} className="btn-primary w-full">
            {state === "sending" ? "Enviando…" : "Enviar link"}
          </button>
        </form>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- editor de filtros (reaproveita o painel da busca)
function AlertEditor({ initial, title, saving, error, onSave, onClose }: {
  initial: Filters; title: string; saving: boolean; error: string;
  onSave: (f: Filters) => void; onClose: () => void;
}) {
  const [draft, setDraft] = useState<Filters>(initial);
  const [facets, setFacets] = useState<Facets | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  useEffect(() => { api.sources().then(setSources).catch(() => undefined); }, []);
  useEffect(() => { api.facets(draft).then(setFacets).catch(() => undefined); }, [draft]);
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => {
    setCount(null);
    api.properties(draft, 1).then((r) => setCount(r.total)).catch(() => undefined);
  }, [draft]);

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/40 p-0 sm:items-center sm:p-4" onClick={onClose}>
      <div className="flex max-h-[92vh] w-full max-w-lg flex-col rounded-t-2xl bg-white shadow-xl sm:rounded-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 p-5">
          <h2 className="text-lg font-bold text-slate-900">{title}</h2>
          <button onClick={onClose} aria-label="Fechar" className="rounded p-1 text-slate-500 hover:bg-slate-100"><CloseIcon className="h-5 w-5" /></button>
        </div>
        <div className="overflow-y-auto p-5">
          <FilterPanel filters={draft} facets={facets} sources={sources} forAlert
            onChange={(patch) => setDraft((d) => ({ ...d, ...patch }))} onClear={() => setDraft({})} />
        </div>
        <div className="border-t border-slate-100 p-5">
          {count !== null && <p className="mb-2 text-xs text-slate-500">Hoje {count === 1 ? "1 imóvel bate" : `${count} imóveis batem`} com esses filtros. O alerta avisa só dos novos.</p>}
          {error && <p className="mb-2 text-sm text-red-600">{error}</p>}
          <div className="flex gap-2">
            <button onClick={onClose} className="btn-secondary flex-1">Cancelar</button>
            <button onClick={() => onSave(draft)} disabled={saving} className="btn-primary flex-1">{saving ? "Salvando…" : "Salvar alerta"}</button>
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- página
function Manage() {
  const token = useSearchParams().get("token") || "";
  const [data, setData] = useState<ManageData | null>(null);
  const [loadError, setLoadError] = useState<{ msg: string; auth: boolean } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ ok: boolean; msg: string } | null>(null);
  const [editing, setEditing] = useState<{ id: string | null; filters: Filters } | null>(null);
  const [editError, setEditError] = useState("");

  const load = useCallback(() => {
    if (!token) return;
    api.manageGet(token)
      .then((d) => { setData(d); setLoadError(null); })
      .catch((e: ApiError) => setLoadError({ msg: e.message, auth: e.status === 401 }));
  }, [token]);
  useEffect(load, [load]);

  const replace = (a: ManagedAlert) => setData((d) => d && { ...d, alerts: d.alerts.map((x) => (x.id === a.id ? a : x)) });

  const toggle = async (a: ManagedAlert) => {
    const activate = !a.active || !a.confirmed;
    setBusy(a.id); setNotice(null);
    try {
      replace(await api.manageEdit(token, a.id, { active: activate }));
      setNotice({ ok: true, msg: activate ? "Alerta ativado." : "Alerta pausado: você não recebe e-mails dele até reativar." });
    } catch (e) {
      setNotice({ ok: false, msg: (e as Error).message });
    } finally { setBusy(null); }
  };

  const remove = async (a: ManagedAlert) => {
    if (!window.confirm(`Excluir o alerta “${a.label}”? Isso não pode ser desfeito.`)) return;
    setBusy(a.id); setNotice(null);
    try {
      await api.manageDelete(token, a.id);
      setData((d) => d && { ...d, alerts: d.alerts.filter((x) => x.id !== a.id) });
      setNotice({ ok: true, msg: "Alerta excluído." });
    } catch (e) {
      setNotice({ ok: false, msg: (e as Error).message });
    } finally { setBusy(null); }
  };

  const save = async (f: Filters) => {
    if (!editing) return;
    setBusy("editor"); setEditError("");
    try {
      const filters = alertFilters(f);
      if (editing.id) {
        replace(await api.manageEdit(token, editing.id, { filters }));
        setNotice({ ok: true, msg: "Alerta atualizado." });
      } else {
        const a = await api.manageCreate(token, filters);
        setData((d) => d && { ...d, alerts: [a, ...d.alerts] });
        setNotice({ ok: true, msg: "Alerta criado e já ativo." });
      }
      setEditing(null);
    } catch (e) {
      setEditError((e as Error).message);
    } finally { setBusy(null); }
  };

  if (!token) {
    return (
      <div className="container-page max-w-2xl py-12 text-center">
        <h1 className="text-2xl font-bold text-slate-900">Gerenciar meus alertas</h1>
        <div className="mt-8"><RequestLink /></div>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="container-page max-w-2xl py-12 text-center">
        <h1 className="text-2xl font-bold text-slate-900">Gerenciar meus alertas</h1>
        <p className="mt-4 text-slate-600">{loadError.msg}</p>
        {loadError.auth ? <div className="mt-8"><RequestLink intro="Esse link não vale mais. Peça um novo: é só informar o e-mail dos seus alertas." /></div>
          : <button onClick={load} className="btn-primary mt-6">Tentar de novo</button>}
      </div>
    );
  }

  if (!data) return <div className="container-page max-w-2xl py-16 text-center text-slate-500">Carregando seus alertas…</div>;

  const activeCount = data.alerts.filter((a) => a.active).length;
  const atLimit = activeCount >= data.max_alerts;

  return (
    <div className="container-page max-w-2xl py-10">
      <h1 className="text-2xl font-bold text-slate-900">Meus alertas</h1>
      <p className="mt-1 text-sm text-slate-600">
        Alertas de <strong>{data.email}</strong> · {activeCount} de {data.max_alerts} ativos. Não compartilhe este link: quem tiver ele consegue mexer nos seus alertas.
      </p>

      {notice && (
        <p className={`mt-4 rounded-xl p-3 text-sm ${notice.ok ? "bg-emerald-50 text-emerald-900" : "bg-red-50 text-red-700"}`}>{notice.msg}</p>
      )}

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <button onClick={() => { setEditError(""); setEditing({ id: null, filters: {} }); }} disabled={atLimit} className="btn-primary">
          + Criar outro alerta
        </button>
        {atLimit && <span className="text-xs text-slate-500">Limite de {data.max_alerts} alertas ativos: pause ou exclua um para criar outro.</span>}
      </div>

      <ul className="mt-6 space-y-3">
        {data.alerts.map((a) => {
          const st = statusOf(a);
          const f = toFilters(a.filters);
          return (
            <li key={a.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="font-semibold text-slate-900">{a.label}</p>
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${st.cls}`}>{st.label}</span>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Criado em {new Date(a.created_at).toLocaleDateString("pt-BR")}
                {a.sent_count > 0 && ` · ${a.sent_count} e-mail${a.sent_count > 1 ? "s" : ""} enviado${a.sent_count > 1 ? "s" : ""}`}
                {a.last_sent_at && `, o último em ${new Date(a.last_sent_at).toLocaleDateString("pt-BR")}`}
              </p>
              <div className="mt-3 flex flex-wrap gap-2 text-sm">
                <button onClick={() => { setEditError(""); setEditing({ id: a.id, filters: f }); }} disabled={busy === a.id} className="btn-secondary px-3 py-1.5">Editar filtros</button>
                <button onClick={() => toggle(a)} disabled={busy === a.id} className="btn-secondary px-3 py-1.5">
                  {!a.active ? "Reativar" : !a.confirmed ? "Confirmar e ativar" : "Pausar"}
                </button>
                <Link href={`/imoveis${toQuery(f, { ordering: "newest" })}`} className="btn-ghost px-3 py-1.5">Ver imóveis</Link>
                <button onClick={() => remove(a)} disabled={busy === a.id}
                  className="ml-auto rounded-lg px-3 py-1.5 font-medium text-red-600 hover:bg-red-50 disabled:opacity-50">Excluir</button>
              </div>
            </li>
          );
        })}
        {!data.alerts.length && (
          <li className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
            Nenhum alerta por aqui. Crie um acima ou pela busca, no botão “Me avise de novos”.
          </li>
        )}
      </ul>

      {editing && (
        <AlertEditor initial={editing.filters} title={editing.id ? "Editar alerta" : "Novo alerta"}
          saving={busy === "editor"} error={editError} onSave={save} onClose={() => setEditing(null)} />
      )}
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={null}><Manage /></Suspense>;
}

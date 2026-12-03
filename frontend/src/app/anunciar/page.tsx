"use client";

import Link from "next/link";
import { useState } from "react";
import { api, TYPE_LABELS } from "@/services/api";

const MAX_PHOTOS = 8;

function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <div className="mt-1">{children}</div>
      {hint && <span className="mt-1 block text-xs font-normal text-slate-400">{hint}</span>}
    </label>
  );
}

export default function AnunciarPage() {
  const [state, setState] = useState<"idle" | "sending" | "done" | "error">("idle");
  const [error, setError] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);

  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    fd.delete("photos");
    photos.forEach((p) => fd.append("photos", p));
    fd.set("accept_terms", (e.currentTarget.elements.namedItem("accept_terms") as HTMLInputElement).checked ? "true" : "false");
    setState("sending");
    setError("");
    try {
      await api.createOwnerListing(fd);
      setState("done");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError((err as Error).message);
      setState("error");
    }
  };

  if (state === "done") {
    return (
      <div className="container-page max-w-2xl py-16 text-center">
        <p className="text-5xl">🏡</p>
        <h1 className="mt-4 text-2xl font-bold text-slate-900">Anúncio enviado!</h1>
        <p className="mt-3 text-slate-600">
          Ele vai passar por uma revisão rápida e, depois de aprovado, aparece no site com um botão para os interessados
          falarem com você pelo WhatsApp.
        </p>
        <Link href="/imoveis" className="btn-primary mt-8">Ver imóveis</Link>
      </div>
    );
  }

  return (
    <div className="container-page max-w-3xl py-10">
      <h1 className="text-2xl font-bold tracking-tight text-slate-900 md:text-3xl">Anuncie seu imóvel de graça</h1>
      <p className="mt-2 text-slate-600">
        É proprietário? Publique seu imóvel direto aqui, sem imobiliária. Os anúncios passam por moderação antes de
        aparecer no site e os interessados falam com você pelo WhatsApp.
      </p>

      <form onSubmit={submit} className="mt-8 space-y-8">
        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-900">O imóvel</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Finalidade *">
              <select name="business_type" required className="input" defaultValue="sale">
                <option value="sale">Venda</option>
                <option value="rent">Aluguel</option>
              </select>
            </Field>
            <Field label="Tipo *">
              <select name="property_type" required className="input" defaultValue="casa">
                {Object.entries(TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Título *" hint="Ex.: Casa 3 quartos com piscina no Jardim Aurélio Bernardi">
            <input name="title" required minLength={5} maxLength={200} className="input" />
          </Field>
          <Field label="Descrição">
            <textarea name="description" rows={5} maxLength={5000} className="input" placeholder="Conte os detalhes: acabamento, reformas, documentação, aceita financiamento…" />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Preço (R$)" hint="Para aluguel, valor mensal. Deixe vazio para “sob consulta”.">
              <input name="price" inputMode="decimal" className="input" placeholder="350.000" />
            </Field>
            <Field label="Cidade *">
              <input name="city" required defaultValue="Ji-Paraná" maxLength={100} className="input" />
            </Field>
            <Field label="Bairro">
              <input name="neighborhood" maxLength={255} className="input" />
            </Field>
            <Field label="Endereço (opcional)" hint="Pode ser só a rua ou um ponto de referência.">
              <input name="address_text" maxLength={500} className="input" />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Field label="Quartos"><input name="bedrooms" type="number" min={0} max={50} className="input" /></Field>
            <Field label="Suítes"><input name="suites" type="number" min={0} max={50} className="input" /></Field>
            <Field label="Banheiros"><input name="bathrooms" type="number" min={0} max={50} className="input" /></Field>
            <Field label="Vagas"><input name="garage_spaces" type="number" min={0} max={50} className="input" /></Field>
            <Field label="Área construída (m²)"><input name="built_area" inputMode="decimal" className="input" /></Field>
            <Field label="Área do terreno (m²)"><input name="land_area" inputMode="decimal" className="input" /></Field>
          </div>
        </section>

        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-900">Fotos</h2>
          <input type="file" accept="image/jpeg,image/png,image/webp" multiple
            onChange={(e) => setPhotos(Array.from(e.target.files || []).slice(0, MAX_PHOTOS))}
            className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-brand-50 file:px-4 file:py-2 file:font-semibold file:text-brand-700" />
          <p className="text-xs text-slate-400">Até {MAX_PHOTOS} fotos (JPG, PNG ou WEBP, até 6 MB cada). A primeira vira a capa.</p>
          {photos.length > 0 && (
            <div className="grid grid-cols-4 gap-2">
              {photos.map((p, i) => (
                // eslint-disable-next-line @next/next/no-img-element
                <img key={i} src={URL.createObjectURL(p)} alt="" className="aspect-square w-full rounded-lg object-cover" />
              ))}
            </div>
          )}
        </section>

        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-900">Seu contato</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Nome *"><input name="contact_name" required minLength={2} maxLength={120} className="input" /></Field>
            <Field label="WhatsApp com DDD *" hint="Aparece no anúncio para os interessados.">
              <input name="contact_phone" required inputMode="tel" placeholder="(69) 99999-9999" className="input" />
            </Field>
            <Field label="E-mail (opcional, não é publicado)"><input name="contact_email" type="email" className="input" /></Field>
          </div>
          <input type="text" name="website" tabIndex={-1} autoComplete="off" className="hidden" aria-hidden="true" />
          <label className="flex items-start gap-2 text-sm text-slate-600">
            <input type="checkbox" name="accept_terms" required className="mt-1" />
            Sou o proprietário (ou responsável) por este imóvel e autorizo a publicação destas informações e do meu WhatsApp.
          </label>
        </section>

        {error && <p className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p>}
        <button type="submit" disabled={state === "sending"} className="btn-primary w-full sm:w-auto">
          {state === "sending" ? "Enviando…" : "Enviar anúncio para aprovação"}
        </button>
      </form>
    </div>
  );
}

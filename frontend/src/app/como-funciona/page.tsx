import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Como funciona",
  description:
    "Como reunimos os anúncios das imobiliárias de Ji-Paraná num só lugar: coleta respeitando o robots.txt, padronização dos dados e atualização automática.",
  alternates: { canonical: "/como-funciona" },
};

const STEPS = [
  ["Coleta educada", "Várias vezes por dia lemos as páginas públicas de cada imobiliária de Ji-Paraná. Respeitamos o robots.txt (inclusive Crawl-delay), espaçamos as requisições e usamos as listagens/sitemaps sempre que possível para fazer poucas requisições."],
  ["Padronização", "Cada site tem um formato diferente. Convertemos preço, tipo, bairro, quartos, vagas e área para um padrão único e removemos anúncios duplicados."],
  ["Atualização", "Imóveis que deixam de aparecer na imobiliária são retirados automaticamente; novos aparecem marcados como “Novo”."],
  ["Você decide", "Filtre por preço, bairro, tipo e quartos e abra o anúncio original para falar direto com a imobiliária."],
];

export default function ComoFunciona() {
  return (
    <div className="container-page max-w-3xl py-12">
      <h1 className="text-3xl font-bold tracking-tight text-slate-900">Como funciona</h1>
      <p className="mt-3 text-slate-600">Um agregador independente: não somos imobiliária e não intermediamos negócios.</p>
      <ol className="mt-8 space-y-4">
        {STEPS.map(([t, d], i) => (
          <li key={t} className="flex gap-4 rounded-2xl border border-slate-200 bg-white p-5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-600 font-bold text-white">{i + 1}</span>
            <div><p className="font-semibold text-slate-900">{t}</p><p className="mt-1 text-sm text-slate-600">{d}</p></div>
          </li>
        ))}
      </ol>
      <Link href="/imoveis" className="btn-primary mt-8">Ver imóveis</Link>
    </div>
  );
}

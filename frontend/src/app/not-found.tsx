import Link from "next/link";

// o Next já marca a resposta 404 como noindex
export const metadata = { title: "Página não encontrada" };

export default function NotFound() {
  return (
    <div className="container-page flex flex-col items-center py-20 text-center">
      <p className="text-sm font-semibold uppercase tracking-wider text-brand-700">Erro 404</p>
      <h1 className="mt-2 text-2xl font-bold text-slate-900 md:text-3xl">Imóvel ou página não encontrado</h1>
      <p className="mt-3 max-w-md text-slate-600">
        O anúncio pode ter saído do ar ou o endereço está errado. Veja os imóveis disponíveis agora em Ji-Paraná e região.
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link href="/imoveis" className="btn-primary">Ver todos os imóveis</Link>
        <Link href="/" className="btn-secondary">Página inicial</Link>
      </div>
    </div>
  );
}

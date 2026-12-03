import Link from "next/link";
import SupportButton from "./SupportButton";

export default function Footer() {
  return (
    <footer className="mt-16 border-t border-slate-200 bg-slate-50">
      <div className="container-page flex flex-col gap-4 py-8 text-sm text-slate-500 md:flex-row md:items-center md:justify-between">
        <p>
          <span className="font-semibold text-slate-700">Imóveis Ji-Paraná</span> — agregador de anúncios públicos das
          imobiliárias da cidade. Preços e disponibilidade são das imobiliárias: confirme sempre no anúncio original.
        </p>
        <div className="flex flex-wrap gap-4">
          <Link href="/imobiliarias" className="hover:text-slate-800">Imobiliárias</Link>
          <Link href="/anunciar" className="hover:text-slate-800">Anuncie grátis</Link>
          <Link href="/como-funciona" className="hover:text-slate-800">Como funciona</Link>
          <SupportButton variant="link" />
        </div>
      </div>
    </footer>
  );
}

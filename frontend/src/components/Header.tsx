"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { CloseIcon, HomeIcon, MenuIcon } from "./Icons";
import SupportButton from "./SupportButton";

const NAV = [
  { href: "/imoveis?business_type=sale", label: "Comprar", match: (p: string, q: string) => p === "/imoveis" && q.includes("business_type=sale") },
  { href: "/imoveis?business_type=rent", label: "Alugar", match: (p: string, q: string) => p === "/imoveis" && q.includes("business_type=rent") },
  { href: "/imoveis?ordering=newest", label: "Novidades", match: (p: string, q: string) => p === "/imoveis" && q.includes("ordering=newest") },
  { href: "/imobiliarias", label: "Imobiliárias", match: (p: string) => p.startsWith("/imobiliarias") },
  { href: "/anunciar", label: "Anunciar", match: (p: string) => p.startsWith("/anunciar") },
  { href: "/como-funciona", label: "Como funciona", match: (p: string) => p.startsWith("/como-funciona") },
];

function NavLinks({ onClick }: { onClick?: () => void }) {
  const pathname = usePathname();
  const q = useSearchParams().toString();
  return (
    <>
      {NAV.map((n) => {
        const active = n.match(pathname, q);
        return (
          <Link key={n.href} href={n.href} onClick={onClick}
            className={`rounded-full px-3.5 py-2 text-sm font-medium transition ${
              active ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"}`}>
            {n.label}
          </Link>
        );
      })}
    </>
  );
}

export default function Header() {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/85 backdrop-blur">
      <div className="container-page flex h-16 items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-brand-500 to-emerald-700 text-white shadow-sm">
            <HomeIcon className="h-5 w-5" />
          </span>
          <span className="leading-tight">
            <span className="block text-[15px] font-bold tracking-tight text-slate-900">Imóveis Ji-Paraná</span>
            <span className="block text-[11px] font-medium text-slate-500">todas as imobiliárias num só lugar</span>
          </span>
        </Link>
        <nav className="hidden items-center gap-1 md:flex">
          <Suspense fallback={null}><NavLinks /></Suspense>
          <SupportButton className="ml-2" />
        </nav>
        <button className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 md:hidden" onClick={() => setOpen(!open)}
          aria-label="Abrir menu">
          {open ? <CloseIcon className="h-6 w-6" /> : <MenuIcon className="h-6 w-6" />}
        </button>
      </div>
      {open && (
        <nav className="container-page flex flex-col gap-1 border-t border-slate-100 pb-4 pt-2 md:hidden">
          <Suspense fallback={null}><NavLinks onClick={() => setOpen(false)} /></Suspense>
          <SupportButton className="mt-2 self-start" />
        </nav>
      )}
    </header>
  );
}

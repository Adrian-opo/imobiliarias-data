"use client";

import { useSiteConfig } from "@/hooks/useSiteConfig";

/** Botão "Apoie o projeto" (LivePix). Some quando LIVEPIX_URL não está configurada na API. */
export default function SupportButton({ variant = "pill", className = "" }: { variant?: "pill" | "link" | "card"; className?: string }) {
  const cfg = useSiteConfig();
  const url = cfg?.livepix_url;
  if (!url) return null;
  if (variant === "link") {
    return <a href={url} target="_blank" rel="noopener noreferrer" className={`hover:text-slate-800 ${className}`}>Apoie o projeto ☕</a>;
  }
  if (variant === "card") {
    return (
      <div className={`rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm ${className}`}>
        <p className="font-semibold text-amber-900">Gostou do site?</p>
        <p className="mt-1 text-amber-800">Ele é gratuito e feito por uma pessoa só. Um Pix de qualquer valor ajuda a manter o servidor no ar.</p>
        <a href={url} target="_blank" rel="noopener noreferrer"
          className="mt-3 inline-flex items-center gap-2 rounded-lg bg-amber-500 px-4 py-2 font-semibold text-white hover:bg-amber-600">
          ☕ Apoie o projeto
        </a>
      </div>
    );
  }
  return (
    <a href={url} target="_blank" rel="noopener noreferrer"
      className={`inline-flex items-center gap-1.5 rounded-full bg-amber-500 px-3.5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-amber-600 ${className}`}>
      ☕ Apoie o projeto
    </a>
  );
}

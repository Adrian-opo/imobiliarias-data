"use client";

import { useState } from "react";
import { HomeIcon } from "./Icons";

/** <img> com lazy-load, sem referrer (alguns CDNs bloqueiam hotlink) e fallback. */
export default function PropertyImage({ src, alt, className = "", eager = false }: {
  src: string | null | undefined; alt: string; className?: string; eager?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) {
    return (
      <div className={`flex flex-col items-center justify-center gap-1 bg-gradient-to-br from-slate-100 to-slate-200 text-slate-400 ${className}`}>
        <HomeIcon className="h-10 w-10" />
        <span className="text-xs font-medium">Sem foto</span>
      </div>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={src} alt={alt} loading={eager ? "eager" : "lazy"} decoding="async" referrerPolicy="no-referrer"
      onError={() => setFailed(true)} className={`object-cover ${className}`} />
  );
}

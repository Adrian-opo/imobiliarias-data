import { ChevronLeft, ChevronRight } from "./Icons";

export default function Pagination({ page, totalPages, onChange }: { page: number; totalPages: number; onChange: (p: number) => void }) {
  if (totalPages <= 1) return null;
  const pages: (number | "…")[] = [];
  const add = (n: number) => { if (!pages.includes(n)) pages.push(n); };
  add(1);
  if (page > 3) pages.push("…");
  for (let n = Math.max(2, page - 1); n <= Math.min(totalPages - 1, page + 1); n++) add(n);
  if (page < totalPages - 2) pages.push("…");
  add(totalPages);
  const btn = "grid h-10 min-w-10 place-items-center rounded-xl px-3 text-sm font-semibold transition";
  return (
    <nav className="mt-10 flex items-center justify-center gap-1.5" aria-label="Paginação">
      <button className={`${btn} text-slate-600 hover:bg-slate-100 disabled:opacity-40`} disabled={page <= 1}
        onClick={() => onChange(page - 1)} aria-label="Página anterior"><ChevronLeft /></button>
      {pages.map((n, i) => n === "…" ? (
        <span key={`e${i}`} className="px-1 text-slate-400">…</span>
      ) : (
        <button key={n} onClick={() => onChange(n)}
          className={`${btn} ${n === page ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"}`}>{n}</button>
      ))}
      <button className={`${btn} text-slate-600 hover:bg-slate-100 disabled:opacity-40`} disabled={page >= totalPages}
        onClick={() => onChange(page + 1)} aria-label="Próxima página"><ChevronRight /></button>
    </nav>
  );
}

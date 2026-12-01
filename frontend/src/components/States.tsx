import Link from "next/link";

export function EmptyState({ title, message, action }: { title: string; message?: string; action?: { href: string; label: string } }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
      <p className="text-lg font-semibold text-slate-800">{title}</p>
      {message && <p className="mt-1 max-w-md text-sm text-slate-500">{message}</p>}
      {action && <Link href={action.href} className="btn-primary mt-5">{action.label}</Link>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-2xl border border-red-200 bg-red-50 px-6 py-10 text-center">
      <p className="font-semibold text-red-800">Algo deu errado</p>
      <p className="mt-1 text-sm text-red-700">{message}</p>
      {onRetry && <button onClick={onRetry} className="btn-secondary mt-4">Tentar novamente</button>}
    </div>
  );
}

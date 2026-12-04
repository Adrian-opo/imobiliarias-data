import type {
  Facets, Filters, Paginated, PropertyDetail, PropertyListItem, Source, Stats,
} from "@/types";

// NEXT_PUBLIC_API_URL vazio ("") = mesma origem: o Next faz proxy de /api/* para a API
// (ver API_PROXY_TARGET em next.config.js). Útil atrás de túnel/domínio público.
export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "") + "/api/v1";

export class ApiError extends Error {
  constructor(message: string, public status?: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), init?.timeoutMs ?? 15000);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: { Accept: "application/json", ...(init?.headers || {}) },
      cache: "no-store",
    });
    if (!res.ok) {
      let detail: string | undefined;
      try {
        const body = await res.json();
        detail = typeof body?.detail === "string" ? body.detail
          : Array.isArray(body?.detail) ? body.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join("; ") : undefined;
      } catch { /* corpo não-JSON */ }
      throw new ApiError(detail || (res.status === 404 ? "Não encontrado" : `Erro ${res.status} na API`), res.status);
    }
    if (res.status === 204) return null as T;
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if ((err as Error).name === "AbortError") throw new ApiError("A API demorou demais para responder");
    throw new ApiError("Não foi possível conectar à API. Ela está rodando?");
  } finally {
    clearTimeout(timer);
  }
}

export function toQuery(filters: Filters, extra: Record<string, string | number | undefined> = {}): string {
  const params = new URLSearchParams();
  Object.entries({ ...filters, ...extra }).forEach(([k, v]) => {
    if (v !== undefined && v !== null && `${v}`.trim() !== "") params.set(k, `${v}`);
  });
  const s = params.toString();
  return s ? `?${s}` : "";
}

export interface SiteConfig { livepix_url: string | null; alerts_enabled: boolean }

export interface ManagedAlert {
  id: string; label: string; filters: Record<string, string | number | boolean>; confirmed: boolean; active: boolean;
  created_at: string; last_sent_at: string | null; sent_count: number;
}
export interface ManageData { email: string; max_alerts: number; alerts: ManagedAlert[] }

/** Filtros que podem ser salvos num alerta (iguais aos do backend). */
export const ALERT_KEYS = [
  "business_type", "property_type", "neighborhood", "city", "min_price", "max_price", "min_area",
  "bedrooms", "bathrooms", "garage_spaces", "source_id", "search", "with_price", "with_photos",
] as const;

export function alertFilters(f: Filters): Record<string, string> {
  const out: Record<string, string> = {};
  ALERT_KEYS.forEach((k) => { const v = f[k]; if (v !== undefined && `${v}`.trim() !== "") out[k] = `${v}`; });
  return out;
}

export interface OwnerListing {
  id: string; status: string; business_type: string; property_type: string; title: string;
  description: string | null; price: number | null; city: string; neighborhood: string | null;
  address_text: string | null; bedrooms: number | null; suites: number | null; bathrooms: number | null;
  garage_spaces: number | null; built_area: number | null; land_area: number | null;
  contact_name: string; contact_phone: string; contact_email: string | null; images: string[];
  review_note: string | null; property_id: string | null; created_at: string; reviewed_at: string | null;
}

const json = (body: unknown): RequestInit => ({
  method: "POST", body: JSON.stringify(body), headers: { "Content-Type": "application/json" },
});
const manage = (token: string, init: RequestInit = {}): RequestInit => ({
  ...init, headers: { ...(init.headers || {}), "X-Manage-Token": token },
});
const admin = (token: string, init: RequestInit = {}): RequestInit => ({
  ...init, headers: { ...(init.headers || {}), "X-Admin-Token": token },
});

export const api = {
  siteConfig: () => request<SiteConfig>("/site-config"),
  createAlert: (email: string, filters: Record<string, string>, website = "") =>
    request<{ status: string }>("/alerts", json({ email, filters, website })),
  confirmAlert: (token: string) =>
    request<{ status: string; label: string; email: string; manage_token?: string }>("/alerts/confirm", json({ token })),
  unsubscribeAlert: (token: string) =>
    request<{ status: string; label: string; manage_token?: string }>("/alerts/unsubscribe", json({ token })),
  // Gerenciar alertas pelo link mágico (token no cabeçalho, sem senha)
  manageLink: (email: string, website = "") => request<{ status: string }>("/alerts/manage/link", json({ email, website })),
  manageGet: (token: string) => request<ManageData>("/alerts/manage", manage(token)),
  manageCreate: (token: string, filters: Record<string, string>) =>
    request<ManagedAlert>("/alerts/manage/alerts", manage(token, json({ filters }))),
  manageEdit: (token: string, id: string, patch: { filters?: Record<string, string>; active?: boolean }) =>
    request<ManagedAlert>(`/alerts/manage/alerts/${encodeURIComponent(id)}`, manage(token, { ...json(patch), method: "PATCH" })),
  manageDelete: (token: string, id: string) =>
    request<null>(`/alerts/manage/alerts/${encodeURIComponent(id)}`, manage(token, { method: "DELETE" })),
  createOwnerListing: (form: FormData) =>
    request<{ status: string; id?: string }>("/owner-listings", { method: "POST", body: form, timeoutMs: 120000 }),
  adminListings: (token: string, status = "pending") =>
    request<OwnerListing[]>(`/admin/owner-listings?status=${encodeURIComponent(status)}`, admin(token)),
  adminAction: (token: string, id: string, action: "approve" | "reject" | "unpublish", note?: string) =>
    request<{ status: string; property_id?: string }>(`/admin/owner-listings/${id}/${action}`,
      admin(token, action === "reject" ? json({ note }) : { method: "POST" })),
  properties: (filters: Filters, pageSize = 24) =>
    request<Paginated<PropertyListItem>>(`/properties${toQuery(filters, { page_size: pageSize })}`),
  property: (id: string) => request<PropertyDetail>(`/properties/${encodeURIComponent(id)}`),
  stats: () => request<Stats>("/stats"),
  sources: () => request<Source[]>("/sources"),
  facets: (filters: Filters = {}) => {
    const { page, ordering, ...rest } = filters; // eslint-disable-line @typescript-eslint/no-unused-vars
    return request<Facets>(`/facets${toQuery(rest)}`);
  },
};

// ---------------------------------------------------------------- formatação
const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });

export function formatPrice(price: number | null | undefined, business?: string): string {
  if (!price || price <= 0) return "Preço sob consulta";
  return brl.format(price) + (business === "rent" ? "/mês" : "");
}

export function formatCompactPrice(value: number): string {
  if (value >= 1_000_000) return `R$ ${(value / 1_000_000).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} mi`;
  if (value >= 1_000) return `R$ ${Math.round(value / 1_000)} mil`;
  return brl.format(value);
}

export function formatArea(p: { built_area?: number | null; total_area?: number | null; land_area?: number | null }): string | null {
  const a = p.built_area || p.total_area || p.land_area;
  if (!a) return null;
  if (a >= 10000) return `${(a / 10000).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} ha`;
  return `${a.toLocaleString("pt-BR", { maximumFractionDigits: 0 })} m²`;
}

export function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const h = Math.floor(diff / 3_600_000);
  if (h < 1) return "agora há pouco";
  if (h < 24) return `há ${h}h`;
  const d = Math.floor(h / 24);
  if (d === 1) return "ontem";
  if (d < 30) return `há ${d} dias`;
  return new Date(dateStr).toLocaleDateString("pt-BR");
}

export function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export const TYPE_LABELS: Record<string, string> = {
  casa: "Casa",
  apartamento: "Apartamento",
  terreno: "Terreno",
  sobrado: "Sobrado",
  comercial: "Comercial",
  sala: "Sala",
  barracao: "Barracão",
  chacara: "Chácara",
  sitio: "Sítio",
  fazenda: "Fazenda",
  outro: "Outro",
};

export const BUSINESS_LABELS: Record<string, string> = { sale: "Venda", rent: "Aluguel" };

export const SORT_OPTIONS = [
  { value: "relevance", label: "Relevância" },
  { value: "newest", label: "Mais recentes" },
  { value: "price_asc", label: "Menor preço" },
  { value: "price_desc", label: "Maior preço" },
  { value: "area_desc", label: "Maior área" },
];

export const PRICE_PRESETS: Record<string, { label: string; min?: number; max?: number }[]> = {
  sale: [
    { label: "Até 200 mil", max: 200000 },
    { label: "200–400 mil", min: 200000, max: 400000 },
    { label: "400–800 mil", min: 400000, max: 800000 },
    { label: "Acima de 800 mil", min: 800000 },
  ],
  rent: [
    { label: "Até R$ 1.000", max: 1000 },
    { label: "R$ 1.000–2.000", min: 1000, max: 2000 },
    { label: "R$ 2.000–4.000", min: 2000, max: 4000 },
    { label: "Acima de R$ 4.000", min: 4000 },
  ],
};

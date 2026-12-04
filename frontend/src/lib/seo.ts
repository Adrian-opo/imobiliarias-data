import type { PropertyDetail } from "@/types";
import { BUSINESS_LABELS, TYPE_LABELS, formatPrice } from "@/services/api";

/** Endereço público do site (canônicas, sitemap, Open Graph). */
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL || "https://imoveis.adrianx.dev").replace(/\/$/, "");
export const SITE_NAME = "Imóveis Ji-Paraná";

/**
 * API vista do servidor do Next (renderização no servidor, sitemap).
 * Na VPS é http://api:8000 (rede do docker compose); localmente, a API do dev.
 */
const SERVER_API = (
  process.env.API_INTERNAL_URL || process.env.API_PROXY_TARGET || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/$/, "") + "/api/v1";

export class NotFoundError extends Error {}

export async function serverGet<T>(path: string, revalidate = 300): Promise<T> {
  const res = await fetch(`${SERVER_API}${path}`, {
    headers: { Accept: "application/json" },
    next: { revalidate },
  });
  if (res.status === 404) throw new NotFoundError(path);
  if (!res.ok) throw new Error(`API ${res.status} em ${path}`);
  return (await res.json()) as T;
}

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Busca o imóvel no servidor; null quando não existe (ou o id nem é um UUID). */
export async function getPropertyServer(id: string): Promise<PropertyDetail | null> {
  if (!UUID_RE.test(id)) return null;
  try {
    return await serverGet<PropertyDetail>(`/properties/${encodeURIComponent(id)}`, 300);
  } catch (e) {
    if (e instanceof NotFoundError) return null;
    throw e;
  }
}

export function absoluteUrl(path: string): string {
  if (/^https?:\/\//.test(path)) return path;
  return `${SITE_URL}${path.startsWith("/") ? "" : "/"}${path}`;
}

function clip(text: string, max: number): string {
  const t = text.replace(/\s+/g, " ").trim();
  return t.length <= max ? t : t.slice(0, max - 1).replace(/\s+\S*$/, "") + "…";
}

/** "Casa para alugar com 2 quartos — Nova Brasília, Ji-Paraná" */
export function propertyTitle(p: PropertyDetail): string {
  const type = TYPE_LABELS[p.property_type] || "Imóvel";
  const action = p.business_type === "rent" ? "para alugar" : "à venda";
  const rooms = p.bedrooms ? ` com ${p.bedrooms} quarto${p.bedrooms > 1 ? "s" : ""}` : "";
  const place = [p.neighborhood, p.city].filter(Boolean).join(", ");
  return `${type} ${action}${rooms}${place ? ` — ${place}` : ""}`;
}

export function propertyDescription(p: PropertyDetail): string {
  const bits = [
    `${TYPE_LABELS[p.property_type] || "Imóvel"} para ${p.business_type === "rent" ? "alugar" : "comprar"}`,
    p.neighborhood ? `no bairro ${p.neighborhood}` : null,
    p.city ? `em ${p.city}` : null,
  ].filter(Boolean).join(" ");
  const price = p.price ? formatPrice(p.price, p.business_type) : "preço sob consulta";
  const feats = [
    p.bedrooms ? `${p.bedrooms} quarto${p.bedrooms > 1 ? "s" : ""}` : null,
    p.bathrooms ? `${p.bathrooms} banheiro${p.bathrooms > 1 ? "s" : ""}` : null,
    p.garage_spaces ? `${p.garage_spaces} vaga${p.garage_spaces > 1 ? "s" : ""}` : null,
    p.built_area || p.total_area ? `${Math.round(Number(p.built_area || p.total_area))} m²` : null,
  ].filter(Boolean).join(", ");
  const head = `${bits}: ${price}${feats ? ` · ${feats}` : ""}.`;
  const desc = p.description ? ` ${p.description}` : p.source ? ` Anunciado por ${p.source.name}.` : "";
  return clip(head + desc, 160);
}

const SCHEMA_TYPE: Record<string, string> = {
  casa: "House", sobrado: "House", apartamento: "Apartment", chacara: "House", sitio: "House",
  fazenda: "Place", terreno: "Place", comercial: "Place", sala: "Place", barracao: "Place", outro: "Place",
};

/** Dados estruturados schema.org (RealEstateListing + Offer + o imóvel em si). */
export function propertyJsonLd(p: PropertyDetail) {
  const url = absoluteUrl(`/imoveis/${p.id}`);
  const area = p.built_area || p.total_area || p.land_area;
  const item: Record<string, unknown> = {
    "@type": SCHEMA_TYPE[p.property_type] || "Place",
    name: p.title || propertyTitle(p),
    address: {
      "@type": "PostalAddress",
      ...(p.address_text ? { streetAddress: p.address_text } : {}),
      ...(p.neighborhood ? { addressNeighborhood: p.neighborhood } : {}),
      addressLocality: p.city,
      addressRegion: p.state || "RO",
      addressCountry: "BR",
    },
  };
  if (item["@type"] !== "Place") {
    if (p.bedrooms) item.numberOfBedrooms = p.bedrooms;
    if (p.bathrooms) item.numberOfBathroomsTotal = p.bathrooms;
  }
  if (area) item.floorSize = { "@type": "QuantitativeValue", value: Number(area), unitCode: "MTK" };
  // addressNeighborhood não existe no schema.org: vira parte do streetAddress
  const addr = item.address as Record<string, unknown>;
  if (addr.addressNeighborhood) {
    addr.streetAddress = [addr.streetAddress, `Bairro ${addr.addressNeighborhood}`].filter(Boolean).join(", ");
    delete addr.addressNeighborhood;
  }

  const ld: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "RealEstateListing",
    "@id": url,
    url,
    name: propertyTitle(p),
    description: propertyDescription(p),
    datePosted: p.published_at_source || p.first_seen_at,
    dateModified: p.updated_at || p.last_seen_at,
    image: p.images.slice(0, 10).map((im) => absoluteUrl(im.url)),
    about: item,
    offers: {
      "@type": "Offer",
      url,
      businessFunction: p.business_type === "rent" ? "http://purl.org/goodrelations/v1#LeaseOut" : "http://purl.org/goodrelations/v1#Sell",
      priceCurrency: "BRL",
      ...(p.price ? { price: Number(p.price) } : {}),
      availability: p.status === "active" ? "https://schema.org/InStock" : "https://schema.org/SoldOut",
      ...(p.source ? { seller: { "@type": "RealEstateAgent", name: p.source.name, ...(p.source.platform !== "Direto" ? { url: p.source.base_url } : {}) } } : {}),
    },
  };
  if (!(ld.image as string[]).length) delete ld.image;

  const breadcrumb = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "Imóveis", item: absoluteUrl("/imoveis") },
      { "@type": "ListItem", position: 2, name: BUSINESS_LABELS[p.business_type], item: absoluteUrl(`/imoveis?business_type=${p.business_type}`) },
      { "@type": "ListItem", position: 3, name: propertyTitle(p), item: url },
    ],
  };
  return [ld, breadcrumb];
}

/** JSON seguro dentro de <script> (evita fechar a tag com "</script>"). */
export function jsonLdString(data: unknown): string {
  return JSON.stringify(data).replace(/</g, "\\u003c");
}

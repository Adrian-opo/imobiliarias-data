import type { MetadataRoute } from "next";
import { SITE_URL, serverGet } from "@/lib/seo";

// Gerado na hora (a lista da API fica em cache por 1 h): nunca congela no build,
// quando a API ainda não está acessível.
export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const now = new Date();
  const pages: MetadataRoute.Sitemap = [
    { url: `${SITE_URL}/`, lastModified: now, changeFrequency: "daily", priority: 1 },
    { url: `${SITE_URL}/imoveis`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
    { url: `${SITE_URL}/imoveis?business_type=rent`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${SITE_URL}/imoveis?business_type=sale`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${SITE_URL}/imobiliarias`, changeFrequency: "weekly", priority: 0.5 },
    { url: `${SITE_URL}/anunciar`, changeFrequency: "monthly", priority: 0.5 },
    { url: `${SITE_URL}/como-funciona`, changeFrequency: "monthly", priority: 0.3 },
  ];
  let items: { id: string; lastmod: string | null }[] = [];
  try {
    items = await serverGet("/sitemap/properties", 3600);
  } catch {
    // API fora do ar: devolve ao menos as páginas fixas (o Google tenta de novo depois)
  }
  return pages.concat(
    items.map((it) => ({
      url: `${SITE_URL}/imoveis/${it.id}`,
      lastModified: it.lastmod ? new Date(it.lastmod) : undefined,
      changeFrequency: "weekly" as const,
      priority: 0.7,
    })),
  );
}

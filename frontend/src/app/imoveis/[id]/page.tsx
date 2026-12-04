import type { Metadata } from "next";
import { notFound } from "next/navigation";
import PropertyView from "./PropertyView";
import { absoluteUrl, getPropertyServer, jsonLdString, propertyDescription, propertyJsonLd, propertyTitle } from "@/lib/seo";

// Renderizado no servidor (HTML completo para o Google), com cache de 5 min.
export const revalidate = 300;

type Props = { params: { id: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const p = await getPropertyServer(params.id);
  if (!p) return { title: "Imóvel não encontrado" };

  const title = propertyTitle(p);
  const description = propertyDescription(p);
  const path = `/imoveis/${p.id}`;
  const images = p.images.slice(0, 4).map((im) => ({ url: absoluteUrl(im.url), alt: p.title || title }));
  return {
    title,
    description,
    alternates: { canonical: path },
    // anúncio que saiu do ar continua acessível pelo link, mas fora do Google
    robots: p.status === "active" ? undefined : { index: false, follow: true },
    openGraph: {
      type: "website",
      url: path,
      title,
      description,
      images,
    },
    twitter: {
      card: images.length ? "summary_large_image" : "summary",
      title,
      description,
      images: images.map((i) => i.url),
    },
  };
}

export default async function PropertyPage({ params }: Props) {
  const p = await getPropertyServer(params.id);
  if (!p) notFound();
  return (
    <>
      {propertyJsonLd(p).map((ld, i) => (
        <script key={i} type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLdString(ld) }} />
      ))}
      <PropertyView p={p} />
    </>
  );
}

import type { Metadata } from "next";
import HomeClient from "./HomeClient";
import { SITE_NAME, SITE_URL, jsonLdString } from "@/lib/seo";

export const metadata: Metadata = {
  title: { absolute: "Imóveis Ji-Paraná — todas as imobiliárias num só lugar" },
  description:
    "Casas, apartamentos, terrenos e salas para comprar ou alugar em Ji-Paraná e região, com os anúncios de várias imobiliárias reunidos num só lugar e atualizados todo dia.",
  alternates: { canonical: "/" },
};

const websiteLd = {
  "@context": "https://schema.org",
  "@type": "WebSite",
  name: SITE_NAME,
  url: `${SITE_URL}/`,
  inLanguage: "pt-BR",
  potentialAction: {
    "@type": "SearchAction",
    target: { "@type": "EntryPoint", urlTemplate: `${SITE_URL}/imoveis?search={search_term_string}` },
    "query-input": "required name=search_term_string",
  },
};

export default function HomePage() {
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLdString(websiteLd) }} />
      <HomeClient />
    </>
  );
}

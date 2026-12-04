import type { Metadata } from "next";
import ImoveisClient from "./ImoveisClient";
import { TYPE_LABELS } from "@/services/api";

type Props = { searchParams: Record<string, string | string[] | undefined> };

const PLURAL: Record<string, string> = {
  casa: "Casas", apartamento: "Apartamentos", terreno: "Terrenos", sobrado: "Sobrados", comercial: "Imóveis comerciais",
  sala: "Salas", barracao: "Barracões", chacara: "Chácaras", sitio: "Sítios", fazenda: "Fazendas", outro: "Imóveis",
};

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) || "";

export function generateMetadata({ searchParams }: Props): Metadata {
  const business = one(searchParams.business_type);
  const type = one(searchParams.property_type);
  const b = business === "rent" || business === "sale" ? business : "";
  const t = type && TYPE_LABELS[type] && !type.includes(",") ? type : "";

  const what = t ? PLURAL[t] : "Imóveis";
  const action = b === "rent" ? "para alugar" : b === "sale" ? "à venda" : "à venda e para alugar";
  const title = `${what} ${action} em Ji-Paraná e região`;
  const description = `${what} ${action} em Ji-Paraná (RO) e cidades vizinhas: anúncios de várias imobiliárias num só lugar, com filtros por preço, bairro, quartos e área.`;

  const canon = new URLSearchParams();
  if (b) canon.set("business_type", b);
  if (t) canon.set("property_type", t);
  const canonical = `/imoveis${canon.toString() ? `?${canon}` : ""}`;

  // Combinações de filtros (preço, bairro, página…) não entram no Google: só as páginas principais.
  const extra = Object.keys(searchParams).some((k) => !["business_type", "property_type"].includes(k))
    || (business && !b) || (type && !t);

  return {
    title,
    description,
    alternates: { canonical },
    robots: extra ? { index: false, follow: true } : undefined,
    openGraph: { type: "website", url: canonical, title, description },
  };
}

export default function ImoveisPage() {
  return <ImoveisClient />;
}

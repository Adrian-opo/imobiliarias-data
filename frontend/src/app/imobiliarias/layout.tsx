import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Imobiliárias de Ji-Paraná acompanhadas",
  description:
    "As imobiliárias de Ji-Paraná e região cujos anúncios reunimos aqui, com a quantidade de imóveis de cada uma e a data da última atualização.",
  alternates: { canonical: "/imobiliarias" },
  openGraph: { type: "website", url: "/imobiliarias", title: "Imobiliárias de Ji-Paraná acompanhadas" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}

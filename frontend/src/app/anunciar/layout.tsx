import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Anuncie seu imóvel de graça em Ji-Paraná",
  description:
    "É proprietário? Publique grátis sua casa, apartamento ou terreno para vender ou alugar em Ji-Paraná. Os interessados falam com você direto pelo WhatsApp.",
  alternates: { canonical: "/anunciar" },
  openGraph: { type: "website", url: "/anunciar", title: "Anuncie seu imóvel de graça em Ji-Paraná" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}

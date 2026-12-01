import type { Metadata } from "next";
import "./globals.css";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AnimatedFavicon from "@/components/AnimatedFavicon";

export const metadata: Metadata = {
  title: {
    default: "Imóveis Ji-Paraná — todas as imobiliárias num só lugar",
    template: "%s | Imóveis",
  },
  description:
    "Central de imóveis de Rondônia - Encontre o imóvel ideal. Imóveis de várias imobiliárias em um só lugar.",
  openGraph: {
    title: "Imóveis - Central de Imóveis",
    description:
      "Central de imóveis de Rondônia - Encontre o imóvel ideal.",
    locale: "pt_BR",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="pt-BR">
      <body className="flex min-h-screen flex-col bg-slate-50">
        <AnimatedFavicon />
        <Header />
        <main className="flex-1">{children}</main>
        <Footer />
      </body>
    </html>
  );
}

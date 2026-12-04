import type { Metadata } from "next";
import "./globals.css";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AnimatedFavicon from "@/components/AnimatedFavicon";
import { SITE_NAME, SITE_URL } from "@/lib/seo";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: "Imóveis Ji-Paraná — todas as imobiliárias num só lugar",
    template: "%s | Imóveis Ji-Paraná",
  },
  description:
    "Casas, apartamentos e terrenos para comprar ou alugar em Ji-Paraná e região: anúncios de várias imobiliárias num só lugar.",
  applicationName: SITE_NAME,
  openGraph: {
    siteName: SITE_NAME,
    title: "Imóveis Ji-Paraná — todas as imobiliárias num só lugar",
    description: "Casas, apartamentos e terrenos para comprar ou alugar em Ji-Paraná e região.",
    locale: "pt_BR",
    type: "website",
  },
  twitter: { card: "summary" },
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

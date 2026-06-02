"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { getStoredCitySlug } from "./CitySelector";

const CITY_NAMES: Record<string, string> = {
  "ji-parana": "Ji-Paraná",
  "ouro-preto-do-oeste": "Ouro Preto do Oeste",
};

export default function Footer() {
  const [citySlug, setCitySlug] = useState<string | null>(null);

  useEffect(() => {
    setCitySlug(getStoredCitySlug());
  }, []);

  const cityName = citySlug ? CITY_NAMES[citySlug] || citySlug : "Ji-Paraná";
  const logoAbbr = cityName
    .split(" ")
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <footer className="border-t border-gray-200 bg-gray-50">
      <div className="container-page py-12">
        <div className="grid grid-cols-1 gap-8 sm:grid-cols-2 lg:grid-cols-4">
          {/* Brand */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white text-xs font-bold">
                {logoAbbr}
              </div>
              <span className="text-base font-bold text-gray-900">
                Imóveis {cityName}
              </span>
            </div>
            <p className="text-sm text-gray-500 leading-relaxed">
              Central de imóveis de {cityName} - RO. Reunimos ofertas de
              diversas imobiliárias em um só lugar para facilitar sua busca.
            </p>
          </div>

          {/* Navegação */}
          <div>
            <h3 className="text-sm font-semibold text-gray-900 mb-3">
              Navegação
            </h3>
            <ul className="space-y-2">
              <li>
                <Link
                  href="/"
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Início
                </Link>
              </li>
              <li>
                <Link
                  href={citySlug ? `/imoveis?city=${citySlug}` : "/imoveis"}
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Imóveis
                </Link>
              </li>
              <li>
                <Link
                  href="/novos"
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Novos
                </Link>
              </li>
              <li>
                <Link
                  href="/como-funciona"
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Como funciona
                </Link>
              </li>
            </ul>
          </div>

          {/* Imóveis */}
          <div>
            <h3 className="text-sm font-semibold text-gray-900 mb-3">
              Imóveis
            </h3>
            <ul className="space-y-2">
              <li>
                <Link
                  href={citySlug ? `/imoveis?purpose=venda&city=${citySlug}` : "/imoveis?purpose=venda"}
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Comprar
                </Link>
              </li>
              <li>
                <Link
                  href={citySlug ? `/imoveis?purpose=aluguel&city=${citySlug}` : "/imoveis?purpose=aluguel"}
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Alugar
                </Link>
              </li>
              <li>
                <Link
                  href="/novos"
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Imóveis novos
                </Link>
              </li>
            </ul>
          </div>

          {/* Info */}
          <div>
            <h3 className="text-sm font-semibold text-gray-900 mb-3">
              Informações
            </h3>
            <ul className="space-y-2">
              <li>
                <Link
                  href="/como-funciona"
                  className="text-sm text-gray-500 hover:text-gray-900 transition-colors"
                >
                  Como funciona
                </Link>
              </li>
              <li className="text-sm text-gray-500">
                {cityName}, Rondônia
              </li>
              <li className="text-sm text-gray-500">
                Dados atualizados 2x ao dia
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 border-t border-gray-200 pt-6 text-center">
          <p className="text-xs text-gray-400">
            &copy; {new Date().getFullYear()} Imóveis {cityName}. Este site é
            um agregador de imóveis e não substitui o site oficial das
            imobiliárias. Preços e disponibilidade sujeitos a alterações.
          </p>
        </div>
      </div>
    </footer>
  );
}

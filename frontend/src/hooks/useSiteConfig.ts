"use client";

import { useEffect, useState } from "react";
import { api, type SiteConfig } from "@/services/api";

let cache: Promise<SiteConfig> | null = null;

/** Config pública lida em tempo de execução (LIVEPIX_URL, alertas ligados) — muda sem rebuild. */
export function useSiteConfig(): SiteConfig | null {
  const [cfg, setCfg] = useState<SiteConfig | null>(null);
  useEffect(() => {
    if (!cache) cache = api.siteConfig().catch(() => ({ livepix_url: null, alerts_enabled: false }));
    let alive = true;
    cache.then((c) => alive && setCfg(c));
    return () => { alive = false; };
  }, []);
  return cfg;
}

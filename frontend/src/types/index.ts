// Tipos alinhados ao contrato real da API FastAPI (/api/v1).

export type BusinessType = "sale" | "rent";

export type PropertyType =
  | "casa" | "apartamento" | "terreno" | "sobrado" | "comercial" | "sala"
  | "barracao" | "chacara" | "sitio" | "fazenda" | "outro";

export interface SourceSummary {
  id: string;
  name: string;
  base_url: string;
  platform: string;
  is_active: boolean;
}

export interface Source extends SourceSummary {
  created_at: string;
  property_count: number;
  last_scraped_at: string | null;
  last_run_status: string | null;
}

export interface PropertyListItem {
  id: string;
  source_id: string;
  source_property_id: string;
  source_url: string;
  business_type: BusinessType;
  property_type: PropertyType;
  title: string | null;
  price: number | null;
  condominium_fee: number | null;
  neighborhood: string | null;
  bedrooms: number | null;
  suites: number | null;
  bathrooms: number | null;
  garage_spaces: number | null;
  total_area: number | null;
  built_area: number | null;
  land_area: number | null;
  status: string;
  is_new: boolean;
  city: string;
  city_slug: string | null;
  first_seen_at: string;
  last_seen_at: string;
  thumbnail_url: string | null;
  images_count: number;
  source: SourceSummary | null;
}

export interface PropertyImage {
  id: string;
  url: string;
  position: number;
}

export interface PropertyDetail extends Omit<PropertyListItem, "thumbnail_url" | "images_count" | "city_slug"> {
  description: string | null;
  iptu: number | null;
  state: string;
  address_text: string | null;
  published_at_source: string | null;
  last_scraped_at: string;
  created_at: string;
  updated_at: string;
  images: PropertyImage[];
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Stats {
  total_properties: number;
  total_sources: number;
  by_type: Record<string, number>;
  by_neighborhood: Record<string, number>;
  by_business_type: Record<string, number>;
  by_source: Record<string, number>;
  with_price: number;
  with_photos: number;
  new_last_24h: number;
  new_last_3d: number;
  new_last_7_days: number;
  updated_at: string;
}

export interface Facets {
  types: Record<string, number>;
  business_types: Record<string, number>;
  cities: Record<string, number>;
  neighborhoods: { name: string; count: number }[];
  price_min: number | null;
  price_max: number | null;
}

/** Filtros da listagem — espelham os query params aceitos por /properties. */
export interface Filters {
  business_type?: string;
  property_type?: string; // lista separada por vírgula
  neighborhood?: string; // lista separada por vírgula
  city?: string;
  min_price?: string;
  max_price?: string;
  min_area?: string;
  bedrooms?: string;
  bathrooms?: string;
  garage_spaces?: string;
  source_id?: string;
  search?: string;
  is_new?: string;
  with_price?: string;
  with_photos?: string;
  ordering?: string;
  page?: string;
}

export type VerificationStatus = 'active' | 'expired' | 'unavailable' | 'unverified';

export interface PriceObservation {
  observation_id: number;
  product_id: string;
  brand_id: string;
  observed_price: number;
  original_price: number | null;
  currency: string;
  source_url: string;
  observed_at: string;
  in_stock: boolean;
  notes: string;
}

export interface OfferItem {
  offer_id: string;
  brand_id: string;
  product_id: string;
  brand_name: string;
  brand_slug: string;
  brand_website: string;
  brand_city: string;
  brand_state: string;
  latitude: number;
  longitude: number;
  craft_heritage: string;
  product_title: string;
  category: string;
  official_image_url: string;
  sku: string;
  original_price: number | null;
  sale_price: number | null;
  savings_amount: number;
  currency: string;
  discount_percentage: number;
  official_product_url: string;
  source_evidence_url: string;
  last_verified_at: string;
  expires_at: string | null;
  verification_status: VerificationStatus;
  promo_code: string | null;
  campaign_name: string | null;
  suspicious_flags: string[];
  is_flagged: boolean;
  is_genuine_drop: boolean;
  is_new_sale: boolean;
  is_significant_drop: boolean;
  price_drop_vs_median_pct: number | null;
  historical_median_price: number | null;
  historical_min_price: number | null;
  radar_score: number;
  verification_note: string;
  price_history?: PriceObservation[];
}

export interface BrandItem {
  brand_id: string;
  name: string;
  slug: string;
  official_website: string;
  category: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
  craft_heritage: string;
  total_tracked: number;
  active_verified_count: number;
}

export interface CategoryItem {
  name: string;
  total_count: number;
  active_count: number;
}

export interface ScanRun {
  scan_id: string;
  started_at: string;
  finished_at: string | null;
  status: 'running' | 'completed' | 'failed';
  mode: string;
  products_checked: number;
  active_offers_found: number;
  flagged_offers_count: number;
  errors_count: number;
  summary: string;
}

export interface RadarSummary {
  total_offers_tracked: number;
  active_verified_count: number;
  flagged_suspicious_count: number;
  expired_count: number;
  unavailable_count: number;
  unverified_count: number;
  avg_verified_discount_pct: number;
  combined_verified_savings_inr: number;
  new_sales_detected: number;
  significant_drops_detected: number;
  brands_tracked: number;
  latest_scan: ScanRun | null;
}

export interface GeoCluster {
  cluster_id: string;
  city: string;
  state: string;
  country: string;
  coordinates: {
    lat: number;
    lng: number;
  };
  active_offers_count: number;
  flagged_count: number;
  top_discount_pct: number;
  categories: string[];
  brands: string[];
  offers: Array<{
    offer_id: string;
    brand_id: string;
    brand_name: string;
    product_title: string;
    category: string;
    sale_price: number | null;
    original_price: number | null;
    currency: string;
    discount_percentage: number;
    verification_status: VerificationStatus;
    is_flagged: boolean;
    official_product_url: string;
  }>;
}

export interface MapReadyResponse {
  schema_version: string;
  region: string;
  total_clusters: number;
  clusters: GeoCluster[];
}

export interface InspectReport {
  url: string;
  reachable: boolean;
  access_restricted: boolean;
  status_code: number;
  from_cache?: boolean;
  verification_status: VerificationStatus;
  reason?: string;
  checked_at?: string;
  extracted: {
    title: string | null;
    currency: string;
    original_price: number | null;
    sale_price: number | null;
    discount_percentage: number;
    promo_code: string | null;
    campaign_name: string | null;
    expires_at: string | null;
    in_stock: boolean | null;
    extraction_method: string;
    stated_discount_pct: number | null;
  } | null;
}

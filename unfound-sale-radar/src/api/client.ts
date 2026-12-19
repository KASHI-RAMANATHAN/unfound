import type {
  BrandItem,
  CategoryItem,
  InspectReport,
  MapReadyResponse,
  OfferItem,
  RadarSummary,
  ScanRun,
} from '../types/radar';

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const errText = await res.text().catch(() => res.statusText);
    throw new Error(errText || `Request failed (${res.status})`);
  }
  return (await res.json()) as T;
}

export const radarApi = {
  listOffers(params?: {
    status?: string;
    category?: string;
    brand_id?: string;
    search?: string;
    flagged_only?: boolean;
    genuine_only?: boolean;
    sort?: string;
  }): Promise<{ count: number; offers: OfferItem[] }> {
    const qs = new URLSearchParams();
    if (params?.status && params.status !== 'all') qs.set('status', params.status);
    if (params?.category && params.category !== 'all') qs.set('category', params.category);
    if (params?.brand_id && params.brand_id !== 'all') qs.set('brand_id', params.brand_id);
    if (params?.search) qs.set('search', params.search);
    if (params?.flagged_only) qs.set('flagged_only', 'true');
    if (params?.genuine_only) qs.set('genuine_only', 'true');
    if (params?.sort) qs.set('sort', params.sort);
    const query = qs.toString();
    return fetchJson(`/api/offers${query ? `?${query}` : ''}`);
  },

  getOffer(offerId: string): Promise<OfferItem> {
    return fetchJson(`/api/offers/${encodeURIComponent(offerId)}`);
  },

  verifyOffer(offerId: string, forceLive = false): Promise<OfferItem> {
    return fetchJson(`/api/offers/${encodeURIComponent(offerId)}/verify`, {
      method: 'POST',
      body: JSON.stringify({ force_live: forceLive }),
    });
  },

  listBrands(): Promise<{ count: number; brands: BrandItem[] }> {
    return fetchJson('/api/brands');
  },

  listCategories(): Promise<{ count: number; categories: CategoryItem[] }> {
    return fetchJson('/api/categories');
  },

  getSummary(): Promise<RadarSummary> {
    return fetchJson('/api/radar/summary');
  },

  getMapReady(): Promise<MapReadyResponse> {
    return fetchJson('/api/radar/map-ready');
  },

  runScan(forceLive = false): Promise<{ scan: ScanRun }> {
    return fetchJson('/api/scans/run', {
      method: 'POST',
      body: JSON.stringify({ mode: 'manual', force_live: forceLive }),
    });
  },

  inspectUrl(url: string): Promise<InspectReport> {
    return fetchJson('/api/inspect-url', {
      method: 'POST',
      body: JSON.stringify({ url }),
    });
  },

  getOpenApiSpec(): Promise<Record<string, unknown>> {
    return fetchJson('/api/openapi.json');
  },
};

import type { ArchiveItem, ArchiveType } from '@/data/fixtures';

const API_BASE = ((import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1').replace(/\/+$/, '');
const TOKEN_KEY = 'unfound-token';

/* ============ Image permission & brand fallback ============ */

const BRAND_FALLBACK_COLOURS: Record<string, string> = {
  claymen: '#8B0000',
  nappa_dori: '#C0392B',
  jaywalking: '#2C3E50',
  nicobar: '#27AE60',
  freedom_tree: '#2980B9',
  daughter_earth: '#8E44AD',
  rubys_organics: '#E74C3C',
  suhani_pittie: '#F1C40F',
  default: '#2C3E50',
};

function brandFallbackColour(brandName: string | null | undefined): string {
  if (!brandName) return BRAND_FALLBACK_COLOURS.default;
  const lower = brandName.toLowerCase();
  if (lower.includes('claymen')) return BRAND_FALLBACK_COLOURS.claymen;
  if (lower.includes('nappa')) return BRAND_FALLBACK_COLOURS.nappa_dori;
  if (lower.includes('jaywalking')) return BRAND_FALLBACK_COLOURS.jaywalking;
  if (lower.includes('nicobar')) return BRAND_FALLBACK_COLOURS.nicobar;
  if (lower.includes('freedom')) return BRAND_FALLBACK_COLOURS.freedom_tree;
  if (lower.includes('daughter')) return BRAND_FALLBACK_COLOURS.daughter_earth;
  if (lower.includes('ruby')) return BRAND_FALLBACK_COLOURS.rubys_organics;
  if (lower.includes('suhani')) return BRAND_FALLBACK_COLOURS.suhani_pittie;
  return BRAND_FALLBACK_COLOURS.default;
}

/**
 * Only images with a verified display basis render the actual URL:
 *   - "permitted", "allowed", "attribution_required": reuse permission granted.
 *   - "source_display": copied from the brand's own published product page and shown
 *     with source tracking. Reuse rights are unresolved, not granted.
 * Unknown-permission images get a brand-coloured editorial fallback marker
 * (`__FALLBACK__<colour>__<id>__`).
 */
export function permittedImage(
  url: string | null | undefined,
  permission: string | null | undefined,
  brandName?: string | null | undefined
): string {
  if (
    permission === 'permitted' ||
    permission === 'allowed' ||
    permission === 'attribution_required' ||
    permission === 'source_display'
  ) {
    return url || '';
  }
  if (permission === 'unknown') {
    const colour = brandFallbackColour(brandName);
    let hash = 0;
    const urlForHash = url || '';
    for (let i = 0; i < urlForHash.length; i++) {
      hash = ((hash << 5) - hash + urlForHash.charCodeAt(i)) | 0;
    }
    const fallbackId = Math.abs(hash).toString(36).substring(0, 6);
    return `__FALLBACK__${colour}__${fallbackId}__`;
  }
  return '';
}

/* ============ Helpers ============ */

function uniqueStrings(...groups: (string[] | null | undefined)[]): string[] {
  const out: string[] = [];
  for (const group of groups) {
    for (const value of group ?? []) {
      if (value && !out.includes(value)) out.push(value);
    }
  }
  return out;
}

export function cityCode(city: string | null | undefined): string {
  if (!city) return 'INDIA';
  const trimmed = city.trim();
  const known: Record<string, string> = {
    Mumbai: 'MUM',
    Delhi: 'DEL',
    'New Delhi': 'DEL',
    Bengaluru: 'BLR',
    Bangalore: 'BLR',
    Chennai: 'MAA',
    Kolkata: 'CCU',
    Hyderabad: 'HYD',
    Pune: 'PNQ',
    Jaipur: 'JAI',
    Goa: 'GOA',
  };
  return known[trimmed] ?? trimmed.toUpperCase().slice(0, 3);
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null) {
  // A different identity must never read another session's cached responses.
  clearApiCache();
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;
  constructor(message: string, status: number, code = 'request_failed', details?: Record<string, unknown>) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export const AUTH_EXPIRED_EVENT = 'unfound:auth-expired';

function isAuthAttempt(path: string): boolean {
  return path.startsWith('/auth/login') || path.startsWith('/auth/register');
}

/* ============ GET dedupe + short-lived cache (QA-32) ============ */

const GET_CACHE_TTL_MS = 10_000;
const GET_CACHE_MAX_ENTRIES = 100;
const getResponseCache = new Map<string, { text: string; expiresAt: number }>();
const getInFlight = new Map<string, Promise<string>>();
let cacheGeneration = 0;

/** Drop every cached/in-flight GET. Called on mutations and token changes. */
export function clearApiCache(): void {
  cacheGeneration += 1;
  getResponseCache.clear();
  getInFlight.clear();
}

function parseText<T>(text: string): T {
  return (text ? JSON.parse(text) : undefined) as T;
}

async function fetchText(path: string, init: RequestInit, headers: Headers, token: string | null): Promise<string> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError('Network error. Check your connection and try again.', 0, 'network_error');
  }
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    let code = 'request_failed';
    let details: Record<string, unknown> | undefined;
    try {
      const data = (await resp.json()) as {
        detail?: string;
        message?: string;
        error?: { message?: string; code?: string; details?: Record<string, unknown> };
      };
      detail = data.error?.message || data.detail || data.message || detail;
      code = data.error?.code || code;
      details = data.error?.details;
      if (Array.isArray(data.detail)) detail = 'Invalid request. Check the fields and try again.';
    } catch {
      // ignore non-json error body
    }
    if (resp.status === 401 && !isAuthAttempt(path)) {
      // A rejected or expired token is never reused. Notify the app once so
      // it can clear user state without causing a redirect loop.
      if (token) {
        setStoredToken(null);
        window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
      }
    }
    throw new ApiError(detail, resp.status, code, details);
  }
  if (resp.status === 204) return '';
  return resp.text();
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || 'GET').toUpperCase();
  const headers = new Headers(init.headers);
  if (!headers.has('Accept')) headers.set('Accept', 'application/json');
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  const token = getStoredToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  // Only idempotent GET reads are deduped/cached. Mutations always hit the
  // network and invalidate cached reads so the next view sees fresh data.
  if (method !== 'GET' || init.signal) {
    if (method !== 'GET') clearApiCache();
    return parseText<T>(await fetchText(path, init, headers, token));
  }

  const key = `${path}\u0000${headers.get('Authorization') ?? ''}`;
  const cached = getResponseCache.get(key);
  if (cached) {
    if (cached.expiresAt > Date.now()) return parseText<T>(cached.text);
    getResponseCache.delete(key);
  }

  const generation = cacheGeneration;
  let pending = getInFlight.get(key);
  if (!pending) {
    const created = fetchText(path, init, headers, token);
    getInFlight.set(key, created);
    // A failed request must never stay registered as in-flight.
    created
      .catch(() => undefined)
      .finally(() => {
        if (getInFlight.get(key) === created) getInFlight.delete(key);
      });
    pending = created;
  }
  const text = await pending;
  if (text && generation === cacheGeneration) {
    if (getResponseCache.size >= GET_CACHE_MAX_ENTRIES) {
      const oldest = getResponseCache.keys().next().value;
      if (oldest !== undefined) getResponseCache.delete(oldest);
    }
    getResponseCache.set(key, { text, expiresAt: Date.now() + GET_CACHE_TTL_MS });
  }
  return parseText<T>(text);
}

function qs(params: Record<string, unknown>): string {
  const entries: string[] = [];
  for (const [k, v] of Object.entries(params)) {
    if (v === null || v === undefined || v === '') continue;
    if (Array.isArray(v)) {
      for (const item of v) {
        if (item !== null && item !== undefined && item !== '') {
          entries.push(`${encodeURIComponent(k)}=${encodeURIComponent(String(item))}`);
        }
      }
    } else {
      entries.push(`${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`);
    }
  }
  return entries.length ? `?${entries.join('&')}` : '';
}

/** True only for http(s) URLs. Never render javascript:, data: or protocol-relative links. */
export function safeExternalUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null;
    return parsed.toString();
  } catch {
    return null;
  }
}

/* ============ Backend DTOs ============ */

export interface BrandOut {
  id: string;
  name: string;
  slug: string;
  domain?: string | null;
  city?: string | null;
  region?: string | null;
  country: string;
  categories?: string[] | null;
  tags?: string[] | null;
  styles?: string[] | null;
  short_description?: string | null;
  description?: string | null;
  publication_status: string;
  official_url?: string | null;
  image_url?: string | null;
  image_permission_status: string;
  editorial_score?: number | null;
  evidence_quality?: number | null;
  last_checked_at?: string | null;
  published_at?: string | null;
}

export interface ProductOut {
  id: string;
  brand_id: string;
  name: string;
  slug: string;
  category?: string | null;
  description?: string | null;
  tags?: string[] | null;
  styles?: string[] | null;
  price_minor?: number | null;
  currency: string;
  availability?: string;
  official_url?: string | null;
  image_url?: string | null;
  image_permission_status: string;
  publication_status: string;
  last_checked_at?: string | null;
  published_at?: string | null;
}

export interface EventOut {
  id: string;
  title: string;
  slug: string;
  description?: string | null;
  organiser?: string | null;
  category?: string | null;
  tags?: string[] | null;
  venue?: string | null;
  address?: string | null;
  city?: string | null;
  region?: string | null;
  country: string;
  starts_at?: string | null;
  ends_at?: string | null;
  timezone: string;
  price_minor?: number | null;
  currency?: string;
  ticket_url?: string | null;
  source_url?: string | null;
  source_attribution?: string | null;
  image_url?: string | null;
  image_permission_status: string;
  is_cancelled: boolean;
  is_expired: boolean;
  publication_status: string;
  last_checked_at?: string | null;
  published_at?: string | null;
}

export interface SearchHit {
  entity_type: string;
  id: string;
  title: string;
  slug: string;
  subtitle?: string | null;
  city?: string | null;
  country?: string | null;
  categories?: string[] | null;
  tags?: string[] | null;
  price_minor?: number | null;
  currency?: string | null;
  image_url?: string | null;
  image_permission_status: string;
  score: number;
  brand_id?: string | null;
  starts_at?: string | null;
  ends_at?: string | null;
}

export interface SearchResponse {
  query: string;
  items: SearchHit[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  personalised: boolean;
  parsed: Record<string, unknown>;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface MeOut {
  id: string;
  email: string;
  display_name: string;
  role: string;
  email_verified: boolean;
}

export interface TokenOut {
  access_token: string;
  token_type: string;
  user_id: string;
  email: string;
  display_name: string;
  role: string;
  email_verified: boolean;
}

export interface CollectionItemOut {
  id: string;
  entity_type: string;
  entity_id: string;
  position: number;
  note?: string | null;
}

export interface CollectionOut {
  id: string;
  owner_id: string;
  title: string;
  slug: string;
  description?: string | null;
  visibility: string;
  share_slug?: string | null;
  items: CollectionItemOut[];
}

export interface SaveOut {
  id: string;
  entity_type: string;
  entity_id: string;
  note?: string | null;
}

export interface SubmissionOut {
  id: string;
  kind: string;
  status: string;
  title?: string | null;
}

/* ============ Data adapters ============ */

function slugifyBrandName(name: string | null | undefined): string {
  if (!name) return '';
  return name
    .toLowerCase()
    .replace(/\./g, '-')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
}

export function brandToItem(b: BrandOut): ArchiveItem {
  const categories = b.categories ?? [];
  const tags = uniqueStrings(b.tags, b.styles, categories);
  return {
    id: b.slug,
    uuid: b.id,
    type: 'brand',
    title: b.name,
    subtitle: b.short_description || categories[0] || '',
    description: b.description || b.short_description || '',
    category: categories[0] ?? 'Brand',
    city: cityCode(b.city),
    cityName: b.city ?? '',
    region: b.region ?? undefined,
    country: b.country,
    meta: b.city ? `${b.city.toUpperCase()} / ${b.country}` : b.country,
    officialUrl: b.official_url ?? undefined,
    startsAt: b.published_at ?? undefined,
    image: permittedImage(b.image_url, b.image_permission_status, b.name),
    imageAlt: `${b.name} (${b.city ?? b.country})`,
    tags,
  };
}

export function productToItem(
  p: ProductOut,
  brandTitle?: string,
  brandCity?: string | null,
  brandName?: string
): ArchiveItem {
  const tags = uniqueStrings(p.tags, p.styles, p.category ? [p.category] : []);
  const resolvedBrandName = brandName ?? brandTitle ?? '';
  return {
    id: p.id,
    uuid: p.id,
    type: 'product',
    title: p.name,
    subtitle: brandTitle ?? '',
    brandName: resolvedBrandName || undefined,
    brandSlug: slugifyBrandName(resolvedBrandName) || undefined,
    availability: p.availability && p.availability !== 'unknown' ? p.availability : undefined,
    description: p.description ?? '',
    category: p.category ?? 'Product',
    city: cityCode(brandCity),
    cityName: brandCity ?? '',
    meta: p.category ?? '',
    price: p.price_minor != null ? p.price_minor / 100 : undefined,
    currency: p.currency,
    officialUrl: p.official_url ?? undefined,
    startsAt: p.published_at ?? undefined,
    image: permittedImage(p.image_url, p.image_permission_status, brandName ?? brandTitle ?? ''),
    imageAlt: p.name,
    tags,
  };
}

export function eventToItem(e: EventOut): ArchiveItem {
  const when = e.starts_at
    ? new Date(e.starts_at).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
    : '';
  const organiserName = e.organiser ?? '';
  return {
    id: e.slug,
    uuid: e.id,
    type: 'event',
    title: e.title,
    subtitle: e.organiser ?? e.category ?? '',
    description: e.description ?? '',
    category: e.category ?? 'Event',
    city: cityCode(e.city),
    cityName: e.city ?? '',
    meta: when,
    startsAt: e.starts_at ?? undefined,
    endsAt: e.ends_at ?? undefined,
    isCancelled: e.is_cancelled,
    isExpired: e.is_expired,
    timezone: e.timezone,
    venue: e.venue ?? undefined,
    address: e.address ?? undefined,
    ticketUrl: e.ticket_url ?? undefined,
    sourceUrl: e.source_url ?? undefined,
    sourceAttribution: e.source_attribution ?? undefined,
    image: permittedImage(e.image_url, e.image_permission_status, organiserName),
    imageAlt: e.title,
    tags: uniqueStrings(e.tags, e.category ? [e.category] : []),
  };
}

export function searchHitToItem(h: SearchHit): ArchiveItem {
  const type = (h.entity_type === 'brand' || h.entity_type === 'product' || h.entity_type === 'event'
    ? h.entity_type
    : 'product') as ArchiveType;
  const slugOrId = type === 'product' ? h.id : h.slug;
  const brandName = h.entity_type === 'brand' ? h.title : (h.subtitle ?? '');
  return {
    id: slugOrId,
    uuid: h.id,
    type,
    title: h.title,
    subtitle: h.subtitle ?? '',
    brandName: type === 'product' && brandName ? brandName : undefined,
    brandSlug: type === 'product' && brandName ? slugifyBrandName(brandName) : undefined,
    description: h.subtitle ?? '',
    category: h.categories?.[0] ?? '',
    city: cityCode(h.city),
    cityName: h.city ?? '',
    meta: h.starts_at
      ? new Date(h.starts_at).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
      : '',
    startsAt: h.starts_at ?? undefined,
    endsAt: h.ends_at ?? undefined,
    price: h.price_minor != null ? h.price_minor / 100 : undefined,
    currency: h.currency ?? undefined,
    image: permittedImage(h.image_url, h.image_permission_status, brandName),
    imageAlt: h.title,
    tags: uniqueStrings(h.tags, h.categories),
  };
}

/* ============ Public Catalogue & Search API ============ */

export const getBrands = (params: { city?: string; category?: string; page?: number; page_size?: number } = {}) =>
  request<Page<BrandOut>>(`/brands${qs(params)}`);

export const getBrandBySlug = (slug: string) =>
  request<BrandOut>(`/brands/${encodeURIComponent(slug)}`);

export const getBrandById = (id: string) =>
  request<BrandOut>(`/brands/id/${encodeURIComponent(id)}`);

export const getBrandProducts = (slug: string, params: { page?: number; page_size?: number } = {}) =>
  request<Page<ProductOut>>(`/brands/${encodeURIComponent(slug)}/products${qs(params)}`);

export const getProducts = (params: {
  brand_id?: string;
  category?: string;
  currency?: string;
  price_min_minor?: number;
  price_max_minor?: number;
  sort?: 'name' | 'price_asc' | 'price_desc' | 'newest';
  page?: number;
  page_size?: number;
} = {}) => request<Page<ProductOut>>(`/products${qs(params)}`);

export interface CategoryCount {
  slug: string;
  name?: string;
  label?: string;
  brands: number;
  products: number;
}

export interface CategoryCountsOut {
  categories: CategoryCount[];
  total_brands: number;
  total_products: number;
}

export const getCategoryCounts = () => request<CategoryCountsOut>('/category-counts');

export const getProductById = (id: string) =>
  request<ProductOut>(`/products/${encodeURIComponent(id)}`);

export const getEvents = (params: { city?: string; category?: string; page?: number; page_size?: number; include_expired?: boolean } = {}) =>
  request<Page<EventOut>>(`/events${qs(params)}`);

export const getEventBySlug = (slug: string) =>
  request<EventOut>(`/events/${encodeURIComponent(slug)}`);

export const searchCatalogue = (params: {
  q?: string;
  entity_type?: string;
  city?: string;
  category?: string;
  budget_max_minor?: number;
  currency?: string;
  sort?: 'relevance' | 'newest' | 'price_asc' | 'price_desc';
  preferred_categories?: string[];
  preferred_styles?: string[];
  preferred_cities?: string[];
  page?: number;
  page_size?: number;
} = {}) => request<SearchResponse>(`/search${qs(params)}`);

export const discoverCatalogue = (params: {
  city?: string;
  category?: string;
  page?: number;
  page_size?: number;
} = {}) => request<SearchResponse>(`/discover${qs(params)}`);

/* ============ Auth, Saves, Collections, Submissions ============ */

export const login = async (email: string, password: string): Promise<TokenOut> => {
  const res = await request<TokenOut>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
  setStoredToken(res.access_token);
  return res;
};

export const register = async (email: string, password: string, display_name: string): Promise<TokenOut> => {
  const res = await request<TokenOut>('/auth/register', {
    method: 'POST',
    body: JSON.stringify({ email, password, display_name }),
  });
  setStoredToken(res.access_token);
  return res;
};

export const logout = async (): Promise<void> => {
  try {
    // Server-side logout increments token_version so the token cannot be reused.
    if (getStoredToken()) await request('/auth/logout', { method: 'POST' });
  } catch {
    // Even if the network fails, the local token is removed.
  } finally {
    setStoredToken(null);
  }
};

export const getMe = () => request<MeOut>('/auth/me');

export const listSaves = (entity_type?: string) =>
  request<SaveOut[]>(`/saves${qs({ entity_type })}`);

export const saveItem = (entity_type: 'brand' | 'product' | 'event', entity_id: string, note?: string) =>
  request<SaveOut>('/saves', {
    method: 'POST',
    body: JSON.stringify({ entity_type, entity_id, note }),
  });

export const unsaveItem = (entity_type: 'brand' | 'product' | 'event', entity_id: string) =>
  request<{ removed: boolean }>(`/saves${qs({ entity_type, entity_id })}`, {
    method: 'DELETE',
  });

export const getMyCollections = () => request<CollectionOut[]>('/collections/mine');

export const getPublicCollections = () => request<CollectionOut[]>('/collections/public');

export const createCollection = (body: { title: string; slug: string; description?: string; visibility?: string }) =>
  request<CollectionOut>('/collections', {
    method: 'POST',
    body: JSON.stringify(body),
  });

export const addCollectionItem = (
  collectionId: string,
  body: { entity_type: string; entity_id: string; note?: string }
) =>
  request<CollectionItemOut>(`/collections/${encodeURIComponent(collectionId)}/items`, {
    method: 'POST',
    body: JSON.stringify(body),
  });

export const createSubmission = (body: {
  kind: 'brand' | 'product' | 'event' | 'correction';
  title?: string;
  payload?: Record<string, unknown>;
  source_url?: string;
  notes?: string;
}) =>
  request<SubmissionOut>('/submissions', {
    method: 'POST',
    body: JSON.stringify(body),
  });

/* ============ Admin Intelligence Engine API ============ */

export interface IntelligenceStats {
  total_brands: number;
  total_products: number;
  total_images: number;
  total_evidence: number;
  total_evaluations: number;
  total_reviews: number;
  enabled_sources: number;
  total_sources: number;
  brands_by_status: Record<string, number>;
}

export interface IntelligenceSource {
  id: string;
  name: string;
  url: string;
  source_type: string;
  crawl_status: string;
  permission_notes: string;
  enabled: boolean;
}

export interface IntelligenceCandidate {
  id: string;
  name: string;
  slug: string;
  official_website: string;
  category?: string | null;
  subcategory?: string | null;
  location?: string | null;
  description?: string | null;
  brand_story?: string | null;
  editorial_status: string;
  latest_overall_score?: number | null;
}

export interface IntelligencePublishPreviewItem {
  engine_product_id: string;
  publish_name?: string | null;
  raw_name?: string | null;
  price: number | null;
  currency: string | null;
  product_url: string;
  reason?: string | null;
}

export interface IntelligenceDossier {
  brand: IntelligenceCandidate;
  validation: {
    completeness_score?: number;
    errors: string[];
    warnings: string[];
  };
  publish_preview: IntelligencePublishPreviewItem[];
  images: Array<{
    id: string;
    image_url: string;
    alt_text?: string | null;
    reuse_permission: string;
    is_cleared_asset?: boolean;
  }>;
  evidence: Array<{
    id: string;
    field_name: string;
    extracted_value: string;
    extraction_method: string;
    source_url: string;
  }>;
  latest_evaluation?: {
    evaluation_method: string;
    overall_score: number;
    explanation: string;
    is_subjective_assessment: boolean;
    recommendation: string;
    confidence_level: string;
  } | null;
  reviews: Array<{
    id: string;
    action: string;
    reviewer: string;
    notes?: string | null;
    reviewed_at: string;
  }>;
}

export interface IntelligenceRun {
  id: string;
  action?: string | null;
  input_url?: string | null;
  stage: string;
  created_at?: string | null;
  completed_at?: string | null;
  error?: string | null;
  result?: unknown;
}

export const getIntelligenceStats = () =>
  request<IntelligenceStats>('/admin/intelligence/stats');

export const getIntelligenceSources = () =>
  request<IntelligenceSource[]>('/admin/intelligence/sources');

export const setIntelligenceSourceEnabled = (sourceId: string, enabled: boolean) =>
  request<IntelligenceSource>(`/admin/intelligence/sources/${encodeURIComponent(sourceId)}/active`, {
    method: 'POST',
    body: JSON.stringify({ enabled }),
  });

export const getIntelligenceRuns = (limit = 40) =>
  request<IntelligenceRun[]>(`/admin/intelligence/runs${qs({ limit })}`);

export const getIntelligenceCandidates = (params: { status?: string; limit?: number } = {}) =>
  request<IntelligenceCandidate[]>(`/admin/intelligence/candidates${qs(params)}`);

export const getIntelligenceCandidate = (brandId: string) =>
  request<IntelligenceDossier>(`/admin/intelligence/candidates/${encodeURIComponent(brandId)}`);

export const patchIntelligenceCandidate = (brandId: string, patch: Record<string, string>) =>
  request<unknown>(`/admin/intelligence/candidates/${encodeURIComponent(brandId)}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  });

export const reviewIntelligenceCandidate = (brandId: string, action: string, notes?: string) =>
  request<unknown>(`/admin/intelligence/candidates/${encodeURIComponent(brandId)}/review`, {
    method: 'POST',
    body: JSON.stringify({ action, notes }),
  });

export const publishIntelligenceCandidate = (brandId: string) =>
  request<unknown>(`/admin/intelligence/candidates/${encodeURIComponent(brandId)}/publish`, {
    method: 'POST',
  });

export const runIntelligenceDiscovery = (limit = 20) =>
  request<unknown>('/admin/intelligence/discovery/run', {
    method: 'POST',
    body: JSON.stringify({ limit }),
  });

export const researchIntelligenceBatch = (batch_size = 3) =>
  request<unknown>('/admin/intelligence/research/batch', {
    method: 'POST',
    body: JSON.stringify({ batch_size }),
  });

export const researchIntelligenceBrand = (brandId: string) =>
  request<unknown>(`/admin/intelligence/research/${encodeURIComponent(brandId)}`, {
    method: 'POST',
  });

export const researchIntelligenceUrl = (body: { url: string; brand_name?: string; category?: string }) =>
  request<unknown>('/admin/intelligence/research/url', {
    method: 'POST',
    body: JSON.stringify(body),
  });

export const evaluateIntelligenceBatch = (use_ai = false) =>
  request<unknown>('/admin/intelligence/evaluate/batch', {
    method: 'POST',
    body: JSON.stringify({ use_ai }),
  });

export const evaluateIntelligenceBrand = (brandId: string, use_ai = false) =>
  request<unknown>(`/admin/intelligence/evaluate/${encodeURIComponent(brandId)}`, {
    method: 'POST',
    body: JSON.stringify({ use_ai }),
  });

/* ============ Admin Photo Check API ============ */

export interface ImageAssetOut {
  id: string | null;
  entity_type: string;
  entity_id: string;
  brand_id: string | null;
  product_id: string | null;
  role: string;
  status: string;
  image_url: string;
  source_url: string | null;
  source_page_url: string | null;
  local_path: string | null;
  alt_text: string | null;
  width: number | null;
  height: number | null;
  image_format: string | null;
  permission_status: string;
  displayable: boolean;
  licence_note: string | null;
  attribution: string | null;
  provenance: Record<string, unknown>;
  engine_image_id: string | null;
  engine_brand_id: string | null;
  engine_product_id: string | null;
  approved_by: string | null;
  approved_at: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  review_notes: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface EntityImagesOut {
  entity_type: string;
  entity_id: string;
  name?: string | null;
  current: ImageAssetOut | null;
  displayable: boolean;
  missing: boolean;
  candidates: ImageAssetOut[];
  candidate_count: number;
  notice?: string | null;
  assets?: ImageAssetOut[];
  rejected_count?: number;
  superseded_count?: number;
}

export interface ImageAlternativesOut {
  entity_type: string;
  entity_id: string;
  engine: {
    enabled: boolean;
    brand_matched: boolean;
    engine_brand_id?: string | null;
    engine_brand_name?: string | null;
    refreshed?: boolean;
    engine_image_count?: number;
    engine_product_count?: number;
  };
  created: number;
  count: number;
  current: ImageAssetOut | null;
  candidates: ImageAssetOut[];
  notice?: string | null;
}

export interface ImageCandidateListOut {
  count: number;
  total?: number;
  page?: number;
  page_size?: number;
  pages?: number;
  assets: ImageAssetOut[];
}

export interface PhotoCheckItem {
  key: string;
  entity_type: 'product' | 'brand';
  entity_id: string;
  brand_id: string;
  brand_name: string;
  name: string;
  image_url: string | null;
  image_permission_status: string;
  pending_candidates: number;
}

export interface PhotoCheckOut {
  items: PhotoCheckItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  counts: { total?: number; missing?: number; brands?: number; products?: number; pending?: number };
}

export const getPhotoCheck = (params: {
  view?: 'review' | 'missing';
  entity_type?: 'all' | 'product' | 'brand';
  brand_id?: string;
  product_id?: string;
  status?: 'all' | 'missing' | 'pending' | 'unknown' | 'restricted';
  q?: string;
  page?: number;
  page_size?: number;
} = {}) => request<PhotoCheckOut>(`/admin/images/photo-check${qs(params)}`);

export const keepCurrentImage = (entityType: string, entityId: string, notes?: string) =>
  request<{ kept: boolean; decision: string; entity_type: string; entity_id: string; recorded_at: string; recorded_by: string }>(
    `/admin/images/entities/${encodeURIComponent(entityType)}/${encodeURIComponent(entityId)}/keep`,
    { method: 'POST', body: JSON.stringify({ notes: notes || null }) }
  );

export interface ImageCandidateApproveOut {
  updated: boolean;
  asset: ImageAssetOut;
  entity: {
    entity_type: string;
    entity_id: string;
    image_url: string;
    image_permission_status: string;
    previous_image_url?: string | null;
    previous_permission_status?: string | null;
  };
}

export const getAdminImageCandidates = (
  params: {
    status?: string;
    entity_type?: string;
    entity_id?: string;
    brand_id?: string;
    product_id?: string;
    limit?: number;
    page?: number;
    page_size?: number;
  } = {}
) => request<ImageCandidateListOut>(`/admin/images/candidates${qs(params)}`);

export const getAdminEntityImages = (entityType: string, entityId: string) =>
  request<EntityImagesOut>(
    `/admin/images/entities/${encodeURIComponent(entityType)}/${encodeURIComponent(entityId)}`
  );

export const requestImageAlternatives = (
  entityType: string,
  entityId: string,
  body: { refresh?: boolean; limit?: number } = {}
) =>
  request<ImageAlternativesOut>(
    `/admin/images/entities/${encodeURIComponent(entityType)}/${encodeURIComponent(entityId)}/alternatives`,
    {
      method: 'POST',
      body: JSON.stringify(body),
    }
  );

export const approveImageCandidate = (
  assetId: string,
  body: { notes?: string; permission_status?: string } = {}
) =>
  request<ImageCandidateApproveOut>(`/admin/images/candidates/${encodeURIComponent(assetId)}/approve`, {
    method: 'POST',
    body: JSON.stringify(body),
  });

export const rejectImageCandidate = (assetId: string, body: { notes?: string } = {}) =>
  request<{ updated: boolean; asset: ImageAssetOut }>(
    `/admin/images/candidates/${encodeURIComponent(assetId)}/reject`,
    {
      method: 'POST',
      body: JSON.stringify(body),
    }
  );

/* ============ Sale Radar API ============ */

export type SaleRadarVerificationStatus = 'active' | 'expired' | 'unavailable' | 'unverified';

export interface SaleRadarMeta {
  mode?: string;
  mock?: boolean;
  notice?: string | null;
  warning?: string | null;
}

export interface SaleRadarPriceObservation {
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

export interface SaleRadarOfferImageMatch {
  matched?: boolean;
  reason?: string;
  product_id?: string;
  brand_id?: string;
  used_fallback?: boolean;
  hidden_radar_image?: boolean;
}

export interface SaleRadarOfferItem extends SaleRadarMeta {
  offer_id: string;
  brand_id: string;
  product_id: string;
  brand_name: string;
  brand_slug: string;
  brand_website: string;
  brand_city?: string | null;
  brand_state?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  craft_heritage?: string | null;
  product_title: string;
  category: string;
  official_image_url: string | null;
  product_image?: ImageAssetOut | null;
  image_available?: boolean;
  image_source?: string;
  image_match?: SaleRadarOfferImageMatch;
  sku?: string | null;
  original_price: number | null;
  sale_price: number | null;
  savings_amount: number;
  currency: string;
  discount_percentage: number;
  official_product_url: string;
  source_evidence_url?: string | null;
  last_verified_at: string;
  expires_at: string | null;
  verification_status: SaleRadarVerificationStatus;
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
  price_history?: SaleRadarPriceObservation[];
}

export interface SaleRadarOfferQuery {
  status?: string;
  category?: string;
  brand_id?: string;
  search?: string;
  flagged_only?: boolean;
  genuine_only?: boolean;
  sort?: string;
  limit?: number;
}

export interface SaleRadarOffersOut extends SaleRadarMeta {
  count: number;
  returned?: number;
  offers: SaleRadarOfferItem[];
}

export interface SaleRadarHistoryOut extends SaleRadarMeta {
  offer_id: string;
  product_id: string;
  currency: string;
  historical_median_price: number | null;
  historical_min_price: number | null;
  observations: SaleRadarPriceObservation[];
}

export interface SaleRadarBrand {
  brand_id: string;
  name: string;
  slug: string;
  official_website: string;
  category: string;
  city?: string | null;
  state?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  craft_heritage?: string | null;
  verified_by_unfound?: number | boolean;
  updated_at?: string | null;
  total_tracked: number;
  active_verified_count: number;
}

export interface SaleRadarBrandsOut extends SaleRadarMeta {
  count: number;
  brands: SaleRadarBrand[];
}

export interface SaleRadarCategory {
  name: string;
  total_count: number;
  active_count: number;
}

export interface SaleRadarCategoriesOut extends SaleRadarMeta {
  count: number;
  categories: SaleRadarCategory[];
}

export interface SaleRadarScanRun {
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

export interface SaleRadarSummary extends SaleRadarMeta {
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
  latest_scan: SaleRadarScanRun | null;
  definitions?: Record<string, string>;
}

export interface SaleRadarScanOut extends SaleRadarMeta {
  scan?: SaleRadarScanRun | null;
  scope?: Partial<SaleRadarScanScope>;
}

export interface SaleRadarGeoOffer {
  offer_id: string;
  brand_id: string;
  brand_name: string;
  product_title: string;
  category: string;
  sale_price: number | null;
  original_price: number | null;
  currency: string;
  discount_percentage: number;
  verification_status: SaleRadarVerificationStatus;
  is_flagged: boolean;
  official_product_url: string;
}

export interface SaleRadarGeoCluster {
  cluster_id: string;
  city: string;
  state: string;
  country?: string | null;
  coordinates?: {
    lat?: number | null;
    lng?: number | null;
  } | null;
  active_offers_count: number;
  flagged_count: number;
  top_discount_pct: number;
  categories?: string[];
  brands?: string[];
  offers?: SaleRadarGeoOffer[];
}

export interface SaleRadarMapReady extends SaleRadarMeta {
  schema_version: string;
  region: string;
  total_clusters: number;
  clusters: SaleRadarGeoCluster[];
}

export interface SaleRadarInspectExtracted {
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
}

export interface SaleRadarInspectReport extends SaleRadarMeta {
  url: string;
  reachable: boolean;
  access_restricted: boolean;
  status_code: number;
  from_cache?: boolean;
  verification_status: SaleRadarVerificationStatus;
  reason?: string;
  checked_at?: string;
  extracted: SaleRadarInspectExtracted | null;
}

export interface SaleRadarHealth extends SaleRadarMeta {
  status: string;
  mode: string;
  enabled: boolean;
  upstream?: string;
  warning?: string;
  error?: string;
  brands_tracked?: number;
}

/**
 * Only a displayable image that the UNFOUND backend matched to a canonical
 * product may render. Mock fixtures and unmatched offers have
 * `image_available === false`, and their bundled demo images are stripped by
 * the backend; this helper enforces the same contract on the client.
 */
export function saleRadarImageUrl(offer: SaleRadarOfferItem): string | null {
  if (offer.image_available !== true) return null;
  if (offer.product_image && offer.product_image.displayable === false) return null;
  const url = (offer.official_image_url || '').trim();
  if (!url) return null;
  if (!/^(https?:\/\/|\/(?!\/))/i.test(url)) return null;
  if (/^\/src\/assets\//i.test(url)) return null;
  return url;
}

export function isHttpUrl(url: string | null | undefined): url is string {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === 'http:' || parsed.protocol === 'https:';
  } catch {
    return false;
  }
}

export const listSaleRadarOffers = (params: SaleRadarOfferQuery = {}) => {
  const query: Record<string, unknown> = {
    sort: params.sort,
    limit: params.limit ?? 200,
  };
  if (params.status && params.status !== 'all') query.status = params.status;
  if (params.category && params.category !== 'all') query.category = params.category;
  if (params.brand_id && params.brand_id !== 'all') query.brand_id = params.brand_id;
  if (params.search) query.search = params.search;
  if (params.flagged_only) query.flagged_only = true;
  if (params.genuine_only) query.genuine_only = true;
  return request<SaleRadarOffersOut>(`/sale-radar/offers${qs(query)}`);
};

export const getSaleRadarOffer = (offerId: string) =>
  request<SaleRadarOfferItem>(`/sale-radar/offers/${encodeURIComponent(offerId)}`);

export const getSaleRadarOfferHistory = (offerId: string) =>
  request<SaleRadarHistoryOut>(`/sale-radar/offers/${encodeURIComponent(offerId)}/history`);

export const getSaleRadarSummary = () => request<SaleRadarSummary>('/sale-radar/summary');

export const getSaleRadarMapReady = () => request<SaleRadarMapReady>('/sale-radar/map-ready');

export const listSaleRadarBrands = () => request<SaleRadarBrandsOut>('/sale-radar/brands');

export const listSaleRadarCategories = () => request<SaleRadarCategoriesOut>('/sale-radar/categories');

export const getSaleRadarHealth = () => request<SaleRadarHealth>('/sale-radar/health');

export interface SaleRadarScanScope {
  mode: string;
  force_live: boolean;
  brand_ids: string[];
  product_ids: string[];
  limit: number;
  default_limit: number;
  max_limit: number;
  confirm_threshold: number;
  total_catalogue_products: number;
  matched_products: number;
  will_check: number;
  is_full_catalogue: boolean;
  requires_large_confirmation: boolean;
  selected_product_ids: string[];
  sample: { product_id: string; name: string; brand_name: string }[];
}

export interface SaleRadarScanPlanOut {
  mode?: string;
  mock?: boolean;
  warning?: string | null;
  scope: SaleRadarScanScope;
}

/** Admin only. Preview the exact scan scope. Makes no outbound request. */
export const planSaleRadarScan = async (body: {
  mode?: 'manual' | 'manual_live';
  force_live?: boolean;
  brand_ids?: string[];
  product_ids?: string[];
  limit?: number;
} = {}): Promise<SaleRadarScanPlanOut> => {
  const raw = await request<
    SaleRadarScanScope & { scope?: SaleRadarScanScope; mode?: string; mock?: boolean; warning?: string | null }
  >('/sale-radar/scans/plan', {
    method: 'POST',
    body: JSON.stringify({ mode: 'manual', ...body }),
  });
  return {
    mode: raw.mode,
    mock: raw.mock,
    warning: raw.warning,
    scope: raw.scope ?? raw,
  };
};

/** Admin only. Confirmation-gated bounded scan. */
export const runSaleRadarScan = (body: {
  force_live?: boolean;
  brand_ids?: string[];
  product_ids?: string[];
  limit?: number;
  confirm: boolean;
  expected_products?: number;
  acknowledge_large_scan?: boolean;
}) =>
  request<SaleRadarScanOut>('/sale-radar/scans/run', {
    method: 'POST',
    body: JSON.stringify({ mode: 'manual', ...body }),
  });

/** Admin only. Re-verify one offer. */
export const verifySaleRadarOffer = (offerId: string, force_live = false) =>
  request<SaleRadarOfferItem>(`/sale-radar/offers/${encodeURIComponent(offerId)}/verify`, {
    method: 'POST',
    body: JSON.stringify({ force_live }),
  });

/** Admin only. Evidence proxy URL (requires bearer token, so fetch it through api). */
export const fetchSaleRadarEvidence = async (filename: string): Promise<string> => {
  const headers = new Headers({ Accept: 'text/html' });
  const token = getStoredToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const resp = await fetch(`${API_BASE}/sale-radar/evidence/${encodeURIComponent(filename)}`, { headers });
  if (!resp.ok) {
    if (resp.status === 401 && token) window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
    throw new ApiError(`Evidence could not be loaded (HTTP ${resp.status})`, resp.status);
  }
  return resp.text();
};

/** Admin only. The UNFOUND backend enforces the editor session and role. */
export const inspectSaleRadarUrl = (url: string) =>
  request<SaleRadarInspectReport>('/sale-radar/inspect-url', {
    method: 'POST',
    body: JSON.stringify({ url }),
  });

/* ============ Admin Operations API ============ */

export interface AdminSubmission {
  id: string;
  kind: string;
  status: string;
  title: string;
}

export const listAdminSubmissions = (status?: string) =>
  request<AdminSubmission[]>(`/admin/submissions${qs({ status })}`);

export const reviewAdminSubmission = (submissionId: string, status: string, reviewer_notes?: string) =>
  request<{ id: string; status: string }>(`/admin/submissions/${encodeURIComponent(submissionId)}/review`, {
    method: 'POST',
    body: JSON.stringify({ status, reviewer_notes }),
  });

export const setAdminEntityStatus = (
  entity: 'brands' | 'products' | 'events',
  entityId: string,
  status: string,
  notes?: string
) =>
  request<{ id: string; publication_status: string }>(`/admin/${entity}/${encodeURIComponent(entityId)}/status`, {
    method: 'POST',
    body: JSON.stringify({ status, notes }),
  });

export interface AuditLogOut {
  id: string;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  actor_email: string | null;
  detail: string | null;
  created_at: string | null;
}

export const getAdminAuditLogs = (limit = 50) =>
  request<AuditLogOut[]>(`/admin/audit-logs${qs({ limit })}`);

export const runImageBackfill = () =>
  request<Record<string, unknown>>('/admin/images/backfill', { method: 'POST' });

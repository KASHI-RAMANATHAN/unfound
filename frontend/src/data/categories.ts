import type { ArchiveItem } from './fixtures';

/**
 * Discovery taxonomy for Indian creativity — six shelves, Clothing first.
 *
 * Rules (kept honest on purpose):
 * - A shelf shows only real catalogue records. Nothing is invented to fill it;
 *   an empty shelf says so and explains why.
 * - Jewellery and Makeup records stay in the catalogue (and in /products and
 *   /search) but are excluded from these primary discovery shelves.
 * - Backend product categories are brand-level and sometimes flat-out wrong
 *   (e.g. Cord Studio dresses carry "Footwear & Bags", perfume titles sit
 *   under "Jewellery & Accessories"), so title-term evidence is used
 *   wherever a narrower test exists.
 */
export interface DiscoveryCategory {
  slug: string;
  name: string;
  kicker: string;
  blurb: string;
  /** Brand slugs shown as labels on this shelf (live index only). */
  brandSlugs: string[];
  /** Backend product categories that count as evidence for this shelf. */
  backendCategories?: string[];
  /** Brand slugs whose products are excluded even if a term/category matches. */
  excludeBrandSlugs?: string[];
  /** Words searched against product name / category / tags (never description alone). */
  productTerms?: string[];
  /** Extra words searched in the full text, including description. */
  textTerms?: string[];
  /** Search queries sent to the existing /search API on the category page. */
  searchTerms: string[];
  /** Why the shelf may be empty. Shown instead of invented stock. */
  emptyNote?: string;
  /** Categories that surface only verified records found so far. */
  verifiedNote?: string;
}

const CLOTHING_BRANDS = [
  '11-11-eleven-eleven-ind',
  'almost-gods',
  'bluorng',
  'codebrwn',
  'cord-studio',
  'doodlage',
  'ela-label',
  'huemn',
  'jaywalking',
  'kumawa',
  'mirchi-komachi',
  'norblack-norwhite',
  'raw-mango',
  'the-summer-house',
  'tribe-fiction',
];

export const DISCOVERY_CATEGORIES: DiscoveryCategory[] = [
  {
    slug: 'clothing',
    name: 'Clothing',
    kicker: 'WESTERNWEAR / STREETWEAR / ETHNIC',
    blurb:
      'Westernwear, streetwear, pants, shirts and dresses — and ethnicwear: sherwanis, sarees, lehengas, kurtas, anarkalis and occasionwear, where the index verifies them.',
    brandSlugs: CLOTHING_BRANDS,
    backendCategories: ['Fashion & Apparel', 'Streetwear', 'Clothing'],
    productTerms: [
      'pant', 'trouser', 'cargo', 'shirt', 'dress', 'kurta', 'kurti', 'sherwani',
      'saree', 'sari', 'lehenga', 'anarkali', 'dupatta', 'kaftan', 'bandhgala',
      'blazer', 'jacket', 'coat', 'skirt', 'jeans', 'denim', 'hoodie', 'sweatshirt',
      't-shirt', 'tee', 'top', 'trousers', 'bottomwear',
    ],
    textTerms: ['ethnic wear', 'occasionwear'],
    searchTerms: ['shirt', 'dress', 'pant', 'trouser', 'kurta', 'sherwani', 'saree', 'lehenga', 'streetwear', 'cargo'],
    emptyNote:
      'No verified clothing is in the loaded index right now. Shelves fill only from real catalogue records — nothing is invented to fill them.',
  },
  {
    slug: 'art-objects',
    name: 'Art & Objects',
    kicker: 'FINE ART / CERAMICS / COLLECTIBLES',
    blurb:
      'Fine art, folk art, illustrations, prints, ceramics, sculptures, collectibles and independent design objects — only where the index already holds a verified studio record.',
    brandSlugs: ['claymen', 'freedom-tree', 'padmehum-studio-india', 'claymistry', 'aura-life', 'alicia-souza'],
    productTerms: [
      'sculpture', 'clayhead', 'glowhead', 'glowbean', 'glowdrop', 'wall light',
      'ceramic', 'stoneware', 'chair', 'table', 'bed', 'lamp', 'lighting',
      'furniture', 'teak', 'acacia',
    ],
    searchTerms: ['sculpture', 'ceramic', 'claymen'],
    verifiedNote:
      'Verified today: Claymen collectables and Freedom Tree furniture and ceramics. Illustrators, folk artists and printmaking studios join this shelf only after their official portfolio is verified.',
  },
  {
    slug: 'footwear',
    name: 'Footwear',
    kicker: 'HANDCRAFTED SHOES',
    blurb:
      'Kolhapuri chappals, juttis, slippers, sandals and handcrafted footwear — only from makers verified in the index.',
    brandSlugs: ['shutiq', 'niira', 'fizzy-goblet', 'needledust', 'pastels-and-pop'],
    productTerms: ['kolhapuri', 'jutti', 'chappal', 'mojari', 'sandal', 'slipper', 'handcrafted shoe', 'handmade shoe'],
    searchTerms: ['shutiq', 'kolhapuri', 'jutti', 'chappal', 'slipper'],
    verifiedNote:
      'Verified handcrafted-footwear makers: Shutiq, Niira (Kolhapuri), Fizzy Goblet, Needledust and Pastels and Pop (juttis).',
  },
  {
    slug: 'fragrance',
    name: 'Fragrance',
    kicker: 'PERFUMES / ATTARS / OUD',
    blurb: 'Perfumes, attars, bakhoor and independent fragrance houses, matched by what the product itself is called.',
    brandSlugs: ['olfa-originals', 'bombay-perfumery', 'naso-profumi', 'amal-jain'],
    productTerms: ['perfume', 'parfum', 'attar', 'bakhoor', 'oud', 'fragrance', 'eau de'],
    searchTerms: ['perfume', 'attar', 'oud', 'bakhoor'],
    verifiedNote:
      'Matched by product name (perfume, parfum, attar, bakhoor, oud) because the catalogue files these titles under a brand-level category that does not describe them.',
  },
  {
    slug: 'accessories',
    name: 'Accessories',
    kicker: 'BAGS / BELTS / SCARVES',
    blurb: 'Bags, belts, scarves and other independent accessories from Indian labels.',
    brandSlugs: ['nappa-dori'],
    productTerms: ['bag', 'backpack', 'tote', 'belt', 'scarf', 'sling', 'wallet', 'cardholder', 'duffle', 'pouch', 'carry-on'],
    searchTerms: ['bag', 'backpack', 'belt', 'scarf', 'tote'],
    verifiedNote:
      'Matched by product name. Nappa Dori is the indexed leather-goods label on this shelf; jewellery pieces are deliberately not counted here.',
  },
  {
    slug: 'craft-textiles',
    name: 'Craft & Textiles',
    kicker: 'KALAMKARI / HANDLOOM / BLOCK PRINT',
    blurb:
      'Kalamkari, handloom, block printing, embroidery, weaving and regional crafts — shown only when the product name or description says so.',
    brandSlugs: ['11-11-eleven-eleven-ind'],
    productTerms: ['bandhani', 'embroider', 'block print', 'block-print', 'kalamkari', 'handloom', 'ikat', 'kantha', 'khadi', 'woven', 'weave', 'zari'],
    searchTerms: ['bandhani', 'embroidered', 'block print', 'kalamkari', 'handloom', 'ikat'],
    verifiedNote:
      'Verified today: bandhani and embroidered pieces surface by their own product names. No Kalamkari or block-print product is claimed until a maker lists one.',
  },
];

/** Legacy shelf URLs keep working and land on the closest new shelf. */
export const DISCOVERY_CATEGORY_ALIASES: Record<string, string> = {
  ethnicwear: 'clothing',
  'contemporary-fashion': 'clothing',
  'textiles-craft': 'craft-textiles',
  'art-design': 'art-objects',
  'home-lifestyle': 'art-objects',
};

export const getDiscoveryCategory = (slug: string) =>
  DISCOVERY_CATEGORIES.find((c) => c.slug === slug) ??
  DISCOVERY_CATEGORIES.find((c) => c.slug === DISCOVERY_CATEGORY_ALIASES[slug]);

export function brandSlugFromTitle(title: string | undefined, brands: ArchiveItem[]): string {
  if (!title) return '';
  const exact = brands.find((b) => b.title.toLowerCase() === title.toLowerCase());
  if (exact) return exact.id;
  return title
    .toLowerCase()
    .replace(/\./g, '-')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
}

function productBrandSlug(item: ArchiveItem, brands: ArchiveItem[]): string {
  return item.brandSlug || brandSlugFromTitle(item.brandName || item.subtitle, brands);
}

function haystacks(item: ArchiveItem) {
  // Title + tags only for term matching. The catalogue `category` is a
  // brand-level label ("Footwear & Bags", "Jewellery & Accessories") and
  // must never be substring-matched — that is how every shoe ended up on
  // the Accessories shelf via the word "Bags". The adapters also copy the
  // category into `tags`, so drop that exact value here too.
  const namePart = `${item.title} ${item.tags.filter((t) => t !== item.category).join(' ')}`.toLowerCase();
  const full = `${namePart} ${item.subtitle} ${item.description} ${item.category}`.toLowerCase();
  return { namePart, full };
}

/**
 * Brands and categories kept out of every discovery surface (homepage,
 * Discover, categories, search, suggestions, collections). The database
 * records stay published; this is a discovery gate only.
 */
export const EXCLUDED_DISCOVERY_BRAND_SLUGS = ['nicobar', 'suhani-pittie', 'ruby-s-organics'];
export const EXCLUDED_DISCOVERY_CATEGORIES = ['Jewellery & Accessories', 'Beauty & Skincare', 'Beauty', 'Makeup'];
const JEWELLERY_MAKEUP_TITLE_TERMS = [
  'earring', 'necklace', 'bracelet', 'bangle', 'pendant', 'jhumka', 'mangalsutra',
  'lipstick', 'mascara', 'concealer', 'kajal', 'eyeshadow', 'bronzer', 'highlighter',
];
/** Bulk/gift-set fragrance listings do not meet the editorial standard. */
const FRAGRANCE_BULK_RE = /discovery set|explorer|pack of|gift (box|set)|set of \d+|mini set|pods/i;

export function isExcludedFromDiscovery(item: ArchiveItem, brands: ArchiveItem[] = []): boolean {
  if (item.type !== 'product' && item.type !== 'brand') return false;
  const slug = item.type === 'brand' ? item.id : productBrandSlug(item, brands);
  if (EXCLUDED_DISCOVERY_BRAND_SLUGS.includes(slug)) return true;
  if (EXCLUDED_DISCOVERY_CATEGORIES.includes(item.category)) return true;
  if (item.type !== 'product') return false;
  const title = item.title.toLowerCase();
  return JEWELLERY_MAKEUP_TITLE_TERMS.some((term) => title.includes(term));
}

export function brandMatchesCategory(brand: ArchiveItem, category: DiscoveryCategory): boolean {
  return brand.type === 'brand' && category.brandSlugs.includes(brand.id);
}

export function productMatchesCategory(
  item: ArchiveItem,
  category: DiscoveryCategory,
  brands: ArchiveItem[]
): boolean {
  if (item.type !== 'product') return false;
  if (isExcludedFromDiscovery(item, brands)) return false;
  const slug = productBrandSlug(item, brands);
  if (slug && category.excludeBrandSlugs?.includes(slug)) return false;
  // Fragrance shelf: genuine perfumery only — bulk sets/pods/gift boxes stay
  // in the catalogue but off the curated shelf.
  if (category.slug === 'fragrance' && FRAGRANCE_BULK_RE.test(item.title)) return false;
  const { namePart, full } = haystacks(item);
  const termHit = (category.productTerms ?? []).some((t) => namePart.includes(t));

  switch (category.slug) {
    case 'clothing':
      // Catalogue category is evidence for apparel brands only; title terms
      // (dress, shirt, kurta…) carry the rest, e.g. Cord Studio dresses.
      return Boolean(category.backendCategories?.includes(item.category)) || termHit;
    case 'footwear':
      return (
        ['shutiq', 'niira', 'fizzy-goblet', 'needledust', 'pastels-and-pop'].includes(slug) ||
        termHit
      );
    case 'art-objects':
      if (slug === 'claymen') {
        return termHit || /clayhead|sculpture|glowhead|glowbean|glowdrop|wall light/i.test(item.title);
      }
      if (slug === 'freedom-tree') return termHit;
      // Verified studios: the whole catalogue is their own work.
      if (['padmehum-studio-india', 'claymistry', 'aura-life', 'alicia-souza'].includes(slug)) return true;
      return termHit;
    case 'fragrance':
    case 'accessories':
    case 'craft-textiles':
      // Title-term evidence only: brand-level categories mislabel these.
      return termHit || (category.textTerms ?? []).some((t) => full.includes(t));
    default:
      return termHit;
  }
}

export function itemsForCategory(
  category: DiscoveryCategory,
  brands: ArchiveItem[],
  products: ArchiveItem[]
): { brands: ArchiveItem[]; products: ArchiveItem[] } {
  return {
    brands: brands.filter((b) => brandMatchesCategory(b, category)),
    products: products.filter((p) => productMatchesCategory(p, category, brands)),
  };
}

export const ART_STUDIO_SLUGS = [
  'claymen',
  'freedom-tree',
  'marwar-miniature-painting',
  'art-of-the-earth-india',
  'aarty',
  'folkartopedia',
  'aathmakala-foundation',
  'padmehum-studio-india',
  'claymistry',
  'aura-life',
  'alicia-souza',
];

/* ============ Search synonyms (mirror of the backend groups) ============ */

export const SEARCH_SYNONYM_GROUPS: Record<string, string[]> = {
  pant: ['pants', 'trousers', 'cargo', 'bottomwear'],
  trouser: ['trousers', 'pants', 'cargo'],
  kurta: ['kurtas', 'kurta sets'],
  sherwani: ['sherwanis', 'occasionwear', 'bandhgala'],
  saree: ['sari', 'sarees'],
  lehenga: ['lehengas'],
  slipper: ['slippers', 'Kolhapuri chappals', 'sandals', 'juttis'],
  chappal: ['Kolhapuri chappals', 'slippers', 'sandals'],
  perfume: ['perfumes', 'attars', 'oud', 'bakhoor'],
  attar: ['perfumes', 'oud'],
  dress: ['dresses'],
  shirt: ['shirts'],
  bag: ['bags', 'tote', 'backpack'],
  shoe: ['shoes', 'sneakers'],
};

/** Query words a shopper might type instead of the catalogue's exact words. */
export const SEARCH_SUGGESTIONS = ['pant', 'kurta', 'sherwani', 'slippers', 'perfume', 'saree', 'kolhapuri', 'streetwear'];

/**
 * Expand a query into the term groups it should match locally (offline
 * fallback + category-shelf filtering). Mirrors the backend parser:
 * singular/plural variants plus the synonym groups above.
 */
export function expandSearchQuery(query: string): string[][] {
  const tokens = query.toLowerCase().split(/\s+/).filter((t) => t.length > 1);
  return tokens.map((token) => {
    const terms = new Set<string>([token]);
    if (token.endsWith('ies') && token.length > 3) terms.add(`${token.slice(0, -3)}y`);
    if (token.endsWith('s') && token.length > 2) terms.add(token.slice(0, -1));
    for (const base of [...terms]) {
      if (!base.endsWith('s')) terms.add(`${base}s`);
    }
    for (const [key, words] of Object.entries(SEARCH_SYNONYM_GROUPS)) {
      if (terms.has(key)) words.forEach((w) => terms.add(w.toLowerCase()));
    }
    return [...terms];
  });
}

/** Human hint shown when a query word expands to related catalogue terms. */
export function synonymHint(query: string): string | null {
  const lower = query.toLowerCase();
  for (const [key, words] of Object.entries(SEARCH_SYNONYM_GROUPS)) {
    if (new RegExp(`\\b${key}s?\\b`).test(lower)) {
      return `“${query.trim()}” also matches ${words.join(', ')}.`;
    }
  }
  return null;
}

/** Local (offline / shelf) matcher using the same synonym groups. */
export function localSearchMatches(query: string, ...texts: (string | undefined)[]): boolean {
  const haystack = texts.filter(Boolean).join(' ').toLowerCase();
  if (!haystack) return false;
  return expandSearchQuery(query).every((group) => group.some((term) => haystack.includes(term)));
}

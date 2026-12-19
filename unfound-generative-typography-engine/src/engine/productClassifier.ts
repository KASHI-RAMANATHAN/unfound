import { CompositionInput, ProductFormId } from './types';

export interface ProductFormMeta {
  id: Exclude<ProductFormId, 'unknown'>;
  label: string;
  silhouetteNote: string;
}

export const PRODUCT_FORM_CATALOG: ProductFormMeta[] = [
  {
    id: 'coat',
    label: 'Coat & Tailoring',
    silhouetteNote: 'Notched lapel split, shoulder yoke, diagonal sleeves, vertical placket seam.',
  },
  {
    id: 'footwear',
    label: 'Sneakers & Footwear',
    silhouetteNote: 'Swept toe-to-heel profile, laced eyelet matrix, sculpted midsole & tread lugs.',
  },
  {
    id: 'handbag',
    label: 'Handbag & Carryall',
    silhouetteNote: 'Arched handle textPath, structured gusset body, clasp & strap geometry.',
  },
  {
    id: 'jewellery',
    label: 'Jewellery & Metalwork',
    silhouetteNote: 'Open cuff torus, suspended pendant axis, chain links & facet crosshairs.',
  },
  {
    id: 'watch',
    label: 'Watches & Horology',
    silhouetteNote: '60-tick radial bezel, curved dial textPath, case lugs & geometric hands.',
  },
  {
    id: 'furniture',
    label: 'Furniture & Joinery',
    silhouetteNote: 'Cantilever seat & backrest planes, leg columns & architectural dimensions.',
  },
  {
    id: 'eyewear',
    label: 'Eyewear & Optics',
    silhouetteNote: 'Twin sculpted lens apertures, keyhole bridge & temple arm typography.',
  },
  {
    id: 'perfume',
    label: 'Perfume & Flacon',
    silhouetteNote: 'Heavy-base bottle chamber, collar neck, apothecary label & mist geometry.',
  },
  {
    id: 'ceramics',
    label: 'Ceramics & Vessels',
    silhouetteNote: 'Wheel-thrown vessel contour, pouring lip & concentric throwing rings.',
  },
  {
    id: 'print',
    label: 'Zines & Print Editions',
    silhouetteNote: 'Open folio spread, spine fold, stepped page edges & press registration.',
  },
];

const FORM_KEYWORDS: { form: Exclude<ProductFormId, 'unknown'>; terms: RegExp }[] = [
  {
    form: 'coat',
    terms:
      /\b(coat|overcoat|trench|jacket|blazer|parka|cape|anorak|overshirt|shirt|kurta|tailoring|outerwear|menswear|womenswear|garment|apparel)\b/i,
  },
  {
    form: 'footwear',
    terms:
      /\b(sneaker|sneakers|shoe|shoes|trainer|trainers|boot|boots|sandal|sandals|chappal|loafer|derby|mule|footwear|kicks|runner)\b/i,
  },
  {
    form: 'handbag',
    terms:
      /\b(handbag|bag|bags|tote|satchel|clutch|pouch|sling|crossbody|backpack|duffel|luggage|carryall|leather\s+goods)\b/i,
  },
  {
    form: 'jewellery',
    terms:
      /\b(jewellery|jewelry|ring|rings|cuff|bracelet|bangle|necklace|pendant|earring|earrings|choker|brooch|chain|dokra)\b/i,
  },
  {
    form: 'watch',
    terms:
      /\b(watch|watches|timepiece|chronograph|horology|automatic|dial|wrist|mechanical\s+watch)\b/i,
  },
  {
    form: 'eyewear',
    terms:
      /\b(eyewear|glasses|sunglasses|spectacles|frames|optical|shades|aviator|acetate\s+frame)\b/i,
  },
  {
    form: 'perfume',
    terms:
      /\b(perfume|fragrance|parfum|extrait|cologne|scent|attar|eau\s+de|botanicals|vetiver|flacon)\b/i,
  },
  {
    form: 'furniture',
    terms:
      /\b(furniture|chair|bench|stool|table|desk|sofa|lounger|lamp|shelf|cabinet|console|joinery|armchair)\b/i,
  },
  {
    form: 'ceramics',
    terms:
      /\b(ceramic|ceramics|stoneware|pottery|vessel|vase|carafe|pitcher|bowl|mug|clay|terracotta)\b/i,
  },
  {
    form: 'print',
    terms:
      /\b(zine|book|monograph|magazine|publishing|print|cassette|vinyl|edition|journal|broadsheet)\b/i,
  },
];

/**
 * Classifies product form strictly from factual input metadata
 * (productName prioritized, then category, collectionName, description).
 */
export function classifyProductForm(input: CompositionInput): ProductFormId {
  const primaryCorpus = `${input.productName} ${input.category}`.trim();
  const fullCorpus = `${primaryCorpus} ${input.collectionName} ${input.description}`.trim();

  // Prioritize explicit product/category keywords first
  for (const rule of FORM_KEYWORDS) {
    if (rule.terms.test(primaryCorpus)) {
      return rule.form;
    }
  }
  for (const rule of FORM_KEYWORDS) {
    if (rule.terms.test(fullCorpus)) {
      return rule.form;
    }
  }
  return 'unknown';
}

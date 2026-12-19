import { CompositionInput } from './types';

export interface BrandPreset {
  id: string;
  label: string;
  input: CompositionInput;
}

/**
 * Strictly factual, realistic editorial presets reflecting independent Indian
 * fashion, footwear, handbags, jewellery, watches, furniture, eyewear, perfume,
 * ceramics, and cultural publishing.
 */
export const BRAND_PRESETS: BrandPreset[] = [
  {
    id: 'karigar-coat',
    label: 'Coat · Kārīgar Atelier',
    input: {
      brandName: 'KĀRĪGAR ATELIER',
      productName: 'Unbleached Kala Cotton Overcoat',
      category: 'Outerwear & Tailoring',
      city: 'Bhuj / Mumbai',
      collectionName: 'Monsoon Archive 04',
      description: 'Single-loom extra-weft kala cotton woven in Kutch, notched lapel, natural horn buttons.',
      issueCode: 'UF-014',
    },
  },
  {
    id: 'kaal-sneakers',
    label: 'Sneakers · Gully Lab',
    input: {
      brandName: 'GULLY LAB',
      productName: 'Baaz Canvas Low Sneakers',
      category: 'Footwear',
      city: 'New Delhi',
      collectionName: 'Deccan Runner 02',
      description: 'Hand-lasted raw cotton upper with vulcanised natural rubber lug outsole.',
      issueCode: 'UF-071',
    },
  },
  {
    id: 'nappa-handbag',
    label: 'Handbag · Nappa Dori',
    input: {
      brandName: 'NAPPA DORI',
      productName: 'Steamer Leather Top-Handle Bag',
      category: 'Handbags & Carryalls',
      city: 'New Delhi',
      collectionName: 'Atelier Trunk 08',
      description: 'Vegetable-tanned harness leather tote with solid brass clasp and stitched gusset.',
      issueCode: 'UF-037',
    },
  },
  {
    id: 'dhatu-jewellery',
    label: 'Jewellery · Dhatu Studio',
    input: {
      brandName: 'DHATU STUDIO',
      productName: 'Hollow-Cast Brass Cuff',
      category: 'Jewellery',
      city: 'Jaipur',
      collectionName: 'Lost Wax Series',
      description: 'Hand-carved wax cast in recycled brass using traditional Dokra mouldings.',
      issueCode: 'UF-058',
    },
  },
  {
    id: 'jaipur-watch',
    label: 'Watches · HMT / Bangalore Horology',
    input: {
      brandName: 'DECCAN HOROLOGY',
      productName: 'Calibre 02 Mechanical Watch',
      category: 'Watches & Timepieces',
      city: 'Bengaluru',
      collectionName: 'Observatory Dial 26',
      description: '38mm brushed steel case, manual-wind mechanical movement, domed acrylic crystal.',
      issueCode: 'UF-064',
    },
  },
  {
    id: 'laterite-furniture',
    label: 'Furniture · Laterite Lab',
    input: {
      brandName: 'LATERITE LAB',
      productName: 'Modular Cane & Teak Bench',
      category: 'Furniture',
      city: 'Assagao, Goa',
      collectionName: 'Tropical Joinery',
      description: 'Reclaimed Burma teak frame with hand-woven rattan cane seating and mortise joints.',
      issueCode: 'UF-132',
    },
  },
  {
    id: 'chashma-eyewear',
    label: 'Eyewear · Noor Optics',
    input: {
      brandName: 'NOOR OPTICS',
      productName: 'Keyhole Acetate Sunglasses',
      category: 'Eyewear',
      city: 'Mumbai',
      collectionName: 'Frame Study 05',
      description: 'Hand-finished cellulose acetate frames with five-barrel riveted hinges.',
      issueCode: 'UF-088',
    },
  },
  {
    id: 'khus-perfume',
    label: 'Perfume · Khus House',
    input: {
      brandName: 'KHUS HOUSE',
      productName: 'Kannauj Rain Extrait Perfume',
      category: 'Fragrance',
      city: 'Kannauj / Lucknow',
      collectionName: 'Copper Deg Series',
      description: 'Wild vetiver root hydro-distilled in copper stills over baked earth, 50ml flacon.',
      issueCode: 'UF-083',
    },
  },
  {
    id: 'shunya-ceramics',
    label: 'Ceramics · Shunya Objects',
    input: {
      brandName: 'SHUNYA OBJECTS',
      productName: 'Basalt Pouring Vessel No. 07',
      category: 'Ceramics & Objects',
      city: 'Bengaluru',
      collectionName: 'Mineral Studies',
      description: 'Wheel-thrown iron-rich stoneware, raw exterior, clear ash glaze interior.',
      issueCode: 'UF-029',
    },
  },
  {
    id: 'talaash-print',
    label: 'Zine · Talaash Press',
    input: {
      brandName: 'TALAASH PRESS',
      productName: 'Concrete Vernacular Issue III',
      category: 'Independent Publishing',
      city: 'Ahmedabad',
      collectionName: 'Architecture Monograph',
      description: '144-page risograph and offset survey of post-independence civic facades.',
      issueCode: 'UF-042',
    },
  },
  {
    id: 'malabar-unknown',
    label: 'Fallback Test · Malabar Sound',
    input: {
      brandName: 'MALABAR COLLECTIVE',
      productName: 'Monsoon Acoustic Archive',
      category: 'Cultural Residency',
      city: 'Kochi',
      collectionName: 'Session 09',
      description: 'Unknown product form automatically falls back to experimental typography systems.',
      issueCode: 'UF-096',
    },
  },
];

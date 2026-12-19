import { classifyProductForm } from './productClassifier';
import { CompositionInput, NormalizedTokens } from './types';

export function normalizeTokens(input: CompositionInput): NormalizedTokens {
  const brand = (input.brandName || '').trim() || 'UNFOUND';
  const product = (input.productName || '').trim();
  const category = (input.category || '').trim();
  const city = (input.city || '').trim();
  const collection = (input.collectionName || '').trim();
  const description = (input.description || '').trim();
  const issueCode = (input.issueCode || '').trim() || 'UF-001';

  const brandWords = brand.split(/\s+/).filter(Boolean);
  const productWords = product ? product.split(/\s+/).filter(Boolean) : [];

  const primaryHeadline = brand.toUpperCase();
  const secondarySubject = product || collection || category || city;

  // Monogram: first letters of up to 2 brand words, or first 2 chars if single word
  let monogram = 'U';
  if (brandWords.length >= 2) {
    monogram = (brandWords[0][0] + brandWords[1][0]).toUpperCase();
  } else if (brandWords[0]) {
    monogram = brandWords[0].slice(0, Math.min(2, brandWords[0].length)).toUpperCase();
  }

  // Extract digits from issueCode or collection for numerical compositions
  const digitMatch = `${issueCode} ${collection}`.match(/\d{2,4}/);
  const indexNumber = digitMatch ? digitMatch[0].padStart(2, '0') : '01';

  return {
    brand,
    brandWords,
    product,
    productWords,
    category,
    city,
    collection,
    description,
    issueCode,
    primaryHeadline,
    secondarySubject,
    monogram,
    indexNumber,
    hasProduct: product.length > 0,
    hasCategory: category.length > 0,
    hasCity: city.length > 0,
    hasCollection: collection.length > 0,
    hasDescription: description.length > 0,
    detectedForm: classifyProductForm(input),
  };
}

export function buildMetadataRow(tokens: NormalizedTokens): string {
  const parts = [tokens.category, tokens.city, tokens.collection].filter(Boolean);
  return parts.join('  ·  ');
}

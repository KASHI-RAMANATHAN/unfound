import { BRAND_PRESETS } from '../engine/presets';
import { PALETTES } from '../engine/palettes';
import { GenerationConfig, ProductFormOverride, SystemId } from '../engine/types';
import { COMPOSITION_SYSTEMS, FONT_PAIRINGS } from '../engine/typography';

export interface CuratedSpecimenSpec {
  id: string;
  config: GenerationConfig;
}

const DEFAULT_LOCKS = {
  system: false,
  palette: false,
  typography: false,
  layout: false,
  texture: false,
};

const CURATED_PAIRS: {
  presetIdx: number;
  systemId: SystemId;
  paletteIdx: number;
  pairingIdx: number;
  seed: string;
  invert?: boolean;
  grain?: number;
  halftone?: number;
  formOverride?: ProductFormOverride;
}[] = [
  // Showcase all product-aware categories with distinct seeds & variations
  { presetIdx: 0, systemId: 'product-architecture', paletteIdx: 0, pairingIdx: 0, seed: 'UNF-1042-CT', grain: 0.18 },
  { presetIdx: 1, systemId: 'product-architecture', paletteIdx: 5, pairingIdx: 6, seed: 'UNF-2084-SN', grain: 0.22 },
  { presetIdx: 2, systemId: 'product-architecture', paletteIdx: 3, pairingIdx: 1, seed: 'UNF-3109-BG', grain: 0.16 },
  { presetIdx: 3, systemId: 'product-architecture', paletteIdx: 4, pairingIdx: 2, seed: 'UNF-4211-JW', grain: 0.18 },
  { presetIdx: 4, systemId: 'product-architecture', paletteIdx: 10, pairingIdx: 8, seed: 'UNF-5320-WT', grain: 0.15 },
  { presetIdx: 5, systemId: 'product-architecture', paletteIdx: 11, pairingIdx: 0, seed: 'UNF-6412-FR', grain: 0.18 },
  { presetIdx: 6, systemId: 'product-architecture', paletteIdx: 2, pairingIdx: 4, seed: 'UNF-7501-EW', grain: 0.14 },
  { presetIdx: 7, systemId: 'product-architecture', paletteIdx: 9, pairingIdx: 5, seed: 'UNF-8614-PF', grain: 0.16 },
  // Second variation per product category
  { presetIdx: 0, systemId: 'product-architecture', paletteIdx: 1, pairingIdx: 3, seed: 'UNF-9723-C2', grain: 0.2 },
  { presetIdx: 1, systemId: 'product-architecture', paletteIdx: 0, pairingIdx: 8, seed: 'UNF-1834-S2', grain: 0.2 },
  { presetIdx: 2, systemId: 'product-architecture', paletteIdx: 7, pairingIdx: 2, seed: 'UNF-2945-B2', grain: 0.18 },
  { presetIdx: 3, systemId: 'product-architecture', paletteIdx: 0, pairingIdx: 5, seed: 'UNF-3056-J2', grain: 0.18 },
  { presetIdx: 4, systemId: 'product-architecture', paletteIdx: 6, pairingIdx: 1, seed: 'UNF-4167-W2', grain: 0.16 },
  { presetIdx: 5, systemId: 'product-architecture', paletteIdx: 1, pairingIdx: 6, seed: 'UNF-5278-F2', grain: 0.16 },
  { presetIdx: 6, systemId: 'product-architecture', paletteIdx: 4, pairingIdx: 0, seed: 'UNF-6389-E2', grain: 0.18 },
  { presetIdx: 7, systemId: 'product-architecture', paletteIdx: 3, pairingIdx: 2, seed: 'UNF-7490-P2', grain: 0.18 },
  // Third variation + Ceramics & Print + Pure Typographic Systems
  { presetIdx: 8, systemId: 'product-architecture', paletteIdx: 0, pairingIdx: 0, seed: 'UNF-8502-CR', grain: 0.2 },
  { presetIdx: 9, systemId: 'product-architecture', paletteIdx: 5, pairingIdx: 6, seed: 'UNF-9613-PR', grain: 0.22 },
  { presetIdx: 0, systemId: 'product-architecture', paletteIdx: 8, pairingIdx: 0, seed: 'UNF-1724-C3', grain: 0.16 },
  { presetIdx: 1, systemId: 'product-architecture', paletteIdx: 2, pairingIdx: 6, seed: 'UNF-2835-S3', grain: 0.15 },
  { presetIdx: 4, systemId: 'product-architecture', paletteIdx: 1, pairingIdx: 0, seed: 'UNF-3946-W3', grain: 0.14 },
  { presetIdx: 7, systemId: 'product-architecture', paletteIdx: 0, pairingIdx: 7, seed: 'UNF-4057-P3', grain: 0.18 },
  // Pure experimental typography systems
  { presetIdx: 0, systemId: 'condensed-monolith', paletteIdx: 0, pairingIdx: 0, seed: 'UNF-5168-CM', grain: 0.18 },
  { presetIdx: 1, systemId: 'fragmented-crop', paletteIdx: 5, pairingIdx: 4, seed: 'UNF-6279-FC', grain: 0.22 },
  { presetIdx: 2, systemId: 'swiss-grid', paletteIdx: 2, pairingIdx: 8, seed: 'UNF-7380-SG', grain: 0.14 },
  { presetIdx: 3, systemId: 'serif-sans-dialogue', paletteIdx: 4, pairingIdx: 2, seed: 'UNF-8491-SS', grain: 0.18 },
  { presetIdx: 4, systemId: 'numerical-matrix', paletteIdx: 10, pairingIdx: 0, seed: 'UNF-9503-NM', grain: 0.2 },
  { presetIdx: 5, systemId: 'vertical-axis', paletteIdx: 9, pairingIdx: 5, seed: 'UNF-1614-VA', grain: 0.16 },
  { presetIdx: 6, systemId: 'overlapping-strata', paletteIdx: 6, pairingIdx: 4, seed: 'UNF-2725-OS', grain: 0.2 },
  { presetIdx: 7, systemId: 'scale-abyss', paletteIdx: 1, pairingIdx: 1, seed: 'UNF-3836-SA', grain: 0.18 },
  { presetIdx: 8, systemId: 'archival-index', paletteIdx: 3, pairingIdx: 3, seed: 'UNF-4947-AI', grain: 0.22 },
  { presetIdx: 9, systemId: 'photocopy-zine', paletteIdx: 5, pairingIdx: 6, seed: 'UNF-5058-PZ', halftone: 0.5, grain: 0.34 },
  { presetIdx: 10, systemId: 'magazine-spread', paletteIdx: 0, pairingIdx: 7, seed: 'UNF-6169-MS', grain: 0.16 },
  { presetIdx: 1, systemId: 'brutalist-block', paletteIdx: 10, pairingIdx: 8, seed: 'UNF-7270-BB', grain: 0.2 },
  { presetIdx: 6, systemId: 'echo-repetition', paletteIdx: 8, pairingIdx: 4, seed: 'UNF-8381-ER', grain: 0.15 },
  { presetIdx: 5, systemId: 'concrete-scatter', paletteIdx: 11, pairingIdx: 9, seed: 'UNF-9492-CS', grain: 0.16 },
];

export function buildCuratedGallery(): CuratedSpecimenSpec[] {
  return CURATED_PAIRS.map((item, idx) => {
    const preset = BRAND_PRESETS[item.presetIdx % BRAND_PRESETS.length];
    const palette = PALETTES[item.paletteIdx % PALETTES.length];
    const pairing = FONT_PAIRINGS[item.pairingIdx % FONT_PAIRINGS.length];
    const system =
      COMPOSITION_SYSTEMS.find((s) => s.id === item.systemId) || COMPOSITION_SYSTEMS[0];

    return {
      id: `specimen-${idx + 1}`,
      config: {
        input: { ...preset.input },
        seed: item.seed,
        aspectRatio: '3:4',
        systemId: system.id,
        paletteId: palette.id,
        pairingId: pairing.id,
        locks: { ...DEFAULT_LOCKS },
        adjustments: {
          scaleBias: 1,
          trackingBias: 0,
          leadingBias: 1,
          grainIntensity: item.grain ?? 0.16,
          halftoneIntensity: item.halftone ?? 0,
          distressIntensity: system.id === 'photocopy-zine' ? 0.5 : 0,
          showCropMarks: idx % 5 === 0,
          showGridGuides: false,
          invertSurface: Boolean(item.invert),
          productFormOverride: item.formOverride ?? 'auto',
        },
      },
    };
  });
}

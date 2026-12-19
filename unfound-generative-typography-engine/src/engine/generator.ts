import { ASPECT_RATIOS, invertPalette, PALETTES } from './palettes';
import { SeededRNG } from './prng';
import { SystemContext } from './systems/helpers';
import {
  buildCoatComposition,
  buildFootwearComposition,
  buildHandbagComposition,
  buildJewelleryComposition,
  buildWatchComposition,
} from './systems/productFormsA';
import {
  buildCeramicsComposition,
  buildEyewearComposition,
  buildFurnitureComposition,
  buildPerfumeComposition,
  buildPrintComposition,
} from './systems/productFormsB';
import {
  buildBrutalistBlock,
  buildCondensedMonolith,
  buildFragmentedCrop,
  buildOverlappingStrata,
  buildSerifSansDialogue,
  buildSwissGrid,
  buildVerticalAxis,
} from './systems/systemsA';
import {
  buildArchivalIndex,
  buildConcreteScatter,
  buildEchoRepetition,
  buildMagazineSpread,
  buildNumericalMatrix,
  buildPhotocopyZine,
  buildScaleAbyss,
} from './systems/systemsB';
import { normalizeTokens } from './tokens';
import {
  ClipDef,
  CompositionScene,
  GenerationConfig,
  PaletteSpec,
  PathDef,
  ProductFormId,
  SystemId,
} from './types';
import { COMPOSITION_SYSTEMS, FONT_PAIRINGS } from './typography';

const PURE_TYPOGRAPHY_BUILDERS: Record<
  Exclude<SystemId, 'product-architecture'>,
  (ctx: SystemContext) => {
    layers: CompositionScene['layers'];
    variationTag: string;
  }
> = {
  'condensed-monolith': buildCondensedMonolith,
  'fragmented-crop': buildFragmentedCrop,
  'swiss-grid': buildSwissGrid,
  'brutalist-block': buildBrutalistBlock,
  'serif-sans-dialogue': buildSerifSansDialogue,
  'vertical-axis': buildVerticalAxis,
  'overlapping-strata': buildOverlappingStrata,
  'scale-abyss': buildScaleAbyss,
  'archival-index': buildArchivalIndex,
  'photocopy-zine': buildPhotocopyZine,
  'magazine-spread': buildMagazineSpread,
  'numerical-matrix': buildNumericalMatrix,
  'echo-repetition': buildEchoRepetition,
  'concrete-scatter': buildConcreteScatter,
};

const PRODUCT_FORM_BUILDERS: Record<
  Exclude<ProductFormId, 'unknown'>,
  (ctx: SystemContext) => {
    layers: CompositionScene['layers'];
    variationTag: string;
  }
> = {
  coat: buildCoatComposition,
  footwear: buildFootwearComposition,
  handbag: buildHandbagComposition,
  jewellery: buildJewelleryComposition,
  watch: buildWatchComposition,
  furniture: buildFurnitureComposition,
  eyewear: buildEyewearComposition,
  perfume: buildPerfumeComposition,
  ceramics: buildCeramicsComposition,
  print: buildPrintComposition,
};

export function generateComposition(config: GenerationConfig): CompositionScene {
  const aspect = ASPECT_RATIOS[config.aspectRatio] || ASPECT_RATIOS['3:4'];
  const tokens = normalizeTokens(config.input);

  const rootRng = new SeededRNG(config.seed);
  const layoutRng = new SeededRNG(config.layoutSeed || config.seed).fork('layout');
  const textureRng = rootRng.fork('texture');

  const systemMeta =
    COMPOSITION_SYSTEMS.find((s) => s.id === config.systemId) || COMPOSITION_SYSTEMS[0];

  let basePalette: PaletteSpec =
    PALETTES.find((p) => p.id === config.paletteId) || PALETTES[0];
  if (config.adjustments.invertSurface) {
    basePalette = invertPalette(basePalette);
  }

  const pairing =
    FONT_PAIRINGS.find((f) => f.id === config.pairingId) || FONT_PAIRINGS[0];

  const clipDefs: ClipDef[] = [];
  const pathDefs: PathDef[] = [];

  const override = config.adjustments.productFormOverride ?? 'auto';
  const resolvedForm: ProductFormId =
    override === 'pure-type'
      ? 'unknown'
      : override === 'auto'
        ? tokens.detectedForm
        : override;

  const ctx: SystemContext = {
    width: aspect.width,
    height: aspect.height,
    rng: layoutRng,
    tokens,
    palette: basePalette,
    pairing,
    adjustments: config.adjustments,
    clipDefs,
    pathDefs,
  };

  let result: { layers: CompositionScene['layers']; variationTag: string };
  let activeForm: ProductFormId = 'unknown';

  if (systemMeta.id === 'product-architecture' && resolvedForm !== 'unknown') {
    activeForm = resolvedForm;
    const productBuilder = PRODUCT_FORM_BUILDERS[resolvedForm];
    result = productBuilder(ctx);
  } else {
    // Fallback to pure experimental typography systems if category is unknown or another system selected
    const pureId: Exclude<SystemId, 'product-architecture'> =
      systemMeta.id === 'product-architecture'
        ? layoutRng.pick(Object.keys(PURE_TYPOGRAPHY_BUILDERS) as Exclude<SystemId, 'product-architecture'>[])
        : systemMeta.id;
    result = PURE_TYPOGRAPHY_BUILDERS[pureId](ctx);
  }

  // Procedural texture adjustments
  const defaultDistress = systemMeta.id === 'photocopy-zine' ? 0.55 : 0;
  const distress = Math.max(config.adjustments.distressIntensity, defaultDistress);
  const halftone =
    systemMeta.id === 'photocopy-zine'
      ? Math.max(0.35, config.adjustments.halftoneIntensity)
      : config.adjustments.halftoneIntensity;

  const grain = Math.min(
    1,
    Math.max(0, config.adjustments.grainIntensity + textureRng.range(-0.02, 0.02))
  );

  return {
    width: aspect.width,
    height: aspect.height,
    seed: config.seed,
    systemId: systemMeta.id,
    systemMeta,
    palette: basePalette,
    pairing,
    variationTag: result.variationTag,
    activeForm,
    textures: {
      grain,
      halftone,
      distress,
      cropMarks: config.adjustments.showCropMarks,
      gridGuides: config.adjustments.showGridGuides,
    },
    clipDefs,
    pathDefs,
    layers: result.layers,
    tokens,
  };
}

/**
 * Generates a randomized next config while honoring all element locks.
 */
export function randomizeWithLocks(
  current: GenerationConfig,
  nextSeed: string
): GenerationConfig {
  const rng = new SeededRNG(nextSeed);

  const nextSystemId = current.locks.system
    ? current.systemId
    : rng.chance(0.55)
      ? 'product-architecture'
      : rng.pick(COMPOSITION_SYSTEMS).id;

  const nextPaletteId = current.locks.palette
    ? current.paletteId
    : rng.pick(PALETTES).id;

  const nextPairingId = current.locks.typography
    ? current.pairingId
    : rng.pick(FONT_PAIRINGS).id;

  const nextLayoutSeed = current.locks.layout
    ? current.layoutSeed || current.seed
    : nextSeed;

  const nextAdjustments = current.locks.texture
    ? current.adjustments
    : {
        ...current.adjustments,
        grainIntensity: Number(rng.range(0.08, 0.32).toFixed(2)),
        halftoneIntensity: rng.chance(0.3) ? Number(rng.range(0.15, 0.42).toFixed(2)) : 0,
        distressIntensity: nextSystemId === 'photocopy-zine' ? 0.5 : rng.chance(0.12) ? 0.22 : 0,
        invertSurface: rng.chance(0.18),
      };

  return {
    ...current,
    seed: nextSeed,
    layoutSeed: nextLayoutSeed,
    systemId: nextSystemId,
    paletteId: nextPaletteId,
    pairingId: nextPairingId,
    adjustments: nextAdjustments,
  };
}

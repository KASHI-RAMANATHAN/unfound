export type ProductFormId =
  | 'coat'
  | 'footwear'
  | 'handbag'
  | 'jewellery'
  | 'watch'
  | 'furniture'
  | 'eyewear'
  | 'perfume'
  | 'ceramics'
  | 'print'
  | 'unknown';

export type ProductFormOverride = 'auto' | 'pure-type' | Exclude<ProductFormId, 'unknown'>;

export type SystemId =
  | 'product-architecture'
  | 'condensed-monolith'
  | 'fragmented-crop'
  | 'swiss-grid'
  | 'brutalist-block'
  | 'serif-sans-dialogue'
  | 'vertical-axis'
  | 'overlapping-strata'
  | 'scale-abyss'
  | 'archival-index'
  | 'photocopy-zine'
  | 'magazine-spread'
  | 'numerical-matrix'
  | 'echo-repetition'
  | 'concrete-scatter';

export type AspectRatioId = '3:4' | '4:5' | '1:1' | '16:9' | '2:3';

export interface AspectRatioSpec {
  id: AspectRatioId;
  label: string;
  width: number;
  height: number;
  note: string;
}

export interface CompositionInput {
  brandName: string;
  productName: string;
  category: string;
  city: string;
  collectionName: string;
  description: string;
  issueCode: string;
}

export interface NormalizedTokens {
  brand: string;
  brandWords: string[];
  product: string;
  productWords: string[];
  category: string;
  city: string;
  collection: string;
  description: string;
  issueCode: string;
  primaryHeadline: string;
  secondarySubject: string;
  monogram: string;
  indexNumber: string;
  hasProduct: boolean;
  hasCategory: boolean;
  hasCity: boolean;
  hasCollection: boolean;
  hasDescription: boolean;
  detectedForm: ProductFormId;
}

export interface PaletteSpec {
  id: string;
  name: string;
  bg: string;
  ink: string;
  muted: string;
  accent: string;
  rule: string;
  surface: string;
  isDark: boolean;
}

export interface FontPairingSpec {
  id: string;
  name: string;
  classification: string;
  displayFont: string;
  displayWeight: number;
  displayStyle: 'normal' | 'italic';
  displayTracking: number;
  secondaryFont: string;
  secondaryWeight: number;
  secondaryStyle: 'normal' | 'italic';
  monoFont: string;
  condensed: boolean;
}

export interface SystemMeta {
  id: SystemId;
  code: string;
  name: string;
  discipline: string;
  summary: string;
  idealFor: string;
}

export interface ElementLocks {
  system: boolean;
  palette: boolean;
  typography: boolean;
  layout: boolean;
  texture: boolean;
}

export interface StudioAdjustments {
  scaleBias: number; // 0.75 to 1.35
  trackingBias: number; // -0.06 to 0.14 em
  leadingBias: number; // 0.78 to 1.35
  grainIntensity: number; // 0 to 1
  halftoneIntensity: number; // 0 to 1
  distressIntensity: number; // 0 to 1
  showCropMarks: boolean;
  showGridGuides: boolean;
  invertSurface: boolean;
  productFormOverride?: ProductFormOverride;
}

export interface GenerationConfig {
  input: CompositionInput;
  seed: string;
  layoutSeed?: string;
  aspectRatio: AspectRatioId;
  systemId: SystemId;
  paletteId: string;
  pairingId: string;
  locks: ElementLocks;
  adjustments: StudioAdjustments;
}

export interface ClipDef {
  id: string;
  x: number;
  y: number;
  width: number;
  height: number;
  polygonPoints?: string;
  pathD?: string;
  extraPaths?: string[];
}

export interface PathDef {
  id: string;
  d: string;
}

export type SceneLayer =
  | {
      kind: 'rect';
      x: number;
      y: number;
      width: number;
      height: number;
      fill?: string;
      stroke?: string;
      strokeWidth?: number;
      opacity?: number;
      dashArray?: string;
      rotate?: { angle: number; cx: number; cy: number };
      clipPathId?: string;
    }
  | {
      kind: 'line';
      x1: number;
      y1: number;
      x2: number;
      y2: number;
      stroke: string;
      strokeWidth: number;
      opacity?: number;
      dashArray?: string;
      clipPathId?: string;
    }
  | {
      kind: 'circle';
      cx: number;
      cy: number;
      r: number;
      fill?: string;
      stroke?: string;
      strokeWidth?: number;
      opacity?: number;
      dashArray?: string;
      clipPathId?: string;
    }
  | {
      kind: 'path';
      d: string;
      fill?: string;
      stroke?: string;
      strokeWidth?: number;
      opacity?: number;
      dashArray?: string;
      strokeLinecap?: 'butt' | 'round' | 'square';
      strokeLinejoin?: 'miter' | 'round' | 'bevel';
      clipPathId?: string;
      filterId?: string;
      transform?: string;
    }
  | {
      kind: 'text';
      text: string;
      x: number;
      y: number;
      fontFamily: string;
      fontSize: number;
      fontWeight?: number | string;
      fontStyle?: 'normal' | 'italic';
      letterSpacing?: number; // px
      fill?: string;
      stroke?: string;
      strokeWidth?: number;
      textAnchor?: 'start' | 'middle' | 'end';
      dominantBaseline?: 'alphabetic' | 'hanging' | 'middle' | 'central' | 'text-after-edge';
      opacity?: number;
      rotate?: { angle: number; cx: number; cy: number };
      skewX?: number;
      scaleX?: number;
      scaleY?: number;
      clipPathId?: string;
      filterId?: string;
    }
  | {
      kind: 'textPath';
      text: string;
      pathId: string;
      startOffset?: string;
      fontFamily: string;
      fontSize: number;
      fontWeight?: number | string;
      fontStyle?: 'normal' | 'italic';
      letterSpacing?: number;
      fill?: string;
      textAnchor?: 'start' | 'middle' | 'end';
      opacity?: number;
    }
  | {
      kind: 'group';
      opacity?: number;
      clipPathId?: string;
      filterId?: string;
      transform?: string;
      children: SceneLayer[];
    };

export interface CompositionScene {
  width: number;
  height: number;
  seed: string;
  systemId: SystemId;
  systemMeta: SystemMeta;
  palette: PaletteSpec;
  pairing: FontPairingSpec;
  variationTag: string;
  activeForm: ProductFormId;
  textures: {
    grain: number;
    halftone: number;
    distress: number;
    cropMarks: boolean;
    gridGuides: boolean;
  };
  clipDefs: ClipDef[];
  pathDefs: PathDef[];
  layers: SceneLayer[];
  tokens: NormalizedTokens;
}

export interface GalleryItem {
  id: string;
  config: GenerationConfig;
  pinned?: boolean;
  curatorialNote?: string;
}

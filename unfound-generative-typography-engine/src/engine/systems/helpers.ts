import { SeededRNG } from '../prng';
import {
  ClipDef,
  FontPairingSpec,
  NormalizedTokens,
  PaletteSpec,
  PathDef,
  SceneLayer,
  StudioAdjustments,
} from '../types';
import { wrapTextToWidth } from '../measure';

export interface SystemContext {
  width: number;
  height: number;
  rng: SeededRNG;
  tokens: NormalizedTokens;
  palette: PaletteSpec;
  pairing: FontPairingSpec;
  adjustments: StudioAdjustments;
  clipDefs: ClipDef[];
  pathDefs: PathDef[];
}

export function pushCrosshair(
  layers: SceneLayer[],
  x: number,
  y: number,
  size: number,
  stroke: string,
  strokeWidth = 0.85,
  opacity = 0.7
) {
  layers.push(
    {
      kind: 'line',
      x1: x - size,
      y1: y,
      x2: x + size,
      y2: y,
      stroke,
      strokeWidth,
      opacity,
    },
    {
      kind: 'line',
      x1: x,
      y1: y - size,
      x2: x,
      y2: y + size,
      stroke,
      strokeWidth,
      opacity,
    }
  );
}

export function pushDescriptionBlock(
  layers: SceneLayer[],
  text: string,
  x: number,
  y: number,
  maxWidth: number,
  fontSize: number,
  lineHeight: number,
  fontFamily: string,
  fill: string,
  align: 'start' | 'middle' | 'end' = 'start',
  maxLines = 4,
  opacity = 0.88
): number {
  if (!text.trim()) return y;
  const wrapped = wrapTextToWidth(text, maxWidth, fontFamily, fontSize, 400, 'normal', 0);
  const clipped = wrapped.slice(0, maxLines);
  clipped.forEach((line, idx) => {
    layers.push({
      kind: 'text',
      text: line,
      x,
      y: y + idx * fontSize * lineHeight,
      fontFamily,
      fontSize,
      fontWeight: 400,
      fill,
      textAnchor: align,
      dominantBaseline: 'hanging',
      opacity,
    });
  });
  return y + clipped.length * fontSize * lineHeight;
}

export function buildEditorialHeaderLine(tokens: NormalizedTokens): string {
  const parts = [tokens.issueCode, tokens.category, tokens.city].filter(Boolean);
  return parts.join('  /  ').toUpperCase();
}

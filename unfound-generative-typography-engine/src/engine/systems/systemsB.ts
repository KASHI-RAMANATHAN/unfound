import {
  buildFittedDisplayBlock,
  fitFontSizeToWidth,
  measureTextWidth,
  wrapTextToWidth,
} from '../measure';
import { SceneLayer } from '../types';
import {
  buildEditorialHeaderLine,
  pushCrosshair,
  pushDescriptionBlock,
  SystemContext,
} from './helpers';

/**
 * 08. EXTREME SCALE CONTRAST
 * Colossal 1–2 character monogram occupying 70%+ of the field
 * juxtaposed with 7–9pt archival micro-annotations in deliberate void.
 */
export function buildScaleAbyss(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.06);
  const mode = rng.pick(['bleed-corner', 'centered-abyss', 'split-glyph'] as const);
  const glyph = tokens.monogram;
  const glyphSize = Math.round(Math.min(width, height) * (mode === 'centered-abyss' ? 0.72 : 0.96) * adjustments.scaleBias);

  let gx = width * 0.5;
  let gy = height * 0.48;
  let anchor: 'start' | 'middle' | 'end' = 'middle';

  if (mode === 'bleed-corner') {
    gx = width * 0.04;
    gy = height * 0.45;
    anchor = 'start';
  } else if (mode === 'split-glyph') {
    gx = width * 0.96;
    gy = height * 0.56;
    anchor = 'end';
  }

  layers.push({
    kind: 'text',
    text: glyph,
    x: gx,
    y: gy,
    fontFamily: pairing.displayFont,
    fontSize: glyphSize,
    fontWeight: pairing.displayWeight,
    fontStyle: pairing.displayStyle,
    letterSpacing: glyphSize * -0.05,
    fill: mode === 'split-glyph' ? 'none' : palette.ink,
    stroke: mode === 'split-glyph' ? palette.ink : undefined,
    strokeWidth: mode === 'split-glyph' ? 2.2 : undefined,
    textAnchor: anchor,
    dominantBaseline: 'central',
    opacity: mode === 'centered-abyss' ? 0.16 : 0.95,
  });

  // Micro-typography floating with deliberate editorial precision
  const microSize = Math.max(10, Math.round(width * 0.0125));
  const titleSize = fitFontSizeToWidth(
    tokens.brand.toUpperCase(),
    width - margin * 2,
    pairing.secondaryFont,
    600,
    'normal',
    0.12,
    14,
    Math.round(width * 0.028)
  );

  const infoX = mode === 'bleed-corner' ? width - margin : margin;
  const infoAnchor = mode === 'bleed-corner' ? 'end' : 'start';

  layers.push({
    kind: 'text',
    text: tokens.issueCode.toUpperCase(),
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: microSize,
    letterSpacing: microSize * 0.24,
    fill: palette.accent,
    dominantBaseline: 'hanging',
  });

  layers.push({
    kind: 'text',
    text: tokens.brand.toUpperCase(),
    x: infoX,
    y: mode === 'centered-abyss' ? height * 0.48 - titleSize * 0.6 : height - margin - 72,
    fontFamily: pairing.secondaryFont,
    fontSize: titleSize,
    fontWeight: 600,
    letterSpacing: titleSize * 0.12,
    fill: palette.ink,
    textAnchor: mode === 'centered-abyss' ? 'middle' : infoAnchor,
    dominantBaseline: 'hanging',
  });

  if (tokens.hasProduct) {
    layers.push({
      kind: 'text',
      text: tokens.product,
      x: mode === 'centered-abyss' ? width / 2 : infoX,
      y: mode === 'centered-abyss' ? height * 0.48 + titleSize * 0.9 : height - margin - 34,
      fontFamily: pairing.monoFont,
      fontSize: microSize * 1.15,
      letterSpacing: microSize * 0.08,
      fill: palette.muted,
      textAnchor: mode === 'centered-abyss' ? 'middle' : infoAnchor,
      dominantBaseline: 'hanging',
    });
  }

  layers.push({
    kind: 'text',
    text: [tokens.category, tokens.city, tokens.collection].filter(Boolean).join('  ·  ').toUpperCase(),
    x: width - margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: microSize,
    letterSpacing: microSize * 0.16,
    fill: palette.muted,
    textAnchor: 'end',
    dominantBaseline: 'hanging',
  });

  return { layers, variationTag: mode };
}

/**
 * 09. MINIMAL ARCHIVAL INDEX
 * Museum specimen / accession sheet with ruled catalogue table and restrained framing.
 */
export function buildArchivalIndex(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.055);
  const innerW = width - margin * 2;
  const monoSize = Math.max(10, Math.round(width * 0.0125));
  const tableTop = Math.round(height * 0.52);

  // Outer museum frame
  layers.push({
    kind: 'rect',
    x: margin,
    y: margin,
    width: innerW,
    height: height - margin * 2,
    fill: 'none',
    stroke: palette.rule,
    strokeWidth: 0.9,
  });

  const pad = Math.round(width * 0.032);
  const headerBarY = margin + pad * 1.65;

  layers.push({
    kind: 'text',
    text: `UNFOUND ARCHIVE  ·  ${tokens.issueCode.toUpperCase()}`,
    x: margin + pad,
    y: margin + pad * 0.65,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.18,
    fill: palette.muted,
    dominantBaseline: 'hanging',
  });

  layers.push({
    kind: 'text',
    text: `INDEX ${tokens.indexNumber}`,
    x: width - margin - pad,
    y: margin + pad * 0.65,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.18,
    fill: palette.accent,
    textAnchor: 'end',
    dominantBaseline: 'hanging',
  });

  layers.push({
    kind: 'line',
    x1: margin,
    y1: headerBarY,
    x2: width - margin,
    y2: headerBarY,
    stroke: palette.rule,
    strokeWidth: 0.9,
  });

  // Specimen aperture in upper chamber
  const chamberH = tableTop - headerBarY;
  const fitted = buildFittedDisplayBlock(
    tokens.brand,
    innerW - pad * 2,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    pairing.displayTracking + adjustments.trackingBias,
    2,
    30,
    Math.round(chamberH * 0.42 * adjustments.scaleBias)
  );
  const totalTextH = fitted.lines.length * fitted.fontSize * 0.96;
  const specStartY = headerBarY + (chamberH - totalTextH) / 2;

  const specAlign = rng.pick(['start', 'middle', 'end'] as const);
  const specX =
    specAlign === 'middle' ? width / 2 : specAlign === 'end' ? width - margin - pad : margin + pad;

  fitted.lines.forEach((ln, i) => {
    layers.push({
      kind: 'text',
      text: ln,
      x: specX,
      y: specStartY + i * fitted.fontSize * 0.96,
      fontFamily: pairing.displayFont,
      fontSize: fitted.fontSize,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      letterSpacing: fitted.fontSize * (pairing.displayTracking + adjustments.trackingBias),
      fill: palette.ink,
      textAnchor: specAlign,
      dominantBaseline: 'hanging',
    });
  });

  // Ruled catalogue table
  const rows: [string, string][] = [
    ['01  BRAND / MAKER', tokens.brand],
    ['02  OBJECT / TITLE', tokens.product || '—'],
    ['03  DISCIPLINE', tokens.category || '—'],
    ['04  ORIGIN', tokens.city || '—'],
    ['05  SERIES / EDITION', tokens.collection || '—'],
  ];

  const rowH = Math.round((height - margin - tableTop - (tokens.hasDescription ? 95 : 24)) / rows.length);
  const colSplitX = margin + innerW * 0.38;

  layers.push({
    kind: 'line',
    x1: colSplitX,
    y1: tableTop,
    x2: colSplitX,
    y2: tableTop + rows.length * rowH,
    stroke: palette.rule,
    strokeWidth: 0.8,
  });

  rows.forEach(([key, val], idx) => {
    const ry = tableTop + idx * rowH;
    layers.push({
      kind: 'line',
      x1: margin,
      y1: ry,
      x2: width - margin,
      y2: ry,
      stroke: palette.rule,
      strokeWidth: 0.8,
    });
    layers.push({
      kind: 'text',
      text: key,
      x: margin + pad,
      y: ry + rowH / 2,
      fontFamily: pairing.monoFont,
      fontSize: monoSize * 0.95,
      letterSpacing: monoSize * 0.12,
      fill: palette.muted,
      dominantBaseline: 'central',
    });
    layers.push({
      kind: 'text',
      text: val,
      x: colSplitX + pad * 0.8,
      y: ry + rowH / 2,
      fontFamily: pairing.secondaryFont,
      fontSize: Math.max(12, Math.round(width * 0.017)),
      fontWeight: 500,
      fill: palette.ink,
      dominantBaseline: 'central',
    });
  });

  const tableEnd = tableTop + rows.length * rowH;
  layers.push({
    kind: 'line',
    x1: margin,
    y1: tableEnd,
    x2: width - margin,
    y2: tableEnd,
    stroke: palette.rule,
    strokeWidth: 0.8,
  });

  if (tokens.hasDescription) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin + pad,
      tableEnd + 18,
      innerW - pad * 2,
      Math.max(11, Math.round(width * 0.0135)),
      1.45,
      pairing.secondaryFont,
      palette.muted,
      'start',
      2
    );
  }

  return { layers, variationTag: 'accession-plate' };
}

/**
 * 10. PHOTOCOPY & DISTRESSED PRINT
 * Zine / xerography aesthetic with skewed ink strips, halftone overlays,
 * double-struck overprint ghosting, and displacement distress filter.
 */
export function buildPhotocopyZine(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.05);
  const innerW = width - margin * 2;
  const skewAngle = rng.range(-2.6, 2.6);

  // Subtle halftone block patch behind composition
  layers.push({
    kind: 'rect',
    x: margin,
    y: Math.round(height * 0.16),
    width: innerW,
    height: Math.round(height * 0.56),
    fill: 'url(#unfound-halftone)',
    opacity: 0.35,
  });

  // Overprint ghost layer + distressed ink layer
  const fitted = buildFittedDisplayBlock(
    tokens.primaryHeadline,
    innerW * 0.92,
    pairing.displayFont,
    800,
    'normal',
    -0.02 + adjustments.trackingBias,
    3,
    46,
    Math.round(height * 0.25 * adjustments.scaleBias)
  );
  const blockY = Math.round(height * 0.2);
  const lineStep = fitted.fontSize * 0.92 * adjustments.leadingBias;

  const stripChildren: SceneLayer[] = [];
  fitted.lines.forEach((ln, idx) => {
    const stripY = blockY + idx * (lineStep + 18);
    const stripTilt = rng.range(-2.2, 2.2);
    const cx = width / 2;
    const cy = stripY + fitted.fontSize * 0.45;

    // Paper-cut / xerox strip rectangle
    stripChildren.push({
      kind: 'rect',
      x: margin + rng.range(-6, 10),
      y: stripY - 6,
      width: innerW - rng.range(0, 24),
      height: fitted.fontSize * 0.96 + 12,
      fill: idx % 2 === 0 ? palette.ink : palette.accent,
      rotate: { angle: stripTilt, cx, cy },
    });

    // Double-struck ghost offset
    stripChildren.push({
      kind: 'text',
      text: ln,
      x: width / 2 + 4,
      y: stripY + 3,
      fontFamily: pairing.displayFont,
      fontSize: fitted.fontSize,
      fontWeight: 800,
      letterSpacing: fitted.fontSize * -0.02,
      fill: palette.ink,
      opacity: 0.35,
      textAnchor: 'middle',
      dominantBaseline: 'hanging',
      rotate: { angle: stripTilt, cx, cy },
    });

    // Crisp knockout text
    stripChildren.push({
      kind: 'text',
      text: ln,
      x: width / 2,
      y: stripY,
      fontFamily: pairing.displayFont,
      fontSize: fitted.fontSize,
      fontWeight: 800,
      letterSpacing: fitted.fontSize * -0.02,
      fill: palette.bg,
      textAnchor: 'middle',
      dominantBaseline: 'hanging',
      rotate: { angle: stripTilt, cx, cy },
    });
  });

  layers.push({
    kind: 'group',
    filterId: 'unfound-distress',
    transform: `rotate(${skewAngle.toFixed(2)} ${width / 2} ${height / 2})`,
    children: stripChildren,
  });

  // Raw zine registration marks & metadata
  const monoSize = Math.max(11, Math.round(width * 0.0135));
  layers.push({
    kind: 'text',
    text: `${tokens.issueCode} // XEROX PLATE`,
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.14,
    fill: palette.ink,
    dominantBaseline: 'hanging',
  });

  if (tokens.secondarySubject) {
    layers.push({
      kind: 'rect',
      x: margin,
      y: height - margin - 94,
      width: Math.min(innerW, measureTextWidth(tokens.secondarySubject, pairing.monoFont, monoSize * 1.25, 600) + 32),
      height: 34,
      fill: palette.ink,
    });
    layers.push({
      kind: 'text',
      text: tokens.secondarySubject.toUpperCase(),
      x: margin + 16,
      y: height - margin - 77,
      fontFamily: pairing.monoFont,
      fontSize: monoSize * 1.15,
      fontWeight: 600,
      letterSpacing: monoSize * 0.1,
      fill: palette.bg,
      dominantBaseline: 'central',
    });
  }

  if (tokens.hasDescription) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin,
      height - margin - 44,
      innerW * 0.78,
      Math.max(11, Math.round(width * 0.0135)),
      1.35,
      pairing.monoFont,
      palette.muted,
      'start',
      2
    );
  }

  pushCrosshair(layers, width - margin - 8, margin + 8, 9, palette.ink, 1.1, 0.85);
  pushCrosshair(layers, width - margin - 8, height - margin - 8, 9, palette.ink, 1.1, 0.85);

  return { layers, variationTag: 'xerox-strips' };
}

/**
 * 11. ASYMMETRIC MAGAZINE SPREAD
 * Gutter-divided publication layout with running masthead, staggered split headline,
 * and structured editorial margin column.
 */
export function buildMagazineSpread(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.055);
  const gutterX = Math.round(width * rng.pick([0.36, 0.44, 0.56] as const));
  const monoSize = Math.max(10, Math.round(width * 0.0125));

  // Masthead top bar
  layers.push({
    kind: 'text',
    text: 'UNFOUND',
    x: margin,
    y: margin,
    fontFamily: pairing.displayFont,
    fontSize: Math.round(width * 0.028),
    fontWeight: 700,
    letterSpacing: width * 0.002,
    fill: palette.ink,
    dominantBaseline: 'hanging',
  });
  layers.push({
    kind: 'text',
    text: buildEditorialHeaderLine(tokens),
    x: width - margin,
    y: margin + 6,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.15,
    fill: palette.muted,
    textAnchor: 'end',
    dominantBaseline: 'hanging',
  });

  const topRuleY = margin + Math.round(width * 0.048);
  layers.push({
    kind: 'line',
    x1: margin,
    y1: topRuleY,
    x2: width - margin,
    y2: topRuleY,
    stroke: palette.ink,
    strokeWidth: 1.1,
  });

  // Vertical magazine gutter
  layers.push({
    kind: 'line',
    x1: gutterX,
    y1: topRuleY,
    x2: gutterX,
    y2: height - margin,
    stroke: palette.rule,
    strokeWidth: 0.85,
  });

  // Left margin column: folio index + product title + description
  const leftW = gutterX - margin - 24;
  let leftY = topRuleY + 28;
  layers.push({
    kind: 'text',
    text: `NO. ${tokens.indexNumber}`,
    x: margin,
    y: leftY,
    fontFamily: pairing.monoFont,
    fontSize: monoSize * 1.1,
    letterSpacing: monoSize * 0.16,
    fill: palette.accent,
    dominantBaseline: 'hanging',
  });
  leftY += 34;

  if (tokens.hasProduct) {
    const pSize = Math.round(width * 0.026);
    const wrappedP = wrapTextToWidth(tokens.product, leftW, pairing.secondaryFont, pSize, 600);
    wrappedP.slice(0, 4).forEach((ln, idx) => {
      layers.push({
        kind: 'text',
        text: ln,
        x: margin,
        y: leftY + idx * pSize * 1.2,
        fontFamily: pairing.secondaryFont,
        fontSize: pSize,
        fontWeight: 600,
        fill: palette.ink,
        dominantBaseline: 'hanging',
      });
    });
    leftY += wrappedP.slice(0, 4).length * pSize * 1.2 + 24;
  }

  if (tokens.hasDescription) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin,
      height - margin - 120,
      leftW,
      Math.max(12, Math.round(width * 0.0145)),
      1.5,
      pairing.secondaryFont,
      palette.muted,
      'start',
      5
    );
  }

  // Right feature column: oversized asymmetric editorial headline
  const rightX = gutterX + 28;
  const rightW = width - rightX - margin;
  const fitted = buildFittedDisplayBlock(
    tokens.brand,
    rightW,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    pairing.displayTracking + adjustments.trackingBias,
    4,
    34,
    Math.round(height * 0.18 * adjustments.scaleBias)
  );

  const headStartY = topRuleY + Math.round((height - topRuleY - margin) * 0.14);
  fitted.lines.forEach((ln, i) => {
    layers.push({
      kind: 'text',
      text: ln,
      x: rightX,
      y: headStartY + i * fitted.fontSize * 0.96 * adjustments.leadingBias,
      fontFamily: pairing.displayFont,
      fontSize: fitted.fontSize,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      letterSpacing: fitted.fontSize * (pairing.displayTracking + adjustments.trackingBias),
      fill: palette.ink,
      dominantBaseline: 'hanging',
    });
  });

  if (tokens.hasCollection) {
    layers.push({
      kind: 'text',
      text: tokens.collection.toUpperCase(),
      x: width - margin,
      y: height - margin,
      fontFamily: pairing.monoFont,
      fontSize: monoSize,
      letterSpacing: monoSize * 0.16,
      fill: palette.ink,
      textAnchor: 'end',
      dominantBaseline: 'text-after-edge',
    });
  }

  return { layers, variationTag: `gutter-${Math.round((gutterX / width) * 100)}` };
}

/**
 * 12. NUMERICAL & TYPOGRAPHIC MATRIX
 * Oversized tabular figures acting as structural scaffolding for brand & collection type.
 */
export function buildNumericalMatrix(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.05);
  const innerW = width - margin * 2;
  const numeral = tokens.indexNumber;

  const numFont = "'Antonio', 'Oswald', sans-serif";
  const numSize = Math.min(
    Math.round(height * 0.78 * adjustments.scaleBias),
    fitFontSizeToWidth(numeral, innerW * 0.95, numFont, 700, 'normal', -0.05, 120, 760)
  );

  const numAlign = rng.pick(['top-right', 'center-bleed', 'bottom-left'] as const);
  let nx = width - margin;
  let ny = margin;
  let nAnchor: 'start' | 'middle' | 'end' = 'end';
  let nBaseline: 'hanging' | 'central' | 'text-after-edge' = 'hanging';

  if (numAlign === 'center-bleed') {
    nx = width / 2;
    ny = height * 0.46;
    nAnchor = 'middle';
    nBaseline = 'central';
  } else if (numAlign === 'bottom-left') {
    nx = margin;
    ny = height - margin + 20;
    nAnchor = 'start';
    nBaseline = 'text-after-edge';
  }

  layers.push({
    kind: 'text',
    text: numeral,
    x: nx,
    y: ny,
    fontFamily: numFont,
    fontSize: numSize,
    fontWeight: 700,
    letterSpacing: numSize * -0.05,
    fill: numAlign === 'center-bleed' ? 'none' : palette.surface,
    stroke: palette.rule,
    strokeWidth: numAlign === 'center-bleed' ? 1.8 : 1.1,
    textAnchor: nAnchor,
    dominantBaseline: nBaseline,
  });

  // Crisp foreground horizontal structural bands
  const monoSize = Math.max(11, Math.round(width * 0.0135));
  const brandY = numAlign === 'bottom-left' ? margin + 52 : Math.round(height * 0.56);

  layers.push({
    kind: 'line',
    x1: margin,
    y1: brandY - 16,
    x2: width - margin,
    y2: brandY - 16,
    stroke: palette.ink,
    strokeWidth: 1.1,
  });

  const fitted = buildFittedDisplayBlock(
    tokens.primaryHeadline,
    innerW,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    pairing.displayTracking + adjustments.trackingBias,
    2,
    32,
    Math.round(height * 0.14 * adjustments.scaleBias)
  );

  fitted.lines.forEach((ln, i) => {
    layers.push({
      kind: 'text',
      text: ln,
      x: margin,
      y: brandY + i * fitted.fontSize * 0.94,
      fontFamily: pairing.displayFont,
      fontSize: fitted.fontSize,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      fill: palette.ink,
      dominantBaseline: 'hanging',
    });
  });

  const subY = brandY + fitted.lines.length * fitted.fontSize * 0.98 + 20;
  if (tokens.hasProduct) {
    layers.push({
      kind: 'text',
      text: tokens.product,
      x: margin,
      y: subY,
      fontFamily: pairing.secondaryFont,
      fontSize: Math.round(width * 0.026),
      fontWeight: 500,
      fill: palette.accent,
      dominantBaseline: 'hanging',
    });
  }

  // Top & bottom matrix coordinates
  layers.push({
    kind: 'text',
    text: `${tokens.issueCode}  ·  ${tokens.category || 'ARCHIVE'}`.toUpperCase(),
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.16,
    fill: palette.muted,
    dominantBaseline: 'hanging',
  });

  if (tokens.hasCity || tokens.hasCollection) {
    layers.push({
      kind: 'text',
      text: [tokens.city, tokens.collection].filter(Boolean).join('  /  ').toUpperCase(),
      x: width - margin,
      y: height - margin,
      fontFamily: pairing.monoFont,
      fontSize: monoSize,
      letterSpacing: monoSize * 0.14,
      fill: palette.muted,
      textAnchor: 'end',
      dominantBaseline: 'text-after-edge',
    });
  }

  return { layers, variationTag: numAlign };
}

/**
 * 13. KINETIC BASELINE ECHO
 * Rhythmic typographic repetition with progressive opacity/outline decay
 * turning the title into structural optical pattern.
 */
export function buildEchoRepetition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.05);
  const innerW = width - margin * 2;
  const count = rng.int(6, 9);
  const cascadeMode = rng.pick(['vertical-fade', 'diagonal-step', 'outline-pulse'] as const);

  const echoFontSize = Math.min(
    Math.round(height * 0.14 * adjustments.scaleBias),
    fitFontSizeToWidth(
      tokens.primaryHeadline,
      innerW * (cascadeMode === 'diagonal-step' ? 0.78 : 0.98),
      pairing.displayFont,
      pairing.displayWeight,
      pairing.displayStyle,
      pairing.displayTracking + adjustments.trackingBias,
      28,
      150
    )
  );

  const startY = margin + 44;
  const availH = height - startY - margin - 90;
  const stepY = availH / count;

  for (let i = 0; i < count; i++) {
    const t = i / (count - 1);
    const isHero = cascadeMode === 'outline-pulse' ? i === Math.floor(count / 2) : i === count - 1;
    const xOffset = cascadeMode === 'diagonal-step' ? t * (innerW * 0.22) : 0;

    layers.push({
      kind: 'text',
      text: tokens.primaryHeadline,
      x: margin + xOffset,
      y: startY + i * stepY,
      fontFamily: pairing.displayFont,
      fontSize: echoFontSize,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      letterSpacing: echoFontSize * (pairing.displayTracking + adjustments.trackingBias),
      fill: isHero ? palette.ink : cascadeMode === 'outline-pulse' ? 'none' : palette.ink,
      stroke: !isHero && cascadeMode === 'outline-pulse' ? palette.ink : undefined,
      strokeWidth: !isHero && cascadeMode === 'outline-pulse' ? 1 : undefined,
      opacity: isHero ? 1 : cascadeMode === 'vertical-fade' ? 0.12 + t * 0.72 : 0.22 + (1 - Math.abs(t - 0.5) * 2) * 0.45,
      dominantBaseline: 'hanging',
    });
  }

  // Footer colophon band
  const monoSize = Math.max(11, Math.round(width * 0.013));
  const footLineY = height - margin - 54;
  layers.push({
    kind: 'line',
    x1: margin,
    y1: footLineY,
    x2: width - margin,
    y2: footLineY,
    stroke: palette.rule,
    strokeWidth: 1,
  });

  if (tokens.hasProduct) {
    layers.push({
      kind: 'text',
      text: tokens.product,
      x: margin,
      y: footLineY + 14,
      fontFamily: pairing.secondaryFont,
      fontSize: Math.round(width * 0.022),
      fontWeight: 500,
      fill: palette.ink,
      dominantBaseline: 'hanging',
    });
  }

  layers.push({
    kind: 'text',
    text: [tokens.issueCode, tokens.category, tokens.city].filter(Boolean).join('  ·  ').toUpperCase(),
    x: width - margin,
    y: footLineY + 18,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.12,
    fill: palette.muted,
    textAnchor: 'end',
    dominantBaseline: 'hanging',
  });

  return { layers, variationTag: cascadeMode };
}

/**
 * 14. CONCRETE COORDINATE MAP
 * Spatial typography distributing individual tokens across weighted quadrants
 * connected by fine vector leaders and registration crosshairs.
 */
export function buildConcreteScatter(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.065);
  const midX = Math.round(width * rng.range(0.42, 0.58));
  const midY = Math.round(height * rng.range(0.42, 0.56));

  // Fine architectural coordinate axes
  layers.push(
    {
      kind: 'line',
      x1: margin,
      y1: midY,
      x2: width - margin,
      y2: midY,
      stroke: palette.rule,
      strokeWidth: 0.75,
      dashArray: '3 5',
    },
    {
      kind: 'line',
      x1: midX,
      y1: margin,
      x2: midX,
      y2: height - margin,
      stroke: palette.rule,
      strokeWidth: 0.75,
      dashArray: '3 5',
    }
  );
  pushCrosshair(layers, midX, midY, 12, palette.accent, 1.1, 0.9);

  // Place brand words across top-left / bottom-right spatial anchors
  const words = tokens.brandWords;
  const wordSize = Math.min(
    Math.round(width * 0.12 * adjustments.scaleBias),
    fitFontSizeToWidth(
      words.reduce((a, b) => (a.length > b.length ? a : b), tokens.brand),
      width * 0.48,
      pairing.displayFont,
      pairing.displayWeight,
      pairing.displayStyle,
      pairing.displayTracking,
      36,
      150
    )
  );

  // Primary brand token top-left quadrant
  layers.push({
    kind: 'text',
    text: (words[0] || tokens.brand).toUpperCase(),
    x: margin,
    y: margin + 24,
    fontFamily: pairing.displayFont,
    fontSize: wordSize,
    fontWeight: pairing.displayWeight,
    fontStyle: pairing.displayStyle,
    fill: palette.ink,
    dominantBaseline: 'hanging',
  });

  if (words.length > 1) {
    layers.push({
      kind: 'text',
      text: words.slice(1).join(' ').toUpperCase(),
      x: width - margin,
      y: midY - 18,
      fontFamily: pairing.displayFont,
      fontSize: wordSize * 0.88,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      fill: palette.ink,
      textAnchor: 'end',
      dominantBaseline: 'text-after-edge',
    });
  }

  const monoSize = Math.max(10, Math.round(width * 0.0125));
  // Coordinate annotations in quadrants
  const anchors = [
    {
      x: width - margin,
      y: margin,
      anchor: 'end' as const,
      label: 'INDEX',
      value: tokens.issueCode.toUpperCase(),
    },
    {
      x: margin,
      y: midY + 28,
      anchor: 'start' as const,
      label: 'OBJECT',
      value: tokens.product || tokens.category,
    },
    {
      x: midX + 24,
      y: height - margin - 48,
      anchor: 'start' as const,
      label: 'PROVENANCE',
      value: [tokens.city, tokens.collection].filter(Boolean).join(' · '),
    },
  ].filter((a) => a.value);

  anchors.forEach((a) => {
    layers.push({
      kind: 'text',
      text: a.label,
      x: a.x,
      y: a.y,
      fontFamily: pairing.monoFont,
      fontSize: monoSize * 0.85,
      letterSpacing: monoSize * 0.16,
      fill: palette.muted,
      textAnchor: a.anchor,
      dominantBaseline: 'hanging',
    });
    layers.push({
      kind: 'text',
      text: a.value,
      x: a.x,
      y: a.y + monoSize * 1.35,
      fontFamily: pairing.secondaryFont,
      fontSize: Math.round(width * 0.02),
      fontWeight: 500,
      fill: palette.ink,
      textAnchor: a.anchor,
      dominantBaseline: 'hanging',
    });
  });

  if (tokens.hasDescription) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin,
      height - margin - 64,
      midX - margin - 28,
      Math.max(11, Math.round(width * 0.0135)),
      1.45,
      pairing.secondaryFont,
      palette.muted,
      'start',
      3
    );
  }

  return { layers, variationTag: 'coordinate-quadrants' };
}

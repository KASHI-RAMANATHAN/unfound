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
 * 01. OVERSIZED CONDENSED MONOLITH
 * Monumental edge-to-edge condensed lines stacked at compressed leading
 * with alternating alignments, hairline rules, and archival margin metadata.
 */
export function buildCondensedMonolith(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.048);
  const innerW = width - margin * 2;
  const variant = rng.pick(['alternating-tower', 'bottom-monolith', 'stroke-rhythm'] as const);
  const useUppercase = rng.chance(0.85);
  const headlineText = useUppercase ? tokens.primaryHeadline : tokens.brand;

  const displayFont = pairing.condensed ? pairing.displayFont : "'Antonio', sans-serif";
  const displayWeight = pairing.condensed ? pairing.displayWeight : 700;
  const trackingEm = (pairing.displayTracking + adjustments.trackingBias) * 0.9;

  const maxLines = height > width ? 4 : 2;
  const fitted = buildFittedDisplayBlock(
    headlineText,
    innerW * 0.98,
    displayFont,
    displayWeight,
    'normal',
    trackingEm,
    maxLines,
    48,
    Math.round(height * 0.34 * adjustments.scaleBias)
  );

  const metaSize = Math.max(11, Math.round(width * 0.0135));
  const bottomPocketH = tokens.hasDescription ? 132 : 84;
  const maxStackH = Math.max(180, height - margin * 2 - metaSize * 3.4 - bottomPocketH - 24);
  const fontSize = Math.min(
    Math.round(fitted.fontSize * adjustments.scaleBias),
    Math.round(maxStackH / Math.max(1, fitted.lines.length) / (0.88 * adjustments.leadingBias))
  );
  const lineStep = fontSize * 0.88 * adjustments.leadingBias;
  const blockHeight = fitted.lines.length * lineStep;

  // Top editorial index header
  layers.push({
    kind: 'text',
    text: tokens.issueCode.toUpperCase(),
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: metaSize,
    fontWeight: 500,
    letterSpacing: metaSize * 0.14,
    fill: palette.muted,
    dominantBaseline: 'hanging',
  });

  if (tokens.hasCity || tokens.hasCategory) {
    layers.push({
      kind: 'text',
      text: [tokens.category, tokens.city].filter(Boolean).join('  ·  ').toUpperCase(),
      x: width - margin,
      y: margin,
      fontFamily: pairing.monoFont,
      fontSize: metaSize,
      fontWeight: 400,
      letterSpacing: metaSize * 0.1,
      fill: palette.muted,
      textAnchor: 'end',
      dominantBaseline: 'hanging',
    });
  }

  layers.push({
    kind: 'line',
    x1: margin,
    y1: margin + metaSize * 2.1,
    x2: width - margin,
    y2: margin + metaSize * 2.1,
    stroke: palette.rule,
    strokeWidth: 0.9,
  });

  let startY = margin + metaSize * 3.2;
  if (variant === 'bottom-monolith') {
    startY = height - margin - blockHeight - 36;
  } else if (variant === 'alternating-tower') {
    const availForTower = height - margin - bottomPocketH - (margin + metaSize * 3.2);
    startY = margin + metaSize * 3.2 + Math.max(0, (availForTower - blockHeight) * 0.35);
  }

  // Secondary subject placed cleanly in the opposing pocket
  if (tokens.secondarySubject) {
    const subjY =
      variant === 'bottom-monolith'
        ? margin + metaSize * 3.6
        : Math.max(startY + blockHeight + 22, height - margin - bottomPocketH + 8);
    const subjSize = Math.round(width * 0.03);
    layers.push({
      kind: 'text',
      text: tokens.secondarySubject,
      x: margin,
      y: subjY,
      fontFamily: pairing.secondaryFont,
      fontSize: subjSize,
      fontWeight: pairing.secondaryWeight,
      fontStyle: pairing.secondaryStyle,
      fill: palette.ink,
      dominantBaseline: 'hanging',
    });
    if (tokens.hasDescription) {
      pushDescriptionBlock(
        layers,
        tokens.description,
        margin,
        subjY + subjSize * 1.4,
        innerW * 0.62,
        Math.max(12, Math.round(width * 0.014)),
        1.4,
        pairing.secondaryFont,
        palette.muted,
        'start',
        2
      );
    }
  }

  fitted.lines.forEach((line, idx) => {
    const y = startY + idx * lineStep;
    let anchor: 'start' | 'middle' | 'end' = 'start';
    let x = margin;

    if (variant === 'alternating-tower') {
      if (idx % 2 === 1) {
        anchor = 'end';
        x = width - margin;
      }
    } else if (variant === 'stroke-rhythm' && idx === 1) {
      anchor = 'middle';
      x = width / 2;
    }

    const isOutlined = variant === 'stroke-rhythm' && idx % 2 === 1;
    const isAccented = idx === fitted.lines.length - 1 && rng.chance(0.45);

    layers.push({
      kind: 'text',
      text: line,
      x,
      y,
      fontFamily: displayFont,
      fontSize,
      fontWeight: displayWeight,
      letterSpacing: fontSize * trackingEm,
      fill: isOutlined ? 'none' : isAccented ? palette.accent : palette.ink,
      stroke: isOutlined ? palette.ink : undefined,
      strokeWidth: isOutlined ? 1.6 : undefined,
      textAnchor: anchor,
      dominantBaseline: 'hanging',
    });

    if (idx < fitted.lines.length - 1 && variant !== 'bottom-monolith') {
      layers.push({
        kind: 'line',
        x1: margin,
        y1: y + lineStep - 4,
        x2: width - margin,
        y2: y + lineStep - 4,
        stroke: palette.rule,
        strokeWidth: 0.75,
        opacity: 0.75,
      });
    }
  });

  // Footer colophon line
  if (tokens.hasCollection) {
    layers.push({
      kind: 'text',
      text: tokens.collection.toUpperCase(),
      x: width - margin,
      y: height - margin,
      fontFamily: pairing.monoFont,
      fontSize: metaSize,
      letterSpacing: metaSize * 0.14,
      fill: palette.ink,
      textAnchor: 'end',
      dominantBaseline: 'text-after-edge',
    });
  }

  return { layers, variationTag: variant };
}

/**
 * 02. FRAGMENTED & CROPPED FORMS
 * Monumental bleed-cropped glyphs sliced across staggered clip bands
 * with deliberate displacement and undisturbed editorial metadata.
 */
export function buildFragmentedCrop(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, clipDefs } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.055);
  const sliceCount = rng.int(3, 5);
  const axis = rng.pick(['horizontal', 'vertical'] as const);
  const heroWord =
    tokens.brandWords.length > 1 && rng.chance(0.5)
      ? tokens.brandWords.join(' ')
      : tokens.brandWords[0] || tokens.primaryHeadline;

  const baseScale = Math.round(height * 0.42 * adjustments.scaleBias);
  const heroFontSize = Math.max(
    110,
    fitFontSizeToWidth(
      heroWord.toUpperCase(),
      width * 1.18,
      pairing.displayFont,
      pairing.displayWeight,
      pairing.displayStyle,
      pairing.displayTracking + adjustments.trackingBias,
      90,
      baseScale
    )
  );

  const bandTop = Math.round(height * 0.14);
  const bandHeight = Math.round(height * 0.56);

  if (axis === 'horizontal') {
    const sliceH = bandHeight / sliceCount;
    for (let i = 0; i < sliceCount; i++) {
      const clipId = `frag-h-${i}`;
      const cy = bandTop + i * sliceH;
      clipDefs.push({
        id: clipId,
        x: 0,
        y: cy,
        width,
        height: sliceH - 2,
      });
      const shiftX = (i % 2 === 0 ? -1 : 1) * rng.range(18, width * 0.075);
      const isInvertedSlice = i === Math.floor(sliceCount / 2) && rng.chance(0.6);

      if (isInvertedSlice) {
        layers.push({
          kind: 'rect',
          x: margin,
          y: cy,
          width: width - margin * 2,
          height: sliceH - 2,
          fill: palette.ink,
          clipPathId: clipId,
        });
      }

      layers.push({
        kind: 'text',
        text: heroWord.toUpperCase(),
        x: width / 2 + shiftX,
        y: bandTop + bandHeight * 0.54,
        fontFamily: pairing.displayFont,
        fontSize: heroFontSize,
        fontWeight: pairing.displayWeight,
        fontStyle: pairing.displayStyle,
        letterSpacing: heroFontSize * (pairing.displayTracking + adjustments.trackingBias),
        fill: isInvertedSlice ? palette.bg : i % 2 === 1 ? palette.accent : palette.ink,
        textAnchor: 'middle',
        dominantBaseline: 'central',
        clipPathId: clipId,
      });

      layers.push({
        kind: 'line',
        x1: margin,
        y1: cy,
        x2: width - margin,
        y2: cy,
        stroke: palette.rule,
        strokeWidth: 0.75,
        opacity: 0.65,
      });
    }
  } else {
    const sliceW = (width - margin * 2) / sliceCount;
    for (let i = 0; i < sliceCount; i++) {
      const clipId = `frag-v-${i}`;
      const cx = margin + i * sliceW;
      clipDefs.push({
        id: clipId,
        x: cx,
        y: bandTop,
        width: sliceW - 3,
        height: bandHeight,
      });
      const shiftY = (i % 2 === 0 ? -1 : 1) * rng.range(20, height * 0.065);
      layers.push({
        kind: 'text',
        text: heroWord.toUpperCase(),
        x: width / 2,
        y: bandTop + bandHeight * 0.5 + shiftY,
        fontFamily: pairing.displayFont,
        fontSize: heroFontSize,
        fontWeight: pairing.displayWeight,
        fontStyle: pairing.displayStyle,
        letterSpacing: heroFontSize * (pairing.displayTracking + adjustments.trackingBias),
        fill: i === 1 ? palette.accent : palette.ink,
        textAnchor: 'middle',
        dominantBaseline: 'central',
        clipPathId: clipId,
      });

      layers.push({
        kind: 'line',
        x1: cx,
        y1: bandTop,
        x2: cx,
        y2: bandTop + bandHeight,
        stroke: palette.rule,
        strokeWidth: 0.75,
        opacity: 0.6,
      });
    }
  }

  // Registration crosshairs
  pushCrosshair(layers, margin, bandTop - 16, 7, palette.muted);
  pushCrosshair(layers, width - margin, bandTop + bandHeight + 16, 7, palette.muted);

  // Clean metadata footer
  const metaSize = Math.max(11, Math.round(width * 0.0135));
  const footerY = bandTop + bandHeight + 48;

  layers.push({
    kind: 'text',
    text: tokens.brand,
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: metaSize,
    fontWeight: 500,
    letterSpacing: metaSize * 0.16,
    fill: palette.ink,
    dominantBaseline: 'hanging',
  });

  layers.push({
    kind: 'text',
    text: buildEditorialHeaderLine(tokens),
    x: width - margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: metaSize,
    letterSpacing: metaSize * 0.12,
    fill: palette.muted,
    textAnchor: 'end',
    dominantBaseline: 'hanging',
  });

  if (tokens.hasProduct) {
    const prodSize = Math.round(width * 0.036);
    layers.push({
      kind: 'text',
      text: tokens.product,
      x: margin,
      y: footerY,
      fontFamily: pairing.secondaryFont,
      fontSize: prodSize,
      fontWeight: 600,
      fill: palette.ink,
      dominantBaseline: 'hanging',
    });
  }

  if (tokens.hasDescription) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin,
      footerY + (tokens.hasProduct ? Math.round(width * 0.055) : 0),
      width - margin * 2,
      Math.max(12, Math.round(width * 0.0145)),
      1.45,
      pairing.secondaryFont,
      palette.muted,
      'start',
      2
    );
  }

  if (tokens.hasCollection) {
    layers.push({
      kind: 'text',
      text: tokens.collection.toUpperCase(),
      x: width - margin,
      y: height - margin,
      fontFamily: pairing.monoFont,
      fontSize: metaSize,
      letterSpacing: metaSize * 0.14,
      fill: palette.muted,
      textAnchor: 'end',
      dominantBaseline: 'text-after-edge',
    });
  }

  return { layers, variationTag: `${axis}-${sliceCount}slices` };
}

/**
 * 03. SWISS EDITORIAL GRID
 * Strict modular International Typographic Style layout with exposed grid lines,
 * mathematical alignment anchors, and disciplined negative space.
 */
export function buildSwissGrid(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.05);
  const cols = width > height ? 4 : 3;
  const rows = width > height ? 3 : 4;
  const cellW = (width - margin * 2) / cols;
  const cellH = (height - margin * 2) / rows;

  // Exposed structural grid lines
  for (let c = 0; c <= cols; c++) {
    const x = margin + c * cellW;
    layers.push({
      kind: 'line',
      x1: x,
      y1: margin,
      x2: x,
      y2: height - margin,
      stroke: palette.rule,
      strokeWidth: 0.75,
    });
  }
  for (let r = 0; r <= rows; r++) {
    const y = margin + r * cellH;
    layers.push({
      kind: 'line',
      x1: margin,
      y1: y,
      x2: width - margin,
      y2: y,
      stroke: palette.rule,
      strokeWidth: 0.75,
    });
  }

  const headlineCol = rng.pick([0, 1] as const);
  const headlineRow = rng.pick([0, 1] as const);
  const spanCols = cols - headlineCol;
  const pad = Math.round(width * 0.018);

  // Contrasting accent module cell
  const accentCol = headlineCol === 0 ? cols - 1 : 0;
  const accentRow = rows - 1;
  layers.push({
    kind: 'rect',
    x: margin + accentCol * cellW,
    y: margin + accentRow * cellH,
    width: cellW,
    height: cellH,
    fill: palette.ink,
  });

  // Inside inverted cell: index + city
  const monoSize = Math.max(10, Math.round(width * 0.013));
  layers.push({
    kind: 'text',
    text: tokens.indexNumber,
    x: margin + accentCol * cellW + pad,
    y: margin + accentRow * cellH + pad,
    fontFamily: pairing.displayFont,
    fontSize: Math.round(cellH * 0.42),
    fontWeight: pairing.displayWeight,
    fill: palette.bg,
    dominantBaseline: 'hanging',
  });
  if (tokens.hasCity) {
    layers.push({
      kind: 'text',
      text: tokens.city.toUpperCase(),
      x: margin + accentCol * cellW + pad,
      y: margin + (accentRow + 1) * cellH - pad,
      fontFamily: pairing.monoFont,
      fontSize: monoSize,
      letterSpacing: monoSize * 0.12,
      fill: palette.bg,
      dominantBaseline: 'text-after-edge',
    });
  }

  // Primary Headline aligned strictly to grid intersection
  const targetHeadW = spanCols * cellW - pad * 2;
  const fitted = buildFittedDisplayBlock(
    tokens.brand,
    targetHeadW,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    pairing.displayTracking + adjustments.trackingBias,
    3,
    36,
    Math.round(cellH * 0.56 * adjustments.scaleBias)
  );
  const headSize = Math.min(fitted.fontSize, Math.round((cellH * 1.65) / fitted.lines.length));
  const headX = margin + headlineCol * cellW + pad;
  const headY = margin + headlineRow * cellH + pad;

  fitted.lines.forEach((line, i) => {
    layers.push({
      kind: 'text',
      text: line,
      x: headX,
      y: headY + i * headSize * 0.94 * adjustments.leadingBias,
      fontFamily: pairing.displayFont,
      fontSize: headSize,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      letterSpacing: headSize * (pairing.displayTracking + adjustments.trackingBias),
      fill: palette.ink,
      dominantBaseline: 'hanging',
    });
  });

  // Top-left / alternate column tabular metadata stack
  const metaCol = headlineCol === 0 ? 0 : 0;
  const metaRow = headlineRow === 0 ? rows - 2 : 0;
  const metaX = margin + metaCol * cellW + pad;
  let metaY = margin + metaRow * cellH + pad;

  const entries = [
    { label: 'OBJECT', value: tokens.product },
    { label: 'DISCIPLINE', value: tokens.category },
    { label: 'SERIES', value: tokens.collection },
  ].filter((e) => e.value);

  entries.forEach((entry) => {
    layers.push({
      kind: 'text',
      text: entry.label,
      x: metaX,
      y: metaY,
      fontFamily: pairing.monoFont,
      fontSize: monoSize * 0.85,
      letterSpacing: monoSize * 0.14,
      fill: palette.muted,
      dominantBaseline: 'hanging',
    });
    const valSize = Math.max(12, Math.round(width * 0.017));
    const wrappedVal = wrapTextToWidth(
      entry.value,
      cellW - pad * 2,
      pairing.secondaryFont,
      valSize,
      500
    );
    wrappedVal.slice(0, 2).forEach((ln, li) => {
      layers.push({
        kind: 'text',
        text: ln,
        x: metaX,
        y: metaY + monoSize * 1.25 + li * valSize * 1.2,
        fontFamily: pairing.secondaryFont,
        fontSize: valSize,
        fontWeight: 500,
        fill: palette.ink,
        dominantBaseline: 'hanging',
      });
    });
    metaY += monoSize * 1.4 + wrappedVal.slice(0, 2).length * valSize * 1.25 + 14;
  });

  // Description in open middle/lower cell
  if (tokens.hasDescription) {
    const descCol = accentCol === 0 ? 1 : 0;
    const descRow = rows - 1;
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin + descCol * cellW + pad,
      margin + descRow * cellH + pad,
      cellW * (cols - 1) - pad * 2,
      Math.max(12, Math.round(width * 0.0145)),
      1.45,
      pairing.secondaryFont,
      palette.muted,
      'start',
      4
    );
  }

  // Issue marker top right
  layers.push({
    kind: 'text',
    text: tokens.issueCode.toUpperCase(),
    x: width - margin - pad,
    y: margin + pad,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.14,
    fill: palette.accent,
    textAnchor: 'end',
    dominantBaseline: 'hanging',
  });

  return { layers, variationTag: `${cols}x${rows}-c${headlineCol}r${headlineRow}` };
}

/**
 * 04. BRUTALIST MONOCHROME
 * Stark ink-vs-paper inversion slabs colliding with heavy grotesque type and raw bars.
 */
export function buildBrutalistBlock(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.04);
  const splitRatio = width > height ? rng.range(0.45, 0.54) : rng.range(0.46, 0.62);
  const topDark = rng.chance(0.5);
  const splitY = Math.round(height * splitRatio);

  if (topDark) {
    layers.push({
      kind: 'rect',
      x: 0,
      y: 0,
      width,
      height: splitY,
      fill: palette.ink,
    });
  } else {
    layers.push({
      kind: 'rect',
      x: 0,
      y: splitY,
      width,
      height: height - splitY,
      fill: palette.ink,
    });
  }

  // Brutalist thick structural bar
  const barY = topDark ? splitY + 14 : splitY - 22;
  layers.push({
    kind: 'rect',
    x: margin,
    y: barY,
    width: width - margin * 2,
    height: 8,
    fill: palette.accent,
  });

  const topColor = topDark ? palette.bg : palette.ink;
  const bottomColor = topDark ? palette.ink : palette.bg;
  const topMuted = topDark ? palette.muted : palette.muted;

  const fitted = buildFittedDisplayBlock(
    tokens.primaryHeadline,
    width - margin * 2,
    pairing.displayFont,
    800,
    'normal',
    -0.03 + adjustments.trackingBias,
    3,
    44,
    Math.round(splitY * 0.45 * adjustments.scaleBias)
  );
  const headSize = Math.min(fitted.fontSize, Math.round((splitY * 0.72) / fitted.lines.length));

  fitted.lines.forEach((line, idx) => {
    layers.push({
      kind: 'text',
      text: line,
      x: margin,
      y: margin + 34 + idx * headSize * 0.9 * adjustments.leadingBias,
      fontFamily: pairing.displayFont,
      fontSize: headSize,
      fontWeight: 800,
      letterSpacing: headSize * (-0.03 + adjustments.trackingBias),
      fill: topColor,
      dominantBaseline: 'hanging',
    });
  });

  // Top-right brutalist stamp block
  const monoSize = Math.max(11, Math.round(width * 0.014));
  layers.push({
    kind: 'text',
    text: `${tokens.issueCode} // ${tokens.city || 'INDIA'}`.toUpperCase(),
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    fontWeight: 600,
    letterSpacing: monoSize * 0.12,
    fill: topMuted,
    dominantBaseline: 'hanging',
  });

  // Lower slab typography
  const lowerStart = splitY + 34;
  let prodBottom = lowerStart;
  if (tokens.hasProduct) {
    const prodFitted = buildFittedDisplayBlock(
      tokens.product.toUpperCase(),
      width - margin * 2,
      pairing.secondaryFont,
      700,
      'normal',
      -0.02,
      2,
      22,
      Math.round(width * 0.056)
    );
    prodFitted.lines.forEach((ln, i) => {
      layers.push({
        kind: 'text',
        text: ln,
        x: margin,
        y: lowerStart + i * prodFitted.fontSize * 1.05,
        fontFamily: pairing.secondaryFont,
        fontSize: prodFitted.fontSize,
        fontWeight: 700,
        letterSpacing: prodFitted.fontSize * -0.02,
        fill: bottomColor,
        dominantBaseline: 'hanging',
      });
    });
    prodBottom = lowerStart + prodFitted.lines.length * prodFitted.fontSize * 1.05 + 14;
  }

  // Raw tabular data rows at bottom
  const specs = [
    ['CATEGORY', tokens.category],
    ['COLLECTION', tokens.collection],
    ['ORIGIN', tokens.city],
  ].filter(([, v]) => v);
  const rowStep = 28;
  const rowStartY = Math.max(prodBottom, height - margin - specs.length * rowStep);

  specs.forEach(([k, v], idx) => {
    const ry = rowStartY + idx * 32;
    layers.push({
      kind: 'line',
      x1: margin,
      y1: ry,
      x2: width - margin,
      y2: ry,
      stroke: bottomColor,
      strokeWidth: 1,
      opacity: 0.35,
    });
    layers.push({
      kind: 'text',
      text: k,
      x: margin,
      y: ry + 8,
      fontFamily: pairing.monoFont,
      fontSize: monoSize,
      letterSpacing: monoSize * 0.14,
      fill: bottomColor,
      opacity: 0.65,
      dominantBaseline: 'hanging',
    });
    layers.push({
      kind: 'text',
      text: v.toUpperCase(),
      x: width - margin,
      y: ry + 8,
      fontFamily: pairing.monoFont,
      fontSize: monoSize,
      fontWeight: 500,
      letterSpacing: monoSize * 0.08,
      fill: bottomColor,
      textAnchor: 'end',
      dominantBaseline: 'hanging',
    });
  });

  return { layers, variationTag: topDark ? 'slab-top' : 'slab-bottom' };
}

/**
 * 05. SERIF / SANS TENSION
 * Contemporary fashion monograph pairing razor-sharp Didone italic display
 * with micro-tracked sans metadata and wide art-book negative space.
 */
export function buildSerifSansDialogue(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.08);
  const innerW = width - margin * 2;
  const serifFont = "'Bodoni Moda', 'Cormorant Garamond', serif";
  const sansFont = "'Plus Jakarta Sans', 'DM Sans', sans-serif";
  const asymmetric = rng.chance(0.55);

  const kickerSize = Math.max(11, Math.round(width * 0.013));
  layers.push({
    kind: 'text',
    text: tokens.brand.toUpperCase(),
    x: asymmetric ? margin : width / 2,
    y: margin,
    fontFamily: sansFont,
    fontSize: kickerSize,
    fontWeight: 600,
    letterSpacing: kickerSize * 0.28,
    fill: palette.ink,
    textAnchor: asymmetric ? 'start' : 'middle',
    dominantBaseline: 'hanging',
  });

  if (tokens.hasCity || tokens.hasCategory) {
    layers.push({
      kind: 'text',
      text: [tokens.category, tokens.city].filter(Boolean).join('  —  '),
      x: asymmetric ? width - margin : width / 2,
      y: asymmetric ? margin : margin + kickerSize * 2.1,
      fontFamily: sansFont,
      fontSize: kickerSize * 0.92,
      fontWeight: 400,
      letterSpacing: kickerSize * 0.14,
      fill: palette.muted,
      textAnchor: asymmetric ? 'end' : 'middle',
      dominantBaseline: 'hanging',
    });
  }

  // Central italic high-contrast serif centerpiece
  const centerpieceText = tokens.hasProduct ? tokens.product : tokens.brand;
  const fitted = buildFittedDisplayBlock(
    centerpieceText,
    innerW * (asymmetric ? 0.92 : 0.88),
    serifFont,
    600,
    'italic',
    -0.015 + adjustments.trackingBias,
    4,
    34,
    Math.round(height * 0.16 * adjustments.scaleBias)
  );

  const serifSize = fitted.fontSize;
  const lineStep = serifSize * 1.06 * adjustments.leadingBias;
  const totalH = fitted.lines.length * lineStep;
  const centerY = (height - totalH) * 0.47;

  fitted.lines.forEach((line, idx) => {
    const staggerX = asymmetric
      ? idx % 2 === 1
        ? margin + innerW * 0.12
        : margin
      : width / 2;
    layers.push({
      kind: 'text',
      text: line,
      x: staggerX,
      y: centerY + idx * lineStep,
      fontFamily: serifFont,
      fontSize: serifSize,
      fontWeight: 600,
      fontStyle: 'italic',
      letterSpacing: serifSize * (-0.015 + adjustments.trackingBias),
      fill: palette.ink,
      textAnchor: asymmetric ? 'start' : 'middle',
      dominantBaseline: 'hanging',
    });
  });

  // Delicate hairline divider below centerpiece
  const ruleY = centerY + totalH + Math.round(height * 0.045);
  layers.push({
    kind: 'line',
    x1: asymmetric ? margin : width * 0.3,
    y1: ruleY,
    x2: asymmetric ? width - margin : width * 0.7,
    y2: ruleY,
    stroke: palette.rule,
    strokeWidth: 0.9,
  });

  // Lower editorial colophon
  const colophonY = height - margin;
  if (tokens.hasDescription) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      asymmetric ? margin : width / 2,
      ruleY + 24,
      innerW * 0.72,
      Math.max(13, Math.round(width * 0.016)),
      1.55,
      "'Cormorant Garamond', serif",
      palette.muted,
      asymmetric ? 'start' : 'middle',
      3
    );
  }

  layers.push({
    kind: 'text',
    text: [tokens.collection, tokens.issueCode].filter(Boolean).join('  ·  ').toUpperCase(),
    x: asymmetric ? margin : width / 2,
    y: colophonY,
    fontFamily: pairing.monoFont,
    fontSize: kickerSize,
    letterSpacing: kickerSize * 0.2,
    fill: palette.muted,
    textAnchor: asymmetric ? 'start' : 'middle',
    dominantBaseline: 'text-after-edge',
  });

  return { layers, variationTag: asymmetric ? 'asymmetric-stagger' : 'centered-folio' };
}

/**
 * 06. VERTICAL & ORTHOGONAL AXIS
 * 90-degree rotated spine typography intersecting horizontal editorial rules
 * and perpendicular metadata columns.
 */
export function buildVerticalAxis(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.055);
  const spineSide = rng.pick(['left', 'right', 'split'] as const);
  const spineTrackW = Math.round(width * 0.34);

  // Target text length along vertical axis
  const verticalSpan = height - margin * 2;
  const spineSize = Math.min(
    Math.round(width * 0.24 * adjustments.scaleBias),
    fitFontSizeToWidth(
      tokens.primaryHeadline,
      verticalSpan * 0.96,
      pairing.displayFont,
      pairing.displayWeight,
      pairing.displayStyle,
      pairing.displayTracking + adjustments.trackingBias,
      38,
      240
    )
  );

  let spineX = margin + spineSize * 0.55;
  let angle = -90;
  let contentX = margin + spineTrackW;
  let contentW = width - contentX - margin;

  if (spineSide === 'right') {
    spineX = width - margin - spineSize * 0.55;
    angle = 90;
    contentX = margin;
    contentW = width - spineTrackW - margin;
  } else if (spineSide === 'split') {
    spineX = Math.round(width * 0.34);
    angle = -90;
    contentX = Math.round(width * 0.44);
    contentW = width - contentX - margin;
  }

  // Spine vertical rule
  const axisRuleX =
    spineSide === 'right' ? width - margin - spineTrackW + 18 : contentX - 24;
  layers.push({
    kind: 'line',
    x1: axisRuleX,
    y1: margin,
    x2: axisRuleX,
    y2: height - margin,
    stroke: palette.rule,
    strokeWidth: 1,
  });

  layers.push({
    kind: 'text',
    text: tokens.primaryHeadline,
    x: spineX,
    y: height / 2,
    fontFamily: pairing.displayFont,
    fontSize: spineSize,
    fontWeight: pairing.displayWeight,
    fontStyle: pairing.displayStyle,
    letterSpacing: spineSize * (pairing.displayTracking + adjustments.trackingBias),
    fill: palette.ink,
    textAnchor: 'middle',
    dominantBaseline: 'central',
    rotate: { angle, cx: spineX, cy: height / 2 },
  });

  // Perpendicular horizontal blocks
  const monoSize = Math.max(11, Math.round(width * 0.0135));
  layers.push({
    kind: 'text',
    text: tokens.issueCode.toUpperCase(),
    x: contentX,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.18,
    fill: palette.accent,
    dominantBaseline: 'hanging',
  });

  let cursorY = margin + Math.round(height * 0.14);
  if (tokens.hasProduct) {
    const prodSize = Math.round(width * 0.044);
    const wrapped = wrapTextToWidth(tokens.product, contentW, pairing.secondaryFont, prodSize, 600);
    wrapped.slice(0, 4).forEach((ln, idx) => {
      layers.push({
        kind: 'text',
        text: ln,
        x: contentX,
        y: cursorY + idx * prodSize * 1.15,
        fontFamily: pairing.secondaryFont,
        fontSize: prodSize,
        fontWeight: 600,
        fill: palette.ink,
        dominantBaseline: 'hanging',
      });
    });
    cursorY += wrapped.slice(0, 4).length * prodSize * 1.15 + 24;
  }

  layers.push({
    kind: 'line',
    x1: contentX,
    y1: cursorY,
    x2: contentX + contentW,
    y2: cursorY,
    stroke: palette.rule,
    strokeWidth: 0.85,
  });
  cursorY += 22;

  if (tokens.hasDescription) {
    cursorY = pushDescriptionBlock(
      layers,
      tokens.description,
      contentX,
      cursorY,
      contentW,
      Math.max(12, Math.round(width * 0.0155)),
      1.5,
      pairing.secondaryFont,
      palette.muted,
      'start',
      height < 900 ? 3 : 5
    );
  }

  // Bottom perpendicular metadata stack
  const bottomItems = [tokens.category, tokens.collection, tokens.city].filter(Boolean);
  bottomItems.forEach((item, idx) => {
    layers.push({
      kind: 'text',
      text: item.toUpperCase(),
      x: contentX,
      y: height - margin - (bottomItems.length - 1 - idx) * (monoSize * 1.85),
      fontFamily: pairing.monoFont,
      fontSize: monoSize,
      letterSpacing: monoSize * 0.14,
      fill: idx === 0 ? palette.ink : palette.muted,
      dominantBaseline: 'text-after-edge',
    });
  });

  return { layers, variationTag: `axis-${spineSide}` };
}

/**
 * 07. OVERLAPPING TYPOGRAPHIC STRATA
 * Multi-plane layered wordforms combining hairline outline strokes,
 * muted underlayers, and sharp foreground editorial typography.
 */
export function buildOverlappingStrata(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];

  const margin = Math.round(width * 0.055);
  const innerW = width - margin * 2;
  const bgWord = (tokens.brandWords[0] || tokens.brand).toUpperCase();
  const secondWord = (tokens.brandWords[1] || tokens.collection || tokens.category || tokens.brand).toUpperCase();

  // Plane 1: Oversized outline echo filling background
  const bgSize = fitFontSizeToWidth(
    bgWord,
    width * 1.15,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    -0.03,
    80,
    Math.round(height * 0.36 * adjustments.scaleBias)
  );

  const rows = 3;
  for (let r = 0; r < rows; r++) {
    layers.push({
      kind: 'text',
      text: r % 2 === 0 ? bgWord : secondWord,
      x: width / 2 + (r === 1 ? rng.range(-40, 40) : 0),
      y: height * (0.2 + r * 0.28),
      fontFamily: pairing.displayFont,
      fontSize: bgSize,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      letterSpacing: bgSize * -0.025,
      fill: 'none',
      stroke: palette.rule,
      strokeWidth: 1.4,
      textAnchor: 'middle',
      dominantBaseline: 'central',
      opacity: 0.85,
    });
  }

  // Plane 2: Translucent accent strata
  const midSize = Math.round(bgSize * 0.58);
  const midY = rng.range(height * 0.32, height * 0.58);
  layers.push({
    kind: 'text',
    text: tokens.primaryHeadline,
    x: margin,
    y: midY,
    fontFamily: pairing.displayFont,
    fontSize: fitFontSizeToWidth(
      tokens.primaryHeadline,
      innerW * 1.04,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      0.02,
      40,
      midSize
    ),
    fontWeight: pairing.displayWeight,
    fill: palette.accent,
    opacity: 0.28,
    dominantBaseline: 'central',
  });

  // Plane 3: Crisp foreground editorial anchor band
  const bandY = Math.round(height * rng.range(0.36, 0.5));
  const bandH = Math.round(height * 0.22);
  layers.push({
    kind: 'rect',
    x: margin,
    y: bandY,
    width: innerW,
    height: bandH,
    fill: palette.bg,
    stroke: palette.ink,
    strokeWidth: 1,
    opacity: 0.94,
  });

  const fgFitted = buildFittedDisplayBlock(
    tokens.brand,
    innerW - 48,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    pairing.displayTracking + adjustments.trackingBias,
    2,
    26,
    Math.round(bandH * 0.44)
  );
  fgFitted.lines.forEach((ln, idx) => {
    layers.push({
      kind: 'text',
      text: ln,
      x: width / 2,
      y: bandY + 26 + idx * fgFitted.fontSize * 0.96,
      fontFamily: pairing.displayFont,
      fontSize: fgFitted.fontSize,
      fontWeight: pairing.displayWeight,
      fontStyle: pairing.displayStyle,
      fill: palette.ink,
      textAnchor: 'middle',
      dominantBaseline: 'hanging',
    });
  });

  const monoSize = Math.max(11, Math.round(width * 0.013));
  if (tokens.secondarySubject) {
    layers.push({
      kind: 'text',
      text: tokens.secondarySubject.toUpperCase(),
      x: width / 2,
      y: bandY + bandH - 22,
      fontFamily: pairing.monoFont,
      fontSize: monoSize,
      letterSpacing: monoSize * 0.16,
      fill: palette.muted,
      textAnchor: 'middle',
      dominantBaseline: 'text-after-edge',
    });
  }

  // Perimeter archival tags
  layers.push({
    kind: 'text',
    text: buildEditorialHeaderLine(tokens),
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.14,
    fill: palette.muted,
    dominantBaseline: 'hanging',
  });

  if (tokens.hasDescription) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin,
      height - margin - 48,
      innerW * 0.68,
      Math.max(12, Math.round(width * 0.014)),
      1.45,
      pairing.secondaryFont,
      palette.muted,
      'start',
      2
    );
  }

  return { layers, variationTag: 'strata-3plane' };
}

import { fitFontSizeToWidth } from '../measure';
import { SceneLayer } from '../types';
import {
  buildEditorialHeaderLine,
  pushCrosshair,
  pushDescriptionBlock,
  SystemContext,
} from './helpers';

function makeBoxMapper(
  width: number,
  height: number,
  targetRatioWtoH: number,
  topFrac = 0.14,
  heightFrac = 0.64
) {
  const availH = height * heightFrac;
  const availW = width * 0.82;
  let boxH = availH;
  let boxW = boxH * targetRatioWtoH;
  if (boxW > availW) {
    boxW = availW;
    boxH = boxW / targetRatioWtoH;
  }
  const bx = (width - boxW) / 2;
  const by = height * topFrac + (availH - boxH) / 2;
  const px = (u: number) => Number((bx + u * boxW).toFixed(1));
  const py = (v: number) => Number((by + v * boxH).toFixed(1));
  return { bx, by, boxW, boxH, px, py };
}

function pushPerimeterMeta(
  ctx: SystemContext,
  layers: SceneLayer[],
  margin: number,
  includeBottomDesc = true
) {
  const { width, height, tokens, palette, pairing } = ctx;
  const monoSize = Math.max(10, Math.round(width * 0.0125));

  layers.push({
    kind: 'text',
    text: `${tokens.issueCode}  ·  ${tokens.brand}`.toUpperCase(),
    x: margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    fontWeight: 500,
    letterSpacing: monoSize * 0.14,
    fill: palette.ink,
    dominantBaseline: 'hanging',
  });

  layers.push({
    kind: 'text',
    text: [tokens.category, tokens.city].filter(Boolean).join('  /  ').toUpperCase(),
    x: width - margin,
    y: margin,
    fontFamily: pairing.monoFont,
    fontSize: monoSize,
    letterSpacing: monoSize * 0.12,
    fill: palette.muted,
    textAnchor: 'end',
    dominantBaseline: 'hanging',
  });

  const footerTop = height - margin - (tokens.hasDescription && includeBottomDesc ? 64 : 28);
  layers.push({
    kind: 'line',
    x1: margin,
    y1: footerTop,
    x2: width - margin,
    y2: footerTop,
    stroke: palette.rule,
    strokeWidth: 0.85,
  });

  if (tokens.hasProduct) {
    layers.push({
      kind: 'text',
      text: tokens.product,
      x: margin,
      y: footerTop + 10,
      fontFamily: pairing.secondaryFont,
      fontSize: Math.max(13, Math.round(width * 0.02)),
      fontWeight: 600,
      fill: palette.ink,
      dominantBaseline: 'hanging',
    });
  }

  if (tokens.hasCollection) {
    layers.push({
      kind: 'text',
      text: tokens.collection.toUpperCase(),
      x: width - margin,
      y: footerTop + 13,
      fontFamily: pairing.monoFont,
      fontSize: monoSize * 0.95,
      letterSpacing: monoSize * 0.12,
      fill: palette.accent,
      textAnchor: 'end',
      dominantBaseline: 'hanging',
    });
  }

  if (tokens.hasDescription && includeBottomDesc) {
    pushDescriptionBlock(
      layers,
      tokens.description,
      margin,
      footerTop + 38,
      width - margin * 2,
      Math.max(11, Math.round(width * 0.013)),
      1.4,
      pairing.secondaryFont,
      palette.muted,
      'start',
      2
    );
  }
}

/**
 * 1. COAT / TAILORING
 * Architectural silhouette with shoulder yoke, notched lapels, sleeves,
 * center placket seam, and pattern-drafting vectors.
 */
export function buildCoatComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, clipDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.05);
  const variant = rng.pick(['pattern-fill', 'lapel-inversion', 'sleeve-axis'] as const);

  const { bx, by, boxW, boxH, px, py } = makeBoxMapper(width, height, 0.78, 0.12, 0.68);

  // Full coat outer silhouette path (collar, lapels, sloped shoulders, sleeves, body hem)
  const coatOuterD = [
    `M ${px(0.39)} ${py(0.02)}`,
    `L ${px(0.45)} ${py(0.11)}`,
    `L ${px(0.50)} ${py(0.26)}`,
    `L ${px(0.55)} ${py(0.11)}`,
    `L ${px(0.61)} ${py(0.02)}`,
    `L ${px(0.79)} ${py(0.10)}`,
    `L ${px(0.98)} ${py(0.64)}`,
    `L ${px(0.84)} ${py(0.68)}`,
    `L ${px(0.75)} ${py(0.36)}`,
    `L ${px(0.79)} ${py(0.98)}`,
    `L ${px(0.21)} ${py(0.98)}`,
    `L ${px(0.25)} ${py(0.36)}`,
    `L ${px(0.16)} ${py(0.68)}`,
    `L ${px(0.02)} ${py(0.64)}`,
    `L ${px(0.21)} ${py(0.10)}`,
    'Z',
  ].join(' ');

  const leftPanelD = [
    `M ${px(0.39)} ${py(0.02)}`,
    `L ${px(0.45)} ${py(0.11)}`,
    `L ${px(0.50)} ${py(0.26)}`,
    `L ${px(0.50)} ${py(0.98)}`,
    `L ${px(0.21)} ${py(0.98)}`,
    `L ${px(0.25)} ${py(0.36)}`,
    `L ${px(0.16)} ${py(0.68)}`,
    `L ${px(0.02)} ${py(0.64)}`,
    `L ${px(0.21)} ${py(0.10)}`,
    'Z',
  ].join(' ');

  const rightPanelD = [
    `M ${px(0.50)} ${py(0.26)}`,
    `L ${px(0.55)} ${py(0.11)}`,
    `L ${px(0.61)} ${py(0.02)}`,
    `L ${px(0.79)} ${py(0.10)}`,
    `L ${px(0.98)} ${py(0.64)}`,
    `L ${px(0.84)} ${py(0.68)}`,
    `L ${px(0.75)} ${py(0.36)}`,
    `L ${px(0.79)} ${py(0.98)}`,
    `L ${px(0.50)} ${py(0.98)}`,
    'Z',
  ].join(' ');

  // Pattern drafting lines (armhole, chest construction, hem baseline)
  layers.push(
    {
      kind: 'line',
      x1: margin,
      y1: py(0.26),
      x2: width - margin,
      y2: py(0.26),
      stroke: palette.rule,
      strokeWidth: 0.75,
      dashArray: '4 4',
    },
    {
      kind: 'line',
      x1: px(0.5),
      y1: by - 14,
      x2: px(0.5),
      y2: by + boxH + 14,
      stroke: palette.rule,
      strokeWidth: 0.75,
      dashArray: '3 5',
    }
  );

  if (variant === 'pattern-fill') {
    clipDefs.push({ id: 'coat-clip', x: bx, y: by, width: boxW, height: boxH, pathD: coatOuterD });

    layers.push({
      kind: 'path',
      d: coatOuterD,
      fill: palette.surface,
      stroke: palette.ink,
      strokeWidth: 1.3,
    });

    // Fill coat interior with stacked oversized typography clipped cleanly to garment shape
    const stackLines = [
      tokens.primaryHeadline,
      (tokens.product || tokens.collection || tokens.primaryHeadline).toUpperCase(),
      tokens.primaryHeadline,
      (tokens.city || tokens.category || tokens.primaryHeadline).toUpperCase(),
      tokens.primaryHeadline,
    ];
    const rowH = boxH / stackLines.length;
    const textChildren: SceneLayer[] = stackLines.map((txt, idx) => {
      const fs = fitFontSizeToWidth(
        txt,
        boxW * 0.94,
        pairing.displayFont,
        pairing.displayWeight,
        pairing.displayStyle,
        -0.025,
        24,
        Math.round(rowH * 1.05 * adjustments.scaleBias)
      );
      return {
        kind: 'text',
        text: txt,
        x: px(0.5),
        y: by + idx * rowH + rowH * 0.5,
        fontFamily: pairing.displayFont,
        fontSize: fs,
        fontWeight: pairing.displayWeight,
        fontStyle: pairing.displayStyle,
        letterSpacing: fs * (-0.025 + adjustments.trackingBias),
        fill: idx % 2 === 0 ? palette.ink : palette.accent,
        textAnchor: 'middle',
        dominantBaseline: 'central',
      };
    });

    layers.push({ kind: 'group', clipPathId: 'coat-clip', children: textChildren });
  } else if (variant === 'lapel-inversion') {
    clipDefs.push({ id: 'coat-left', x: bx, y: by, width: boxW, height: boxH, pathD: leftPanelD });
    clipDefs.push({ id: 'coat-right', x: bx, y: by, width: boxW, height: boxH, pathD: rightPanelD });

    // Left panel solid ink, right panel hairline outline
    layers.push(
      { kind: 'path', d: leftPanelD, fill: palette.ink, stroke: palette.ink, strokeWidth: 1.2 },
      { kind: 'path', d: rightPanelD, fill: 'none', stroke: palette.ink, strokeWidth: 1.3 }
    );

    const words = tokens.brandWords;
    const wLeft = (words[0] || tokens.primaryHeadline).toUpperCase();
    const wRight = (words[1] || tokens.product || words[0] || 'ATELIER').toUpperCase();
    const fsL = Math.round(boxH * 0.22 * adjustments.scaleBias);

    layers.push({
      kind: 'group',
      clipPathId: 'coat-left',
      children: [
        {
          kind: 'text',
          text: wLeft,
          x: px(0.36),
          y: py(0.56),
          fontFamily: pairing.displayFont,
          fontSize: fsL,
          fontWeight: pairing.displayWeight,
          fill: palette.bg,
          textAnchor: 'middle',
          dominantBaseline: 'central',
          rotate: { angle: -90, cx: px(0.36), cy: py(0.56) },
        },
      ],
    });

    layers.push({
      kind: 'group',
      clipPathId: 'coat-right',
      children: [
        {
          kind: 'text',
          text: wRight,
          x: px(0.64),
          y: py(0.58),
          fontFamily: pairing.displayFont,
          fontSize: fsL,
          fontWeight: pairing.displayWeight,
          fill: palette.ink,
          textAnchor: 'middle',
          dominantBaseline: 'central',
          rotate: { angle: 90, cx: px(0.64), cy: py(0.58) },
        },
      ],
    });
  } else {
    // Sleeve-axis typographic construction
    layers.push({
      kind: 'path',
      d: coatOuterD,
      fill: 'none',
      stroke: palette.rule,
      strokeWidth: 1.1,
    });

    const sleeveSize = fitFontSizeToWidth(
      tokens.primaryHeadline,
      boxH * 0.56,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      -0.02,
      24,
      Math.round(boxW * 0.14 * adjustments.scaleBias)
    );

    // Left sleeve typography
    layers.push({
      kind: 'text',
      text: tokens.primaryHeadline,
      x: px(0.14),
      y: py(0.38),
      fontFamily: pairing.displayFont,
      fontSize: sleeveSize,
      fontWeight: pairing.displayWeight,
      fill: palette.ink,
      textAnchor: 'middle',
      dominantBaseline: 'central',
      rotate: { angle: -72, cx: px(0.14), cy: py(0.38) },
    });

    // Right sleeve typography
    layers.push({
      kind: 'text',
      text: (tokens.collection || tokens.primaryHeadline).toUpperCase(),
      x: px(0.86),
      y: py(0.38),
      fontFamily: pairing.displayFont,
      fontSize: sleeveSize,
      fontWeight: pairing.displayWeight,
      fill: palette.accent,
      textAnchor: 'middle',
      dominantBaseline: 'central',
      rotate: { angle: 72, cx: px(0.86), cy: py(0.38) },
    });

    // Central torso placket text column
    const bodySize = Math.round(boxW * 0.055);
    layers.push({
      kind: 'text',
      text: tokens.brand.toUpperCase(),
      x: px(0.5),
      y: py(0.42),
      fontFamily: pairing.secondaryFont,
      fontSize: bodySize,
      fontWeight: 700,
      fill: palette.ink,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });
  }

  // Tailored lapel notches, pocket welts, and placket button points
  const lapelLeft = `M ${px(0.39)} ${py(0.02)} L ${px(0.35)} ${py(0.16)} L ${px(0.41)} ${py(0.18)} L ${px(0.50)} ${py(0.34)}`;
  const lapelRight = `M ${px(0.61)} ${py(0.02)} L ${px(0.65)} ${py(0.16)} L ${px(0.59)} ${py(0.18)} L ${px(0.50)} ${py(0.34)}`;
  layers.push(
    { kind: 'path', d: lapelLeft, fill: 'none', stroke: palette.ink, strokeWidth: 1.4 },
    { kind: 'path', d: lapelRight, fill: 'none', stroke: palette.ink, strokeWidth: 1.4 },
    { kind: 'line', x1: px(0.5), y1: py(0.34), x2: px(0.5), y2: py(0.98), stroke: palette.ink, strokeWidth: 1.1 },
    // Welt pockets
    { kind: 'line', x1: px(0.28), y1: py(0.63), x2: px(0.41), y2: py(0.63), stroke: palette.ink, strokeWidth: 1.4 },
    { kind: 'line', x1: px(0.59), y1: py(0.63), x2: px(0.72), y2: py(0.63), stroke: palette.ink, strokeWidth: 1.4 }
  );

  // Placket button ticks
  [0.40, 0.54, 0.68].forEach((bv) => {
    layers.push({
      kind: 'circle',
      cx: px(0.48),
      cy: py(bv),
      r: 3.8,
      fill: variant === 'lapel-inversion' ? palette.bg : palette.ink,
      stroke: palette.ink,
      strokeWidth: 1,
    });
  });

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `coat-${variant}` };
}

/**
 * 2. SNEAKERS & FOOTWEAR
 * Dynamic side-profile footwear silhouette with toe spring, lace throat,
 * heel counter, sculpted midsole wedge, and serrated outsole lugs.
 */
export function buildFootwearComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, clipDefs, pathDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.05);
  const variant = rng.pick(['silhouette-strata', 'sole-blueprint', 'lace-matrix'] as const);

  const { bx, by, boxW, boxH, px, py } = makeBoxMapper(width, height, 1.38, 0.19, 0.56);

  // Upper sneaker silhouette (heel counter -> collar -> tongue -> laced throat -> toe vamp)
  const upperD = [
    `M ${px(0.06)} ${py(0.70)}`,
    `C ${px(0.05)} ${py(0.50)}, ${px(0.09)} ${py(0.28)}, ${px(0.14)} ${py(0.16)}`,
    `Q ${px(0.24)} ${py(0.32)}, ${px(0.36)} ${py(0.22)}`,
    `L ${px(0.45)} ${py(0.10)}`,
    `L ${px(0.53)} ${py(0.18)}`,
    `L ${px(0.68)} ${py(0.44)}`,
    `C ${px(0.84)} ${py(0.47)}, ${px(0.95)} ${py(0.56)}, ${px(0.95)} ${py(0.69)}`,
    `L ${px(0.06)} ${py(0.70)}`,
    'Z',
  ].join(' ');

  // Sculpted midsole wedge
  const midsoleD = [
    `M ${px(0.04)} ${py(0.71)}`,
    `L ${px(0.96)} ${py(0.70)}`,
    `Q ${px(0.97)} ${py(0.82)}, ${px(0.92)} ${py(0.85)}`,
    `L ${px(0.06)} ${py(0.87)}`,
    `Q ${px(0.02)} ${py(0.81)}, ${px(0.04)} ${py(0.71)}`,
    'Z',
  ].join(' ');

  // Sole curve path for textPath
  const soleCurveId = 'sneaker-sole-curve';
  pathDefs.push({
    id: soleCurveId,
    d: `M ${px(0.09)} ${py(0.79)} L ${px(0.91)} ${py(0.78)}`,
  });

  // Oversized background index or brand watermark inside upper silhouette
  clipDefs.push({ id: 'sneaker-upper-clip', x: bx, y: by, width: boxW, height: boxH, pathD: upperD });
  clipDefs.push({ id: 'sneaker-sole-clip', x: bx, y: by, width: boxW, height: boxH, pathD: midsoleD });

  if (variant === 'silhouette-strata') {
    layers.push(
      { kind: 'path', d: upperD, fill: palette.surface, stroke: palette.ink, strokeWidth: 1.5 },
      { kind: 'path', d: midsoleD, fill: palette.ink, stroke: palette.ink, strokeWidth: 1.3 }
    );

    const upperFs = fitFontSizeToWidth(
      tokens.primaryHeadline,
      boxW * 0.92,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      -0.03,
      36,
      Math.round(boxH * 0.34 * adjustments.scaleBias)
    );

    layers.push({
      kind: 'group',
      clipPathId: 'sneaker-upper-clip',
      children: [
        {
          kind: 'text',
          text: tokens.primaryHeadline,
          x: px(0.5),
          y: py(0.45),
          fontFamily: pairing.displayFont,
          fontSize: upperFs,
          fontWeight: pairing.displayWeight,
          letterSpacing: upperFs * -0.03,
          fill: palette.ink,
          textAnchor: 'middle',
          dominantBaseline: 'central',
          rotate: { angle: -8, cx: px(0.5), cy: py(0.45) },
        },
        {
          kind: 'text',
          text: (tokens.collection || tokens.primaryHeadline).toUpperCase(),
          x: px(0.48),
          y: py(0.62),
          fontFamily: pairing.displayFont,
          fontSize: upperFs * 0.65,
          fontWeight: pairing.displayWeight,
          fill: 'none',
          stroke: palette.accent,
          strokeWidth: 1.2,
          textAnchor: 'middle',
          dominantBaseline: 'central',
        },
      ],
    });

    // Midsole contrast text
    layers.push({
      kind: 'textPath',
      pathId: soleCurveId,
      text: [tokens.product || tokens.brand, tokens.city, tokens.issueCode]
        .filter(Boolean)
        .join('   ·   ')
        .toUpperCase(),
      startOffset: '50%',
      textAnchor: 'middle',
      fontFamily: pairing.monoFont,
      fontSize: Math.max(10, Math.round(boxH * 0.036)),
      fontWeight: 600,
      letterSpacing: 2,
      fill: palette.bg,
    });
  } else if (variant === 'sole-blueprint') {
    layers.push(
      { kind: 'path', d: upperD, fill: 'none', stroke: palette.ink, strokeWidth: 1.4 },
      { kind: 'path', d: midsoleD, fill: 'none', stroke: palette.ink, strokeWidth: 1.4 }
    );

    // Exploded technical lines and heel-to-toe typography
    const upperFs = fitFontSizeToWidth(
      tokens.primaryHeadline,
      boxW * 0.85,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      -0.02,
      28,
      Math.round(boxH * 0.28 * adjustments.scaleBias)
    );
    layers.push({
      kind: 'group',
      clipPathId: 'sneaker-upper-clip',
      children: [
        {
          kind: 'text',
          text: tokens.primaryHeadline,
          x: px(0.1),
          y: py(0.56),
          fontFamily: pairing.displayFont,
          fontSize: upperFs,
          fontWeight: pairing.displayWeight,
          fill: palette.ink,
          dominantBaseline: 'central',
        },
      ],
    });

    // Technical blueprint callouts
    const calloutSize = Math.max(9, Math.round(width * 0.011));
    layers.push(
      { kind: 'line', x1: px(0.14), y1: py(0.16), x2: px(0.14), y2: by - 26, stroke: palette.rule, strokeWidth: 0.8 },
      { kind: 'text', text: 'HEEL COLLAR', x: px(0.14), y: by - 32, fontFamily: pairing.monoFont, fontSize: calloutSize, fill: palette.muted },
      { kind: 'line', x1: px(0.88), y1: py(0.56), x2: px(0.88), y2: by - 26, stroke: palette.rule, strokeWidth: 0.8 },
      { kind: 'text', text: 'TOE VAMP', x: px(0.88), y: by - 32, fontFamily: pairing.monoFont, fontSize: calloutSize, textAnchor: 'end', fill: palette.muted }
    );
  } else {
    // Lace-matrix diagonal footwear composition
    layers.push(
      { kind: 'path', d: upperD, fill: palette.ink, stroke: palette.ink, strokeWidth: 1.4 },
      { kind: 'path', d: midsoleD, fill: palette.surface, stroke: palette.ink, strokeWidth: 1.4 }
    );
    const fs = Math.round(boxH * 0.2 * adjustments.scaleBias);
    layers.push({
      kind: 'group',
      clipPathId: 'sneaker-upper-clip',
      children: [
        {
          kind: 'text',
          text: tokens.primaryHeadline,
          x: px(0.45),
          y: py(0.48),
          fontFamily: pairing.displayFont,
          fontSize: fs,
          fontWeight: pairing.displayWeight,
          fill: palette.bg,
          textAnchor: 'middle',
          dominantBaseline: 'central',
        },
      ],
    });
    layers.push({
      kind: 'textPath',
      pathId: soleCurveId,
      text: `${tokens.brand} — ${tokens.category || 'FOOTWEAR'}`.toUpperCase(),
      startOffset: '50%',
      textAnchor: 'middle',
      fontFamily: pairing.monoFont,
      fontSize: Math.max(10, Math.round(boxH * 0.036)),
      fill: palette.ink,
    });
  }

  // Distinct sneaker details: lace eyelets & crisscross laces + serrated outsole lugs
  const laceColor = variant === 'lace-matrix' ? palette.accent : palette.ink;
  const eyelets = [0, 1, 2, 3, 4].map((i) => {
    const t = i / 4;
    return {
      x: px(0.49 + t * 0.16),
      y: py(0.22 + t * 0.21),
    };
  });
  eyelets.forEach((pt, idx) => {
    layers.push({
      kind: 'circle',
      cx: pt.x,
      cy: pt.y,
      r: 3.5,
      fill: palette.bg,
      stroke: laceColor,
      strokeWidth: 1.2,
    });
    if (idx < eyelets.length - 1) {
      layers.push({
        kind: 'line',
        x1: pt.x - 10,
        y1: pt.y + 8,
        x2: pt.x + 14,
        y2: pt.y - 6,
        stroke: laceColor,
        strokeWidth: 1.8,
      });
    }
  });

  // Outsole tread lugs along bottom
  for (let i = 0; i < 16; i++) {
    const lx = px(0.08 + (i / 15) * 0.82);
    layers.push({
      kind: 'line',
      x1: lx,
      y1: py(0.86),
      x2: lx,
      y2: py(0.91),
      stroke: palette.ink,
      strokeWidth: 2.2,
    });
  }

  // Heel tab & quarter panel stitch arc
  layers.push({
    kind: 'path',
    d: `M ${px(0.11)} ${py(0.68)} Q ${px(0.26)} ${py(0.46)}, ${px(0.42)} ${py(0.68)}`,
    fill: 'none',
    stroke: variant === 'lace-matrix' ? palette.bg : palette.accent,
    strokeWidth: 1.1,
    dashArray: '3 3',
  });

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `footwear-${variant}` };
}

/**
 * 3. HANDBAG & CARRYALL
 * Sculptural handle/strap textPath paired with structured trapezoidal bag body,
 * gusset folds, hardware rings, and clasp architecture.
 */
export function buildHandbagComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, clipDefs, pathDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.05);
  const variant = rng.pick(['arch-handle', 'crossbody-strap', 'gusset-tote'] as const);

  const { bx, by, boxW, boxH, px, py } = makeBoxMapper(width, height, 0.88, 0.14, 0.64);

  // Structured bag body trapezoid
  const bodyD = [
    `M ${px(0.18)} ${py(0.38)}`,
    `L ${px(0.82)} ${py(0.38)}`,
    `L ${px(0.90)} ${py(0.96)}`,
    `L ${px(0.10)} ${py(0.96)}`,
    'Z',
  ].join(' ');

  const flapD = [
    `M ${px(0.18)} ${py(0.38)}`,
    `L ${px(0.82)} ${py(0.38)}`,
    `L ${px(0.85)} ${py(0.62)}`,
    `Q ${px(0.50)} ${py(0.68)}, ${px(0.15)} ${py(0.62)}`,
    'Z',
  ].join(' ');

  // Handle arch path for curved brand text
  const handlePathId = 'bag-handle-arc';
  const handleD =
    variant === 'crossbody-strap'
      ? `M ${px(0.16)} ${py(0.02)} Q ${px(0.38)} ${py(0.24)}, ${px(0.78)} ${py(0.42)}`
      : `M ${px(0.28)} ${py(0.38)} C ${px(0.28)} ${py(0.02)}, ${px(0.72)} ${py(0.02)}, ${px(0.72)} ${py(0.38)}`;

  pathDefs.push({ id: handlePathId, d: handleD });
  clipDefs.push({ id: 'bag-body-clip', x: bx, y: by, width: boxW, height: boxH, pathD: bodyD });

  // Handle silhouette
  layers.push({
    kind: 'path',
    d: handleD,
    fill: 'none',
    stroke: palette.ink,
    strokeWidth: variant === 'gusset-tote' ? 3.2 : 1.8,
  });

  // Curved text flowing along handle / crossbody strap
  layers.push({
    kind: 'textPath',
    pathId: handlePathId,
    text: `${tokens.brand.toUpperCase()}  ·  ${(tokens.city || tokens.collection || 'EDITION').toUpperCase()}`,
    startOffset: '50%',
    textAnchor: 'middle',
    fontFamily: pairing.monoFont,
    fontSize: Math.max(10, Math.round(width * 0.013)),
    fontWeight: 500,
    letterSpacing: 2.2,
    fill: palette.accent,
  });

  // Bag body & flap
  const bodyDark = variant !== 'gusset-tote';
  layers.push({
    kind: 'path',
    d: bodyD,
    fill: bodyDark ? palette.ink : palette.surface,
    stroke: palette.ink,
    strokeWidth: 1.5,
  });

  if (variant === 'arch-handle') {
    layers.push({
      kind: 'path',
      d: flapD,
      fill: palette.bg,
      stroke: palette.ink,
      strokeWidth: 1.3,
    });
  }

  // Oversized typography inside the bag body
  const bagFs = fitFontSizeToWidth(
    tokens.primaryHeadline,
    boxW * 0.68,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    -0.02,
    26,
    Math.round(boxH * 0.16 * adjustments.scaleBias)
  );

  layers.push({
    kind: 'group',
    clipPathId: 'bag-body-clip',
    children: [
      {
        kind: 'text',
        text: tokens.primaryHeadline,
        x: px(0.5),
        y: variant === 'arch-handle' ? py(0.79) : py(0.66),
        fontFamily: pairing.displayFont,
        fontSize: bagFs,
        fontWeight: pairing.displayWeight,
        fontStyle: pairing.displayStyle,
        fill: bodyDark ? palette.bg : palette.ink,
        textAnchor: 'middle',
        dominantBaseline: 'central',
      },
    ],
  });

  // Hardware anchor rings & central clasp lock
  const anchorPts = variant === 'crossbody-strap' ? [[0.22, 0.38], [0.78, 0.38]] : [[0.28, 0.38], [0.72, 0.38]];
  anchorPts.forEach(([u, v]) => {
    layers.push({
      kind: 'circle',
      cx: px(u),
      cy: py(v),
      r: 6,
      fill: palette.bg,
      stroke: palette.ink,
      strokeWidth: 1.6,
    });
  });

  // Clasp hardware rectangle
  layers.push({
    kind: 'rect',
    x: px(0.46),
    y: variant === 'arch-handle' ? py(0.60) : py(0.44),
    width: px(0.54) - px(0.46),
    height: py(0.08) - by,
    fill: palette.accent,
    stroke: palette.ink,
    strokeWidth: 1.1,
  });

  // Gusset side fold lines
  layers.push(
    { kind: 'line', x1: px(0.18), y1: py(0.38), x2: px(0.16), y2: py(0.96), stroke: bodyDark ? palette.muted : palette.rule, strokeWidth: 0.85 },
    { kind: 'line', x1: px(0.82), y1: py(0.38), x2: px(0.84), y2: py(0.96), stroke: bodyDark ? palette.muted : palette.rule, strokeWidth: 0.85 }
  );

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `handbag-${variant}` };
}

/**
 * 4. JEWELLERY & METALWORK
 * Forged open-cuff torus, suspended pendant plumb-line, or interlocking chain links
 * with curved textPath inscriptions and precision facet geometry.
 */
export function buildJewelleryComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, pathDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.055);
  const variant = rng.pick(['cuff-torus', 'pendant-plumb', 'chain-links'] as const);

  const cx = width / 2;
  const cy = height * 0.45;
  const R = Math.min(width, height) * 0.28 * adjustments.scaleBias;

  if (variant === 'cuff-torus') {
    // Open cuff / sculptural ring arc (300 deg sweep with open gap at bottom-right)
    const arcOuterId = 'jewellery-cuff-arc';
    const rText = R * 1.14;
    const x1 = cx - rText;
    const x2 = cx + rText;
    pathDefs.push({
      id: arcOuterId,
      d: `M ${x1} ${cy} A ${rText} ${rText} 0 1 1 ${x2} ${cy}`,
    });

    // Double open-cuff arc path
    const startRad = (35 * Math.PI) / 180;
    const endRad = (310 * Math.PI) / 180;
    const ox1 = cx + R * Math.cos(startRad);
    const oy1 = cy + R * Math.sin(startRad);
    const ox2 = cx + R * Math.cos(endRad);
    const oy2 = cy + R * Math.sin(endRad);

    const ir = R * 0.76;
    const ix1 = cx + ir * Math.cos(startRad);
    const iy1 = cy + ir * Math.sin(startRad);
    const ix2 = cx + ir * Math.cos(endRad);
    const iy2 = cy + ir * Math.sin(endRad);

    const cuffD = [
      `M ${ox1.toFixed(1)} ${oy1.toFixed(1)}`,
      `A ${R.toFixed(1)} ${R.toFixed(1)} 0 1 1 ${ox2.toFixed(1)} ${oy2.toFixed(1)}`,
      `L ${ix2.toFixed(1)} ${iy2.toFixed(1)}`,
      `A ${ir.toFixed(1)} ${ir.toFixed(1)} 0 1 0 ${ix1.toFixed(1)} ${iy1.toFixed(1)}`,
      'Z',
    ].join(' ');

    layers.push({
      kind: 'path',
      d: cuffD,
      fill: palette.ink,
      stroke: palette.ink,
      strokeWidth: 1.2,
    });

    // Delicate curved serif engraving along outer circumference
    layers.push({
      kind: 'textPath',
      pathId: arcOuterId,
      text: `${tokens.brand}  ·  ${tokens.product || tokens.category}`.toUpperCase(),
      startOffset: '50%',
      textAnchor: 'middle',
      fontFamily: pairing.monoFont,
      fontSize: Math.max(10, Math.round(width * 0.013)),
      letterSpacing: 3,
      fill: palette.accent,
    });

    // Centered monogram inside forged void
    layers.push({
      kind: 'text',
      text: tokens.monogram,
      x: cx,
      y: cy,
      fontFamily: "'Bodoni Moda', serif",
      fontSize: Math.round(R * 0.56),
      fontWeight: 600,
      fontStyle: 'italic',
      fill: palette.ink,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });

    pushCrosshair(layers, cx, cy, R * 0.15, palette.rule, 0.75, 0.8);
  } else if (variant === 'pendant-plumb') {
    // Vertical chain descending from top frame to geometric diamond pendant
    const chainEndY = cy - R * 0.48;
    layers.push({
      kind: 'line',
      x1: cx,
      y1: margin + 32,
      x2: cx,
      y2: chainEndY,
      stroke: palette.ink,
      strokeWidth: 1.2,
      dashArray: '4 4',
    });

    // Bail ring
    layers.push({
      kind: 'circle',
      cx,
      cy: chainEndY + 8,
      r: 8,
      fill: 'none',
      stroke: palette.ink,
      strokeWidth: 1.5,
    });

    // Geometric facet pendant diamond
    const pTop = chainEndY + 16;
    const pBot = cy + R * 0.95;
    const pW = R * 0.78;
    const midY = (pTop + pBot) / 2;
    const pendantD = `M ${cx} ${pTop} L ${cx + pW} ${midY} L ${cx} ${pBot} L ${cx - pW} ${midY} Z`;

    layers.push(
      { kind: 'path', d: pendantD, fill: palette.surface, stroke: palette.ink, strokeWidth: 1.5 },
      { kind: 'line', x1: cx - pW * 0.6, y1: midY, x2: cx + pW * 0.6, y2: midY, stroke: palette.rule, strokeWidth: 0.85 }
    );

    const bFs = fitFontSizeToWidth(
      tokens.brand,
      width * 0.72,
      "'Bodoni Moda', serif",
      600,
      'italic',
      -0.01,
      28,
      Math.round(width * 0.085)
    );
    layers.push({
      kind: 'text',
      text: tokens.brand,
      x: cx,
      y: midY,
      fontFamily: "'Bodoni Moda', serif",
      fontSize: bFs,
      fontWeight: 600,
      fontStyle: 'italic',
      fill: palette.ink,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });
  } else {
    // Interlocking oval chain links across diagonal
    const linkCount = 5;
    const linkW = R * 0.95;
    const linkH = R * 0.44;
    for (let i = 0; i < linkCount; i++) {
      const t = (i - (linkCount - 1) / 2) / 2;
      const lx = cx + t * R * 0.72;
      const ly = cy + t * R * 0.44;
      const d = `M ${lx - linkW / 2 + linkH / 2} ${ly - linkH / 2} H ${lx + linkW / 2 - linkH / 2} A ${linkH / 2} ${linkH / 2} 0 0 1 ${lx + linkW / 2 - linkH / 2} ${ly + linkH / 2} H ${lx - linkW / 2 + linkH / 2} A ${linkH / 2} ${linkH / 2} 0 0 1 ${lx - linkW / 2 + linkH / 2} ${ly - linkH / 2} Z`;
      layers.push({
        kind: 'path',
        d,
        fill: i === 2 ? palette.ink : 'none',
        stroke: palette.ink,
        strokeWidth: 1.6,
        transform: `rotate(${i % 2 === 0 ? -24 : 24} ${lx} ${ly})`,
      });
    }

    layers.push({
      kind: 'text',
      text: tokens.primaryHeadline,
      x: cx,
      y: cy,
      fontFamily: pairing.displayFont,
      fontSize: Math.round(R * 0.24),
      fontWeight: pairing.displayWeight,
      fill: palette.bg,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });
  }

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `jewellery-${variant}` };
}

/**
 * 5. WATCHES & HOROLOGY
 * Precision circular bezel, 60 radial minute ticks, stepped case lugs,
 * side crown, geometric hands, and curved textPath dial lettering.
 */
export function buildWatchComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, pathDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.055);
  const variant = rng.pick(['chronograph-dial', 'tank-bezel', 'exploded-caliber'] as const);

  const cx = width / 2;
  const cy = height * 0.45;
  const R = Math.min(width, height) * 0.3 * adjustments.scaleBias;

  if (variant === 'tank-bezel') {
    // Rectangular dress watch brancards + railway minute track
    const caseW = R * 1.48;
    const caseH = R * 1.95;
    const x0 = cx - caseW / 2;
    const y0 = cy - caseH / 2;

    // Lugs & crown
    layers.push(
      { kind: 'rect', x: x0 - 10, y: y0 - 24, width: 14, height: caseH + 48, fill: palette.ink },
      { kind: 'rect', x: x0 + caseW - 4, y: y0 - 24, width: 14, height: caseH + 48, fill: palette.ink },
      { kind: 'rect', x: x0 + caseW + 10, y: cy - 12, width: 12, height: 24, fill: palette.accent },
      // Dial frame
      { kind: 'rect', x: x0 + 10, y: y0 + 12, width: caseW - 20, height: caseH - 24, fill: palette.surface, stroke: palette.ink, strokeWidth: 1.4 },
      // Railway minute track
      { kind: 'rect', x: x0 + 24, y: y0 + 26, width: caseW - 48, height: caseH - 52, fill: 'none', stroke: palette.ink, strokeWidth: 2, dashArray: '3 5' }
    );

    // 12 / 6 markers
    layers.push(
      { kind: 'text', text: '12', x: cx, y: y0 + 44, fontFamily: pairing.displayFont, fontSize: R * 0.24, fontWeight: 700, fill: palette.ink, textAnchor: 'middle', dominantBaseline: 'hanging' },
      { kind: 'text', text: '06', x: cx, y: y0 + caseH - 44, fontFamily: pairing.displayFont, fontSize: R * 0.24, fontWeight: 700, fill: palette.ink, textAnchor: 'middle', dominantBaseline: 'text-after-edge' },
      { kind: 'text', text: tokens.primaryHeadline, x: cx, y: cy - 16, fontFamily: pairing.monoFont, fontSize: Math.max(11, Math.round(R * 0.095)), letterSpacing: 2, fill: palette.ink, textAnchor: 'middle', dominantBaseline: 'central' }
    );
  } else {
    const offset = variant === 'exploded-caliber' ? R * 0.14 : 0;

    // Stepped lugs at 12 & 6 o'clock + crown at 3 o'clock
    layers.push(
      { kind: 'rect', x: cx - R * 0.44, y: cy - R * 1.24, width: R * 0.16, height: R * 0.32, fill: palette.ink },
      { kind: 'rect', x: cx + R * 0.28, y: cy - R * 1.24, width: R * 0.16, height: R * 0.32, fill: palette.ink },
      { kind: 'rect', x: cx - R * 0.44, y: cy + R * 0.92, width: R * 0.16, height: R * 0.32, fill: palette.ink },
      { kind: 'rect', x: cx + R * 0.28, y: cy + R * 0.92, width: R * 0.16, height: R * 0.32, fill: palette.ink },
      { kind: 'rect', x: cx + R * 0.98, y: cy - 14, width: 16, height: 28, fill: palette.accent, stroke: palette.ink, strokeWidth: 1 }
    );

    // Outer bezel & dial circles
    layers.push(
      { kind: 'circle', cx, cy, r: R, fill: palette.surface, stroke: palette.ink, strokeWidth: 2 },
      { kind: 'circle', cx: cx - offset, cy: cy - offset * 0.6, r: R * 0.84, fill: 'none', stroke: palette.rule, strokeWidth: 1 }
    );

    // 60 radial ticks + 12 index markers
    for (let i = 0; i < 60; i++) {
      const ang = (i / 60) * Math.PI * 2 - Math.PI / 2;
      const isHour = i % 5 === 0;
      const rIn = R * (isHour ? 0.83 : 0.9);
      const rOut = R * 0.95;
      layers.push({
        kind: 'line',
        x1: cx + rIn * Math.cos(ang),
        y1: cy + rIn * Math.sin(ang),
        x2: cx + rOut * Math.cos(ang),
        y2: cy + rOut * Math.sin(ang),
        stroke: isHour ? palette.ink : palette.muted,
        strokeWidth: isHour ? 2.2 : 0.85,
      });
    }

    // Curved dial textPath along upper inner arc
    const dialArcId = 'watch-dial-arc';
    const rDial = R * 0.66;
    pathDefs.push({
      id: dialArcId,
      d: `M ${cx - rDial} ${cy} A ${rDial} ${rDial} 0 1 1 ${cx + rDial} ${cy}`,
    });
    layers.push({
      kind: 'textPath',
      pathId: dialArcId,
      text: `${tokens.brand}  ·  ${tokens.collection || tokens.issueCode}`.toUpperCase(),
      startOffset: '50%',
      textAnchor: 'middle',
      fontFamily: pairing.monoFont,
      fontSize: Math.max(10, Math.round(R * 0.085)),
      fontWeight: 600,
      letterSpacing: 2.4,
      fill: palette.ink,
    });

    // Sub-dial ring at 6 o'clock
    layers.push({
      kind: 'circle',
      cx,
      cy: cy + R * 0.42,
      r: R * 0.2,
      fill: 'none',
      stroke: palette.ink,
      strokeWidth: 1,
    });
  }

  // Editorial watch hands (set to 10:10 iconic horological symmetry)
  const hourAng = (-150 * Math.PI) / 180;
  const minAng = (-30 * Math.PI) / 180;
  layers.push(
    {
      kind: 'line',
      x1: cx,
      y1: cy,
      x2: cx + R * 0.52 * Math.cos(hourAng),
      y2: cy + R * 0.52 * Math.sin(hourAng),
      stroke: palette.ink,
      strokeWidth: 4.2,
    },
    {
      kind: 'line',
      x1: cx,
      y1: cy,
      x2: cx + R * 0.76 * Math.cos(minAng),
      y2: cy + R * 0.76 * Math.sin(minAng),
      stroke: palette.ink,
      strokeWidth: 2.8,
    },
    {
      kind: 'line',
      x1: cx - R * 0.16,
      y1: cy + R * 0.16,
      x2: cx + R * 0.74,
      y2: cy - R * 0.24,
      stroke: palette.accent,
      strokeWidth: 1.2,
    },
    { kind: 'circle', cx, cy, r: 5, fill: palette.accent, stroke: palette.ink, strokeWidth: 1.2 }
  );

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `watch-${variant}` };
}

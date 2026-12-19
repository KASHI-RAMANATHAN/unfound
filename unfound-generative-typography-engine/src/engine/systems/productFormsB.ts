import { fitFontSizeToWidth } from '../measure';
import { SceneLayer } from '../types';
import { pushCrosshair, pushDescriptionBlock, SystemContext } from './helpers';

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
  margin: number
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

  const footerTop = height - margin - (tokens.hasDescription ? 64 : 28);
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

  if (tokens.hasDescription) {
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
 * 6. FURNITURE & JOINERY
 * Architectural orthographic elevations (cantilever lounge chair, joinery bench,
 * axonometric frame) where structural beams and legs become typographic surfaces.
 */
export function buildFurnitureComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.055);
  const variant = rng.pick(['cantilever-elevation', 'joinery-grid', 'axonometric-frame'] as const);

  const { bx, by, boxW, boxH, px, py } = makeBoxMapper(width, height, 1.05, 0.15, 0.62);

  // Floor baseline
  layers.push({
    kind: 'line',
    x1: margin,
    y1: py(0.96),
    x2: width - margin,
    y2: py(0.96),
    stroke: palette.rule,
    strokeWidth: 0.9,
  });

  if (variant === 'cantilever-elevation') {
    // Tubular steel / timber cantilever chair profile
    const frameD = [
      `M ${px(0.24)} ${py(0.10)}`,
      `L ${px(0.20)} ${py(0.56)}`,
      `L ${px(0.82)} ${py(0.56)}`,
      `C ${px(0.82)} ${py(0.76)}, ${px(0.80)} ${py(0.96)}, ${px(0.76)} ${py(0.96)}`,
      `L ${px(0.20)} ${py(0.96)}`,
    ].join(' ');

    layers.push({
      kind: 'path',
      d: frameD,
      fill: 'none',
      stroke: palette.ink,
      strokeWidth: 5,
      strokeLinecap: 'square',
    });

    // Backrest cushion slab & seat cushion slab carrying brand & product typography
    layers.push(
      { kind: 'rect', x: px(0.24), y: py(0.10), width: px(0.32) - px(0.24), height: py(0.42) - py(0.10), fill: palette.ink },
      { kind: 'rect', x: px(0.22), y: py(0.49), width: px(0.82) - px(0.22), height: py(0.57) - py(0.49), fill: palette.ink }
    );

    const seatFs = fitFontSizeToWidth(
      tokens.primaryHeadline,
      (px(0.82) - px(0.22)) * 0.92,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      -0.02,
      16,
      Math.round(boxH * 0.08 * adjustments.scaleBias)
    );
    layers.push({
      kind: 'text',
      text: tokens.primaryHeadline,
      x: px(0.52),
      y: py(0.53),
      fontFamily: pairing.displayFont,
      fontSize: seatFs,
      fontWeight: pairing.displayWeight,
      fill: palette.bg,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });

    // Architectural elevation callouts in void under seat
    layers.push({
      kind: 'text',
      text: (tokens.collection || 'ELEVATION 1:5').toUpperCase(),
      x: px(0.48),
      y: py(0.76),
      fontFamily: pairing.monoFont,
      fontSize: Math.max(10, Math.round(width * 0.0125)),
      letterSpacing: 2,
      fill: palette.muted,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });
  } else if (variant === 'joinery-grid') {
    // Low architectural teak & cane bench elevation
    const seatY = py(0.46);
    const seatH = boxH * 0.14;
    // Backrest frame with cane grid lines
    layers.push({
      kind: 'rect',
      x: px(0.08),
      y: py(0.20),
      width: px(0.92) - px(0.08),
      height: seatY - py(0.20),
      fill: 'none',
      stroke: palette.ink,
      strokeWidth: 1.6,
    });
    for (let i = 1; i < 12; i++) {
      const gx = px(0.08 + (i / 12) * 0.84);
      layers.push({
        kind: 'line',
        x1: gx,
        y1: py(0.20),
        x2: gx,
        y2: seatY,
        stroke: palette.rule,
        strokeWidth: 0.75,
      });
    }

    // Solid horizontal seat beam
    layers.push({
      kind: 'rect',
      x: px(0.05),
      y: seatY,
      width: px(0.95) - px(0.05),
      height: seatH,
      fill: palette.ink,
    });

    const beamFs = fitFontSizeToWidth(
      tokens.primaryHeadline,
      boxW * 0.84,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      -0.02,
      18,
      Math.round(seatH * 0.82 * adjustments.scaleBias)
    );
    layers.push({
      kind: 'text',
      text: tokens.primaryHeadline,
      x: px(0.5),
      y: seatY + seatH / 2,
      fontFamily: pairing.displayFont,
      fontSize: beamFs,
      fontWeight: pairing.displayWeight,
      fill: palette.bg,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });

    // Splayed legs & stretcher bar
    layers.push(
      { kind: 'line', x1: px(0.16), y1: seatY + seatH, x2: px(0.10), y2: py(0.96), stroke: palette.ink, strokeWidth: 7 },
      { kind: 'line', x1: px(0.84), y1: seatY + seatH, x2: px(0.90), y2: py(0.96), stroke: palette.ink, strokeWidth: 7 },
      { kind: 'line', x1: px(0.13), y1: py(0.82), x2: px(0.87), y2: py(0.82), stroke: palette.ink, strokeWidth: 2 }
    );
  } else {
    // Axonometric minimal table/stool geometry
    const topD = `M ${px(0.50)} ${py(0.16)} L ${px(0.92)} ${py(0.32)} L ${px(0.50)} ${py(0.48)} L ${px(0.08)} ${py(0.32)} Z`;
    layers.push(
      { kind: 'path', d: topD, fill: palette.surface, stroke: palette.ink, strokeWidth: 1.6 },
      { kind: 'line', x1: px(0.08), y1: py(0.32), x2: px(0.08), y2: py(0.82), stroke: palette.ink, strokeWidth: 2.4 },
      { kind: 'line', x1: px(0.50), y1: py(0.48), x2: px(0.50), y2: py(0.96), stroke: palette.ink, strokeWidth: 2.4 },
      { kind: 'line', x1: px(0.92), y1: py(0.32), x2: px(0.92), y2: py(0.82), stroke: palette.ink, strokeWidth: 2.4 }
    );

    const fs = fitFontSizeToWidth(
      tokens.primaryHeadline,
      boxW * 0.72,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      -0.02,
      20,
      Math.round(boxH * 0.14 * adjustments.scaleBias)
    );
    layers.push({
      kind: 'text',
      text: tokens.primaryHeadline,
      x: px(0.5),
      y: py(0.32),
      fontFamily: pairing.displayFont,
      fontSize: fs,
      fontWeight: pairing.displayWeight,
      fill: palette.ink,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });
  }

  // Dimension ticks
  layers.push(
    { kind: 'line', x1: bx, y1: py(0.04), x2: bx + boxW, y2: py(0.04), stroke: palette.rule, strokeWidth: 0.75 },
    { kind: 'line', x1: bx, y1: py(0.01), x2: bx, y2: py(0.07), stroke: palette.rule, strokeWidth: 0.75 },
    { kind: 'line', x1: bx + boxW, y1: py(0.01), x2: bx + boxW, y2: py(0.07), stroke: palette.rule, strokeWidth: 0.75 }
  );

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `furniture-${variant}` };
}

/**
 * 7. EYEWEAR & OPTICS
 * Sculptural twin-lens apertures, keyhole nose bridge, and horizontal temple bars
 * with lens-clipped typography and browline textPath.
 */
export function buildEyewearComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, clipDefs, pathDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.05);
  const variant = rng.pick(['acetate-silhouette', 'wireframe-optics', 'temple-profile'] as const);

  const { bx, by, boxW, boxH, px, py } = makeBoxMapper(width, height, 2.0, 0.22, 0.50);

  // Outer sculpted frame + keyhole bridge + dual lens apertures
  const leftLensD = [
    `M ${px(0.06)} ${py(0.24)}`,
    `Q ${px(0.24)} ${py(0.16)}, ${px(0.42)} ${py(0.26)}`,
    `Q ${px(0.43)} ${py(0.68)}, ${px(0.25)} ${py(0.76)}`,
    `Q ${px(0.07)} ${py(0.74)}, ${px(0.06)} ${py(0.24)}`,
    'Z',
  ].join(' ');

  const rightLensD = [
    `M ${px(0.58)} ${py(0.26)}`,
    `Q ${px(0.76)} ${py(0.16)}, ${px(0.94)} ${py(0.24)}`,
    `Q ${px(0.93)} ${py(0.74)}, ${px(0.75)} ${py(0.76)}`,
    `Q ${px(0.57)} ${py(0.68)}, ${px(0.58)} ${py(0.26)}`,
    'Z',
  ].join(' ');

  const browPathId = 'eyewear-brow-arc';
  pathDefs.push({
    id: browPathId,
    d: `M ${px(0.05)} ${py(0.12)} Q ${px(0.50)} ${py(0.04)}, ${px(0.95)} ${py(0.12)}`,
  });

  clipDefs.push({ id: 'lens-left-clip', x: bx, y: by, width: boxW, height: boxH, pathD: leftLensD });
  clipDefs.push({ id: 'lens-right-clip', x: bx, y: by, width: boxW, height: boxH, pathD: rightLensD });

  // Optical focal crosshairs & bridge arch
  layers.push({
    kind: 'path',
    d: `M ${px(0.42)} ${py(0.32)} Q ${px(0.50)} ${py(0.20)}, ${px(0.58)} ${py(0.32)}`,
    fill: 'none',
    stroke: palette.ink,
    strokeWidth: variant === 'acetate-silhouette' ? 6 : 2,
  });

  // Hinge endpieces
  layers.push(
    { kind: 'line', x1: px(0.01), y1: py(0.26), x2: px(0.06), y2: py(0.26), stroke: palette.ink, strokeWidth: 4 },
    { kind: 'line', x1: px(0.94), y1: py(0.26), x2: px(0.99), y2: py(0.26), stroke: palette.ink, strokeWidth: 4 }
  );

  if (variant === 'acetate-silhouette') {
    layers.push(
      { kind: 'path', d: leftLensD, fill: palette.ink, stroke: palette.ink, strokeWidth: 7 },
      { kind: 'path', d: rightLensD, fill: palette.surface, stroke: palette.ink, strokeWidth: 7 }
    );

    const w1 = (tokens.brandWords[0] || tokens.primaryHeadline).toUpperCase();
    const w2 = (tokens.brandWords[1] || tokens.monogram).toUpperCase();
    const fs = Math.round(boxH * 0.42 * adjustments.scaleBias);

    layers.push({
      kind: 'group',
      clipPathId: 'lens-left-clip',
      children: [
        {
          kind: 'text',
          text: w1,
          x: px(0.24),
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
      kind: 'group',
      clipPathId: 'lens-right-clip',
      children: [
        {
          kind: 'text',
          text: w2,
          x: px(0.76),
          y: py(0.48),
          fontFamily: pairing.displayFont,
          fontSize: fs,
          fontWeight: pairing.displayWeight,
          fill: palette.ink,
          textAnchor: 'middle',
          dominantBaseline: 'central',
        },
      ],
    });
  } else if (variant === 'wireframe-optics') {
    layers.push(
      { kind: 'path', d: leftLensD, fill: 'none', stroke: palette.ink, strokeWidth: 1.6 },
      { kind: 'path', d: rightLensD, fill: 'none', stroke: palette.ink, strokeWidth: 1.6 }
    );
    pushCrosshair(layers, px(0.24), py(0.47), 16, palette.accent, 0.9, 0.85);
    pushCrosshair(layers, px(0.76), py(0.47), 16, palette.accent, 0.9, 0.85);

    layers.push({
      kind: 'textPath',
      pathId: browPathId,
      text: `${tokens.brand}  ·  ${tokens.product || 'OPTICS'}`.toUpperCase(),
      startOffset: '50%',
      textAnchor: 'middle',
      fontFamily: pairing.monoFont,
      fontSize: Math.max(10, Math.round(width * 0.013)),
      letterSpacing: 2.5,
      fill: palette.ink,
    });
  } else {
    // Elongated horizontal temple arm piercing dual wireframe lenses
    layers.push(
      { kind: 'path', d: leftLensD, fill: palette.surface, stroke: palette.ink, strokeWidth: 2 },
      { kind: 'path', d: rightLensD, fill: palette.surface, stroke: palette.ink, strokeWidth: 2 },
      { kind: 'rect', x: margin, y: py(0.42), width: width - margin * 2, height: py(0.56) - py(0.42), fill: palette.ink }
    );
    const barFs = fitFontSizeToWidth(
      tokens.primaryHeadline,
      width - margin * 2.4,
      pairing.displayFont,
      pairing.displayWeight,
      'normal',
      0.02,
      18,
      Math.round((py(0.56) - py(0.42)) * 0.78)
    );
    layers.push({
      kind: 'text',
      text: tokens.primaryHeadline,
      x: width / 2,
      y: py(0.49),
      fontFamily: pairing.displayFont,
      fontSize: barFs,
      fontWeight: pairing.displayWeight,
      fill: palette.bg,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    });
  }

  // Hinge pins
  layers.push(
    { kind: 'circle', cx: px(0.08), cy: py(0.28), r: 2.5, fill: palette.accent },
    { kind: 'circle', cx: px(0.92), cy: py(0.28), r: 2.5, fill: palette.accent }
  );

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `eyewear-${variant}` };
}

/**
 * 8. PERFUME & FLACON
 * Heavy-base architectural glass bottle silhouette, stepped atomizer cap,
 * apothecary label geometry, and refined luxury monograph typography.
 */
export function buildPerfumeComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, clipDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.06);
  const variant = rng.pick(['flacon-chamber', 'apothecary-label', 'vapor-prism'] as const);

  const { bx, by, boxW, boxH, px, py } = makeBoxMapper(width, height, 0.56, 0.13, 0.65);

  // Cap + collar + sloped shoulders + thick glass base
  const capD = `M ${px(0.37)} ${py(0.02)} H ${px(0.63)} V ${py(0.20)} H ${px(0.37)} Z`;
  const neckD = `M ${px(0.42)} ${py(0.20)} H ${px(0.58)} V ${py(0.27)} H ${px(0.42)} Z`;
  const bottleD = [
    `M ${px(0.42)} ${py(0.27)}`,
    `L ${px(0.58)} ${py(0.27)}`,
    `Q ${px(0.84)} ${py(0.30)}, ${px(0.88)} ${py(0.40)}`,
    `L ${px(0.88)} ${py(0.96)}`,
    `Q ${px(0.88)} ${py(0.99)}, ${px(0.82)} ${py(0.99)}`,
    `L ${px(0.18)} ${py(0.99)}`,
    `Q ${px(0.12)} ${py(0.99)}, ${px(0.12)} ${py(0.96)}`,
    `L ${px(0.12)} ${py(0.40)}`,
    `Q ${px(0.16)} ${py(0.30)}, ${px(0.42)} ${py(0.27)}`,
    'Z',
  ].join(' ');

  clipDefs.push({ id: 'perfume-chamber-clip', x: bx, y: by, width: boxW, height: boxH, pathD: bottleD });

  // Heavy cap & atomizer collar
  layers.push(
    { kind: 'path', d: capD, fill: palette.ink, stroke: palette.ink, strokeWidth: 1.2 },
    { kind: 'path', d: neckD, fill: palette.surface, stroke: palette.ink, strokeWidth: 1.1 }
  );

  if (variant === 'flacon-chamber') {
    layers.push({ kind: 'path', d: bottleD, fill: palette.surface, stroke: palette.ink, strokeWidth: 1.5 });

    // Liquid level meniscus line & dense chamber typography
    layers.push({
      kind: 'line',
      x1: px(0.13),
      y1: py(0.48),
      x2: px(0.87),
      y2: py(0.48),
      stroke: palette.accent,
      strokeWidth: 0.9,
    });

    const chamberFs = fitFontSizeToWidth(
      tokens.primaryHeadline,
      boxW * 0.72,
      "'Bodoni Moda', serif",
      600,
      'italic',
      -0.01,
      20,
      Math.round(boxH * 0.12 * adjustments.scaleBias)
    );
    layers.push({
      kind: 'group',
      clipPathId: 'perfume-chamber-clip',
      children: [
        {
          kind: 'text',
          text: tokens.primaryHeadline,
          x: px(0.5),
          y: py(0.64),
          fontFamily: "'Bodoni Moda', serif",
          fontSize: chamberFs,
          fontWeight: 600,
          fontStyle: 'italic',
          fill: palette.ink,
          textAnchor: 'middle',
          dominantBaseline: 'central',
        },
        {
          kind: 'text',
          text: (tokens.product || 'EXTRAIT').toUpperCase(),
          x: px(0.5),
          y: py(0.76),
          fontFamily: pairing.monoFont,
          fontSize: Math.max(9, Math.round(boxW * 0.036)),
          letterSpacing: 1.8,
          fill: palette.muted,
          textAnchor: 'middle',
          dominantBaseline: 'central',
        },
      ],
    });
  } else if (variant === 'apothecary-label') {
    layers.push({ kind: 'path', d: bottleD, fill: 'none', stroke: palette.ink, strokeWidth: 1.6 });

    // Crisp rectangular apothecary label anchored on glass body
    const lblX = px(0.18);
    const lblY = py(0.44);
    const lblW = px(0.82) - lblX;
    const lblH = py(0.86) - lblY;
    layers.push({
      kind: 'rect',
      x: lblX,
      y: lblY,
      width: lblW,
      height: lblH,
      fill: palette.ink,
    });

    const lblFs = fitFontSizeToWidth(
      tokens.brand,
      lblW * 0.84,
      pairing.displayFont,
      pairing.displayWeight,
      pairing.displayStyle,
      0,
      18,
      Math.round(lblH * 0.22 * adjustments.scaleBias)
    );
    layers.push(
      {
        kind: 'text',
        text: tokens.brand.toUpperCase(),
        x: px(0.5),
        y: lblY + lblH * 0.34,
        fontFamily: pairing.displayFont,
        fontSize: lblFs,
        fontWeight: pairing.displayWeight,
        fill: palette.bg,
        textAnchor: 'middle',
        dominantBaseline: 'central',
      },
      {
        kind: 'line',
        x1: lblX + 20,
        y1: lblY + lblH * 0.56,
        x2: lblX + lblW - 20,
        y2: lblY + lblH * 0.56,
        stroke: palette.muted,
        strokeWidth: 0.75,
      },
      {
        kind: 'text',
        text: (tokens.city || tokens.category || 'EAU DE PARFUM').toUpperCase(),
        x: px(0.5),
        y: lblY + lblH * 0.74,
        fontFamily: pairing.monoFont,
        fontSize: Math.max(9, Math.round(boxW * 0.036)),
        letterSpacing: 1.8,
        fill: palette.bg,
        textAnchor: 'middle',
        dominantBaseline: 'central',
      }
    );
  } else {
    // Bisected symmetry bottle + delicate atomizer mist rays
    const halfD = [
      `M ${px(0.50)} ${py(0.27)}`,
      `L ${px(0.58)} ${py(0.27)}`,
      `Q ${px(0.84)} ${py(0.30)}, ${px(0.88)} ${py(0.40)}`,
      `L ${px(0.88)} ${py(0.96)}`,
      `Q ${px(0.88)} ${py(0.99)}, ${px(0.82)} ${py(0.99)}`,
      `L ${px(0.50)} ${py(0.99)}`,
      'Z',
    ].join(' ');

    layers.push(
      { kind: 'path', d: bottleD, fill: 'none', stroke: palette.ink, strokeWidth: 1.5 },
      { kind: 'path', d: halfD, fill: palette.ink }
    );

    // Radiating geometric mist lines from nozzle
    [-26, -13, 0, 13, 26].forEach((deg) => {
      const rad = ((deg - 90) * Math.PI) / 180;
      layers.push({
        kind: 'line',
        x1: px(0.5),
        y1: py(0.02),
        x2: px(0.5) + Math.cos(rad) * 58,
        y2: py(0.02) + Math.sin(rad) * 58,
        stroke: palette.accent,
        strokeWidth: 0.85,
        dashArray: '2 4',
      });
    });

    layers.push({
      kind: 'text',
      text: tokens.brand,
      x: px(0.5),
      y: py(0.62),
      fontFamily: "'Bodoni Moda', serif",
      fontSize: Math.round(boxW * 0.14 * adjustments.scaleBias),
      fontWeight: 600,
      fontStyle: 'italic',
      fill: palette.accent,
      textAnchor: 'middle',
      dominantBaseline: 'central',
      rotate: { angle: -90, cx: px(0.5), cy: py(0.62) },
    });
  }

  // Thick glass base line
  layers.push({
    kind: 'line',
    x1: px(0.14),
    y1: py(0.91),
    x2: px(0.86),
    y2: py(0.91),
    stroke: palette.rule,
    strokeWidth: 1.1,
  });

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `perfume-${variant}` };
}

/**
 * 9. CERAMICS & VESSELS
 * Wheel-thrown vessel profile, pouring lip, concentric throwing rings,
 * and belly-clipped editorial typography.
 */
export function buildCeramicsComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, rng, tokens, palette, pairing, adjustments, clipDefs } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.055);
  const variant = rng.pick(['amphora-strata', 'throwing-rings'] as const);

  const { bx, by, boxW, boxH, px, py } = makeBoxMapper(width, height, 0.72, 0.14, 0.64);
  const vesselD = [
    `M ${px(0.32)} ${py(0.06)}`,
    `L ${px(0.68)} ${py(0.06)}`,
    `L ${px(0.62)} ${py(0.22)}`,
    `C ${px(0.92)} ${py(0.38)}, ${px(0.94)} ${py(0.74)}, ${px(0.68)} ${py(0.97)}`,
    `L ${px(0.32)} ${py(0.97)}`,
    `C ${px(0.06)} ${py(0.74)}, ${px(0.08)} ${py(0.38)}, ${px(0.38)} ${py(0.22)}`,
    'Z',
  ].join(' ');

  clipDefs.push({ id: 'ceramic-clip', x: bx, y: by, width: boxW, height: boxH, pathD: vesselD });

  layers.push({
    kind: 'path',
    d: vesselD,
    fill: variant === 'amphora-strata' ? palette.ink : palette.surface,
    stroke: palette.ink,
    strokeWidth: 1.6,
  });

  // Horizontal wheel-throwing striations clipped inside vessel
  const ringLines: SceneLayer[] = [];
  for (let i = 1; i < 14; i++) {
    const ry = py(0.08 + (i / 14) * 0.88);
    ringLines.push({
      kind: 'line',
      x1: bx,
      y1: ry,
      x2: bx + boxW,
      y2: ry,
      stroke: variant === 'amphora-strata' ? palette.muted : palette.rule,
      strokeWidth: 0.75,
      opacity: 0.45,
    });
  }

  const fs = fitFontSizeToWidth(
    tokens.primaryHeadline,
    boxW * 0.84,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    -0.02,
    24,
    Math.round(boxH * 0.16 * adjustments.scaleBias)
  );
  ringLines.push({
    kind: 'text',
    text: tokens.primaryHeadline,
    x: px(0.5),
    y: py(0.56),
    fontFamily: pairing.displayFont,
    fontSize: fs,
    fontWeight: pairing.displayWeight,
    fill: variant === 'amphora-strata' ? palette.bg : palette.ink,
    textAnchor: 'middle',
    dominantBaseline: 'central',
  });

  layers.push({ kind: 'group', clipPathId: 'ceramic-clip', children: ringLines });
  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: `ceramics-${variant}` };
}

/**
 * 10. ZINES & PRINT EDITIONS
 * Open editorial spread / stacked folio sheets with angled spine fold and registration marks.
 */
export function buildPrintComposition(ctx: SystemContext): {
  layers: SceneLayer[];
  variationTag: string;
} {
  const { width, height, tokens, palette, pairing, adjustments } = ctx;
  const layers: SceneLayer[] = [];
  const margin = Math.round(width * 0.055);
  const { px, py, boxW, boxH } = makeBoxMapper(width, height, 1.15, 0.16, 0.60);

  // Stacked offset folio sheets
  layers.push(
    { kind: 'rect', x: px(0.10), y: py(0.06), width: boxW * 0.84, height: boxH * 0.86, fill: palette.surface, stroke: palette.rule, strokeWidth: 1.1 },
    { kind: 'rect', x: px(0.04), y: py(0.12), width: boxW * 0.86, height: boxH * 0.84, fill: palette.bg, stroke: palette.ink, strokeWidth: 1.5 },
    { kind: 'line', x1: px(0.47), y1: py(0.12), x2: px(0.47), y2: py(0.96), stroke: palette.ink, strokeWidth: 1.1, dashArray: '4 4' }
  );

  const fs = fitFontSizeToWidth(
    tokens.primaryHeadline,
    boxW * 0.4,
    pairing.displayFont,
    pairing.displayWeight,
    pairing.displayStyle,
    -0.02,
    24,
    Math.round(boxH * 0.22 * adjustments.scaleBias)
  );
  layers.push(
    {
      kind: 'text',
      text: (tokens.brandWords[0] || tokens.primaryHeadline).toUpperCase(),
      x: px(0.25),
      y: py(0.52),
      fontFamily: pairing.displayFont,
      fontSize: fs,
      fontWeight: pairing.displayWeight,
      fill: palette.ink,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    },
    {
      kind: 'text',
      text: (tokens.brandWords.slice(1).join(' ') || tokens.indexNumber).toUpperCase(),
      x: px(0.68),
      y: py(0.52),
      fontFamily: pairing.displayFont,
      fontSize: fs,
      fontWeight: pairing.displayWeight,
      fill: palette.accent,
      textAnchor: 'middle',
      dominantBaseline: 'central',
    }
  );

  pushPerimeterMeta(ctx, layers, margin);
  return { layers, variationTag: 'print-open-folio' };
}

/**
 * Browser Canvas2D text measurement and typographic fitting utilities.
 * Ensures oversized headlines, multi-line stacks, and Swiss columns
 * calculate accurate pixel metrics before emitting SVG scene nodes.
 */

let measureCanvas: HTMLCanvasElement | null = null;
let measureCtx: CanvasRenderingContext2D | null = null;

function getCtx(): CanvasRenderingContext2D | null {
  if (typeof document === 'undefined') return null;
  if (!measureCanvas) {
    measureCanvas = document.createElement('canvas');
    measureCtx = measureCanvas.getContext('2d');
  }
  return measureCtx;
}

export function measureTextWidth(
  text: string,
  fontFamily: string,
  fontSize: number,
  fontWeight: number | string = 400,
  fontStyle: 'normal' | 'italic' = 'normal',
  letterSpacingPx = 0
): number {
  if (!text) return 0;
  const ctx = getCtx();
  const spacingTotal = Math.max(0, text.length - 1) * letterSpacingPx;
  if (!ctx) {
    // Fallback heuristic if SSR
    const condensed = /Antonio|Barlow Condensed|Oswald/i.test(fontFamily);
    const avgRatio = condensed ? 0.44 : 0.58;
    return text.length * fontSize * avgRatio + spacingTotal;
  }
  ctx.font = `${fontStyle} ${fontWeight} ${fontSize}px ${fontFamily}`;
  const metrics = ctx.measureText(text);
  return metrics.width + spacingTotal;
}

export function fitFontSizeToWidth(
  text: string,
  targetWidth: number,
  fontFamily: string,
  fontWeight: number | string,
  fontStyle: 'normal' | 'italic',
  letterSpacingEm: number,
  minSize: number,
  maxSize: number
): number {
  if (!text.trim()) return minSize;
  let low = minSize;
  let high = maxSize;
  for (let i = 0; i < 14; i++) {
    const mid = (low + high) / 2;
    const w = measureTextWidth(
      text,
      fontFamily,
      mid,
      fontWeight,
      fontStyle,
      mid * letterSpacingEm
    );
    if (w <= targetWidth) {
      low = mid;
    } else {
      high = mid;
    }
  }
  return Math.floor(low);
}

/**
 * Splits text into lines so no line exceeds maxWidth at given fontSize.
 * Preserves deliberate word boundaries unless a single word exceeds maxWidth.
 */
export function wrapTextToWidth(
  text: string,
  maxWidth: number,
  fontFamily: string,
  fontSize: number,
  fontWeight: number | string = 400,
  fontStyle: 'normal' | 'italic' = 'normal',
  letterSpacingPx = 0
): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  const lines: string[] = [];
  let current = words[0];
  for (let i = 1; i < words.length; i++) {
    const candidate = `${current} ${words[i]}`;
    const width = measureTextWidth(
      candidate,
      fontFamily,
      fontSize,
      fontWeight,
      fontStyle,
      letterSpacingPx
    );
    if (width <= maxWidth) {
      current = candidate;
    } else {
      lines.push(current);
      current = words[i];
    }
  }
  lines.push(current);
  return lines;
}

/**
 * Splits a multi-word brand/title into impactful display lines (1 to maxLines)
 * and computes exact fontSize so the widest line fills targetWidth.
 */
export function buildFittedDisplayBlock(
  text: string,
  targetWidth: number,
  fontFamily: string,
  fontWeight: number | string,
  fontStyle: 'normal' | 'italic',
  letterSpacingEm: number,
  maxLines = 3,
  minSize = 28,
  maxSize = 280
): { lines: string[]; fontSize: number } {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return { lines: ['UNFOUND'], fontSize: 120 };

  let lines: string[] = [];
  if (words.length === 1) {
    const word = words[0];
    if (word.length > 9 && maxLines >= 2) {
      const splitIdx = Math.ceil(word.length / 2);
      lines = [word.slice(0, splitIdx), word.slice(splitIdx)];
    } else {
      lines = [word];
    }
  } else if (words.length <= maxLines) {
    lines = words;
  } else {
    // Group evenly into maxLines
    const perLine = Math.ceil(words.length / maxLines);
    for (let i = 0; i < words.length; i += perLine) {
      lines.push(words.slice(i, i + perLine).join(' '));
    }
  }

  let bestSize = maxSize;
  for (const line of lines) {
    const size = fitFontSizeToWidth(
      line,
      targetWidth,
      fontFamily,
      fontWeight,
      fontStyle,
      letterSpacingEm,
      minSize,
      maxSize
    );
    bestSize = Math.min(bestSize, size);
  }

  return { lines, fontSize: bestSize };
}

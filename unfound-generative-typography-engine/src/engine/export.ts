import { CompositionScene, SceneLayer } from './types';

const GOOGLE_FONTS_CSS_URL =
  'https://fonts.googleapis.com/css2?family=Antonio:wght@200;400;700&family=Barlow+Condensed:ital,wght@0,400;0,600;0,700;0,800;1,600&family=Bodoni+Moda:ital,opsz,wght@0,6..96,400;0,6..96,600;0,6..96,700;0,6..96,900;1,6..96,400;1,6..96,600;1,6..96,800&family=Cormorant+Garamond:ital,wght@0,400;0,600;0,700;1,400;1,600&family=DM+Sans:ital,wght@0,400;0,500;0,700;1,400&family=IBM+Plex+Mono:ital,wght@0,400;0,500;0,600;1,400&family=Oswald:wght@400;500;700&family=Playfair+Display:ital,wght@0,400;0,700;0,900;1,400;1,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=Syne:wght@600;700;800&display=swap';

let cachedEmbeddedFontCss: string | null = null;

function escapeXml(str: string): string {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

/**
 * Fetches Google Fonts stylesheet and embeds woff2 binaries as base64 data URIs
 * so standalone SVG and Canvas raster exports render exact typography offline.
 */
async function getEmbeddedFontCss(): Promise<string> {
  if (cachedEmbeddedFontCss !== null) return cachedEmbeddedFontCss;
  try {
    const res = await fetch(GOOGLE_FONTS_CSS_URL);
    if (!res.ok) throw new Error('Font CSS fetch failed');
    let css = await res.text();
    const urlMatches = [...css.matchAll(/url\((https:\/\/[^)]+)\)/g)];
    const uniqueUrls = [...new Set(urlMatches.map((m) => m[1]))];

    const replacements = await Promise.all(
      uniqueUrls.map(async (fontUrl) => {
        try {
          const fRes = await fetch(fontUrl);
          if (!fRes.ok) return [fontUrl, fontUrl] as const;
          const buf = await fRes.arrayBuffer();
          const b64 = arrayBufferToBase64(buf);
          const mime = fontUrl.endsWith('.woff2') ? 'font/woff2' : 'font/woff';
          return [fontUrl, `data:${mime};base64,${b64}`] as const;
        } catch {
          return [fontUrl, fontUrl] as const;
        }
      })
    );

    for (const [orig, dataUri] of replacements) {
      css = css.split(orig).join(dataUri);
    }
    cachedEmbeddedFontCss = css;
    return css;
  } catch {
    return `@import url('${GOOGLE_FONTS_CSS_URL}');`;
  }
}

function buildTransformAttr(layer: Extract<SceneLayer, { kind: 'text' | 'rect' }>): string {
  const parts: string[] = [];
  if (layer.rotate) {
    parts.push(`rotate(${layer.rotate.angle} ${layer.rotate.cx} ${layer.rotate.cy})`);
  }
  if ('skewX' in layer && layer.skewX) {
    parts.push(`skewX(${layer.skewX})`);
  }
  if ('scaleX' in layer && (layer.scaleX || layer.scaleY)) {
    parts.push(`scale(${layer.scaleX ?? 1} ${layer.scaleY ?? 1})`);
  }
  return parts.length > 0 ? ` transform="${parts.join(' ')}"` : '';
}

function serializeLayer(layer: SceneLayer): string {
  switch (layer.kind) {
    case 'rect': {
      const attrs = [
        `x="${layer.x}"`,
        `y="${layer.y}"`,
        `width="${Math.max(0, layer.width)}"`,
        `height="${Math.max(0, layer.height)}"`,
        `fill="${escapeXml(layer.fill ?? 'none')}"`,
        layer.stroke ? `stroke="${escapeXml(layer.stroke)}"` : '',
        layer.strokeWidth ? `stroke-width="${layer.strokeWidth}"` : '',
        layer.opacity !== undefined ? `opacity="${layer.opacity}"` : '',
        layer.dashArray ? `stroke-dasharray="${escapeXml(layer.dashArray)}"` : '',
        layer.clipPathId ? `clip-path="url(#${escapeXml(layer.clipPathId)})"` : '',
      ]
        .filter(Boolean)
        .join(' ');
      return `<rect ${attrs}${buildTransformAttr(layer)} />`;
    }
    case 'line': {
      const attrs = [
        `x1="${layer.x1}"`,
        `y1="${layer.y1}"`,
        `x2="${layer.x2}"`,
        `y2="${layer.y2}"`,
        `stroke="${escapeXml(layer.stroke)}"`,
        `stroke-width="${layer.strokeWidth}"`,
        layer.opacity !== undefined ? `opacity="${layer.opacity}"` : '',
        layer.dashArray ? `stroke-dasharray="${escapeXml(layer.dashArray)}"` : '',
        layer.clipPathId ? `clip-path="url(#${escapeXml(layer.clipPathId)})"` : '',
      ]
        .filter(Boolean)
        .join(' ');
      return `<line ${attrs} />`;
    }
    case 'circle': {
      const attrs = [
        `cx="${layer.cx}"`,
        `cy="${layer.cy}"`,
        `r="${layer.r}"`,
        `fill="${escapeXml(layer.fill ?? 'none')}"`,
        layer.stroke ? `stroke="${escapeXml(layer.stroke)}"` : '',
        layer.strokeWidth ? `stroke-width="${layer.strokeWidth}"` : '',
        layer.opacity !== undefined ? `opacity="${layer.opacity}"` : '',
        layer.dashArray ? `stroke-dasharray="${escapeXml(layer.dashArray)}"` : '',
        layer.clipPathId ? `clip-path="url(#${escapeXml(layer.clipPathId)})"` : '',
      ]
        .filter(Boolean)
        .join(' ');
      return `<circle ${attrs} />`;
    }
    case 'path': {
      const attrs = [
        `d="${escapeXml(layer.d)}"`,
        `fill="${escapeXml(layer.fill ?? 'none')}"`,
        layer.stroke ? `stroke="${escapeXml(layer.stroke)}"` : '',
        layer.strokeWidth ? `stroke-width="${layer.strokeWidth}"` : '',
        layer.opacity !== undefined ? `opacity="${layer.opacity}"` : '',
        layer.dashArray ? `stroke-dasharray="${escapeXml(layer.dashArray)}"` : '',
        layer.strokeLinecap ? `stroke-linecap="${layer.strokeLinecap}"` : '',
        layer.strokeLinejoin ? `stroke-linejoin="${layer.strokeLinejoin}"` : '',
        layer.transform ? `transform="${escapeXml(layer.transform)}"` : '',
        layer.clipPathId ? `clip-path="url(#${escapeXml(layer.clipPathId)})"` : '',
        layer.filterId ? `filter="url(#${escapeXml(layer.filterId)})"` : '',
      ]
        .filter(Boolean)
        .join(' ');
      return `<path ${attrs} />`;
    }
    case 'text': {
      const attrs = [
        `x="${layer.x}"`,
        `y="${layer.y}"`,
        `font-family="${escapeXml(layer.fontFamily)}"`,
        `font-size="${layer.fontSize}"`,
        `font-weight="${layer.fontWeight ?? 400}"`,
        `font-style="${layer.fontStyle ?? 'normal'}"`,
        layer.letterSpacing !== undefined ? `letter-spacing="${layer.letterSpacing}"` : '',
        `fill="${escapeXml(layer.fill ?? 'currentColor')}"`,
        layer.stroke ? `stroke="${escapeXml(layer.stroke)}"` : '',
        layer.strokeWidth ? `stroke-width="${layer.strokeWidth}"` : '',
        `text-anchor="${layer.textAnchor ?? 'start'}"`,
        `dominant-baseline="${layer.dominantBaseline ?? 'alphabetic'}"`,
        layer.opacity !== undefined ? `opacity="${layer.opacity}"` : '',
        layer.clipPathId ? `clip-path="url(#${escapeXml(layer.clipPathId)})"` : '',
        layer.filterId ? `filter="url(#${escapeXml(layer.filterId)})"` : '',
      ]
        .filter(Boolean)
        .join(' ');
      return `<text ${attrs}${buildTransformAttr(layer)}>${escapeXml(layer.text)}</text>`;
    }
    case 'textPath': {
      const attrs = [
        `font-family="${escapeXml(layer.fontFamily)}"`,
        `font-size="${layer.fontSize}"`,
        `font-weight="${layer.fontWeight ?? 400}"`,
        `font-style="${layer.fontStyle ?? 'normal'}"`,
        layer.letterSpacing !== undefined ? `letter-spacing="${layer.letterSpacing}"` : '',
        `fill="${escapeXml(layer.fill ?? 'currentColor')}"`,
        layer.opacity !== undefined ? `opacity="${layer.opacity}"` : '',
      ]
        .filter(Boolean)
        .join(' ');
      return `<text ${attrs}><textPath href="#${escapeXml(layer.pathId)}" startOffset="${escapeXml(layer.startOffset ?? '50%')}" text-anchor="${layer.textAnchor ?? 'middle'}">${escapeXml(layer.text)}</textPath></text>`;
    }
    case 'group': {
      const attrs = [
        layer.opacity !== undefined ? `opacity="${layer.opacity}"` : '',
        layer.transform ? `transform="${escapeXml(layer.transform)}"` : '',
        layer.clipPathId ? `clip-path="url(#${escapeXml(layer.clipPathId)})"` : '',
        layer.filterId ? `filter="url(#${escapeXml(layer.filterId)})"` : '',
      ]
        .filter(Boolean)
        .join(' ');
      return `<g ${attrs}>${layer.children.map(serializeLayer).join('')}</g>`;
    }
  }
}

export function serializeSceneToSvg(
  scene: CompositionScene,
  fontCss = `@import url('${GOOGLE_FONTS_CSS_URL}');`
): string {
  const { width, height, palette, textures, clipDefs, pathDefs, layers } = scene;
  const clipsXml = clipDefs
    .map((clip) => {
      const inner = clip.pathD
        ? `<path d="${escapeXml(clip.pathD)}" />`
        : clip.polygonPoints
          ? `<polygon points="${escapeXml(clip.polygonPoints)}" />`
          : `<rect x="${clip.x}" y="${clip.y}" width="${clip.width}" height="${clip.height}" />`;
      const extras = (clip.extraPaths ?? [])
        .map((d) => `<path d="${escapeXml(d)}" />`)
        .join('');
      return `<clipPath id="${escapeXml(clip.id)}">${inner}${extras}</clipPath>`;
    })
    .join('');

  const pathsXml = (pathDefs ?? [])
    .map((p) => `<path id="${escapeXml(p.id)}" d="${escapeXml(p.d)}" fill="none" />`)
    .join('');

  const cropMarksXml = textures.cropMarks
    ? `<g stroke="${escapeXml(palette.muted)}" stroke-width="0.85" opacity="0.65">
        <line x1="18" y1="8" x2="18" y2="26" /><line x1="8" y1="18" x2="26" y2="18" />
        <line x1="${width - 18}" y1="8" x2="${width - 18}" y2="26" /><line x1="${width - 26}" y1="18" x2="${width - 8}" y2="18" />
        <line x1="18" y1="${height - 26}" x2="18" y2="${height - 8}" /><line x1="8" y1="${height - 18}" x2="26" y2="${height - 18}" />
        <line x1="${width - 18}" y1="${height - 26}" x2="${width - 18}" y2="${height - 8}" /><line x1="${width - 26}" y1="${height - 18}" x2="${width - 8}" y2="${height - 18}" />
      </g>`
    : '';

  const halftoneXml =
    textures.halftone > 0.01
      ? `<rect x="0" y="0" width="${width}" height="${height}" fill="url(#unfound-halftone)" opacity="${textures.halftone * 0.22}" />`
      : '';

  const grainXml =
    textures.grain > 0.02
      ? `<rect x="0" y="0" width="${width}" height="${height}" fill="${escapeXml(palette.ink)}" opacity="${textures.grain * 0.08}" filter="url(#unfound-grain)" />`
      : '';

  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}">
  <defs>
    <style type="text/css"><![CDATA[${fontCss}]]></style>
    ${clipsXml}
    ${pathsXml}
    <pattern id="unfound-halftone" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(24)">
      <circle cx="3" cy="3" r="1.45" fill="${escapeXml(palette.ink)}" opacity="0.55" />
    </pattern>
    <filter id="unfound-grain" x="0%" y="0%" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.72" numOctaves="3" seed="11" result="noise" />
      <feColorMatrix type="matrix" values="0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0.38 0" in="noise" result="monoNoise" />
      <feBlend in="SourceGraphic" in2="monoNoise" mode="overlay" />
    </filter>
    <filter id="unfound-distress" x="-5%" y="-5%" width="110%" height="110%">
      <feTurbulence type="fractalNoise" baseFrequency="0.065" numOctaves="2" seed="4" result="warp" />
      <feDisplacementMap in="SourceGraphic" in2="warp" scale="${Math.max(1.2, textures.distress * 5.2)}" xChannelSelector="R" yChannelSelector="G" />
    </filter>
  </defs>
  <rect x="0" y="0" width="${width}" height="${height}" fill="${escapeXml(palette.bg)}" />
  ${halftoneXml}
  <g>${layers.map(serializeLayer).join('')}</g>
  ${cropMarksXml}
  ${grainXml}
</svg>`;
}

function buildFilename(scene: CompositionScene, ext: string): string {
  const slug = scene.tokens.brand
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/(^-|-$)/g, '');
  return `unfound-${slug || 'plate'}-${scene.systemId}-${scene.seed.toLowerCase()}.${ext}`;
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function downloadSvg(scene: CompositionScene): Promise<void> {
  const fontCss = await getEmbeddedFontCss();
  const svgStr = serializeSceneToSvg(scene, fontCss);
  const blob = new Blob([svgStr], { type: 'image/svg+xml;charset=utf-8' });
  triggerDownload(blob, buildFilename(scene, 'svg'));
}

export async function downloadRaster(
  scene: CompositionScene,
  format: 'png' | 'webp',
  scale: 1 | 2 | 3 = 2
): Promise<void> {
  const fontCss = await getEmbeddedFontCss();
  const svgStr = serializeSceneToSvg(scene, fontCss);
  const svgBlob = new Blob([svgStr], { type: 'image/svg+xml;charset=utf-8' });
  const svgUrl = URL.createObjectURL(svgBlob);

  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = (err) => reject(err);
      image.src = svgUrl;
    });

    const canvas = document.createElement('canvas');
    canvas.width = scene.width * scale;
    canvas.height = scene.height * scale;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas 2D context unavailable');

    ctx.fillStyle = scene.palette.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

    const mime = format === 'png' ? 'image/png' : 'image/webp';
    const outBlob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error('Failed to encode raster image'))),
        mime,
        0.96
      );
    });

    triggerDownload(outBlob, buildFilename(scene, format));
  } finally {
    URL.revokeObjectURL(svgUrl);
  }
}

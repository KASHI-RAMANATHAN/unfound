import React, { useId } from 'react';
import { CompositionScene, SceneLayer } from '../engine/types';

interface SceneRendererProps {
  scene: CompositionScene;
  className?: string;
}

function buildTransform(layer: Extract<SceneLayer, { kind: 'text' | 'rect' }>): string | undefined {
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
  return parts.length > 0 ? parts.join(' ') : undefined;
}

function resolveUrlRef(val: string | undefined, uid: string): string | undefined {
  if (!val) return undefined;
  if (val.startsWith('url(#') && val.endsWith(')')) {
    const rawId = val.slice(5, -1);
    return `url(#${uid}-${rawId})`;
  }
  return val;
}

function renderLayer(layer: SceneLayer, uid: string, key: string): React.ReactNode {
  switch (layer.kind) {
    case 'rect':
      return (
        <rect
          key={key}
          x={layer.x}
          y={layer.y}
          width={Math.max(0, layer.width)}
          height={Math.max(0, layer.height)}
          fill={resolveUrlRef(layer.fill, uid) ?? 'none'}
          stroke={layer.stroke}
          strokeWidth={layer.strokeWidth}
          opacity={layer.opacity}
          strokeDasharray={layer.dashArray}
          transform={buildTransform(layer)}
          clipPath={layer.clipPathId ? `url(#${uid}-${layer.clipPathId})` : undefined}
        />
      );

    case 'line':
      return (
        <line
          key={key}
          x1={layer.x1}
          y1={layer.y1}
          x2={layer.x2}
          y2={layer.y2}
          stroke={layer.stroke}
          strokeWidth={layer.strokeWidth}
          opacity={layer.opacity}
          strokeDasharray={layer.dashArray}
          clipPath={layer.clipPathId ? `url(#${uid}-${layer.clipPathId})` : undefined}
        />
      );

    case 'circle':
      return (
        <circle
          key={key}
          cx={layer.cx}
          cy={layer.cy}
          r={layer.r}
          fill={layer.fill ?? 'none'}
          stroke={layer.stroke}
          strokeWidth={layer.strokeWidth}
          opacity={layer.opacity}
          strokeDasharray={layer.dashArray}
          clipPath={layer.clipPathId ? `url(#${uid}-${layer.clipPathId})` : undefined}
        />
      );

    case 'path':
      return (
        <path
          key={key}
          d={layer.d}
          fill={resolveUrlRef(layer.fill, uid) ?? 'none'}
          stroke={layer.stroke}
          strokeWidth={layer.strokeWidth}
          opacity={layer.opacity}
          strokeDasharray={layer.dashArray}
          strokeLinecap={layer.strokeLinecap}
          strokeLinejoin={layer.strokeLinejoin}
          transform={layer.transform}
          clipPath={layer.clipPathId ? `url(#${uid}-${layer.clipPathId})` : undefined}
          filter={layer.filterId ? `url(#${uid}-${layer.filterId})` : undefined}
        />
      );

    case 'text':
      return (
        <text
          key={key}
          x={layer.x}
          y={layer.y}
          fontFamily={layer.fontFamily}
          fontSize={layer.fontSize}
          fontWeight={layer.fontWeight ?? 400}
          fontStyle={layer.fontStyle ?? 'normal'}
          letterSpacing={layer.letterSpacing}
          fill={layer.fill ?? 'currentColor'}
          stroke={layer.stroke}
          strokeWidth={layer.strokeWidth}
          textAnchor={layer.textAnchor ?? 'start'}
          dominantBaseline={layer.dominantBaseline ?? 'alphabetic'}
          opacity={layer.opacity}
          transform={buildTransform(layer)}
          clipPath={layer.clipPathId ? `url(#${uid}-${layer.clipPathId})` : undefined}
          filter={layer.filterId ? `url(#${uid}-${layer.filterId})` : undefined}
        >
          {layer.text}
        </text>
      );

    case 'textPath':
      return (
        <text
          key={key}
          fontFamily={layer.fontFamily}
          fontSize={layer.fontSize}
          fontWeight={layer.fontWeight ?? 400}
          fontStyle={layer.fontStyle ?? 'normal'}
          letterSpacing={layer.letterSpacing}
          fill={layer.fill ?? 'currentColor'}
          opacity={layer.opacity}
        >
          <textPath
            href={`#${uid}-${layer.pathId}`}
            startOffset={layer.startOffset ?? '50%'}
            textAnchor={layer.textAnchor ?? 'middle'}
          >
            {layer.text}
          </textPath>
        </text>
      );

    case 'group':
      return (
        <g
          key={key}
          opacity={layer.opacity}
          transform={layer.transform}
          clipPath={layer.clipPathId ? `url(#${uid}-${layer.clipPathId})` : undefined}
          filter={layer.filterId ? `url(#${uid}-${layer.filterId})` : undefined}
        >
          {layer.children.map((child, idx) => renderLayer(child, uid, `${key}-${idx}`))}
        </g>
      );
  }
}

export const SceneRenderer: React.FC<SceneRendererProps> = ({ scene, className }) => {
  const rawUid = useId();
  const uid = rawUid.replace(/[^a-zA-Z0-9_-]/g, '');
  const { width, height, palette, textures, clipDefs, pathDefs, layers } = scene;

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox={`0 0 ${width} ${height}`}
      className={className}
      role="img"
      aria-label={`${scene.tokens.brand} — ${scene.systemMeta.name}`}
    >
      <defs>
        {/* Dynamic clip paths for silhouettes and fragmented crops */}
        {clipDefs.map((clip) => (
          <clipPath key={clip.id} id={`${uid}-${clip.id}`}>
            {clip.pathD ? (
              <path d={clip.pathD} />
            ) : clip.polygonPoints ? (
              <polygon points={clip.polygonPoints} />
            ) : (
              <rect x={clip.x} y={clip.y} width={clip.width} height={clip.height} />
            )}
            {clip.extraPaths?.map((d, idx) => (
              <path key={idx} d={d} />
            ))}
          </clipPath>
        ))}

        {/* Named paths for contour-following textPath layers */}
        {pathDefs.map((p) => (
          <path key={p.id} id={`${uid}-${p.id}`} d={p.d} fill="none" />
        ))}

        {/* Procedural Halftone Dot Screen */}
        <pattern
          id={`${uid}-unfound-halftone`}
          width="8"
          height="8"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(24)"
        >
          <circle cx="3" cy="3" r="1.45" fill={palette.ink} opacity="0.55" />
        </pattern>

        {/* Procedural Film / Paper Grain */}
        <filter id={`${uid}-unfound-grain`} x="0%" y="0%" width="100%" height="100%">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.72"
            numOctaves="3"
            seed="11"
            result="noise"
          />
          <feColorMatrix
            type="matrix"
            values="0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0.38 0"
            in="noise"
            result="monoNoise"
          />
          <feBlend in="SourceGraphic" in2="monoNoise" mode="overlay" />
        </filter>

        {/* Procedural Photocopy / Ink Bleed Displacement */}
        <filter id={`${uid}-unfound-distress`} x="-5%" y="-5%" width="110%" height="110%">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.065"
            numOctaves="2"
            seed="4"
            result="warp"
          />
          <feDisplacementMap
            in="SourceGraphic"
            in2="warp"
            scale={Math.max(1.2, textures.distress * 5.2)}
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>
      </defs>

      {/* Base Paper / Obsidian Field */}
      <rect x={0} y={0} width={width} height={height} fill={palette.bg} />

      {/* Optional Halftone Texture Veil */}
      {textures.halftone > 0.01 && (
        <rect
          x={0}
          y={0}
          width={width}
          height={height}
          fill={`url(#${uid}-unfound-halftone)`}
          opacity={textures.halftone * 0.22}
        />
      )}

      {/* Optional Grid Inspection Overlay */}
      {textures.gridGuides && (
        <g opacity={0.28}>
          {[0.25, 0.5, 0.75].map((ratio) => (
            <React.Fragment key={ratio}>
              <line
                x1={width * ratio}
                y1={0}
                x2={width * ratio}
                y2={height}
                stroke={palette.accent}
                strokeWidth={0.75}
                strokeDasharray="4 4"
              />
              <line
                x1={0}
                y1={height * ratio}
                x2={width}
                y2={height * ratio}
                stroke={palette.accent}
                strokeWidth={0.75}
                strokeDasharray="4 4"
              />
            </React.Fragment>
          ))}
        </g>
      )}

      {/* Generative Typography Scene Layers */}
      <g>{layers.map((layer, idx) => renderLayer(layer, uid, `layer-${idx}`))}</g>

      {/* Optional Printmaker Registration & Crop Marks */}
      {textures.cropMarks && (
        <g stroke={palette.muted} strokeWidth={0.85} opacity={0.65}>
          <line x1={18} y1={8} x2={18} y2={26} />
          <line x1={8} y1={18} x2={26} y2={18} />
          <line x1={width - 18} y1={8} x2={width - 18} y2={26} />
          <line x1={width - 26} y1={18} x2={width - 8} y2={18} />
          <line x1={18} y1={height - 26} x2={18} y2={height - 8} />
          <line x1={8} y1={height - 18} x2={26} y2={height - 18} />
          <line x1={width - 18} y1={height - 26} x2={width - 18} y2={height - 8} />
          <line x1={width - 26} y1={height - 18} x2={width - 8} y2={height - 18} />
        </g>
      )}

      {/* Subtle Procedural Paper / Film Grain Overlay */}
      {textures.grain > 0.02 && (
        <rect
          x={0}
          y={0}
          width={width}
          height={height}
          fill={palette.ink}
          opacity={textures.grain * 0.08}
          filter={`url(#${uid}-unfound-grain)`}
          pointerEvents="none"
        />
      )}
    </svg>
  );
};

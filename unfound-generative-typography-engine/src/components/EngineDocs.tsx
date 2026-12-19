import React from 'react';
import { PRODUCT_FORM_CATALOG } from '../engine/productClassifier';
import { COMPOSITION_SYSTEMS, FONT_PAIRINGS } from '../engine/typography';
import { PALETTES } from '../engine/palettes';

export const EngineDocs: React.FC = () => {
  return (
    <article className="max-w-4xl mx-auto px-6 lg:px-10 py-14 space-y-14">
      <header className="border-b border-[#222226] pb-8">
        <p className="text-xs font-mono uppercase tracking-[0.16em] text-[#82828A] mb-3">
          Technical &amp; Art-Direction Monograph
        </p>
        <h1
          className="text-3xl lg:text-5xl font-semibold tracking-tight text-[#EDEBE4]"
          style={{ fontFamily: "'Bodoni Moda', serif", textWrap: 'balance' }}
        >
          How the UNFOUND Generative Typography Engine Works
        </h1>
        <p className="mt-4 text-base text-[#A3A3AC] leading-relaxed max-w-2xl">
          A deterministic, zero-dependency browser graphics engine that synthesizes art-directed editorial plates and product-aware typographic silhouettes from factual brand and object metadata when photography is absent.
        </p>
      </header>

      {/* Architecture */}
      <section className="space-y-4 max-w-2xl">
        <h2 className="text-lg font-semibold text-[#EDEBE4]">
          01. Pure Vector Architecture &amp; Factual Integrity
        </h2>
        <p className="text-sm text-[#A8A8B0] leading-relaxed">
          The engine runs entirely inside the browser using TypeScript, Canvas 2D font metrics, and an intermediate SVG scene graph. No external AI models, image-generation APIs, or server-side rendering pipelines are invoked.
        </p>
        <p className="text-sm text-[#A8A8B0] leading-relaxed">
          Input normalization converts brand name, product title, category, city, collection, index code, and optional description into structured tokens. When an optional field is left blank, the layout system omits its slot and redistributes whitespace rather than fabricating slogans or placeholder filler copy.
        </p>
      </section>

      {/* Product-Aware Architecture */}
      <section className="space-y-6">
        <div className="max-w-2xl space-y-3">
          <h2 className="text-lg font-semibold text-[#EDEBE4]">
            02. Product-Category-Aware Silhouette Architecture
          </h2>
          <p className="text-sm text-[#A8A8B0] leading-relaxed">
            When System 00 (Product-Form Architecture) is active, the classifier inspects product title and category metadata to resolve the physical object archetype. Procedural SVG silhouettes, vector <span className="font-mono text-[#EDEBE4]">clipPath</span> masks, and contour-following <span className="font-mono text-[#EDEBE4]">textPath</span> geometries allow typography to fill, wrap, bisect, and structurally define the garment or object. Unknown categories automatically fall back to pure experimental typography.
          </p>
        </div>

        <div className="border-t border-[#222226] divide-y divide-[#222226]">
          {PRODUCT_FORM_CATALOG.map((item) => (
            <div
              key={item.id}
              className="py-3 grid grid-cols-1 md:grid-cols-12 gap-2 md:gap-6 items-baseline"
            >
              <div className="md:col-span-4 text-sm font-medium text-[#EDEBE4]">
                {item.label}
              </div>
              <div className="md:col-span-8 text-xs text-[#A3A3AC] leading-relaxed">
                {item.silhouetteNote}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Deterministic PRNG */}
      <section className="space-y-4 max-w-2xl">
        <h2 className="text-lg font-semibold text-[#EDEBE4]">
          03. Deterministic Seeded Randomness &amp; Element Locking
        </h2>
        <p className="text-sm text-[#A8A8B0] leading-relaxed">
          Every composition begins by hashing the alphanumeric seed string (such as{' '}
          <span className="font-mono text-[#EDEBE4]">UNF-4821-KP</span>) via a 128-bit avalanche hash into a Mulberry32 pseudorandom stream. From that root stream, independent sub-streams are forked for layout geometry and procedural surface noise.
        </p>
        <p className="text-sm text-[#A8A8B0] leading-relaxed">
          Re-entering the same seed with identical metadata reproduces the exact pixel coordinates, slice displacements, and typographic alignments. Element locks allow a designer to freeze System, Palette, Typography, Layout, or Texture individually while exploring seeded permutations across the remaining dimensions.
        </p>
      </section>

      {/* Pixel-Accurate Measurement */}
      <section className="space-y-4 max-w-2xl">
        <h2 className="text-lg font-semibold text-[#EDEBE4]">
          04. Canvas2D Typographic Fitting &amp; Scale Math
        </h2>
        <p className="text-sm text-[#A8A8B0] leading-relaxed">
          Unlike naive SVG generators that estimate character widths with fixed constants, the engine queries an offscreen Canvas 2D context (<span className="font-mono text-[#EDEBE4]">measureText</span>) with the active font family, weight, italic slope, and tracking. Binary-search fitting calculates the exact point size so oversized condensed headlines fill target columns edge-to-edge without unintended clipping or orphan breaks.
        </p>
      </section>

      {/* Composition Systems */}
      <section className="space-y-6">
        <div className="max-w-2xl">
          <h2 className="text-lg font-semibold text-[#EDEBE4]">
            05. Composition Systems ({COMPOSITION_SYSTEMS.length})
          </h2>
          <p className="mt-2 text-sm text-[#A8A8B0] leading-relaxed">
            Each system encodes a distinct spatial grammar drawn from Swiss International Typographic Style, brutalist zines, fashion monographs, and museum specimen archives.
          </p>
        </div>

        <div className="border-t border-[#222226] divide-y divide-[#222226]">
          {COMPOSITION_SYSTEMS.map((sys) => (
            <div
              key={sys.id}
              className="py-4 grid grid-cols-1 md:grid-cols-12 gap-3 md:gap-6 items-baseline"
            >
              <div className="md:col-span-4 flex items-baseline gap-3">
                <span className="font-mono text-xs text-[#7C7C84] tabular-nums">{sys.code}</span>
                <span className="text-sm font-medium text-[#EDEBE4]">{sys.name}</span>
              </div>
              <div className="md:col-span-3 text-xs font-mono text-[#888890]">
                {sys.discipline}
              </div>
              <div className="md:col-span-5 text-xs text-[#A3A3AC] leading-relaxed">
                {sys.summary}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Curated Typography & Palettes */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-10 border-t border-[#222226] pt-10">
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-[#EDEBE4]">
            05. Typographic Pairings ({FONT_PAIRINGS.length})
          </h3>
          <ul className="space-y-2 text-xs text-[#9C9CA4]">
            {FONT_PAIRINGS.map((fp) => (
              <li key={fp.id} className="flex justify-between gap-4 py-1 border-b border-[#19191D]">
                <span className="text-[#DCDAD2]">{fp.name}</span>
                <span className="font-mono text-[#787880] text-right">{fp.classification}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-[#EDEBE4]">
            06. Restrained Print Palettes ({PALETTES.length})
          </h3>
          <ul className="space-y-2 text-xs text-[#9C9CA4]">
            {PALETTES.map((pal) => (
              <li key={pal.id} className="flex items-center justify-between gap-4 py-1 border-b border-[#19191D]">
                <span className="text-[#DCDAD2]">{pal.name}</span>
                <span className="flex items-center gap-2 font-mono text-[#787880]">
                  <span>{pal.bg}</span>
                  <span>/</span>
                  <span>{pal.ink}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Export Pipeline */}
      <section className="space-y-4 max-w-2xl border-t border-[#222226] pt-10">
        <h2 className="text-lg font-semibold text-[#EDEBE4]">
          07. Procedural Print Textures &amp; Self-Contained Export
        </h2>
        <p className="text-sm text-[#A8A8B0] leading-relaxed">
          Paper grain, halftone dot screens, and xerographic ink bleed are synthesized directly in SVG using <span className="font-mono text-[#EDEBE4]">feTurbulence</span>, <span className="font-mono text-[#EDEBE4]">feDisplacementMap</span>, and angled vector pattern primitives—requiring zero external bitmap assets.
        </p>
        <p className="text-sm text-[#A8A8B0] leading-relaxed">
          When exporting to SVG, PNG (2× high-DPI), or WebP, the exporter fetches and caches the active webfont binaries as embedded base64 <span className="font-mono text-[#EDEBE4]">@font-face</span> rules inside the SVG header so rasterized output preserves exact kerning and display proportions offline.
        </p>
      </section>
    </article>
  );
};

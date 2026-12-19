import React, { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, Download, Plus, X } from 'lucide-react';
import { buildCuratedGallery } from '../data/galleryCurated';
import { downloadRaster, downloadSvg } from '../engine/export';
import { generateComposition } from '../engine/generator';
import { CompositionScene, GenerationConfig, SystemId } from '../engine/types';
import { COMPOSITION_SYSTEMS } from '../engine/typography';
import { SceneRenderer } from './SceneRenderer';

interface SpecimenGalleryProps {
  studioConfig: GenerationConfig;
  onOpenInStudio: (config: GenerationConfig) => void;
  onPinToCompare: (config: GenerationConfig) => void;
}

export const SpecimenGallery: React.FC<SpecimenGalleryProps> = ({
  studioConfig,
  onOpenInStudio,
  onPinToCompare,
}) => {
  const [sourceMode, setSourceMode] = useState<'curated' | 'studio'>('curated');
  const [systemFilter, setSystemFilter] = useState<'all' | SystemId>('all');
  const [inspectedIdx, setInspectedIdx] = useState<number | null>(null);

  const baseItems = useMemo(() => buildCuratedGallery(), []);

  const computedItems = useMemo(() => {
    const filtered =
      systemFilter === 'all'
        ? baseItems
        : baseItems.filter((item) => item.config.systemId === systemFilter);

    return filtered.map((item) => {
      const activeConfig: GenerationConfig =
        sourceMode === 'studio'
          ? {
              ...item.config,
              input: { ...studioConfig.input },
              aspectRatio: studioConfig.aspectRatio,
            }
          : item.config;

      const scene: CompositionScene = generateComposition(activeConfig);
      return {
        id: item.id,
        config: activeConfig,
        scene,
      };
    });
  }, [baseItems, systemFilter, sourceMode, studioConfig.input, studioConfig.aspectRatio]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setInspectedIdx(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const inspectedItem =
    inspectedIdx !== null && computedItems[inspectedIdx] ? computedItems[inspectedIdx] : null;

  return (
    <div className="max-w-[1440px] mx-auto px-6 lg:px-10 py-10">
      {/* Gallery Header & Filter Controls */}
      <div className="border-b border-[#222226] pb-6 mb-8 flex flex-col lg:flex-row lg:items-end justify-between gap-6">
        <div>
          <p className="text-xs font-mono uppercase tracking-[0.16em] text-[#82828A] mb-2">
            Visual Archive · {computedItems.length} Plates
          </p>
          <h1
            className="text-3xl lg:text-4xl font-semibold tracking-tight text-[#EDEBE4]"
            style={{ fontFamily: "'Bodoni Moda', serif" }}
          >
            Editorial Specimen Gallery
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Source Switch */}
          <div className="flex items-center border border-[#26262B] bg-[#0E0E11]">
            <button
              type="button"
              onClick={() => setSourceMode('curated')}
              className={`px-3 py-2 text-xs transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                sourceMode === 'curated'
                  ? 'bg-[#EDEBE4] text-[#09090B] font-medium'
                  : 'text-[#8B8B93] hover:text-[#EDEBE4]'
              }`}
            >
              Curated Specimens (36)
            </button>
            <button
              type="button"
              onClick={() => setSourceMode('studio')}
              className={`px-3 py-2 text-xs transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                sourceMode === 'studio'
                  ? 'bg-[#EDEBE4] text-[#09090B] font-medium'
                  : 'text-[#8B8B93] hover:text-[#EDEBE4]'
              }`}
            >
              Current Studio Text (36)
            </button>
          </div>

          {/* System Filter */}
          <select
            aria-label="Filter by Composition System"
            value={systemFilter}
            onChange={(e) => {
              setSystemFilter(e.target.value as 'all' | SystemId);
              setInspectedIdx(null);
            }}
            className="bg-[#121216] border border-[#26262B] px-3 py-2 text-xs text-[#EDEBE4] focus:outline-none focus:border-[#EDEBE4]"
          >
            <option value="all">All Composition Systems ({COMPOSITION_SYSTEMS.length})</option>
            {COMPOSITION_SYSTEMS.map((sys) => (
              <option key={sys.id} value={sys.id}>
                {sys.code}. {sys.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* 36-Plate Editorial Masonry / Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-8">
        {computedItems.map((item, idx) => (
          <article key={item.id} className="group flex flex-col">
            <button
              type="button"
              onClick={() => setInspectedIdx(idx)}
              className="w-full text-left border border-[#232328] group-hover:border-[#EDEBE4] transition-colors bg-[#111114] overflow-hidden cursor-pointer focus:outline-none focus-visible:ring-1 focus-visible:ring-[#EDEBE4]"
            >
              <SceneRenderer scene={item.scene} className="w-full h-auto block" />
            </button>

            <div className="mt-3 flex items-baseline justify-between gap-2">
              <div className="min-w-0">
                <div className="text-sm font-medium text-[#EDEBE4] truncate">
                  {item.scene.tokens.brand}
                </div>
                <div className="text-xs text-[#82828A] truncate mt-0.5">
                  {item.scene.systemMeta.code}. {item.scene.systemMeta.name}
                  {item.scene.tokens.city ? ` · ${item.scene.tokens.city}` : ''}
                </div>
              </div>
              <button
                type="button"
                onClick={() => onOpenInStudio(item.config)}
                className="text-xs font-mono text-[#8B8B93] hover:text-[#EDEBE4] inline-flex items-center gap-0.5 shrink-0 cursor-pointer"
                title="Open in Studio"
              >
                <span>Edit</span>
                <ArrowUpRight className="w-3 h-3" />
              </button>
            </div>
          </article>
        ))}
      </div>

      {/* Fullscreen Plate Lightbox */}
      {inspectedItem && (
        <div
          className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4 lg:p-10"
          role="dialog"
          aria-modal="true"
          aria-label="Inspect Specimen Plate"
        >
          <div className="max-w-5xl w-full bg-[#0D0D10] border border-[#26262B] grid grid-cols-1 lg:grid-cols-12 overflow-hidden max-h-[92vh]">
            <div className="lg:col-span-7 bg-[#09090B] p-6 lg:p-8 flex items-center justify-center overflow-auto">
              <div className="w-full max-w-[440px] border border-[#242428]">
                <SceneRenderer scene={inspectedItem.scene} className="w-full h-auto block" />
              </div>
            </div>

            <div className="lg:col-span-5 p-6 lg:p-8 border-t lg:border-t-0 lg:border-l border-[#222226] flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-4 mb-6">
                  <div>
                    <p className="text-[11px] font-mono uppercase tracking-[0.16em] text-[#82828A]">
                      Plate {inspectedItem.scene.tokens.issueCode}
                    </p>
                    <h2 className="text-xl font-semibold text-[#EDEBE4] mt-1">
                      {inspectedItem.scene.tokens.brand}
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setInspectedIdx(null)}
                    aria-label="Close inspector"
                    className="p-2 text-[#8B8B93] hover:text-[#EDEBE4] cursor-pointer"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>

                <dl className="divide-y divide-[#222226] text-xs border-y border-[#222226]">
                  <div className="py-2.5 flex justify-between gap-4">
                    <dt className="font-mono text-[#82828A]">SYSTEM</dt>
                    <dd className="text-[#EDEBE4] text-right">
                      {inspectedItem.scene.systemMeta.code}. {inspectedItem.scene.systemMeta.name}
                    </dd>
                  </div>
                  <div className="py-2.5 flex justify-between gap-4">
                    <dt className="font-mono text-[#82828A]">DISCIPLINE</dt>
                    <dd className="text-[#EDEBE4] text-right">
                      {inspectedItem.scene.systemMeta.discipline}
                    </dd>
                  </div>
                  <div className="py-2.5 flex justify-between gap-4">
                    <dt className="font-mono text-[#82828A]">TYPOGRAPHY</dt>
                    <dd className="text-[#EDEBE4] text-right">{inspectedItem.scene.pairing.name}</dd>
                  </div>
                  <div className="py-2.5 flex justify-between gap-4">
                    <dt className="font-mono text-[#82828A]">PALETTE</dt>
                    <dd className="text-[#EDEBE4] text-right">{inspectedItem.scene.palette.name}</dd>
                  </div>
                  <div className="py-2.5 flex justify-between gap-4">
                    <dt className="font-mono text-[#82828A]">SEED</dt>
                    <dd className="font-mono text-[#EDEBE4]">{inspectedItem.scene.seed}</dd>
                  </div>
                </dl>

                {inspectedItem.scene.tokens.description && (
                  <p className="mt-5 text-xs text-[#9C9CA4] leading-relaxed">
                    {inspectedItem.scene.tokens.description}
                  </p>
                )}
              </div>

              <div className="pt-6 space-y-2.5">
                <button
                  type="button"
                  onClick={() => {
                    onOpenInStudio(inspectedItem.config);
                    setInspectedIdx(null);
                  }}
                  className="w-full py-2.5 px-4 bg-[#EDEBE4] text-[#09090B] text-xs font-medium hover:bg-white transition-colors cursor-pointer"
                >
                  Load Composition into Studio
                </button>
                <div className="grid grid-cols-3 gap-2">
                  <button
                    type="button"
                    onClick={() => onPinToCompare(inspectedItem.config)}
                    className="py-2 px-2 border border-[#2B2B31] text-xs text-[#DCDAD2] hover:border-[#EDEBE4] inline-flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Compare</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadSvg(inspectedItem.scene)}
                    className="py-2 px-2 border border-[#2B2B31] text-xs text-[#DCDAD2] hover:border-[#EDEBE4] inline-flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>SVG</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadRaster(inspectedItem.scene, 'png', 2)}
                    className="py-2 px-2 border border-[#2B2B31] text-xs text-[#DCDAD2] hover:border-[#EDEBE4] inline-flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>PNG</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

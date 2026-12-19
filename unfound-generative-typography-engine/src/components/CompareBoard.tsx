import React, { useMemo } from 'react';
import { ArrowUpRight, Download, Trash2 } from 'lucide-react';
import { downloadRaster, downloadSvg } from '../engine/export';
import { generateComposition } from '../engine/generator';
import { GenerationConfig } from '../engine/types';
import { SceneRenderer } from './SceneRenderer';

interface CompareBoardProps {
  pinnedConfigs: GenerationConfig[];
  onRemovePin: (index: number) => void;
  onOpenInStudio: (config: GenerationConfig) => void;
  onClearAll: () => void;
}

export const CompareBoard: React.FC<CompareBoardProps> = ({
  pinnedConfigs,
  onRemovePin,
  onOpenInStudio,
  onClearAll,
}) => {
  const scenes = useMemo(
    () => pinnedConfigs.map((cfg) => ({ config: cfg, scene: generateComposition(cfg) })),
    [pinnedConfigs]
  );

  return (
    <div className="max-w-[1440px] mx-auto px-6 lg:px-10 py-10">
      <div className="border-b border-[#222226] pb-6 mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-[0.16em] text-[#82828A] mb-2">
            Side-by-Side Evaluation · {scenes.length} of 4 Slots
          </p>
          <h1
            className="text-3xl lg:text-4xl font-semibold tracking-tight text-[#EDEBE4]"
            style={{ fontFamily: "'Bodoni Moda', serif" }}
          >
            Composition Comparison Board
          </h1>
        </div>

        {scenes.length > 0 && (
          <button
            type="button"
            onClick={onClearAll}
            className="px-3 py-2 text-xs border border-[#2A2A30] text-[#9C9CA4] hover:text-[#EDEBE4] hover:border-[#EDEBE4] transition-colors cursor-pointer"
          >
            Clear Board
          </button>
        )}
      </div>

      {scenes.length === 0 ? (
        <div className="border border-[#222226] p-16 text-center max-w-xl mx-auto my-12">
          <p className="text-sm text-[#EDEBE4] mb-2">No compositions pinned for comparison.</p>
          <p className="text-xs text-[#82828A] leading-relaxed">
            Use &ldquo;Pin to Compare&rdquo; from the Studio toolbar or any plate in the Specimen Gallery to inspect up to four compositions side by side.
          </p>
        </div>
      ) : (
        <div
          className={`grid gap-8 ${
            scenes.length === 1
              ? 'grid-cols-1 max-w-md'
              : scenes.length === 2
                ? 'grid-cols-1 md:grid-cols-2'
                : scenes.length === 3
                  ? 'grid-cols-1 md:grid-cols-3'
                  : 'grid-cols-1 md:grid-cols-2 xl:grid-cols-4'
          }`}
        >
          {scenes.map(({ config, scene }, idx) => (
            <div key={`${config.seed}-${idx}`} className="flex flex-col border border-[#222226] bg-[#0D0D10]">
              <div className="p-4 bg-[#09090B] border-b border-[#222226]">
                <SceneRenderer scene={scene} className="w-full h-auto block border border-[#232328]" />
              </div>

              <div className="p-4 space-y-3 text-xs flex-1 flex flex-col justify-between">
                <dl className="space-y-2">
                  <div className="flex justify-between gap-2">
                    <dt className="font-mono text-[#7C7C84]">SYSTEM</dt>
                    <dd className="text-[#EDEBE4] text-right">
                      {scene.systemMeta.code}. {scene.systemMeta.name}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="font-mono text-[#7C7C84]">VARIANT</dt>
                    <dd className="font-mono text-[#B0B0B8] text-right">{scene.variationTag}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="font-mono text-[#7C7C84]">PAIRING</dt>
                    <dd className="text-[#EDEBE4] text-right">{scene.pairing.name}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="font-mono text-[#7C7C84]">PALETTE</dt>
                    <dd className="text-[#EDEBE4] text-right">{scene.palette.name}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="font-mono text-[#7C7C84]">SEED</dt>
                    <dd className="font-mono text-[#EDEBE4]">{scene.seed}</dd>
                  </div>
                </dl>

                <div className="pt-3 border-t border-[#222226] flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenInStudio(config)}
                    className="text-xs text-[#EDEBE4] hover:underline inline-flex items-center gap-1 cursor-pointer"
                  >
                    <span>Open in Studio</span>
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => downloadSvg(scene)}
                      className="p-1.5 text-[#8B8B93] hover:text-[#EDEBE4] cursor-pointer"
                      title="Export SVG"
                    >
                      <Download className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => downloadRaster(scene, 'png', 2)}
                      className="text-[11px] font-mono text-[#8B8B93] hover:text-[#EDEBE4] px-1 cursor-pointer"
                      title="Export PNG"
                    >
                      PNG
                    </button>
                    <button
                      type="button"
                      onClick={() => onRemovePin(idx)}
                      className="p-1.5 text-[#8B8B93] hover:text-[#EDEBE4] cursor-pointer"
                      title="Remove from Compare"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

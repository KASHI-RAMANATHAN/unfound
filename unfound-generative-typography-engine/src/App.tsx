import { useEffect, useState } from 'react';
import { CompareBoard } from './components/CompareBoard';
import { EngineDocs } from './components/EngineDocs';
import { SpecimenGallery } from './components/SpecimenGallery';
import { StudioWorkspace } from './components/StudioWorkspace';
import { buildCuratedGallery } from './data/galleryCurated';
import { randomizeWithLocks } from './engine/generator';
import { BRAND_PRESETS } from './engine/presets';
import { generateSeedCode } from './engine/prng';
import { GenerationConfig } from './engine/types';

type AppView = 'studio' | 'gallery' | 'compare' | 'docs';

const INITIAL_CONFIG: GenerationConfig = {
  input: { ...BRAND_PRESETS[0].input },
  seed: 'UNF-1042-CT',
  aspectRatio: '3:4',
  systemId: 'product-architecture',
  paletteId: 'obsidian-bone',
  pairingId: 'antonio-plex',
  locks: {
    system: false,
    palette: false,
    typography: false,
    layout: false,
    texture: false,
  },
  adjustments: {
    scaleBias: 1,
    trackingBias: 0,
    leadingBias: 1,
    grainIntensity: 0.18,
    halftoneIntensity: 0,
    distressIntensity: 0,
    showCropMarks: true,
    showGridGuides: false,
    invertSurface: false,
    productFormOverride: 'auto',
  },
};

export default function App() {
  const [view, setView] = useState<AppView>('studio');
  const [fontsLoadedTick, setFontsLoadedTick] = useState(0);

  const [config, setConfig] = useState<GenerationConfig>(() => {
    try {
      const saved = localStorage.getItem('unfound_studio_config_v2');
      if (saved) return JSON.parse(saved) as GenerationConfig;
    } catch {
      // Fallback to initial config
    }
    return INITIAL_CONFIG;
  });

  const [pinnedConfigs, setPinnedConfigs] = useState<GenerationConfig[]>(() => {
    try {
      const saved = localStorage.getItem('unfound_pinned_configs_v2');
      if (saved) return JSON.parse(saved) as GenerationConfig[];
    } catch {
      // Ignore storage error
    }
    const gallery = buildCuratedGallery();
    return [gallery[0].config, gallery[1].config, gallery[2].config];
  });

  // Re-measure Canvas2D text metrics once Google Fonts finish loading
  useEffect(() => {
    let active = true;
    if (typeof document !== 'undefined' && document.fonts) {
      document.fonts.ready.then(() => {
        if (active) setFontsLoadedTick((t) => t + 1);
      });
    }
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem('unfound_studio_config_v2', JSON.stringify(config));
    } catch {
      // Ignore storage quota errors
    }
  }, [config]);

  useEffect(() => {
    try {
      localStorage.setItem('unfound_pinned_configs_v2', JSON.stringify(pinnedConfigs));
    } catch {
      // Ignore storage quota errors
    }
  }, [pinnedConfigs]);

  const handlePinToCompare = (target: GenerationConfig) => {
    setPinnedConfigs((prev) => {
      const next = [...prev, target];
      return next.length > 4 ? next.slice(next.length - 4) : next;
    });
  };

  const handleOpenInStudio = (target: GenerationConfig) => {
    setConfig(target);
    setView('studio');
  };

  const handleGlobalRandomize = () => {
    const nextSeed = generateSeedCode();
    setConfig((prev) => randomizeWithLocks(prev, nextSeed));
    if (view !== 'studio') setView('studio');
  };

  return (
    <div
      className="min-h-screen bg-[#09090B] text-[#EDEBE4] flex flex-col"
      data-fonts-tick={fontsLoadedTick}
    >
      {/* Top Bar — 3-Zone Editorial Contract */}
      <header className="border-b border-[#222226] bg-[#09090B] px-6 lg:px-8 h-16 flex items-center justify-between gap-8 sticky top-0 z-40">
        {/* Zone 1: Single-Element Wordmark */}
        <button
          type="button"
          onClick={() => setView('studio')}
          className="text-xl font-bold tracking-[0.14em] text-[#EDEBE4] whitespace-nowrap shrink-0 cursor-pointer focus:outline-none"
          style={{ fontFamily: "'Bodoni Moda', serif" }}
        >
          UNFOUND
        </button>

        {/* Zone 2: 4 Single-Line Navigation Links */}
        <nav className="flex items-center gap-6 lg:gap-8 overflow-x-auto">
          {(
            [
              ['studio', 'Studio'],
              ['gallery', 'Gallery (36)'],
              ['compare', `Compare (${pinnedConfigs.length})`],
              ['docs', 'Engine Docs'],
            ] as const
          ).map(([id, label]) => {
            const active = view === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setView(id)}
                className={`py-1 text-xs lg:text-sm tracking-wide transition-colors whitespace-nowrap shrink-0 cursor-pointer border-b ${
                  active
                    ? 'text-[#EDEBE4] border-[#EDEBE4]'
                    : 'text-[#84848C] border-transparent hover:text-[#EDEBE4]'
                }`}
              >
                {label}
              </button>
            );
          })}
        </nav>

        {/* Zone 3: 1 Primary Action */}
        <button
          type="button"
          onClick={handleGlobalRandomize}
          className="px-4 py-2 bg-[#EDEBE4] text-[#09090B] text-xs font-medium tracking-wide hover:bg-white transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          Randomize
        </button>
      </header>

      {/* Active Workspace View */}
      <div className="flex-1">
        {view === 'studio' && (
          <StudioWorkspace
            key={`studio-${fontsLoadedTick}`}
            config={config}
            onChangeConfig={setConfig}
            onPinToCompare={handlePinToCompare}
            pinnedCount={pinnedConfigs.length}
          />
        )}
        {view === 'gallery' && (
          <SpecimenGallery
            key={`gallery-${fontsLoadedTick}`}
            studioConfig={config}
            onOpenInStudio={handleOpenInStudio}
            onPinToCompare={handlePinToCompare}
          />
        )}
        {view === 'compare' && (
          <CompareBoard
            key={`compare-${fontsLoadedTick}`}
            pinnedConfigs={pinnedConfigs}
            onRemovePin={(idx) =>
              setPinnedConfigs((prev) => prev.filter((_, i) => i !== idx))
            }
            onOpenInStudio={handleOpenInStudio}
            onClearAll={() => setPinnedConfigs([])}
          />
        )}
        {view === 'docs' && <EngineDocs />}
      </div>
    </div>
  );
}

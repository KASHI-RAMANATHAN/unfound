import React, { useMemo, useState } from 'react';
import {
  Check,
  Copy,
  Download,
  Lock,
  Plus,
  RefreshCw,
  Shuffle,
  Unlock,
} from 'lucide-react';
import { ASPECT_RATIOS, PALETTES } from '../engine/palettes';
import { generateComposition, randomizeWithLocks } from '../engine/generator';
import { classifyProductForm, PRODUCT_FORM_CATALOG } from '../engine/productClassifier';
import { BRAND_PRESETS } from '../engine/presets';
import { generateSeedCode } from '../engine/prng';
import { downloadRaster, downloadSvg } from '../engine/export';
import {
  AspectRatioId,
  CompositionScene,
  ElementLocks,
  GenerationConfig,
  ProductFormOverride,
  SystemId,
} from '../engine/types';
import { COMPOSITION_SYSTEMS, FONT_PAIRINGS } from '../engine/typography';
import { SceneRenderer } from './SceneRenderer';

interface StudioWorkspaceProps {
  config: GenerationConfig;
  onChangeConfig: (next: GenerationConfig) => void;
  onPinToCompare: (config: GenerationConfig) => void;
  pinnedCount: number;
}

const LOCK_LABELS: { key: keyof ElementLocks; label: string }[] = [
  { key: 'system', label: 'System' },
  { key: 'palette', label: 'Palette' },
  { key: 'typography', label: 'Type' },
  { key: 'layout', label: 'Layout' },
  { key: 'texture', label: 'Texture' },
];

export const StudioWorkspace: React.FC<StudioWorkspaceProps> = ({
  config,
  onChangeConfig,
  onPinToCompare,
  pinnedCount,
}) => {
  const [variationSeeds, setVariationSeeds] = useState<string[]>(() => [
    `${config.seed}-V1`,
    `${config.seed}-V2`,
    `${config.seed}-V3`,
    `${config.seed}-V4`,
    `${config.seed}-V5`,
    `${config.seed}-V6`,
  ]);
  const [copiedSeed, setCopiedSeed] = useState(false);
  const [exportStatus, setExportStatus] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'content' | 'system' | 'surface'>('content');

  const scene: CompositionScene = useMemo(() => generateComposition(config), [config]);

  const variationScenes = useMemo(() => {
    return variationSeeds.map((vSeed) => {
      const nextCfg = randomizeWithLocks(config, vSeed);
      return {
        config: nextCfg,
        scene: generateComposition(nextCfg),
      };
    });
  }, [config, variationSeeds]);

  const updateInput = (field: keyof GenerationConfig['input'], value: string) => {
    onChangeConfig({
      ...config,
      input: {
        ...config.input,
        [field]: value,
      },
    });
  };

  const updateAdjustments = (patch: Partial<GenerationConfig['adjustments']>) => {
    onChangeConfig({
      ...config,
      adjustments: {
        ...config.adjustments,
        ...patch,
      },
    });
  };

  const toggleLock = (key: keyof ElementLocks) => {
    onChangeConfig({
      ...config,
      locks: {
        ...config.locks,
        [key]: !config.locks[key],
      },
    });
  };

  const handleRandomizeMain = () => {
    const nextSeed = generateSeedCode();
    onChangeConfig(randomizeWithLocks(config, nextSeed));
  };

  const handleRegenerateVariations = () => {
    const batch = Array.from({ length: 6 }, () => generateSeedCode());
    setVariationSeeds(batch);
  };

  const handleCopySeed = async () => {
    try {
      await navigator.clipboard.writeText(config.seed);
      setCopiedSeed(true);
      setTimeout(() => setCopiedSeed(false), 1600);
    } catch {
      // Ignore clipboard failures in restricted iframes
    }
  };

  const handleExport = async (kind: 'svg' | 'png' | 'webp') => {
    setExportStatus(`Rendering ${kind.toUpperCase()}...`);
    try {
      if (kind === 'svg') {
        await downloadSvg(scene);
      } else {
        await downloadRaster(scene, kind, 2);
      }
      setExportStatus(`Exported ${kind.toUpperCase()}`);
      setTimeout(() => setExportStatus(null), 2000);
    } catch {
      setExportStatus('Export failed');
      setTimeout(() => setExportStatus(null), 2200);
    }
  };

  const activeSystemMeta =
    COMPOSITION_SYSTEMS.find((s) => s.id === config.systemId) || COMPOSITION_SYSTEMS[0];
  const detectedForm = classifyProductForm(config.input);
  const detectedLabel =
    PRODUCT_FORM_CATALOG.find((f) => f.id === detectedForm)?.label ??
    'Unknown (Pure Typography Fallback)';

  return (
    <div className="flex flex-col lg:flex-row min-h-[calc(100vh-65px)]">
      {/* Left Art Direction Control Rail */}
      <aside className="w-full lg:w-[372px] shrink-0 border-b lg:border-b-0 lg:border-r border-[#222226] bg-[#0D0D10] flex flex-col">
        {/* Control Tabs */}
        <div className="grid grid-cols-3 border-b border-[#222226]">
          {(
            [
              ['content', 'Copy & Meta'],
              ['system', 'System & Type'],
              ['surface', 'Palette & Print'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              className={`py-3 px-2 text-xs tracking-wide transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                activeTab === id
                  ? 'bg-[#17171B] text-[#EDEBE4] border-b border-[#EDEBE4]'
                  : 'text-[#82828A] hover:text-[#EDEBE4]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="p-5 space-y-6 overflow-y-auto flex-1">
          {activeTab === 'content' && (
            <>
              {/* Brand Presets */}
              <div className="space-y-2">
                <label
                  htmlFor="preset-select"
                  className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono"
                >
                  Index Presets
                </label>
                <select
                  id="preset-select"
                  value=""
                  onChange={(e) => {
                    const preset = BRAND_PRESETS.find((p) => p.id === e.target.value);
                    if (preset) {
                      onChangeConfig({
                        ...config,
                        input: { ...preset.input },
                      });
                    }
                  }}
                  className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] focus:outline-none focus:border-[#EDEBE4]"
                >
                  <option value="" disabled>
                    Load a product category preset...
                  </option>
                  {BRAND_PRESETS.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.label}
                    </option>
                  ))}
                </select>
                <div className="flex items-center justify-between text-[11px] font-mono pt-1">
                  <span className="text-[#787880]">Detected Form</span>
                  <span className="text-[#DCDAD2]">{detectedLabel}</span>
                </div>
                <div className="grid grid-cols-4 gap-1.5 pt-1">
                  {BRAND_PRESETS.slice(0, 8).map((p) => {
                    const shortLabel = p.label.split(' · ')[0];
                    const active =
                      config.input.brandName === p.input.brandName &&
                      config.input.productName === p.input.productName;
                    return (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() =>
                          onChangeConfig({
                            ...config,
                            systemId: 'product-architecture',
                            input: { ...p.input },
                          })
                        }
                        className={`py-1.5 px-1 text-[11px] border transition-colors whitespace-nowrap truncate cursor-pointer ${
                          active
                            ? 'bg-[#EDEBE4] text-[#09090B] border-[#EDEBE4] font-medium'
                            : 'bg-[#141418] text-[#9C9CA4] border-[#26262B] hover:border-[#4A4A52] hover:text-[#EDEBE4]'
                        }`}
                      >
                        {shortLabel}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="h-px bg-[#222226]" />

              <div className="space-y-4">
                <div>
                  <label
                    htmlFor="input-brand"
                    className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono mb-1.5"
                  >
                    Brand Name
                  </label>
                  <input
                    id="input-brand"
                    type="text"
                    value={config.input.brandName}
                    onChange={(e) => updateInput('brandName', e.target.value)}
                    placeholder="e.g. KĀRĪGAR ATELIER"
                    className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] placeholder:text-[#55555C] focus:outline-none focus:border-[#EDEBE4]"
                  />
                </div>

                <div>
                  <label
                    htmlFor="input-product"
                    className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono mb-1.5"
                  >
                    Product / Work Title
                  </label>
                  <input
                    id="input-product"
                    type="text"
                    value={config.input.productName}
                    onChange={(e) => updateInput('productName', e.target.value)}
                    placeholder="Optional"
                    className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] placeholder:text-[#55555C] focus:outline-none focus:border-[#EDEBE4]"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor="input-category"
                      className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono mb-1.5"
                    >
                      Category
                    </label>
                    <input
                      id="input-category"
                      type="text"
                      value={config.input.category}
                      onChange={(e) => updateInput('category', e.target.value)}
                      placeholder="e.g. Jewellery"
                      className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] placeholder:text-[#55555C] focus:outline-none focus:border-[#EDEBE4]"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="input-city"
                      className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono mb-1.5"
                    >
                      City
                    </label>
                    <input
                      id="input-city"
                      type="text"
                      value={config.input.city}
                      onChange={(e) => updateInput('city', e.target.value)}
                      placeholder="e.g. Jaipur"
                      className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] placeholder:text-[#55555C] focus:outline-none focus:border-[#EDEBE4]"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor="input-collection"
                      className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono mb-1.5"
                    >
                      Collection
                    </label>
                    <input
                      id="input-collection"
                      type="text"
                      value={config.input.collectionName}
                      onChange={(e) => updateInput('collectionName', e.target.value)}
                      placeholder="Optional"
                      className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] placeholder:text-[#55555C] focus:outline-none focus:border-[#EDEBE4]"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="input-issue"
                      className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono mb-1.5"
                    >
                      Index Code
                    </label>
                    <input
                      id="input-issue"
                      type="text"
                      value={config.input.issueCode}
                      onChange={(e) => updateInput('issueCode', e.target.value)}
                      placeholder="UF-014"
                      className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm font-mono text-[#EDEBE4] placeholder:text-[#55555C] focus:outline-none focus:border-[#EDEBE4]"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="input-desc"
                    className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono mb-1.5"
                  >
                    Factual Note (Optional)
                  </label>
                  <textarea
                    id="input-desc"
                    rows={3}
                    value={config.input.description}
                    onChange={(e) => updateInput('description', e.target.value)}
                    placeholder="Material, process, or factual archive note. Blank fields are omitted cleanly."
                    className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] placeholder:text-[#55555C] focus:outline-none focus:border-[#EDEBE4] resize-none"
                  />
                </div>
              </div>
            </>
          )}

          {activeTab === 'system' && (
            <>
              {/* Seed & Randomize */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono">
                    Deterministic Seed
                  </span>
                  <button
                    type="button"
                    onClick={handleCopySeed}
                    className="text-xs text-[#9C9CA4] hover:text-[#EDEBE4] inline-flex items-center gap-1 cursor-pointer"
                  >
                    {copiedSeed ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
                    <span>{copiedSeed ? 'Copied' : 'Copy'}</span>
                  </button>
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    aria-label="Deterministic Seed"
                    value={config.seed}
                    onChange={(e) => onChangeConfig({ ...config, seed: e.target.value })}
                    className="flex-1 bg-[#141418] border border-[#26262B] px-3 py-2 text-xs font-mono text-[#EDEBE4] focus:outline-none focus:border-[#EDEBE4]"
                  />
                  <button
                    type="button"
                    onClick={handleRandomizeMain}
                    className="px-3 py-2 bg-[#EDEBE4] text-[#09090B] text-xs font-medium hover:bg-white transition-colors inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    <Shuffle className="w-3.5 h-3.5" />
                    <span>Randomize</span>
                  </button>
                </div>
              </div>

              {/* Element Locks */}
              <div className="space-y-2">
                <span className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono">
                  Lock Elements During Randomize
                </span>
                <div className="grid grid-cols-5 gap-1.5">
                  {LOCK_LABELS.map(({ key, label }) => {
                    const locked = config.locks[key];
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() => toggleLock(key)}
                        className={`py-2 px-1 text-[11px] border flex flex-col items-center justify-center gap-1 transition-colors cursor-pointer ${
                          locked
                            ? 'bg-[#EDEBE4] text-[#09090B] border-[#EDEBE4]'
                            : 'bg-[#141418] text-[#8B8B93] border-[#26262B] hover:border-[#4A4A52]'
                        }`}
                      >
                        {locked ? <Lock className="w-3 h-3" /> : <Unlock className="w-3 h-3" />}
                        <span className="whitespace-nowrap">{label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="h-px bg-[#222226]" />

              {/* Composition System Selector */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="system-select"
                    className="text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono"
                  >
                    Composition System (15)
                  </label>
                  <span className="text-[11px] font-mono text-[#82828A]">
                    System {activeSystemMeta.code}
                  </span>
                </div>
                <select
                  id="system-select"
                  value={config.systemId}
                  onChange={(e) =>
                    onChangeConfig({ ...config, systemId: e.target.value as SystemId })
                  }
                  className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] focus:outline-none focus:border-[#EDEBE4]"
                >
                  {COMPOSITION_SYSTEMS.map((sys) => (
                    <option key={sys.id} value={sys.id}>
                      {sys.code}. {sys.name}
                    </option>
                  ))}
                </select>
                <p className="text-xs text-[#919199] leading-relaxed">
                  {activeSystemMeta.summary}
                </p>
              </div>

              {/* Product Form Geometry Override */}
              {config.systemId === 'product-architecture' && (
                <div className="space-y-2">
                  <label
                    htmlFor="form-override-select"
                    className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono"
                  >
                    Product Silhouette Source
                  </label>
                  <select
                    id="form-override-select"
                    value={config.adjustments.productFormOverride ?? 'auto'}
                    onChange={(e) =>
                      updateAdjustments({
                        productFormOverride: e.target.value as ProductFormOverride,
                      })
                    }
                    className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] focus:outline-none focus:border-[#EDEBE4]"
                  >
                    <option value="auto">Auto-Detect ({detectedLabel})</option>
                    <option value="pure-type">Force Pure Typography Fallback</option>
                    {PRODUCT_FORM_CATALOG.map((form) => (
                      <option key={form.id} value={form.id}>
                        {form.label}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Font Pairing */}
              <div className="space-y-2">
                <label
                  htmlFor="pairing-select"
                  className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono"
                >
                  Typographic Pairing
                </label>
                <select
                  id="pairing-select"
                  value={config.pairingId}
                  onChange={(e) => onChangeConfig({ ...config, pairingId: e.target.value })}
                  className="w-full bg-[#141418] border border-[#26262B] px-3 py-2 text-sm text-[#EDEBE4] focus:outline-none focus:border-[#EDEBE4]"
                >
                  {FONT_PAIRINGS.map((fp) => (
                    <option key={fp.id} value={fp.id}>
                      {fp.name}
                    </option>
                  ))}
                </select>
              </div>

              {/* Scale, Tracking, Leading */}
              <div className="space-y-4 pt-1">
                <div>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-[#919199]">Display Scale</span>
                    <span className="font-mono tabular-nums text-[#EDEBE4]">
                      {config.adjustments.scaleBias.toFixed(2)}×
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Display Scale"
                    min={0.75}
                    max={1.35}
                    step={0.02}
                    value={config.adjustments.scaleBias}
                    onChange={(e) =>
                      updateAdjustments({ scaleBias: parseFloat(e.target.value) })
                    }
                    className="w-full editorial-range"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-[#919199]">Letter Spacing</span>
                    <span className="font-mono tabular-nums text-[#EDEBE4]">
                      {config.adjustments.trackingBias >= 0 ? '+' : ''}
                      {config.adjustments.trackingBias.toFixed(2)}em
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Letter Spacing"
                    min={-0.06}
                    max={0.14}
                    step={0.01}
                    value={config.adjustments.trackingBias}
                    onChange={(e) =>
                      updateAdjustments({ trackingBias: parseFloat(e.target.value) })
                    }
                    className="w-full editorial-range"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-[#919199]">Line Leading</span>
                    <span className="font-mono tabular-nums text-[#EDEBE4]">
                      {config.adjustments.leadingBias.toFixed(2)}×
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Line Leading"
                    min={0.78}
                    max={1.35}
                    step={0.02}
                    value={config.adjustments.leadingBias}
                    onChange={(e) =>
                      updateAdjustments({ leadingBias: parseFloat(e.target.value) })
                    }
                    className="w-full editorial-range"
                  />
                </div>
              </div>
            </>
          )}

          {activeTab === 'surface' && (
            <>
              {/* Curated Editorial Palettes */}
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono">
                    Editorial Ink Palette
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      updateAdjustments({ invertSurface: !config.adjustments.invertSurface })
                    }
                    className={`px-2.5 py-1 text-[11px] border transition-colors cursor-pointer ${
                      config.adjustments.invertSurface
                        ? 'bg-[#EDEBE4] text-[#09090B] border-[#EDEBE4]'
                        : 'border-[#26262B] text-[#9C9CA4] hover:text-[#EDEBE4]'
                    }`}
                  >
                    Invert Polarity
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  {PALETTES.map((pal) => {
                    const active = config.paletteId === pal.id;
                    return (
                      <button
                        key={pal.id}
                        type="button"
                        onClick={() => onChangeConfig({ ...config, paletteId: pal.id })}
                        className={`p-2 border text-left transition-colors flex items-center gap-2.5 cursor-pointer ${
                          active
                            ? 'border-[#EDEBE4] bg-[#18181D]'
                            : 'border-[#242429] bg-[#121215] hover:border-[#3E3E45]'
                        }`}
                      >
                        <span className="flex shrink-0 border border-[#323238]">
                          <span
                            className="w-3.5 h-5"
                            style={{ backgroundColor: pal.bg }}
                          />
                          <span
                            className="w-3.5 h-5"
                            style={{ backgroundColor: pal.ink }}
                          />
                          <span
                            className="w-2 h-5"
                            style={{ backgroundColor: pal.accent }}
                          />
                        </span>
                        <span className="text-xs text-[#DCDAD2] truncate">{pal.name}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="h-px bg-[#222226]" />

              {/* Procedural Print Textures */}
              <div className="space-y-4">
                <span className="block text-[11px] uppercase tracking-[0.14em] text-[#82828A] font-mono">
                  Procedural Print Surface
                </span>

                <div>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-[#919199]">Paper / Film Grain</span>
                    <span className="font-mono tabular-nums text-[#EDEBE4]">
                      {Math.round(config.adjustments.grainIntensity * 100)}%
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Paper Grain"
                    min={0}
                    max={1}
                    step={0.05}
                    value={config.adjustments.grainIntensity}
                    onChange={(e) =>
                      updateAdjustments({ grainIntensity: parseFloat(e.target.value) })
                    }
                    className="w-full editorial-range"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-[#919199]">Halftone Screen</span>
                    <span className="font-mono tabular-nums text-[#EDEBE4]">
                      {Math.round(config.adjustments.halftoneIntensity * 100)}%
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Halftone Screen"
                    min={0}
                    max={1}
                    step={0.05}
                    value={config.adjustments.halftoneIntensity}
                    onChange={(e) =>
                      updateAdjustments({ halftoneIntensity: parseFloat(e.target.value) })
                    }
                    className="w-full editorial-range"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-[#919199]">Photocopy Ink Bleed</span>
                    <span className="font-mono tabular-nums text-[#EDEBE4]">
                      {Math.round(config.adjustments.distressIntensity * 100)}%
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Photocopy Ink Bleed"
                    min={0}
                    max={1}
                    step={0.05}
                    value={config.adjustments.distressIntensity}
                    onChange={(e) =>
                      updateAdjustments({ distressIntensity: parseFloat(e.target.value) })
                    }
                    className="w-full editorial-range"
                  />
                </div>

                <div className="grid grid-cols-2 gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() =>
                      updateAdjustments({ showCropMarks: !config.adjustments.showCropMarks })
                    }
                    className={`py-2 px-3 text-xs border transition-colors cursor-pointer ${
                      config.adjustments.showCropMarks
                        ? 'bg-[#EDEBE4] text-[#09090B] border-[#EDEBE4]'
                        : 'bg-[#141418] text-[#919199] border-[#26262B] hover:text-[#EDEBE4]'
                    }`}
                  >
                    Crop Marks
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      updateAdjustments({ showGridGuides: !config.adjustments.showGridGuides })
                    }
                    className={`py-2 px-3 text-xs border transition-colors cursor-pointer ${
                      config.adjustments.showGridGuides
                        ? 'bg-[#EDEBE4] text-[#09090B] border-[#EDEBE4]'
                        : 'bg-[#141418] text-[#919199] border-[#26262B] hover:text-[#EDEBE4]'
                    }`}
                  >
                    Grid Guides
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </aside>

      {/* Center Artboard + Export Bar + Live Variations */}
      <main className="flex-1 flex flex-col bg-[#09090B] min-w-0">
        {/* Workspace Toolbar */}
        <div className="border-b border-[#222226] px-5 py-3 flex flex-wrap items-center justify-between gap-4 bg-[#0B0B0D]">
          {/* Aspect Ratio Switcher */}
          <div className="flex items-center gap-1.5 overflow-x-auto">
            {(Object.keys(ASPECT_RATIOS) as AspectRatioId[]).map((ratioId) => {
              const active = config.aspectRatio === ratioId;
              return (
                <button
                  key={ratioId}
                  type="button"
                  onClick={() => onChangeConfig({ ...config, aspectRatio: ratioId })}
                  className={`px-2.5 py-1.5 text-xs font-mono transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                    active
                      ? 'bg-[#EDEBE4] text-[#09090B]'
                      : 'text-[#8B8B93] hover:text-[#EDEBE4] border border-[#242429]'
                  }`}
                >
                  {ratioId}
                </button>
              );
            })}
          </div>

          {/* Actions: Pin & Export */}
          <div className="flex items-center gap-2 flex-wrap">
            {exportStatus && (
              <span className="text-xs font-mono text-[#A6A6AE] mr-2">{exportStatus}</span>
            )}
            <button
              type="button"
              onClick={() => onPinToCompare(config)}
              className="px-3 py-1.5 text-xs border border-[#2B2B31] text-[#DCDAD2] hover:border-[#EDEBE4] transition-colors inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Pin to Compare ({pinnedCount}/4)</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport('svg')}
              className="px-3 py-1.5 text-xs border border-[#2B2B31] text-[#EDEBE4] hover:bg-[#1A1A1F] transition-colors inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>SVG</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport('png')}
              className="px-3 py-1.5 text-xs border border-[#2B2B31] text-[#EDEBE4] hover:bg-[#1A1A1F] transition-colors inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>PNG 2x</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport('webp')}
              className="px-3 py-1.5 text-xs bg-[#EDEBE4] text-[#09090B] font-medium hover:bg-white transition-colors inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>WebP</span>
            </button>
          </div>
        </div>

        {/* Main Artboard Stage */}
        <div className="flex-1 flex flex-col items-center justify-center p-6 lg:p-10 bg-[#09090B]">
          <div
            className="w-full flex items-center justify-center"
            style={{
              maxWidth:
                config.aspectRatio === '16:9'
                  ? '820px'
                  : config.aspectRatio === '1:1'
                    ? '540px'
                    : '470px',
            }}
          >
            <div className="w-full border border-[#242428] shadow-2xl">
              <SceneRenderer scene={scene} className="w-full h-auto block" />
            </div>
          </div>

          {/* Unboxed Editorial Caption */}
          <div className="mt-5 flex flex-wrap items-center justify-center gap-x-3 gap-y-1 text-xs text-[#888890] font-mono">
            <span className="text-[#EDEBE4]">
              {scene.systemMeta.code}. {scene.systemMeta.name}
            </span>
            {scene.activeForm !== 'unknown' && (
              <>
                <span aria-hidden="true">·</span>
                <span className="text-[#DCDAD2]">Form: {scene.variationTag}</span>
              </>
            )}
            <span aria-hidden="true">·</span>
            <span>{scene.pairing.name}</span>
            <span aria-hidden="true">·</span>
            <span>{scene.palette.name}</span>
            <span aria-hidden="true">·</span>
            <span>Seed {scene.seed}</span>
          </div>
        </div>

        {/* Bottom 6-Variation Strip */}
        <section className="border-t border-[#222226] bg-[#0B0B0D] px-6 py-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3 text-xs">
              <span className="font-mono uppercase tracking-[0.14em] text-[#EDEBE4]">
                Seeded Variations
              </span>
              <span className="text-[#787880]">
                Honoring locked attributes
              </span>
            </div>
            <button
              type="button"
              onClick={handleRegenerateVariations}
              className="px-3 py-1.5 text-xs border border-[#2A2A30] text-[#DCDAD2] hover:border-[#EDEBE4] transition-colors inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Generate 6 Variations</span>
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
            {variationScenes.map((item, idx) => (
              <button
                key={`${item.config.seed}-${idx}`}
                type="button"
                onClick={() => onChangeConfig(item.config)}
                className="group text-left focus:outline-none cursor-pointer"
              >
                <div className="border border-[#232328] group-hover:border-[#EDEBE4] transition-colors overflow-hidden bg-[#111114]">
                  <SceneRenderer scene={item.scene} className="w-full h-auto block" />
                </div>
                <div className="mt-1.5 flex items-center justify-between text-[11px] font-mono text-[#7C7C84] group-hover:text-[#EDEBE4] transition-colors">
                  <span className="truncate">{item.scene.systemMeta.code} · {item.scene.variationTag}</span>
                </div>
              </button>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
};

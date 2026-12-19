import { useMemo, useState } from 'react';
import type { OfferItem } from '../types/radar';

interface RadarScopeProps {
  offers: OfferItem[];
  isScanning: boolean;
  lastScanTime?: string | null;
  onSelectOffer: (offer: OfferItem) => void;
}

interface PlottedBlip {
  offer: OfferItem;
  x: number;
  y: number;
  isFlagged: boolean;
  isActive: boolean;
  isSignificant: boolean;
}

const CATEGORY_ANGLES: Record<string, number> = {
  Apparel: 28,
  Fragrance: 86,
  Lighting: 146,
  'Specialty Coffee': 208,
  Accessories: 266,
  'Home Textiles': 324,
};

export function RadarScope({
  offers,
  isScanning,
  lastScanTime,
  onSelectOffer,
}: RadarScopeProps) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const blips = useMemo<PlottedBlip[]>(() => {
    const seenCategories: Record<string, number> = {};
    return offers.map((offer, idx) => {
      const baseAngle = CATEGORY_ANGLES[offer.category] ?? ((idx * 53) % 360);
      const countInCat = seenCategories[offer.category] || 0;
      seenCategories[offer.category] = countInCat + 1;
      const angleDeg = baseAngle + countInCat * 16;
      const angleRad = (angleDeg * Math.PI) / 180;

      // Higher verified discount -> closer to inner focal bullseye (radius 48..148)
      const disc = Math.min(Math.max(offer.discount_percentage, 0), 45);
      const normalized = offer.verification_status === 'active' && !offer.is_flagged
        ? 135 - (disc / 45) * 82
        : 152;
      const x = 180 + Math.cos(angleRad) * normalized;
      const y = 180 + Math.sin(angleRad) * normalized;

      return {
        offer,
        x,
        y,
        isFlagged: offer.is_flagged,
        isActive: offer.verification_status === 'active' && !offer.is_flagged,
        isSignificant: offer.is_significant_drop,
      };
    });
  }, [offers]);

  const hoveredBlip = blips.find((b) => b.offer.offer_id === hoveredId) || null;
  const activeCount = blips.filter((b) => b.isActive).length;

  return (
    <div className="relative flex flex-col justify-between overflow-hidden rounded-xl border border-white/10 bg-[#101420] p-6">
      {/* Subtle Indian geometric corner accents */}
      <div className="flex items-center justify-between gap-4 border-b border-white/8 pb-4">
        <div>
          <h2 className="font-display text-lg font-normal tracking-tight text-[#F4F1EA]">
            Price Verification Scope
          </h2>
          <p className="mt-0.5 text-xs text-[#A3A8B8]">
            {isScanning
              ? 'Verifying official brand product pages...'
              : `Showing ${activeCount} verified active deals across tracked Indian ateliers`}
          </p>
        </div>
        <span className="font-mono text-xs tabular-nums text-[#EFA026] whitespace-nowrap shrink-0">
          {isScanning
            ? 'VERIFYING'
            : lastScanTime
              ? `CHECKED ${new Date(lastScanTime).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}`
              : 'VERIFIED STATE'}
        </span>
      </div>

      {/* Circular Radar Canvas */}
      <div className="relative my-4 flex items-center justify-center">
        <svg
          viewBox="0 0 360 360"
          className="h-[300px] w-[300px] sm:h-[340px] sm:w-[340px]"
          role="img"
          aria-label="Sale Radar verification scope displaying verified Indian brand offers by category and discount depth"
        >
          <defs>
            <radialGradient id="radarBgGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#3B54C4" stopOpacity="0.18" />
              <stop offset="65%" stopColor="#121625" stopOpacity="0.08" />
              <stop offset="100%" stopColor="#090B10" stopOpacity="0" />
            </radialGradient>
            <linearGradient id="sweepGradient" x1="50%" y1="50%" x2="100%" y2="20%">
              <stop offset="0%" stopColor="#E24A2B" stopOpacity="0.34" />
              <stop offset="100%" stopColor="#EFA026" stopOpacity="0" />
            </linearGradient>
          </defs>

          <circle cx="180" cy="180" r="164" fill="url(#radarBgGlow)" />

          {/* Concentric range rings */}
          <circle cx="180" cy="180" r="160" fill="none" stroke="rgba(79,109,245,0.22)" strokeWidth="1" />
          <circle cx="180" cy="180" r="120" fill="none" stroke="rgba(255,255,255,0.09)" strokeWidth="1" strokeDasharray="3 4" />
          <circle cx="180" cy="180" r="80" fill="none" stroke="rgba(239,160,38,0.22)" strokeWidth="1" />
          <circle cx="180" cy="180" r="40" fill="none" stroke="rgba(226,74,43,0.32)" strokeWidth="1" />

          {/* Subtle 12-petal Indian mandala / compass radial geometry */}
          {Array.from({ length: 12 }).map((_, i) => {
            const deg = i * 30;
            const rad = (deg * Math.PI) / 180;
            const x2 = 180 + Math.cos(rad) * 160;
            const y2 = 180 + Math.sin(rad) * 160;
            return (
              <line
                key={deg}
                x1="180"
                y1="180"
                x2={x2}
                y2={y2}
                stroke={i % 3 === 0 ? 'rgba(239,160,38,0.16)' : 'rgba(255,255,255,0.05)'}
                strokeWidth="1"
              />
            );
          })}

          {/* Inner lotus diamond motif */}
          <polygon
            points="180,152 208,180 180,208 152,180"
            fill="none"
            stroke="rgba(239,160,38,0.28)"
            strokeWidth="1"
          />

          {/* Visual presentation radar sweep arm (compositor transform only) */}
          <g className="radar-sweep-arm" style={{ transformOrigin: '180px 180px' }}>
            <path d="M180,180 L180,20 A160,160 0 0,1 305,80 Z" fill="url(#sweepGradient)" />
            <line
              x1="180"
              y1="180"
              x2="180"
              y2="20"
              stroke="#E24A2B"
              strokeWidth="1.25"
              strokeOpacity="0.65"
            />
          </g>

          {/* Ring scale labels */}
          <text x="184" y="57" fill="#A3A8B8" fontSize="9" fontFamily="IBM Plex Mono, monospace">
            25%+
          </text>
          <text x="184" y="97" fill="#A3A8B8" fontSize="9" fontFamily="IBM Plex Mono, monospace">
            15%+
          </text>

          {/* Plotted real offer blips */}
          {blips.map((blip) => {
            const isHovered = hoveredId === blip.offer.offer_id;
            const fill = blip.isFlagged
              ? '#64748B'
              : blip.isSignificant
                ? '#E24A2B'
                : blip.isActive
                  ? '#EFA026'
                  : '#475569';
            return (
              <g
                key={blip.offer.offer_id}
                className="cursor-pointer"
                onMouseEnter={() => setHoveredId(blip.offer.offer_id)}
                onMouseLeave={() => setHoveredId(null)}
                onClick={() => onSelectOffer(blip.offer)}
                role="button"
                tabIndex={0}
                aria-label={`${blip.offer.brand_name}: ${blip.offer.product_title}, ${blip.offer.discount_percentage}% off`}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onSelectOffer(blip.offer);
                  }
                }}
              >
                {blip.isActive && (
                  <circle
                    cx={blip.x}
                    cy={blip.y}
                    r={isHovered ? 13 : 9}
                    fill={fill}
                    fillOpacity="0.18"
                  />
                )}
                <circle
                  cx={blip.x}
                  cy={blip.y}
                  r={isHovered ? 6.5 : 5}
                  fill={fill}
                  stroke="#090B10"
                  strokeWidth="1.5"
                />
              </g>
            );
          })}

          <circle cx="180" cy="180" r="3.5" fill="#F4F1EA" />
        </svg>
      </div>

      {/* Interactive scope readout footer */}
      <div className="min-h-[56px] rounded-lg border border-white/8 bg-[#0B0E16] px-4 py-3">
        {hoveredBlip ? (
          <div className="flex items-center justify-between gap-4">
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-[#F4F1EA]">
                {hoveredBlip.offer.product_title}
              </p>
              <p className="truncate text-xs text-[#A3A8B8]">
                {hoveredBlip.offer.brand_name} · {hoveredBlip.offer.brand_city} ·{' '}
                {hoveredBlip.isFlagged
                  ? 'Flagged suspicious pricing'
                  : hoveredBlip.offer.verification_status === 'active'
                    ? 'Verified active'
                    : hoveredBlip.offer.verification_status}
              </p>
            </div>
            <div className="shrink-0 text-right font-mono tabular-nums">
              <span className="text-sm font-medium text-[#EFA026]">
                {hoveredBlip.offer.discount_percentage > 0
                  ? `-${Math.round(hoveredBlip.offer.discount_percentage)}%`
                  : 'Standard'}
              </span>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-[#A3A8B8]">
            <span>Hover or select any radar target to inspect price history</span>
            <div className="flex items-center gap-4 font-mono text-[11px]">
              <span className="text-[#E24A2B]">● Deep drop</span>
              <span className="text-[#EFA026]">● Verified sale</span>
              <span className="text-slate-400">● Flagged / Expired</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

import { useMemo, useState } from 'react';
import type { SaleRadarOfferItem } from '@/lib/api';

interface RadarScopeProps {
  offers: SaleRadarOfferItem[];
  isScanning: boolean;
  isMock?: boolean;
  lastScanTime?: string | null;
  onSelectOffer: (offer: SaleRadarOfferItem) => void;
}

interface PlottedBlip {
  offer: SaleRadarOfferItem;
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

function formatScanTime(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return `CHECKED ${date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}`;
}

export function RadarScope({
  offers,
  isScanning,
  isMock = false,
  lastScanTime,
  onSelectOffer,
}: RadarScopeProps) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const blips = useMemo<PlottedBlip[]>(() => {
    const seenCategories: Record<string, number> = {};
    return offers.map((offer, index) => {
      const baseAngle = CATEGORY_ANGLES[offer.category] ?? (index * 53) % 360;
      const countInCategory = seenCategories[offer.category] || 0;
      seenCategories[offer.category] = countInCategory + 1;
      const angleDeg = baseAngle + countInCategory * 16;
      const angleRad = (angleDeg * Math.PI) / 180;

      const discount = Math.min(Math.max(Number.isFinite(offer.discount_percentage) ? offer.discount_percentage : 0, 0), 45);
      const isActive = offer.verification_status === 'active' && !offer.is_flagged;
      const radius = isActive ? 135 - (discount / 45) * 82 : 152;
      const x = 180 + Math.cos(angleRad) * radius;
      const y = 180 + Math.sin(angleRad) * radius;

      return {
        offer,
        x,
        y,
        isFlagged: Boolean(offer.is_flagged),
        isActive,
        isSignificant: Boolean(offer.is_significant_drop),
      };
    });
  }, [offers]);

  const hoveredBlip = blips.find((blip) => blip.offer.offer_id === hoveredId) || null;
  const activeCount = blips.filter((blip) => blip.isActive).length;
  const scanLabel = isScanning
    ? 'VERIFYING'
    : formatScanTime(lastScanTime) || (isMock ? 'DEMO SNAPSHOT' : 'AWAITING SCAN');

  return (
    <div className="sr-scope">
      <div className="sr-scope-head">
        <div>
          <h2>Price Verification Scope</h2>
          <p>
            {isScanning
              ? 'Verifying official brand product pages…'
              : isMock
                ? `Showing ${activeCount} active demo ${activeCount === 1 ? 'fixture' : 'fixtures'} from the bundled sample catalogue`
                : `Showing ${activeCount} verified active ${activeCount === 1 ? 'deal' : 'deals'} across tracked Indian ateliers`}
          </p>
        </div>
        <span className="sr-scope-stamp">{scanLabel}</span>
      </div>

      <div className="sr-scope-canvas">
        <svg
          viewBox="0 0 360 360"
          className="sr-scope-svg"
          role="img"
          aria-label="Sale Radar verification scope plotting offers by category and discount depth"
        >
          <defs>
            <radialGradient id="srRadarBgGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#46557f" stopOpacity="0.22" />
              <stop offset="65%" stopColor="#121212" stopOpacity="0.08" />
              <stop offset="100%" stopColor="#0a0a0a" stopOpacity="0" />
            </radialGradient>
            <linearGradient id="srSweepGradient" x1="50%" y1="50%" x2="100%" y2="20%">
              <stop offset="0%" stopColor="#c9472a" stopOpacity="0.32" />
              <stop offset="100%" stopColor="#d68a2f" stopOpacity="0" />
            </linearGradient>
          </defs>

          <circle cx="180" cy="180" r="164" fill="url(#srRadarBgGlow)" />

          <circle cx="180" cy="180" r="160" fill="none" stroke="rgba(70,85,127,0.42)" strokeWidth="1" />
          <circle cx="180" cy="180" r="120" fill="none" stroke="rgba(242,240,236,0.1)" strokeWidth="1" strokeDasharray="3 4" />
          <circle cx="180" cy="180" r="80" fill="none" stroke="rgba(214,138,47,0.28)" strokeWidth="1" />
          <circle cx="180" cy="180" r="40" fill="none" stroke="rgba(201,71,42,0.42)" strokeWidth="1" />

          {Array.from({ length: 12 }).map((_, index) => {
            const rad = ((index * 30) * Math.PI) / 180;
            return (
              <line
                key={index}
                x1="180"
                y1="180"
                x2={180 + Math.cos(rad) * 160}
                y2={180 + Math.sin(rad) * 160}
                stroke={index % 3 === 0 ? 'rgba(214,138,47,0.18)' : 'rgba(242,240,236,0.055)'}
                strokeWidth="1"
              />
            );
          })}

          <polygon
            points="180,152 208,180 180,208 152,180"
            fill="none"
            stroke="rgba(214,138,47,0.34)"
            strokeWidth="1"
          />

          <g className="radar-sweep-arm" style={{ transformOrigin: '180px 180px' }}>
            <path d="M180,180 L180,20 A160,160 0 0,1 305,80 Z" fill="url(#srSweepGradient)" />
            <line x1="180" y1="180" x2="180" y2="20" stroke="#c9472a" strokeWidth="1.25" strokeOpacity="0.7" />
          </g>

          <text x="184" y="57" fill="#8a8782" fontSize="9" fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace">
            25%+
          </text>
          <text x="184" y="97" fill="#8a8782" fontSize="9" fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace">
            15%+
          </text>

          {blips.map((blip) => {
            const isHovered = hoveredId === blip.offer.offer_id;
            const fill = blip.isFlagged
              ? '#8a8782'
              : blip.isSignificant
                ? '#c9472a'
                : blip.isActive
                  ? '#d68a2f'
                  : '#46557f';
            return (
              <g
                key={blip.offer.offer_id}
                className="sr-scope-blip"
                onMouseEnter={() => setHoveredId(blip.offer.offer_id)}
                onMouseLeave={() => setHoveredId(null)}
                onFocus={() => setHoveredId(blip.offer.offer_id)}
                onBlur={() => setHoveredId(null)}
                onClick={() => onSelectOffer(blip.offer)}
                role="button"
                tabIndex={0}
                aria-label={`${blip.offer.brand_name}: ${blip.offer.product_title}, ${
                  blip.isFlagged
                    ? 'flagged suspicious pricing'
                    : blip.isActive
                      ? `${Math.round(blip.offer.discount_percentage || 0)}% off`
                      : blip.offer.verification_status
                }`}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    onSelectOffer(blip.offer);
                  }
                }}
              >
                {blip.isActive && (
                  <circle cx={blip.x} cy={blip.y} r={isHovered ? 13 : 9} fill={fill} fillOpacity="0.18" />
                )}
                <circle
                  cx={blip.x}
                  cy={blip.y}
                  r={isHovered ? 6.5 : 5}
                  fill={fill}
                  stroke="#0a0a0a"
                  strokeWidth="1.5"
                />
              </g>
            );
          })}

          <circle cx="180" cy="180" r="3.5" fill="#f2f0ec" />
        </svg>
      </div>

      <div className="sr-scope-readout">
        {hoveredBlip ? (
          <div className="sr-scope-readout-active">
            <div>
              <p className="sr-scope-readout-title">{hoveredBlip.offer.product_title}</p>
              <p className="sr-scope-readout-meta">
                {[
                  hoveredBlip.offer.brand_name,
                  hoveredBlip.offer.brand_city,
                  hoveredBlip.isFlagged
                    ? 'Flagged suspicious pricing'
                    : hoveredBlip.offer.verification_status === 'active'
                      ? isMock
                        ? 'Demo fixture · active'
                        : 'Verified active'
                      : hoveredBlip.offer.verification_status,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            </div>
            <span className="sr-scope-readout-value">
              {hoveredBlip.isFlagged
                ? 'Flagged'
                : hoveredBlip.isActive && hoveredBlip.offer.discount_percentage > 0
                  ? `-${Math.round(hoveredBlip.offer.discount_percentage)}%`
                  : hoveredBlip.isActive
                    ? 'Standard'
                    : hoveredBlip.offer.verification_status}
            </span>
          </div>
        ) : (
          <div className="sr-scope-legend-row">
            <span>{offers.length === 0 ? 'No offers are plotted yet.' : 'Hover or select any target to inspect price history'}</span>
            <div className="sr-scope-legend">
              <span className="legend-deep">● Deep drop</span>
              <span className="legend-active">● {isMock ? 'Demo active' : 'Verified sale'}</span>
              <span className="legend-muted">● Flagged / inactive</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

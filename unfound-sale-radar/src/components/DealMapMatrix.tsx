import { ArrowUpRight, MapPin } from 'lucide-react';
import type { MapReadyResponse } from '../types/radar';

interface DealMapMatrixProps {
  mapData: MapReadyResponse | null;
}

// Projects India bounding box (lat 7..35, lng 68..96) onto SVG 320x360
function projectIndia(lat: number, lng: number): { x: number; y: number } {
  const minLng = 68;
  const maxLng = 96;
  const minLat = 7;
  const maxLat = 35;
  const x = 32 + ((lng - minLng) / (maxLng - minLng)) * 256;
  const y = 328 - ((lat - minLat) / (maxLat - minLat)) * 296;
  return { x, y };
}

export function DealMapMatrix({ mapData }: DealMapMatrixProps) {
  if (!mapData) {
    return (
      <div className="rounded-xl border border-white/10 bg-[#121621] p-8 text-center text-sm text-[#A3A8B8]">
        Loading location-ready deal clusters...
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left: Structured SVG Coordinate Projection */}
      <div className="rounded-xl border border-white/10 bg-[#101420] p-6 lg:col-span-5">
        <h2 className="font-display text-2xl font-normal text-[#F4F1EA]">
          Location-Aware Deal Radar
        </h2>
        <p className="mt-1 text-xs leading-relaxed text-[#A3A8B8]">
          Geo-clustered verified Indian brand nodes served by <code className="font-mono text-[#EFA026]">/api/radar/map-ready</code>, structured for direct map-tile integration.
        </p>

        <div className="mt-6 flex items-center justify-center rounded-lg border border-white/8 bg-[#090B10] p-4">
          <svg
            viewBox="0 0 320 360"
            className="h-[320px] w-full max-w-[320px]"
            role="img"
            aria-label="India regional deal cluster coordinate plot"
          >
            {/* Coordinate grid */}
            {[60, 120, 180, 240, 300].map((v) => (
              <g key={v}>
                <line x1={v} y1={20} x2={v} y2={340} stroke="rgba(255,255,255,0.05)" />
                <line x1={20} y1={v} x2={300} y2={v} stroke="rgba(255,255,255,0.05)" />
              </g>
            ))}

            {/* Subtle bounding reference frame */}
            <rect
              x="28"
              y="28"
              width="264"
              height="304"
              fill="none"
              stroke="rgba(79,109,245,0.22)"
              strokeDasharray="4 4"
            />

            {mapData.clusters.map((cluster) => {
              const { x, y } = projectIndia(cluster.coordinates.lat, cluster.coordinates.lng);
              const hasActive = cluster.active_offers_count > 0;
              return (
                <g key={cluster.cluster_id}>
                  {hasActive && (
                    <circle
                      cx={x}
                      cy={y}
                      r={14 + cluster.active_offers_count * 4}
                      fill="#E24A2B"
                      fillOpacity="0.14"
                    />
                  )}
                  <circle
                    cx={x}
                    cy={y}
                    r="5.5"
                    fill={hasActive ? '#E24A2B' : '#64748B'}
                    stroke="#090B10"
                    strokeWidth="1.5"
                  />
                  <text
                    x={x + 9}
                    y={y + 3}
                    fill="#F4F1EA"
                    fontSize="10"
                    fontFamily="Plus Jakarta Sans, sans-serif"
                  >
                    {cluster.city}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      </div>

      {/* Right: Regional Cluster Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-7">
        {mapData.clusters.map((cluster) => (
          <div
            key={cluster.cluster_id}
            className="flex flex-col justify-between rounded-xl border border-white/10 bg-[#121621] p-5"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-1.5 text-xs text-[#EFA026]">
                    <MapPin className="h-3.5 w-3.5" />
                    <span>{cluster.state}</span>
                  </div>
                  <h3 className="mt-1 font-display text-xl text-[#F4F1EA]">{cluster.city}</h3>
                </div>
                <span className="font-mono text-xs tabular-nums text-[#A3A8B8]">
                  {cluster.coordinates.lat.toFixed(2)}°N, {cluster.coordinates.lng.toFixed(2)}°E
                </span>
              </div>

              <div className="mt-3 flex flex-wrap gap-x-2 gap-y-1 text-xs text-[#A3A8B8]">
                <span>{cluster.active_offers_count} active verified</span>
                <span aria-hidden="true">·</span>
                <span>Top savings {cluster.top_discount_pct}%</span>
              </div>

              <p className="mt-2 text-xs text-[#7B8296]">
                Brands: {cluster.brands.join(', ')}
              </p>
            </div>

            <div className="mt-4 space-y-2 border-t border-white/8 pt-3">
              {cluster.offers.map((o) => (
                <a
                  key={o.offer_id}
                  href={o.official_product_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-between gap-2 text-xs text-[#D5D8E2] hover:text-[#EFA026]"
                >
                  <span className="truncate">{o.product_title}</span>
                  <span className="inline-flex items-center gap-1 font-mono tabular-nums shrink-0">
                    {o.discount_percentage > 0 ? `-${Math.round(o.discount_percentage)}%` : 'Audited'}
                    <ArrowUpRight className="h-3 w-3" />
                  </span>
                </a>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

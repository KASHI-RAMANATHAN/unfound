import { ArrowUpRight, MapPin } from 'lucide-react';
import {
  isHttpUrl,
  type SaleRadarGeoCluster,
  type SaleRadarMapReady,
} from '@/lib/api';
import { formatInr, offerStatusView } from './utils';

interface DealMapMatrixProps {
  mapData: SaleRadarMapReady | null;
  isMock?: boolean;
  loading?: boolean;
}

interface ClusterPoint {
  lat: number;
  lng: number;
}

// Projects the India bounding box (lat 7..35, lng 68..96) onto the SVG frame.
function projectIndia(lat: number, lng: number): { x: number; y: number } {
  const minLng = 68;
  const maxLng = 96;
  const minLat = 7;
  const maxLat = 35;
  const x = 32 + ((lng - minLng) / (maxLng - minLng)) * 256;
  const y = 328 - ((lat - minLat) / (maxLat - minLat)) * 296;
  return { x, y };
}

function clusterPoint(cluster: SaleRadarGeoCluster): ClusterPoint | null {
  const lat = cluster.coordinates?.lat;
  const lng = cluster.coordinates?.lng;
  if (typeof lat !== 'number' || typeof lng !== 'number') return null;
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null;
  if (lat < -90 || lat > 90 || lng < -180 || lng > 180) return null;
  return { lat, lng };
}

export function DealMapMatrix({ mapData, isMock = false, loading = false }: DealMapMatrixProps) {
  if (loading && !mapData) {
    return (
      <div className="sr-panel sr-empty-panel" role="status">
        <span className="index-tag accent">SALE RADAR / MAP</span>
        <p>Loading location-ready clusters…</p>
      </div>
    );
  }

  if (!mapData) {
    return (
      <div className="sr-panel sr-empty-panel">
        <span className="index-tag accent">SALE RADAR / MAP</span>
        <p>Map data is unavailable right now.</p>
        <small>Refresh Sale Radar to try loading location-ready offer clusters again.</small>
      </div>
    );
  }

  const clusters = mapData.clusters ?? [];
  const locatedClusters = clusters
    .map((cluster) => ({ cluster, point: clusterPoint(cluster) }))
    .filter((entry): entry is { cluster: SaleRadarGeoCluster; point: ClusterPoint } => entry.point !== null);
  const unlocatedCount = clusters.length - locatedClusters.length;

  if (clusters.length === 0) {
    return (
      <div className="sr-panel sr-empty-panel">
        <span className="index-tag accent">SALE RADAR / MAP</span>
        <p>No location-ready clusters yet.</p>
        <small>
          {isMock
            ? 'The bundled demo catalogue has not produced any geo-clustered offers.'
            : 'Live Sale Radar only maps offers whose brands have verified coordinates. No locations are invented when coordinates are missing.'}
        </small>
      </div>
    );
  }

  return (
    <div className="sr-map-view">
      {isMock && (
        <div className="sr-inline-demo-note">
          <span className="sr-tag sr-tag-demo">Mock clusters</span>
          <span>Coordinates below belong to bundled demonstration fixtures, not live UNFOUND offers.</span>
        </div>
      )}

      <div className="sr-map-layout">
        <section className="sr-panel sr-map-canvas-panel">
          <div className="sr-panel-head">
            <div>
              <span className="index-tag accent">SALE RADAR / GEO</span>
              <h2>Location-aware deal radar</h2>
            </div>
            <span className="sr-panel-count">
              {locatedClusters.length} of {clusters.length} located
            </span>
          </div>
          <p className="sr-panel-copy">
            City clusters returned by <code>/api/v1/sale-radar/map-ready</code>. Clusters without published
            coordinates stay off the plot instead of being guessed.
          </p>

          <div className="sr-map-frame">
            <svg
              viewBox="0 0 320 360"
              className="sr-map-svg"
              role="img"
              aria-label="India regional deal cluster coordinate plot"
            >
              {[60, 120, 180, 240, 300].map((value) => (
                <g key={value}>
                  <line x1={value} y1={20} x2={value} y2={340} stroke="rgba(242,240,236,0.055)" />
                  <line x1={20} y1={value} x2={300} y2={value} stroke="rgba(242,240,236,0.055)" />
                </g>
              ))}
              <rect
                x="28"
                y="28"
                width="264"
                height="304"
                fill="none"
                stroke="rgba(70,85,127,0.45)"
                strokeDasharray="4 4"
              />

              {locatedClusters.map(({ cluster, point }) => {
                const { x, y } = projectIndia(point.lat, point.lng);
                const hasActive = cluster.active_offers_count > 0;
                const hasFlagged = (cluster.flagged_count || 0) > 0;
                const fill = hasActive ? '#c9472a' : hasFlagged ? '#d68a2f' : '#5c5a56';
                return (
                  <g key={cluster.cluster_id}>
                    {hasActive && (
                      <circle cx={x} cy={y} r={14 + cluster.active_offers_count * 4} fill={fill} fillOpacity="0.16" />
                    )}
                    <circle cx={x} cy={y} r="5.5" fill={fill} stroke="#0a0a0a" strokeWidth="1.5" />
                    <text x={x + 9} y={y + 3} fill="#f2f0ec" fontSize="10" fontFamily="Georgia, serif">
                      {cluster.city}
                    </text>
                  </g>
                );
              })}

              {locatedClusters.length === 0 && (
                <text
                  x="160"
                  y="180"
                  textAnchor="middle"
                  fill="#8a8782"
                  fontSize="10"
                  fontFamily="Arial, Helvetica, sans-serif"
                >
                  No clusters with published coordinates
                </text>
              )}
            </svg>
          </div>
          {unlocatedCount > 0 && (
            <p className="sr-map-coordinate-note">
              {unlocatedCount} {unlocatedCount === 1 ? 'cluster has' : 'clusters have'} no published coordinates
              and {unlocatedCount === 1 ? 'is' : 'are'} listed without a map pin.
            </p>
          )}
        </section>

        <div className="sr-map-cards">
          {clusters.map((cluster) => {
            const point = clusterPoint(cluster);
            const brands = cluster.brands ?? [];
            const offers = cluster.offers ?? [];
            return (
              <section key={cluster.cluster_id} className="sr-map-card">
                <header className="sr-map-card-head">
                  <div>
                    <div className="sr-map-state">
                      <MapPin size={13} aria-hidden="true" />
                      <span>{cluster.state}</span>
                    </div>
                    <h3>{cluster.city}</h3>
                  </div>
                  <span className="sr-map-coords">
                    {point
                      ? `${point.lat.toFixed(2)}°N, ${point.lng.toFixed(2)}°E`
                      : 'Coordinates not published'}
                  </span>
                </header>

                <div className="sr-map-stats">
                  <span>
                    {cluster.active_offers_count} {isMock ? 'active fixtures' : 'active verified'}
                  </span>
                  {cluster.active_offers_count > 0 && cluster.top_discount_pct > 0 && (
                    <>
                      <span aria-hidden="true">·</span>
                      <span>Top savings {Math.round(cluster.top_discount_pct)}%</span>
                    </>
                  )}
                  {cluster.flagged_count > 0 && (
                    <>
                      <span aria-hidden="true">·</span>
                      <span className="tone-danger">{cluster.flagged_count} flagged</span>
                    </>
                  )}
                </div>

                <p className="sr-map-brands">
                  {brands.length > 0 ? `Brands: ${brands.join(', ')}` : 'Brands not listed for this cluster.'}
                </p>

                <div className="sr-map-offers">
                  {offers.length === 0 ? (
                    <p className="sr-map-no-offers">No offer rows in this cluster.</p>
                  ) : (
                    offers.map((offer) => {
                      const status = offerStatusView(offer, isMock, true);
                      const canShowDiscount =
                        status.kind === 'active' &&
                        offer.verification_status === 'active' &&
                        !offer.is_flagged &&
                        offer.discount_percentage > 0;
                      const label = canShowDiscount
                        ? `-${Math.round(offer.discount_percentage)}%`
                        : status.kind === 'flagged'
                          ? 'Flagged'
                          : status.kind === 'active'
                            ? isMock
                              ? 'Demo active'
                              : 'Audited'
                            : status.kind === 'expired'
                              ? isMock
                                ? 'Expired · demo'
                                : 'Expired'
                              : status.kind === 'unavailable'
                                ? 'Unavailable'
                                : 'Unverified';
                      const hasLink = isHttpUrl(offer.official_product_url);
                      const body = (
                        <>
                          <span className="sr-map-offer-copy">
                            <span className="sr-map-offer-title">{offer.product_title}</span>
                            <small>
                              {offer.brand_name} · {formatInr(offer.sale_price)}
                            </small>
                          </span>
                          <span className={`sr-map-offer-value tone-${status.tone}`}>
                            {label}
                            {hasLink && <ArrowUpRight size={12} aria-hidden="true" />}
                          </span>
                        </>
                      );
                      return hasLink ? (
                        <a
                          key={offer.offer_id}
                          href={offer.official_product_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="sr-map-offer"
                        >
                          {body}
                        </a>
                      ) : (
                        <span key={offer.offer_id} className="sr-map-offer sr-map-offer-static">
                          {body}
                        </span>
                      );
                    })
                  )}
                </div>
              </section>
            );
          })}
        </div>
      </div>
    </div>
  );
}

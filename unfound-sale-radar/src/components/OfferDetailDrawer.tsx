import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  ExternalLink,
  RefreshCw,
  X,
} from 'lucide-react';
import { radarApi } from '../api/client';
import type { OfferItem } from '../types/radar';
import { ProductImage } from './ProductImage';

interface OfferDetailDrawerProps {
  offerId: string | null;
  onClose: () => void;
  onUpdated: () => void;
}

function formatInr(val: number | null): string {
  if (val === null || Number.isNaN(val)) return '—';
  return `₹${val.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
}

export function OfferDetailDrawer({
  offerId,
  onClose,
  onUpdated,
}: OfferDetailDrawerProps) {
  const [offer, setOffer] = useState<OfferItem | null>(null);
  const [loading, setLoading] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!offerId) {
      setOffer(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    radarApi
      .getOffer(offerId)
      .then((data) => {
        if (!cancelled) setOffer(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load offer');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [offerId]);

  if (!offerId) return null;

  const handleReverify = async () => {
    if (!offer) return;
    setVerifying(true);
    try {
      const updated = await radarApi.verifyOffer(offer.offer_id, false);
      setOffer(updated);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setVerifying(false);
    }
  };

  const history = offer?.price_history || [];
  const allPrices = history.flatMap((h) =>
    h.original_price ? [h.observed_price, h.original_price] : [h.observed_price]
  );
  const minP = allPrices.length ? Math.min(...allPrices) * 0.92 : 0;
  const maxP = allPrices.length ? Math.max(...allPrices) * 1.06 : 100;
  const span = Math.max(maxP - minP, 1);

  const chartW = 460;
  const chartH = 150;
  const padX = 18;
  const padY = 16;

  const points = history.map((obs, idx) => {
    const x =
      history.length <= 1
        ? chartW / 2
        : padX + (idx / (history.length - 1)) * (chartW - padX * 2);
    const y =
      chartH - padY - ((obs.observed_price - minP) / span) * (chartH - padY * 2);
    return { x, y, obs };
  });

  const polyline = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const medianY =
    offer?.historical_median_price != null
      ? chartH -
        padY -
        ((offer.historical_median_price - minP) / span) * (chartH - padY * 2)
      : null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Offer Price Intelligence Audit"
    >
      <div className="flex h-full w-full max-w-xl flex-col overflow-y-auto border-l border-white/12 bg-[#0D1017] p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-white/10 pb-4">
          <div>
            <p className="text-xs text-[#EFA026]">Price Intelligence &amp; Audit Trail</p>
            <h2 className="mt-1 font-display text-2xl font-normal text-[#F4F1EA]">
              {offer ? offer.product_title : 'Loading offer...'}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close audit drawer"
            className="rounded-lg border border-white/12 p-2 text-[#A3A8B8] transition-colors hover:border-white/25 hover:text-[#F4F1EA]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {loading && (
          <div className="py-12 text-center text-sm text-[#A3A8B8]">
            Loading historical price observations...
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
            {error}
          </div>
        )}

        {offer && !loading && (
          <div className="mt-5 space-y-6">
            {/* Summary row */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="col-span-1 aspect-[4/3] overflow-hidden rounded-lg border border-white/10 bg-[#121621]">
                <ProductImage
                  src={offer.official_image_url}
                  alt={offer.product_title}
                  brandName={offer.brand_name}
                  category={offer.category}
                />
              </div>
              <div className="col-span-2 flex flex-col justify-between">
                <div className="space-y-1">
                  <p className="text-xs text-[#A3A8B8]">
                    {offer.brand_name} · {offer.brand_city}, {offer.brand_state}
                  </p>
                  <p className="text-xs text-[#7B8296]">{offer.craft_heritage}</p>
                </div>

                <div className="mt-3 flex flex-wrap items-baseline gap-3 font-mono tabular-nums">
                  <span className="text-2xl font-medium text-[#F4F1EA]">
                    {formatInr(offer.sale_price)}
                  </span>
                  {offer.original_price && offer.original_price > (offer.sale_price || 0) && (
                    <del className="text-sm text-[#7B8296]">{formatInr(offer.original_price)}</del>
                  )}
                  {offer.discount_percentage > 0 && (
                    <span className="text-sm font-medium text-[#E24A2B]">
                      -{offer.discount_percentage}%
                    </span>
                  )}
                </div>

                <div className="mt-3 flex items-center gap-2 text-xs">
                  {offer.is_flagged ? (
                    <span className="inline-flex items-center gap-1.5 text-amber-400">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      <span>Flagged: {offer.suspicious_flags.join(', ')}</span>
                    </span>
                  ) : offer.verification_status === 'active' ? (
                    <span className="inline-flex items-center gap-1.5 text-emerald-400">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Verified Active Offer</span>
                    </span>
                  ) : (
                    <span className="text-slate-400 capitalize">
                      Status: {offer.verification_status}
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Historical Price Timeline SVG */}
            <div className="rounded-xl border border-white/10 bg-[#121621] p-4">
              <div className="flex items-center justify-between gap-4 pb-3">
                <h3 className="text-sm font-medium text-[#F4F1EA]">
                  Historical Price Observations ({history.length})
                </h3>
                {offer.historical_median_price && (
                  <span className="font-mono text-xs tabular-nums text-[#EFA026]">
                    Median {formatInr(offer.historical_median_price)}
                  </span>
                )}
              </div>

              {points.length > 0 ? (
                <svg
                  viewBox={`0 0 ${chartW} ${chartH}`}
                  className="h-40 w-full overflow-visible"
                  role="img"
                  aria-label="Historical price line chart"
                >
                  {medianY !== null && (
                    <line
                      x1={padX}
                      y1={medianY}
                      x2={chartW - padX}
                      y2={medianY}
                      stroke="#EFA026"
                      strokeOpacity="0.45"
                      strokeWidth="1"
                      strokeDasharray="4 4"
                    />
                  )}
                  {points.length > 1 && (
                    <polyline
                      fill="none"
                      stroke="#4F6DF5"
                      strokeWidth="2"
                      points={polyline}
                    />
                  )}
                  {points.map((p, idx) => (
                    <g key={p.obs.observation_id || idx}>
                      <circle
                        cx={p.x}
                        cy={p.y}
                        r={idx === points.length - 1 ? 5 : 3.5}
                        fill={idx === points.length - 1 ? '#E24A2B' : '#4F6DF5'}
                        stroke="#0D1017"
                        strokeWidth="1.5"
                      />
                    </g>
                  ))}
                </svg>
              ) : (
                <p className="py-6 text-center text-xs text-[#A3A8B8]">
                  No prior price observations recorded yet.
                </p>
              )}

              <div className="mt-2 max-h-40 overflow-y-auto border-t border-white/8 pt-2">
                <table className="w-full text-left font-mono text-[11px] tabular-nums">
                  <thead>
                    <tr className="text-[#7B8296]">
                      <th className="py-1 font-normal">Observed</th>
                      <th className="py-1 font-normal">Price</th>
                      <th className="py-1 font-normal">Compare-At</th>
                      <th className="py-1 font-normal">Note</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/6 text-[#D5D8E2]">
                    {history.map((obs) => (
                      <tr key={obs.observation_id}>
                        <td className="py-1.5 pr-2">
                          {new Date(obs.observed_at).toLocaleDateString('en-IN', {
                            day: '2-digit',
                            month: 'short',
                          })}
                        </td>
                        <td className="py-1.5 pr-2">{formatInr(obs.observed_price)}</td>
                        <td className="py-1.5 pr-2 text-[#7B8296]">
                          {formatInr(obs.original_price)}
                        </td>
                        <td className="py-1.5 text-[#A3A8B8] truncate max-w-[170px]">
                          {obs.notes}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Verification Record Metadata */}
            <div className="rounded-xl border border-white/10 bg-[#121621] p-4">
              <h3 className="text-sm font-medium text-[#F4F1EA]">
                Verification Record
              </h3>
              <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs">
                <div>
                  <dt className="text-[#7B8296]">Brand ID</dt>
                  <dd className="font-mono text-[#D5D8E2]">{offer.brand_id}</dd>
                </div>
                <div>
                  <dt className="text-[#7B8296]">Product ID</dt>
                  <dd className="font-mono text-[#D5D8E2]">{offer.product_id}</dd>
                </div>
                <div>
                  <dt className="text-[#7B8296]">Currency / Score</dt>
                  <dd className="font-mono tabular-nums text-[#D5D8E2]">
                    {offer.currency} · Radar {offer.radar_score}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#7B8296]">Last Verified</dt>
                  <dd className="font-mono tabular-nums text-[#D5D8E2]">
                    {new Date(offer.last_verified_at).toLocaleString('en-IN')}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#7B8296]">Campaign / Promo</dt>
                  <dd className="text-[#D5D8E2]">
                    {offer.campaign_name || '—'}
                    {offer.promo_code ? ` (${offer.promo_code})` : ''}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#7B8296]">Expiry</dt>
                  <dd className="font-mono text-[#D5D8E2]">
                    {offer.expires_at ? offer.expires_at.slice(0, 10) : 'Not stated'}
                  </dd>
                </div>
                <div className="col-span-2">
                  <dt className="text-[#7B8296]">Evidence Source</dt>
                  <dd className="mt-0.5 flex items-center gap-2">
                    <a
                      href={offer.source_evidence_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-mono text-xs text-[#4F6DF5] hover:underline"
                    >
                      <span>{offer.source_evidence_url}</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </dd>
                </div>
              </dl>
              <p className="mt-3 border-t border-white/8 pt-3 text-xs leading-relaxed text-[#A3A8B8]">
                {offer.verification_note}
              </p>
            </div>

            {/* Footer actions */}
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={handleReverify}
                disabled={verifying}
                className="inline-flex items-center gap-2 rounded-lg border border-white/14 bg-[#171C29] px-4 py-2.5 text-xs font-medium text-[#F4F1EA] transition-colors hover:border-white/25 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${verifying ? 'animate-spin' : ''}`} />
                <span>{verifying ? 'Re-verifying...' : 'Re-verify Now'}</span>
              </button>

              <a
                href={offer.official_product_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-[#E24A2B] px-4 py-2.5 text-xs font-medium text-white transition-colors hover:bg-[#C93E21]"
              >
                <span>Open Official Product Page</span>
                <ArrowUpRight className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

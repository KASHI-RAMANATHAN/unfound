import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  ExternalLink,
  X,
  XCircle,
} from 'lucide-react';
import {
  fetchSaleRadarEvidence,
  getSaleRadarOffer,
  getSaleRadarOfferHistory,
  isHttpUrl,
  safeExternalUrl,
  saleRadarImageUrl,
  verifySaleRadarOffer,
  type SaleRadarHistoryOut,
  type SaleRadarOfferItem,
} from '@/lib/api';
import { ProductImage } from './ProductImage';
import { formatDateTime, formatInr, formatLocation, offerStatusView } from './utils';

interface OfferDetailDrawerProps {
  offerId: string | null;
  onClose: () => void;
  isAdmin?: boolean;
  isMock?: boolean;
}

export function OfferDetailDrawer({ offerId, onClose, isAdmin = false, isMock = false }: OfferDetailDrawerProps) {
  const [offer, setOffer] = useState<SaleRadarOfferItem | null>(null);
  const [history, setHistory] = useState<SaleRadarHistoryOut | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [actionBusy, setActionBusy] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [evidenceText, setEvidenceText] = useState<string | null>(null);

  useEffect(() => {
    if (!offerId) {
      setOffer(null);
      setHistory(null);
      setError(null);
      setHistoryError(null);
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);
    setHistoryError(null);
    setOffer(null);
    setHistory(null);

    void Promise.allSettled([
      getSaleRadarOffer(offerId),
      getSaleRadarOfferHistory(offerId),
    ]).then(([detailResult, historyResult]) => {
      if (cancelled) return;
      if (detailResult.status === 'fulfilled') {
        setOffer(detailResult.value);
      } else {
        const reason = detailResult.reason;
        setError(reason instanceof Error ? reason.message : 'Failed to load offer');
      }
      if (historyResult.status === 'fulfilled') {
        setHistory(historyResult.value);
      } else {
        const reason = historyResult.reason;
        setHistoryError(reason instanceof Error ? reason.message : 'Price history could not be loaded');
      }
      setLoading(false);
    });

    return () => {
      cancelled = true;
    };
  }, [offerId]);

  useEffect(() => {
    if (!offerId) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [offerId, onClose]);

  if (!offerId) return null;

  const modeIsMock = isMock || Boolean(offer?.mock || offer?.mode === 'mock' || offer?.mode === 'auto');
  const observations = history?.observations ?? offer?.price_history ?? [];
  const historicalMedian = history?.historical_median_price ?? offer?.historical_median_price ?? null;

  const allPrices = observations
    .flatMap((entry) =>
      entry.original_price != null
        ? [entry.observed_price, entry.original_price]
        : [entry.observed_price]
    )
    .filter((value) => Number.isFinite(value));
  const minPrice = allPrices.length ? Math.min(...allPrices) * 0.92 : 0;
  const maxPrice = allPrices.length ? Math.max(...allPrices) * 1.06 : 100;
  const span = Math.max(maxPrice - minPrice, 1);

  const chartWidth = 460;
  const chartHeight = 150;
  const padX = 18;
  const padY = 16;

  const points = observations.map((observation, index) => {
    const x =
      observations.length <= 1
        ? chartWidth / 2
        : padX + (index / (observations.length - 1)) * (chartWidth - padX * 2);
    const y =
      chartHeight -
      padY -
      ((observation.observed_price - minPrice) / span) * (chartHeight - padY * 2);
    return { x, y, observation };
  });

  const polyline = points.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(' ');
  const medianY =
    historicalMedian != null
      ? chartHeight - padY - ((historicalMedian - minPrice) / span) * (chartHeight - padY * 2)
      : null;

  const status = offer ? offerStatusView(offer, modeIsMock) : null;
  const activeClean = Boolean(offer && offer.verification_status === 'active' && !offer.is_flagged);
  const hasOriginalPrice =
    Boolean(offer) &&
    offer!.original_price != null &&
    offer!.sale_price != null &&
    offer!.original_price > offer!.sale_price;
  const canShowDiscount =
    activeClean &&
    Boolean(offer) &&
    Number.isFinite(offer!.discount_percentage) &&
    offer!.discount_percentage > 0;
  const hasOfficialLink = Boolean(offer && isHttpUrl(offer.official_product_url));
  const evidenceUrl = offer?.source_evidence_url || null;
  const hasExternalEvidence = Boolean(safeExternalUrl(evidenceUrl));

  const handleReverify = async () => {
    if (!offerId) return;
    setActionBusy('verify');
    setActionNotice(null);
    try {
      const updated = await verifySaleRadarOffer(offerId, false);
      setOffer(updated);
      setActionNotice('Offer re-verified. Verification status is shown above.');
    } catch (caught) {
      setActionNotice(caught instanceof Error ? caught.message : 'Could not re-verify this offer.');
    } finally {
      setActionBusy(null);
    }
  };

  const handleEvidence = async () => {
    if (!evidenceUrl) return;
    setActionBusy('evidence');
    setActionNotice(null);
    try {
      const filename = evidenceUrl.split('/').filter(Boolean).pop() ?? '';
      const content = await fetchSaleRadarEvidence(filename);
      setEvidenceText(content);
    } catch (caught) {
      setActionNotice(caught instanceof Error ? caught.message : 'Could not load the evidence snapshot.');
    } finally {
      setActionBusy(null);
    }
  };

  return (
    <div
      className="sr-drawer-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <aside
        className="sr-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Offer price intelligence audit"
      >
        <div className="sr-drawer-head">
          <div>
            <span className="index-tag accent">
              {modeIsMock ? 'DEMO FIXTURE · PRICE AUDIT' : 'PRICE INTELLIGENCE & AUDIT TRAIL'}
            </span>
            <h2>{offer ? offer.product_title : loading ? 'Loading offer…' : 'Offer unavailable'}</h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Close audit drawer" className="sr-icon-button">
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        {modeIsMock && (
          <div className="sr-inline-demo-note sr-drawer-demo-note">
            <span className="sr-tag sr-tag-demo">Mock mode</span>
            <span>
              This is a bundled Sale Radar demonstration record, not a live UNFOUND offer or a genuine sale.
            </span>
          </div>
        )}

        {loading && <div className="sr-drawer-loading">Loading historical price observations…</div>}

        {error && (
          <div className="sr-drawer-error" role="alert">
            <AlertTriangle size={15} aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {offer && !loading && status && (
          <div className="sr-drawer-body">
            <div className="sr-drawer-summary">
              <div className="sr-drawer-image">
                <ProductImage
                  src={saleRadarImageUrl(offer)}
                  alt={`${offer.product_title} by ${offer.brand_name}`}
                  brandName={offer.brand_name}
                  category={offer.category}
                  isMock={modeIsMock}
                />
              </div>
              <div className="sr-drawer-summary-copy">
                <div>
                  <p className="sr-drawer-byline">
                    {[offer.brand_name, formatLocation(offer.brand_city, offer.brand_state)]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                  {offer.craft_heritage && <p className="sr-drawer-craft">{offer.craft_heritage}</p>}
                </div>

                <div className="sr-drawer-price">
                  <span className="sr-drawer-price-current">{formatInr(offer.sale_price)}</span>
                  {hasOriginalPrice && <del>{formatInr(offer.original_price)}</del>}
                  {canShowDiscount && (
                    <span className="sr-discount">-{Math.round(offer.discount_percentage)}%</span>
                  )}
                </div>

                <div className={`sr-status-line tone-${status.tone}`}>
                  {status.kind === 'flagged' && <AlertTriangle size={14} aria-hidden="true" />}
                  {status.kind === 'active' &&
                    (status.tone === 'ok' ? (
                      <CheckCircle2 size={14} aria-hidden="true" />
                    ) : (
                      <AlertTriangle size={14} aria-hidden="true" />
                    ))}
                  {status.kind === 'expired' && <Clock size={14} aria-hidden="true" />}
                  {(status.kind === 'unavailable' || status.kind === 'unverified') && (
                    <XCircle size={14} aria-hidden="true" />
                  )}
                  <span>{status.label}</span>
                </div>
              </div>
            </div>

            {historyError && (
              <div className="sr-inline-warning" role="status">
                Price history endpoint failed ({historyError}). {offer.price_history?.length ? 'Showing history attached to the offer detail instead.' : 'No history is available.'}
              </div>
            )}

            <section className="sr-panel sr-drawer-panel">
              <div className="sr-drawer-panel-head">
                <h3>Historical price observations ({observations.length})</h3>
                {historicalMedian != null && (
                  <span className="sr-drawer-median">Median {formatInr(historicalMedian)}</span>
                )}
              </div>

              {points.length > 0 ? (
                <svg
                  viewBox={`0 0 ${chartWidth} ${chartHeight}`}
                  className="sr-price-chart"
                  role="img"
                  aria-label="Historical price line chart"
                >
                  {medianY != null && (
                    <line
                      x1={padX}
                      y1={medianY}
                      x2={chartWidth - padX}
                      y2={medianY}
                      stroke="#d68a2f"
                      strokeOpacity="0.55"
                      strokeWidth="1"
                      strokeDasharray="4 4"
                    />
                  )}
                  {points.length > 1 && (
                    <polyline fill="none" stroke="#46557f" strokeWidth="2" points={polyline} />
                  )}
                  {points.map((point, index) => (
                    <circle
                      key={point.observation.observation_id ?? index}
                      cx={point.x}
                      cy={point.y}
                      r={index === points.length - 1 ? 5 : 3.5}
                      fill={index === points.length - 1 ? '#c9472a' : '#46557f'}
                      stroke="#0a0a0a"
                      strokeWidth="1.5"
                    />
                  ))}
                </svg>
              ) : (
                <p className="sr-drawer-empty-copy">No prior price observations recorded yet.</p>
              )}

              {observations.length > 0 && (
                <div className="sr-observation-table-wrap">
                  <table className="sr-observation-table">
                    <thead>
                      <tr>
                        <th>Observed</th>
                        <th>Current</th>
                        <th>Compare-at</th>
                        <th>Note</th>
                      </tr>
                    </thead>
                    <tbody>
                      {observations.map((observation) => (
                        <tr key={observation.observation_id}>
                          <td>
                            {new Date(observation.observed_at).toLocaleDateString('en-IN', {
                              day: '2-digit',
                              month: 'short',
                              year: '2-digit',
                            })}
                          </td>
                          <td>{formatInr(observation.observed_price)}</td>
                          <td className="sr-muted">{formatInr(observation.original_price)}</td>
                          <td className="sr-observation-note">{observation.notes || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="sr-panel sr-drawer-panel">
              <h3>Verification record</h3>
              <dl className="sr-record-grid">
                <div>
                  <dt>Brand ID</dt>
                  <dd>{offer.brand_id}</dd>
                </div>
                <div>
                  <dt>Product ID</dt>
                  <dd>{offer.product_id}</dd>
                </div>
                <div>
                  <dt>Currency / Score</dt>
                  <dd>
                    {offer.currency} · Radar {offer.radar_score}
                  </dd>
                </div>
                <div>
                  <dt>Last verified</dt>
                  <dd>{formatDateTime(offer.last_verified_at)}</dd>
                </div>
                <div>
                  <dt>Campaign / Promo</dt>
                  <dd>
                    {offer.campaign_name || '—'}
                    {offer.promo_code ? ` (${offer.promo_code})` : ''}
                  </dd>
                </div>
                <div>
                  <dt>Expiry</dt>
                  <dd>{offer.expires_at ? offer.expires_at.slice(0, 10) : 'Not stated'}</dd>
                </div>
                <div>
                  <dt>SKU</dt>
                  <dd>{offer.sku || '—'}</dd>
                </div>
                <div>
                  <dt>Catalogue image</dt>
                  <dd>
                    {offer.image_available
                      ? 'Matched UNFOUND product image'
                      : offer.image_match?.matched
                        ? 'Matched product has no displayable image'
                        : 'No matching UNFOUND product image'}
                  </dd>
                </div>
                <div className="sr-record-wide">
                  <dt>Evidence source</dt>
                  <dd>
                    {hasExternalEvidence ? (
                      <a href={safeExternalUrl(evidenceUrl)!} target="_blank" rel="noopener noreferrer">
                        <span>{safeExternalUrl(evidenceUrl)}</span>
                        <ExternalLink size={12} aria-hidden="true" />
                      </a>
                    ) : evidenceUrl ? (
                      <>
                        <code>{evidenceUrl}</code>
                        {isAdmin ? (
                          <div>
                            <button type="button" className="text-link" disabled={actionBusy === 'evidence'} onClick={() => void handleEvidence()}>
                              {actionBusy === 'evidence' ? 'Loading evidence…' : 'View evidence snapshot'}
                            </button>
                          </div>
                        ) : (
                          <small>Evidence snapshots are available to UNFOUND editors only.</small>
                        )}
                      </>
                    ) : (
                      '—'
                    )}
                    {evidenceText && (
                      <pre className="sr-evidence-preview" aria-label="Evidence snapshot text">{evidenceText.slice(0, 4000)}</pre>
                    )}
                  </dd>
                </div>
              </dl>
              {offer.verification_note && <p className="sr-drawer-verification-note">{offer.verification_note}</p>}
            </section>

            <div className="sr-drawer-actions">
              <button type="button" onClick={onClose} className="sr-button sr-button-ghost">
                Close audit
              </button>
              {hasOfficialLink ? (
                <a
                  href={offer.official_product_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="sr-button sr-button-primary sr-drawer-store-link"
                >
                  <span>{modeIsMock ? 'Open fixture store page' : 'Open Official Product Page'}</span>
                  <ArrowUpRight size={14} aria-hidden="true" />
                </a>
              ) : (
                <span className="sr-button sr-button-disabled sr-drawer-store-link" aria-disabled="true">
                  Official link unavailable
                </span>
              )}
            </div>
            {isAdmin && (
              <div className="detail-actions">
                <button type="button" className="sr-button sr-button-ghost" disabled={actionBusy === 'verify'} onClick={() => void handleReverify()}>
                  {actionBusy === 'verify' ? 'Re-verifying…' : 'Re-verify this offer'}
                </button>
              </div>
            )}
            {actionNotice && <p className="sr-scan-note" role="status">{actionNotice}</p>}
            <p className="sr-drawer-footnote">
              {isAdmin
                ? 'Editors can re-verify a single offer through the authenticated backend. Respectful fetch limits still apply.'
                : 'Experiencing this as a visitor. Single-offer re-verification is restricted to UNFOUND editors.'}
            </p>
          </div>
        )}
      </aside>
    </div>
  );
}

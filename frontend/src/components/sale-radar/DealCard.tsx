import { useState } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  History,
  XCircle,
} from 'lucide-react';
import { isHttpUrl, saleRadarImageUrl, type SaleRadarOfferItem } from '@/lib/api';
import { ProductImage } from './ProductImage';
import { formatDateShort, formatInr, offerStatusView } from './utils';

interface DealCardProps {
  offer: SaleRadarOfferItem;
  isMock: boolean;
  onInspect: (offer: SaleRadarOfferItem) => void;
}

export function DealCard({ offer, isMock, onInspect }: DealCardProps) {
  const [copied, setCopied] = useState(false);

  const status = offerStatusView(offer, isMock);
  const imageSrc = saleRadarImageUrl(offer);
  const activeClean = offer.verification_status === 'active' && !offer.is_flagged;

  const hasSalePrice = typeof offer.sale_price === 'number' && Number.isFinite(offer.sale_price);
  const hasOriginalPrice =
    typeof offer.original_price === 'number' &&
    Number.isFinite(offer.original_price) &&
    hasSalePrice &&
    offer.original_price > (offer.sale_price as number);
  const hasDiscount =
    activeClean &&
    Number.isFinite(offer.discount_percentage) &&
    offer.discount_percentage > 0;
  const hasSavings =
    hasDiscount &&
    Number.isFinite(offer.savings_amount) &&
    offer.savings_amount > 0;
  const hasOfficialLink = isHttpUrl(offer.official_product_url);

  const handleCopyCode = async () => {
    if (!offer.promo_code) return;
    try {
      await navigator.clipboard.writeText(offer.promo_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Restricted clipboard contexts simply leave the code visible to copy manually.
    }
  };

  return (
    <article className={`sr-deal-card${isMock ? ' sr-deal-card-demo' : ''}`}>
      <div className="sr-deal-media">
        <ProductImage
          src={imageSrc}
          alt={`${offer.product_title} by ${offer.brand_name}`}
          brandName={offer.brand_name}
          category={offer.category}
          isMock={isMock}
        />
        <div className="sr-deal-media-tags">
          {isMock && <span className="sr-tag sr-tag-demo">Mock fixture</span>}
          {offer.is_flagged && <span className="sr-tag sr-tag-danger">Flagged</span>}
        </div>
      </div>

      <div className="sr-deal-body">
        <div>
          <div className="sr-deal-meta">
            <span className="sr-deal-brand">{offer.brand_name}</span>
            {offer.brand_city && (
              <>
                <span aria-hidden="true">·</span>
                <span>{offer.brand_city}</span>
              </>
            )}
            <span aria-hidden="true">·</span>
            <span>{offer.category}</span>
          </div>

          <h3 className="sr-deal-title">{offer.product_title}</h3>

          <div className={`sr-status-line tone-${status.tone}`}>
            {status.kind === 'active' && (
              status.tone === 'ok' ? (
                <CheckCircle2 size={14} aria-hidden="true" />
              ) : (
                <AlertTriangle size={14} aria-hidden="true" />
              )
            )}
            {status.kind === 'flagged' && <AlertTriangle size={14} aria-hidden="true" />}
            {status.kind === 'expired' && <Clock size={14} aria-hidden="true" />}
            {(status.kind === 'unavailable' || status.kind === 'unverified') && (
              <XCircle size={14} aria-hidden="true" />
            )}
            <span>{status.label}</span>
            {offer.expires_at && (
              <>
                <span className="sr-dot" aria-hidden="true">
                  ·
                </span>
                <span className="sr-expiry">Ends {formatDateShort(offer.expires_at)}</span>
              </>
            )}
          </div>

          <div className="sr-price-row">
            <div className="sr-price-main">
              <span className="sr-price-current">{formatInr(offer.sale_price)}</span>
              {hasOriginalPrice && (
                <del className="sr-price-original">{formatInr(offer.original_price)}</del>
              )}
            </div>

            {hasDiscount ? (
              <div className="sr-price-savings">
                <span className="sr-discount">-{Math.round(offer.discount_percentage)}% off</span>
                {hasSavings && <small>Save {formatInr(offer.savings_amount)}</small>}
              </div>
            ) : (
              <span className="sr-price-note">
                {offer.is_flagged
                  ? 'Compare-at flagged'
                  : offer.historical_median_price != null
                    ? `Median ${formatInr(offer.historical_median_price)}`
                    : 'No median recorded'}
              </span>
            )}
          </div>
          {!hasSalePrice && (
            <p className="sr-price-missing">No current price is recorded in the backend evidence.</p>
          )}

          {offer.promo_code && activeClean && (
            <div className="sr-promo">
              <div className="sr-promo-copy">
                <span>{isMock ? 'Demo promo code' : 'Official promo code'}</span>
                <code>{offer.promo_code}</code>
              </div>
              <button
                type="button"
                onClick={() => void handleCopyCode()}
                className="sr-copy-button"
                aria-label={`Copy promo code ${offer.promo_code}`}
              >
                {copied ? <Check size={13} aria-hidden="true" /> : <Copy size={13} aria-hidden="true" />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
          )}

          {offer.verification_note && (
            <p className="sr-deal-note">{offer.verification_note}</p>
          )}
        </div>

        <div className="sr-deal-actions">
          <button
            type="button"
            onClick={() => onInspect(offer)}
            className="sr-button sr-button-ghost sr-deal-action"
          >
            <History size={14} aria-hidden="true" />
            <span>Price History</span>
          </button>

          {hasOfficialLink ? (
            <a
              href={offer.official_product_url}
              target="_blank"
              rel="noopener noreferrer"
              className="sr-button sr-button-primary sr-deal-action"
            >
              <span>{isMock ? 'Fixture store link' : 'Official Store'}</span>
              <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          ) : (
            <span className="sr-button sr-button-disabled sr-deal-action" aria-disabled="true">
              Store link unavailable
            </span>
          )}
        </div>
      </div>
    </article>
  );
}

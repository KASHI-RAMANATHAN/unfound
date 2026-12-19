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
import type { OfferItem } from '../types/radar';
import { ProductImage } from './ProductImage';

interface DealCardProps {
  offer: OfferItem;
  onInspect: (offer: OfferItem) => void;
}

function formatInr(amount: number | null): string {
  if (amount === null || Number.isNaN(amount)) return '—';
  return `₹${amount.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
}

function formatDateShort(iso: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

export function DealCard({ offer, onInspect }: DealCardProps) {
  const [copied, setCopied] = useState(false);

  const isActiveVerified = offer.verification_status === 'active' && !offer.is_flagged;

  const handleCopyCode = async () => {
    if (!offer.promo_code) return;
    try {
      await navigator.clipboard.writeText(offer.promo_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Fallback ignored in restricted clipboard contexts
    }
  };

  return (
    <article className="group flex flex-col overflow-hidden rounded-xl border border-white/10 bg-[#121621] transition-transform duration-200 ease-out hover:-translate-y-0.5 hover:border-white/20">
      {/* 4:3 Verified Official Product Image */}
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-[#0D1017]">
        <ProductImage
          src={offer.official_image_url}
          alt={`${offer.product_title} by ${offer.brand_name}`}
          brandName={offer.brand_name}
          category={offer.category}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-[#121621] via-[#121621]/45 to-transparent"
        />
      </div>

      {/* Card Body */}
      <div className="flex flex-1 flex-col justify-between p-5">
        <div>
          {/* Clean unboxed metadata line with typographic separators (zero-pill rule) */}
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#A3A8B8]">
            <span className="font-medium text-[#EFA026]">{offer.brand_name}</span>
            <span aria-hidden="true">·</span>
            <span>{offer.brand_city}</span>
            <span aria-hidden="true">·</span>
            <span>{offer.category}</span>
          </div>

          {/* Product Title */}
          <h3 className="mt-2 font-display text-xl font-normal leading-snug text-[#F4F1EA] text-balance">
            {offer.product_title}
          </h3>

          {/* Explicit Verification Status (always icon + text, never hue alone) */}
          <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
            {isActiveVerified && (
              <span className="inline-flex items-center gap-1.5 font-medium text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                <span>
                  {offer.is_genuine_drop ? 'Verified genuine drop' : 'Verified active'}
                </span>
              </span>
            )}
            {offer.is_flagged && (
              <span className="inline-flex items-center gap-1.5 font-medium text-amber-400">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                <span>Flagged: {offer.suspicious_flags[0]?.replace(/_/g, ' ').toLowerCase()}</span>
              </span>
            )}
            {!offer.is_flagged && offer.verification_status === 'expired' && (
              <span className="inline-flex items-center gap-1.5 font-medium text-slate-400">
                <Clock className="h-3.5 w-3.5 shrink-0" />
                <span>Expired offer</span>
              </span>
            )}
            {!offer.is_flagged &&
              (offer.verification_status === 'unavailable' ||
                offer.verification_status === 'unverified') && (
                <span className="inline-flex items-center gap-1.5 font-medium text-slate-400">
                  <XCircle className="h-3.5 w-3.5 shrink-0" />
                  <span className="capitalize">{offer.verification_status}</span>
                </span>
              )}

            {offer.expires_at && (
              <>
                <span aria-hidden="true" className="text-white/20">
                  ·
                </span>
                <span className="font-mono text-[11px] text-[#A3A8B8]">
                  Ends {formatDateShort(offer.expires_at)}
                </span>
              </>
            )}
          </div>

          {/* Pricing Block (Tabular INR Numerals) */}
          <div className="mt-4 flex items-baseline justify-between gap-3 border-t border-white/8 pt-4">
            <div className="flex items-baseline gap-2.5 font-mono tabular-nums">
              <span className="text-xl font-medium text-[#F4F1EA]">
                {formatInr(offer.sale_price)}
              </span>
              {offer.original_price &&
                offer.sale_price &&
                offer.original_price > offer.sale_price && (
                  <del className="text-sm text-[#7B8296]">
                    {formatInr(offer.original_price)}
                  </del>
                )}
            </div>

            {isActiveVerified && offer.discount_percentage > 0 ? (
              <div className="text-right font-mono tabular-nums">
                <span className="text-sm font-medium text-[#E24A2B]">
                  -{Math.round(offer.discount_percentage)}% off
                </span>
                {offer.savings_amount > 0 && (
                  <p className="text-[11px] text-[#A3A8B8]">
                    Save {formatInr(offer.savings_amount)}
                  </p>
                )}
              </div>
            ) : (
              <span className="font-mono text-xs text-[#7B8296]">
                {offer.historical_median_price
                  ? `Median ${formatInr(offer.historical_median_price)}`
                  : 'Audited'}
              </span>
            )}
          </div>

          {/* Promo Code & Note */}
          {offer.promo_code && isActiveVerified && (
            <div className="mt-3 flex items-center justify-between rounded-lg border border-[#EFA026]/25 bg-[#EFA026]/8 px-3 py-2">
              <div className="min-w-0">
                <span className="text-[11px] text-[#EFA026]/85">Official promo code</span>
                <p className="font-mono text-xs font-medium tracking-wider text-[#F4F1EA]">
                  {offer.promo_code}
                </p>
              </div>
              <button
                type="button"
                onClick={handleCopyCode}
                className="inline-flex items-center gap-1.5 rounded-md border border-white/10 bg-[#171C29] px-2.5 py-1.5 text-xs font-medium text-[#F4F1EA] transition-colors hover:border-[#EFA026]/50 whitespace-nowrap shrink-0"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
          )}

          <p className="mt-3 text-xs leading-relaxed text-[#A3A8B8] line-clamp-2">
            {offer.verification_note}
          </p>
        </div>

        {/* Actions */}
        <div className="mt-5 flex items-center gap-2.5 pt-2">
          <button
            type="button"
            onClick={() => onInspect(offer)}
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-white/12 bg-[#171C29] px-3 py-2.5 text-xs font-medium text-[#F4F1EA] transition-colors hover:border-white/25 hover:bg-[#1E2434] whitespace-nowrap"
          >
            <History className="h-3.5 w-3.5 text-[#4F6DF5]" />
            <span>Price History</span>
          </button>

          <a
            href={offer.official_product_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#E24A2B] px-3 py-2.5 text-xs font-medium text-white transition-colors hover:bg-[#C93E21] whitespace-nowrap"
          >
            <span>Official Store</span>
            <ArrowUpRight className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </article>
  );
}

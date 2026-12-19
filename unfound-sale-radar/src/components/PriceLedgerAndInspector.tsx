import { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Search,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import { radarApi } from '../api/client';
import type { InspectReport, OfferItem } from '../types/radar';

interface PriceLedgerAndInspectorProps {
  offers: OfferItem[];
  onInspectOffer: (offer: OfferItem) => void;
}

function formatInr(val: number | null): string {
  if (val === null || Number.isNaN(val)) return '—';
  return `₹${val.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
}

const SAMPLE_SNAPSHOTS = [
  {
    label: 'Neelam Chanderi Overshirt (Genuine)',
    url: 'snapshot://neelam_chanderi_overshirt.html',
  },
  {
    label: 'Vanya Kora Kurta (Inflated Anchor)',
    url: 'snapshot://suspicious_inflated_kurta.html',
  },
  {
    label: 'Kochi Kasavu Runner (Expired)',
    url: 'snapshot://expired_festive_shawl.html',
  },
];

export function PriceLedgerAndInspector({
  offers,
  onInspectOffer,
}: PriceLedgerAndInspectorProps) {
  const [urlInput, setUrlInput] = useState('snapshot://neelam_chanderi_overshirt.html');
  const [inspecting, setInspecting] = useState(false);
  const [report, setReport] = useState<InspectReport | null>(null);
  const [inspectError, setInspectError] = useState<string | null>(null);

  const runInspect = async (targetUrl: string) => {
    const trimmed = targetUrl.trim();
    if (!trimmed) return;
    setInspecting(true);
    setInspectError(null);
    try {
      const res = await radarApi.inspectUrl(trimmed);
      setReport(res);
    } catch (err) {
      setInspectError(err instanceof Error ? err.message : 'Inspection failed');
    } finally {
      setInspecting(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Live / Snapshot URL Offer Verifier */}
      <section className="rounded-xl border border-white/10 bg-[#121621] p-6">
        <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
          <div>
            <h2 className="font-display text-2xl font-normal text-[#F4F1EA]">
              Respectful Official URL Verifier
            </h2>
            <p className="mt-1 max-w-2xl text-sm text-[#A3A8B8]">
              Test the Python OfferExtractor &amp; RespectfulFetcher directly on any official product URL or bundled evidence snapshot. Respects robots.txt, rate limits, and anti-bot walls.
            </p>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void runInspect(urlInput);
          }}
          className="mt-5 flex flex-col gap-3 sm:flex-row"
        >
          <input
            type="text"
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
            placeholder="https://brand.in/products/item or snapshot://..."
            aria-label="Official product URL to inspect"
            className="flex-1 rounded-lg border border-white/12 bg-[#090B10] px-4 py-2.5 font-mono text-xs text-[#F4F1EA] placeholder:text-[#7B8296] focus:border-[#4F6DF5] focus:outline-none"
          />
          <button
            type="submit"
            disabled={inspecting}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#E24A2B] px-5 py-2.5 text-xs font-medium text-white transition-colors hover:bg-[#C93E21] disabled:opacity-50 whitespace-nowrap shrink-0"
          >
            <Search className="h-3.5 w-3.5" />
            <span>{inspecting ? 'Inspecting...' : 'Inspect Page'}</span>
          </button>
        </form>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-xs text-[#7B8296]">Quick evidence presets:</span>
          {SAMPLE_SNAPSHOTS.map((sample) => (
            <button
              key={sample.url}
              type="button"
              onClick={() => {
                setUrlInput(sample.url);
                void runInspect(sample.url);
              }}
              className="rounded-md border border-white/10 bg-[#171C29] px-2.5 py-1 text-xs text-[#D5D8E2] transition-colors hover:border-[#EFA026]/50 hover:text-[#F4F1EA]"
            >
              {sample.label}
            </button>
          ))}
        </div>

        {inspectError && (
          <div className="mt-4 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">
            {inspectError}
          </div>
        )}

        {report && (
          <div className="mt-5 rounded-lg border border-white/10 bg-[#0B0E16] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/8 pb-3">
              <div className="font-mono text-xs text-[#D5D8E2] break-all">{report.url}</div>
              <span className="font-mono text-xs text-[#EFA026]">
                HTTP {report.status_code} · {report.verification_status.toUpperCase()}
              </span>
            </div>

            {!report.reachable ? (
              <div className="mt-3 flex items-start gap-2 text-xs text-amber-300">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-medium">
                    {report.access_restricted
                      ? 'Access restriction respected (never bypassed)'
                      : 'Source page unavailable'}
                  </p>
                  <p className="mt-0.5 text-[#A3A8B8]">{report.reason}</p>
                </div>
              </div>
            ) : (
              report.extracted && (
                <dl className="mt-3 grid grid-cols-2 gap-4 text-xs sm:grid-cols-4">
                  <div>
                    <dt className="text-[#7B8296]">Detected Title</dt>
                    <dd className="mt-0.5 text-[#F4F1EA]">{report.extracted.title || '—'}</dd>
                  </div>
                  <div>
                    <dt className="text-[#7B8296]">Original / Sale</dt>
                    <dd className="mt-0.5 font-mono tabular-nums text-[#F4F1EA]">
                      {formatInr(report.extracted.original_price)} →{' '}
                      {formatInr(report.extracted.sale_price)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#7B8296]">Discount / Promo</dt>
                    <dd className="mt-0.5 font-mono tabular-nums text-[#EFA026]">
                      {report.extracted.discount_percentage}%{' '}
                      {report.extracted.promo_code ? `(${report.extracted.promo_code})` : ''}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#7B8296]">Extractor / Expiry</dt>
                    <dd className="mt-0.5 font-mono text-[#D5D8E2]">
                      {report.extracted.extraction_method} ·{' '}
                      {report.extracted.expires_at
                        ? report.extracted.expires_at.slice(0, 10)
                        : 'No expiry'}
                    </dd>
                  </div>
                </dl>
              )
            )}
          </div>
        )}
      </section>

      {/* Complete Price Verification Ledger */}
      <section className="overflow-hidden rounded-xl border border-white/10 bg-[#121621]">
        <div className="border-b border-white/10 px-6 py-4">
          <h2 className="font-display text-xl font-normal text-[#F4F1EA]">
            Complete Price Intelligence Ledger
          </h2>
          <p className="mt-0.5 text-xs text-[#A3A8B8]">
            Includes active offers, flagged suspicious anchor traps, and expired/unavailable records.
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/8 bg-[#0E121B] text-[#7B8296]">
              <tr>
                <th className="px-4 py-3 font-medium">Product &amp; Brand</th>
                <th className="px-4 py-3 font-medium text-right">Original</th>
                <th className="px-4 py-3 font-medium text-right">Current</th>
                <th className="px-4 py-3 font-medium text-right">Hist. Median</th>
                <th className="px-4 py-3 font-medium text-right">Discount</th>
                <th className="px-4 py-3 font-medium">Audit State</th>
                <th className="px-4 py-3 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {offers.map((offer) => (
                <tr key={offer.offer_id} className="hover:bg-white/[0.02]">
                  <td className="px-4 py-3">
                    <p className="font-medium text-[#F4F1EA]">{offer.product_title}</p>
                    <p className="text-[#A3A8B8]">
                      {offer.brand_name} · {offer.category}
                    </p>
                  </td>
                  <td className="px-4 py-3 text-right font-mono tabular-nums text-[#7B8296]">
                    {formatInr(offer.original_price)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono tabular-nums text-[#F4F1EA]">
                    {formatInr(offer.sale_price)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono tabular-nums text-[#A3A8B8]">
                    {formatInr(offer.historical_median_price)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono tabular-nums text-[#EFA026]">
                    {offer.discount_percentage > 0 ? `-${offer.discount_percentage}%` : '0%'}
                  </td>
                  <td className="px-4 py-3">
                    {offer.is_flagged ? (
                      <span className="inline-flex items-center gap-1.5 text-amber-400">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        <span>{offer.suspicious_flags.join(', ')}</span>
                      </span>
                    ) : offer.verification_status === 'active' ? (
                      <span className="inline-flex items-center gap-1.5 text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>Verified Active</span>
                      </span>
                    ) : offer.verification_status === 'expired' ? (
                      <span className="inline-flex items-center gap-1.5 text-slate-400">
                        <Clock className="h-3.5 w-3.5" />
                        <span>Expired</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 text-slate-400">
                        <XCircle className="h-3.5 w-3.5" />
                        <span className="capitalize">{offer.verification_status}</span>
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => onInspectOffer(offer)}
                      className="font-medium text-[#4F6DF5] hover:underline whitespace-nowrap"
                    >
                      Audit History
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

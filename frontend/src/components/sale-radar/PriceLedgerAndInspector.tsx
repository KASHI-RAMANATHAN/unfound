import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Search,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import {
  inspectSaleRadarUrl,
  type SaleRadarInspectReport,
  type SaleRadarOfferItem,
} from '@/lib/api';
import { formatInr, offerStatusView } from './utils';

interface PriceLedgerAndInspectorProps {
  offers: SaleRadarOfferItem[];
  onInspectOffer: (offer: SaleRadarOfferItem) => void;
  isAdmin: boolean;
  isSignedIn?: boolean;
  isMock: boolean;
  loading?: boolean;
  onSignIn?: () => void;
}

const SAMPLE_SNAPSHOTS = [
  {
    label: 'Neelam Chanderi Overshirt (demo genuine)',
    url: 'snapshot://neelam_chanderi_overshirt.html',
  },
  {
    label: 'Vanya Kora Kurta (demo inflated anchor)',
    url: 'snapshot://suspicious_inflated_kurta.html',
  },
  {
    label: 'Kochi Kasavu Runner (demo expired)',
    url: 'snapshot://expired_festive_shawl.html',
  },
];

function StatusGlyph({ tone, kind }: { tone: string; kind: string }) {
  if (kind === 'flagged' || (kind === 'active' && tone === 'warn')) {
    return <AlertTriangle size={14} aria-hidden="true" />;
  }
  if (kind === 'active') return <CheckCircle2 size={14} aria-hidden="true" />;
  if (kind === 'expired') return <Clock size={14} aria-hidden="true" />;
  return <XCircle size={14} aria-hidden="true" />;
}

export function PriceLedgerAndInspector({
  offers,
  onInspectOffer,
  isAdmin,
  isSignedIn = false,
  isMock,
  loading = false,
  onSignIn,
}: PriceLedgerAndInspectorProps) {
  const [urlInput, setUrlInput] = useState(isMock ? 'snapshot://neelam_chanderi_overshirt.html' : '');
  const [inspecting, setInspecting] = useState(false);
  const [report, setReport] = useState<SaleRadarInspectReport | null>(null);
  const [inspectError, setInspectError] = useState<string | null>(null);

  // Demo presets are only valid in mock mode; clear any snapshot URL in live mode.
  useEffect(() => {
    if (!isMock) {
      setUrlInput((current) => (current.startsWith('snapshot://') ? '' : current));
      setReport((current) => (current?.mock ? null : current));
    }
  }, [isMock]);

  const runInspect = async (targetUrl: string) => {
    if (!isAdmin) return;
    const trimmed = targetUrl.trim();
    if (!trimmed) return;
    setInspecting(true);
    setInspectError(null);
    try {
      const result = await inspectSaleRadarUrl(trimmed);
      setReport(result);
    } catch (error) {
      setInspectError(error instanceof Error ? error.message : 'Inspection failed');
    } finally {
      setInspecting(false);
    }
  };

  return (
    <div className="sr-ledger-view">
      {isAdmin ? (
        <section className="sr-panel sr-inspector">
          <div className="sr-panel-head">
            <div>
              <span className="index-tag accent">EDITOR TOOL · ADMIN ONLY</span>
              <h2>Respectful official URL verifier</h2>
            </div>
            {report?.mock && <span className="sr-tag sr-tag-demo">Mock inspection</span>}
          </div>
          <p className="sr-panel-copy">
            Inspect an official product URL or a bundled evidence snapshot through the UNFOUND backend. The Sale
            Radar fetcher respects robots.txt, rate limits and anti-bot walls; it never bypasses a challenge.
          </p>

          <form
            onSubmit={(event) => {
              event.preventDefault();
              void runInspect(urlInput);
            }}
            className="sr-inspect-form"
          >
            <label className="sr-sr-only" htmlFor="sr-inspect-url">
              Official product URL to inspect
            </label>
            <input
              id="sr-inspect-url"
              type="text"
              value={urlInput}
              onChange={(event) => setUrlInput(event.target.value)}
              placeholder={isMock ? 'https://brand.in/products/item or snapshot://…' : 'https://brand.in/products/item'}
              className="sr-inspect-input"
            />
            <button
              type="submit"
              disabled={inspecting}
              className="sr-button sr-button-primary"
            >
              <Search size={14} aria-hidden="true" />
              <span>{inspecting ? 'Inspecting…' : 'Inspect page'}</span>
            </button>
          </form>

          {isMock ? (
            <div className="sr-inspect-presets">
              <span className="index-tag">Bundled evidence presets (demo mode only)</span>
              {SAMPLE_SNAPSHOTS.map((sample) => (
                <button
                  key={sample.url}
                  type="button"
                  onClick={() => {
                    setUrlInput(sample.url);
                    void runInspect(sample.url);
                  }}
                  className="sr-preset-button"
                >
                  {sample.label}
                </button>
              ))}
            </div>
          ) : (
            <p className="sr-panel-copy">Demo snapshot presets are hidden in live mode. Inspect an http(s) official product URL only.</p>
          )}

          {inspectError && (
            <div className="sr-inline-error" role="alert">
              <AlertTriangle size={14} aria-hidden="true" />
              <span>{inspectError}</span>
            </div>
          )}

          {report && (
            <div className="sr-inspect-report">
              <div className="sr-inspect-report-head">
                <code>{report.url}</code>
                <span className="sr-inspect-status">
                  HTTP {report.status_code} · {report.verification_status.toUpperCase()}
                </span>
              </div>

              {!report.reachable ? (
                <div className="sr-inspect-unreachable">
                  <ShieldAlert size={17} aria-hidden="true" />
                  <div>
                    <p>
                      {report.access_restricted
                        ? 'Access restriction respected (never bypassed)'
                        : 'Source page unavailable'}
                    </p>
                    {report.reason && <small>{report.reason}</small>}
                  </div>
                </div>
              ) : report.extracted ? (
                <dl className="sr-inspect-grid">
                  <div>
                    <dt>Detected title</dt>
                    <dd>{report.extracted.title || '—'}</dd>
                  </div>
                  <div>
                    <dt>Original / Sale</dt>
                    <dd className="sr-mono">
                      {formatInr(report.extracted.original_price)} → {formatInr(report.extracted.sale_price)}
                    </dd>
                  </div>
                  <div>
                    <dt>Discount / Promo</dt>
                    <dd className="sr-mono">
                      {report.extracted.discount_percentage}%{' '}
                      {report.extracted.promo_code ? `(${report.extracted.promo_code})` : ''}
                    </dd>
                  </div>
                  <div>
                    <dt>Extractor / Expiry</dt>
                    <dd className="sr-mono">
                      {report.extracted.extraction_method} ·{' '}
                      {report.extracted.expires_at ? report.extracted.expires_at.slice(0, 10) : 'No expiry'}
                    </dd>
                  </div>
                </dl>
              ) : (
                <p className="sr-drawer-empty-copy">No extractable price data was returned for this page.</p>
              )}
              {report.notice && <p className="sr-inspect-notice">{report.notice}</p>}
            </div>
          )}
        </section>
      ) : (
        <section className="sr-panel sr-locked-panel">
          <span className="index-tag accent">
            {isSignedIn ? 'EDITOR TOOL · EDITOR ACCESS REQUIRED' : 'EDITOR TOOL · SIGN IN REQUIRED'}
          </span>
          <h2>Official URL verifier</h2>
          <p>
            {isSignedIn
              ? 'Your account does not have editor permissions. Running live URL or snapshot inspections is restricted to UNFOUND admin or moderator accounts. The verification ledger below remains public.'
              : 'Running live URL or snapshot inspections is restricted to authenticated UNFOUND editors. The verification ledger below remains public.'}
          </p>
          {onSignIn && (
            <button type="button" onClick={onSignIn} className="sr-button sr-button-ghost">
              {isSignedIn ? 'Switch account' : 'Go to sign in'}
            </button>
          )}
        </section>
      )}

      <section className="sr-panel sr-ledger-panel">
        <div className="sr-panel-head">
          <div>
            <span className="index-tag accent">FULL AUDIT TRAIL</span>
            <h2>Complete price intelligence ledger</h2>
          </div>
          {isMock && <span className="sr-tag sr-tag-demo">Mock demonstration records</span>}
        </div>
        <p className="sr-panel-copy">
          Includes active offers, flagged suspicious anchor traps, and expired or unavailable records. Discounts
          are only shown for clean active states supported by evidence.
        </p>

        <div className="sr-table-wrap">
          <table className="sr-ledger-table">
            <thead>
              <tr>
                <th>Product &amp; brand</th>
                <th className="sr-num">Original</th>
                <th className="sr-num">Current</th>
                <th className="sr-num">Hist. median</th>
                <th className="sr-num">Discount</th>
                <th>Audit state</th>
                <th className="sr-num">Action</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={7} className="sr-table-empty">
                    Loading tracked offers…
                  </td>
                </tr>
              ) : offers.length === 0 ? (
                <tr>
                  <td colSpan={7} className="sr-table-empty">
                    No offers are available in the ledger yet.
                  </td>
                </tr>
              ) : (
                offers.map((offer) => {
                  const status = offerStatusView(offer, isMock, true);
                  const showDiscount =
                    offer.verification_status === 'active' &&
                    !offer.is_flagged &&
                    offer.discount_percentage > 0;
                  return (
                    <tr key={offer.offer_id}>
                      <td>
                        <p className="sr-ledger-product">{offer.product_title}</p>
                        <p className="sr-ledger-meta">
                          {offer.brand_name} · {offer.category}
                          {offer.brand_city ? ` · ${offer.brand_city}` : ''}
                        </p>
                      </td>
                      <td className="sr-num sr-mono sr-muted">{formatInr(offer.original_price)}</td>
                      <td className="sr-num sr-mono">{formatInr(offer.sale_price)}</td>
                      <td className="sr-num sr-mono sr-muted">{formatInr(offer.historical_median_price)}</td>
                      <td className="sr-num sr-mono">
                        {showDiscount ? `-${Math.round(offer.discount_percentage)}%` : '—'}
                      </td>
                      <td>
                        <span className={`sr-status-inline tone-${status.tone}`}>
                          <StatusGlyph tone={status.tone} kind={status.kind} />
                          <span>{status.label}</span>
                        </span>
                      </td>
                      <td className="sr-num">
                        <button
                          type="button"
                          onClick={() => onInspectOffer(offer)}
                          className="sr-table-link"
                        >
                          Audit history
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

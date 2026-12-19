import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, RefreshCw, Search } from 'lucide-react';
import { KalamkariRule } from '@/components/HomeOrnaments';
import { ApiDocsPanel } from '@/components/sale-radar/ApiDocsPanel';
import { DealCard } from '@/components/sale-radar/DealCard';
import { DealMapMatrix } from '@/components/sale-radar/DealMapMatrix';
import { OfferDetailDrawer } from '@/components/sale-radar/OfferDetailDrawer';
import { PriceLedgerAndInspector } from '@/components/sale-radar/PriceLedgerAndInspector';
import { RadarScope } from '@/components/sale-radar/RadarScope';
import { formatDateTime } from '@/components/sale-radar/utils';
import {
  getSaleRadarMapReady,
  getSaleRadarSummary,
  listSaleRadarBrands,
  listSaleRadarCategories,
  listSaleRadarOffers,
  planSaleRadarScan,
  runSaleRadarScan,
  type MeOut,
  type SaleRadarBrand,
  type SaleRadarCategory,
  type SaleRadarMapReady,
  type SaleRadarMeta,
  type SaleRadarOfferItem,
  type SaleRadarScanPlanOut,
  type SaleRadarSummary,
} from '@/lib/api';
import '@/styles/sale-radar.css';

type ActiveView = 'deals' | 'ledger' | 'map' | 'api';
type StatusFilter = 'active_clean' | 'all' | 'flagged' | 'expired_other';

interface RadarMetaState {
  mode: string;
  mock: boolean;
  notice: string | null;
  warning: string | null;
}

function rejectionMessage(reason: unknown): string {
  return reason instanceof Error ? reason.message : 'Request failed';
}

function extractMeta(result: PromiseSettledResult<SaleRadarMeta>): RadarMetaState | null {
  if (result.status !== 'fulfilled') return null;
  const value = result.value;
  if (!value.mode && typeof value.mock !== 'boolean') return null;
  return {
    mode: value.mode || 'unknown',
    mock: Boolean(value.mock),
    notice: value.notice ?? null,
    warning: value.warning ?? null,
  };
}

function isCleanActive(offer: SaleRadarOfferItem): boolean {
  return offer.verification_status === 'active' && !offer.is_flagged;
}

export default function SaleRadarPage({
  user,
  onNavigate,
}: {
  user: MeOut | null;
  onNavigate: (path: string) => void;
}) {
  const isAdmin = user?.role === 'admin' || user?.role === 'moderator';

  const [activeView, setActiveView] = useState<ActiveView>('deals');
  const [offers, setOffers] = useState<SaleRadarOfferItem[]>([]);
  const [brands, setBrands] = useState<SaleRadarBrand[]>([]);
  const [categories, setCategories] = useState<SaleRadarCategory[]>([]);
  const [summary, setSummary] = useState<SaleRadarSummary | null>(null);
  const [mapData, setMapData] = useState<SaleRadarMapReady | null>(null);
  const [meta, setMeta] = useState<RadarMetaState | null>(null);

  const [statusFilter, setStatusFilter] = useState<StatusFilter>('active_clean');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [brandFilter, setBrandFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('radar_score');

  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [scanNotice, setScanNotice] = useState<string | null>(null);
  const [scanPlan, setScanPlan] = useState<SaleRadarScanPlanOut | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);
  const [selectedOfferId, setSelectedOfferId] = useState<string | null>(null);

  const requestIdRef = useRef(0);

  const loadData = useCallback(async () => {
    const requestId = ++requestIdRef.current;
    setLoading(true);
    setError(null);

    try {
      const settled = await Promise.allSettled(
        [
          listSaleRadarOffers({ sort: sortBy, limit: 200 }),
          listSaleRadarBrands(),
          listSaleRadarCategories(),
          getSaleRadarSummary(),
          getSaleRadarMapReady(),
        ] as const
      );

      if (requestId !== requestIdRef.current) return;

      const [offersResult, brandsResult, categoriesResult, summaryResult, mapResult] = settled;
      const failures: string[] = [];

      if (offersResult.status === 'fulfilled') {
        setOffers(offersResult.value.offers ?? []);
      } else {
        failures.push(`Offers: ${rejectionMessage(offersResult.reason)}`);
      }

      if (brandsResult.status === 'fulfilled') {
        setBrands(brandsResult.value.brands ?? []);
      } else {
        failures.push(`Brands: ${rejectionMessage(brandsResult.reason)}`);
      }

      if (categoriesResult.status === 'fulfilled') {
        setCategories(categoriesResult.value.categories ?? []);
      } else {
        failures.push(`Categories: ${rejectionMessage(categoriesResult.reason)}`);
      }

      if (summaryResult.status === 'fulfilled') {
        setSummary(summaryResult.value);
      } else {
        failures.push(`Summary: ${rejectionMessage(summaryResult.reason)}`);
      }

      if (mapResult.status === 'fulfilled') {
        setMapData(mapResult.value);
      } else {
        failures.push(`Map: ${rejectionMessage(mapResult.reason)}`);
      }

      const firstMeta = [
        extractMeta(offersResult),
        extractMeta(summaryResult),
        extractMeta(brandsResult),
        extractMeta(categoriesResult),
        extractMeta(mapResult),
      ].find((candidate): candidate is RadarMetaState => candidate !== null);

      if (firstMeta) setMeta(firstMeta);

      if (failures.length > 0) {
        setError(failures.join(' · '));
      }
    } finally {
      if (requestId === requestIdRef.current) {
        setLoading(false);
      }
    }
  }, [sortBy]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const isMock = Boolean(meta?.mock || meta?.mode === 'mock');
  const isDisabled = meta?.mode === 'disabled';

  const handlePlanVerification = async () => {
    if (!isAdmin) {
      setError('Admin access is required to run a Sale Radar verification scan.');
      return;
    }
    setScanning(true);
    setScanError(null);
    setScanNotice(null);
    try {
      // Planning shows the exact scope and makes no outbound request.
      const plan = await planSaleRadarScan({ force_live: false });
      setScanPlan(plan);
    } catch (caught) {
      setScanError(caught instanceof Error ? caught.message : 'Could not plan the verification scan.');
    } finally {
      setScanning(false);
    }
  };

  const handleConfirmVerification = async () => {
    if (!scanPlan) return;
    setScanning(true);
    setScanError(null);
    try {
      const result = await runSaleRadarScan({
        force_live: false,
        product_ids: scanPlan.scope.selected_product_ids,
        limit: scanPlan.scope.limit,
        confirm: true,
        expected_products: scanPlan.scope.will_check,
        acknowledge_large_scan: scanPlan.scope.requires_large_confirmation,
      });
      const scan = result.scan;
      setScanNotice(
        scan?.summary ||
          `Verification pass finished with status: ${scan?.status || 'completed'}.`
      );
      setScanPlan(null);
      await loadData();
    } catch (caught) {
      setScanError(caught instanceof Error ? caught.message : 'Verification scan failed.');
    } finally {
      setScanning(false);
    }
  };

  const statusCounts = useMemo(() => {
    let activeClean = 0;
    let flagged = 0;
    let expiredOther = 0;
    for (const offer of offers) {
      if (isCleanActive(offer)) activeClean += 1;
      else if (offer.is_flagged) flagged += 1;
      else if (offer.verification_status !== 'active') expiredOther += 1;
    }
    return {
      active_clean: activeClean,
      all: offers.length,
      flagged,
      expired_other: expiredOther,
    };
  }, [offers]);

  const filteredOffers = useMemo(() => {
    return offers.filter((offer) => {
      if (statusFilter === 'active_clean') {
        if (!isCleanActive(offer)) return false;
      } else if (statusFilter === 'flagged') {
        if (!offer.is_flagged) return false;
      } else if (statusFilter === 'expired_other') {
        if (offer.is_flagged || offer.verification_status === 'active') return false;
      }

      if (categoryFilter !== 'all' && offer.category !== categoryFilter) return false;
      if (brandFilter !== 'all' && offer.brand_id !== brandFilter) return false;

      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase();
        const haystack = [
          offer.product_title,
          offer.brand_name,
          offer.category,
          offer.promo_code || '',
          offer.campaign_name || '',
        ]
          .join(' ')
          .toLowerCase();
        if (!haystack.includes(query)) return false;
      }

      return true;
    });
  }, [offers, statusFilter, categoryFilter, brandFilter, searchQuery]);

  const hasActiveFilters =
    statusFilter !== 'active_clean' ||
    categoryFilter !== 'all' ||
    brandFilter !== 'all' ||
    searchQuery.trim() !== '';

  const resetFilters = () => {
    setStatusFilter('all');
    setCategoryFilter('all');
    setBrandFilter('all');
    setSearchQuery('');
  };

  const views: Array<[ActiveView, string]> = [
    ['deals', isMock ? 'Demo Offer Board' : 'Verified Deals'],
    ['ledger', 'Price Ledger'],
    ['map', 'Deal Map'],
    ['api', 'API & Docs'],
  ];

  const modeChip = isMock
    ? meta?.mode === 'auto'
      ? 'AUTO FALLBACK · MOCK DATA'
      : 'MOCK MODE · DEMO DATA'
    : isDisabled
      ? 'SALE RADAR DISABLED'
      : meta?.mode === 'live'
        ? 'LIVE UPSTREAM'
        : meta?.mode
          ? meta.mode.toUpperCase()
          : 'SALE RADAR';

  const latestScanLabel = summary?.latest_scan?.finished_at
    ? formatDateTime(summary.latest_scan.finished_at)
    : null;

  return (
    <main className="page-shell inner-page sale-radar-page">
      {(isMock || isDisabled || (meta?.warning && !isMock)) && (
        <div className="sr-banners">
          {isMock && (
            <div className="sr-mode-banner" role="status">
              <span className="sr-mode-pill">Demo data</span>
              <div>
                <strong>Mock mode is showing bundled Sale Radar demonstration fixtures, not live UNFOUND offers.</strong>
                <p>
                  {meta?.notice ||
                    "These records come from Sale Radar's bundled demonstration catalogue and snapshots, not the live UNFOUND catalogue."}{' '}
                  Do not read them as genuine live deals.
                </p>
                {meta?.warning && (
                  <p className="sr-banner-warning">
                    Live service fallback: {meta.warning}
                  </p>
                )}
              </div>
            </div>
          )}

          {isDisabled && (
            <div className="sr-mode-banner sr-mode-banner-muted" role="status">
              <span className="sr-mode-pill">Disabled</span>
              <div>
                <strong>Sale Radar is disabled on this backend.</strong>
                <p>
                  Public endpoints return empty payloads and scan or inspect actions are unavailable until the
                  service is enabled.
                </p>
              </div>
            </div>
          )}

          {meta?.warning && !isMock && (
            <div className="sr-mode-banner sr-mode-banner-warning" role="status">
              <span className="sr-mode-pill">Warning</span>
              <div>
                <strong>Sale Radar returned a backend warning.</strong>
                <p>{meta.warning}</p>
              </div>
            </div>
          )}
        </div>
      )}

      <section className={`sr-hero${activeView === 'deals' ? '' : ' sr-hero-solo'}`}>
        <div className="sr-hero-copy">
          <div className="sr-hero-eyebrow">
            <span className="index-tag accent">SALE RADAR</span>
            <span className="index-tag">OFFICIAL-SOURCE PRICE INTELLIGENCE</span>
          </div>
          <h1>Sale Radar</h1>
          <KalamkariRule className="sr-hero-rule" />
          <p className="sr-hero-dek">
            Genuine discounts, verified against price history. Sale Radar tracks official storefronts of Indian
            independent ateliers in the UNFOUND catalogue, separating real seasonal markdowns from inflated
            compare-at anchors and stale strikethroughs.
          </p>

          <div className="sr-hero-meta">
            <span className={`sr-mode-chip${isMock ? ' sr-mode-chip-demo' : isDisabled ? ' sr-mode-chip-muted' : ''}`}>
              <span className="sr-mode-dot" aria-hidden="true" />
              {modeChip}
            </span>
            <span className="sr-hero-stamp">
              {latestScanLabel ? `Latest scan ${latestScanLabel}` : 'No verification scan recorded yet'}
            </span>
          </div>

          {isAdmin && (
            <div className="sr-hero-admin">
              <button
                type="button"
                onClick={() => void handlePlanVerification()}
                disabled={scanning}
                className="sr-button sr-button-primary"
              >
                <RefreshCw size={14} className={scanning ? 'sr-spin' : undefined} aria-hidden="true" />
                <span>
                  {scanning ? 'Verifying…' : isMock ? 'Run demo scan' : 'Verify offers'}
                </span>
              </button>
              <span className="sr-hero-admin-note">
                Editor action · runs through UNFOUND&apos;s authenticated admin endpoint
              </span>
            </div>
          )}

          {scanNotice && (
            <p className="sr-scan-note" role="status">
              {scanNotice}
            </p>
          )}
          {scanError && !scanPlan && (
            <p className="sr-scan-note" role="alert">
              {scanError}
            </p>
          )}
          {summary?.definitions && (
            <p className="sr-definition-note">
              Counts: active = {summary.definitions.active_verified_count}. Flagged = {summary.definitions.flagged_suspicious_count}. Expired = {summary.definitions.expired_count}. Unavailable = {summary.definitions.unavailable_count}. Timestamps use UTC.
            </p>
          )}

          <div className="sr-kpi-strip">
            <div>
              <span>{isMock ? 'Demo active' : 'Verified active'}</span>
              <b>{summary ? summary.active_verified_count : '—'}</b>
            </div>
            <div>
              <span>{isMock ? 'Demo avg. saving' : 'Avg. savings'}</span>
              <b>
                {summary && typeof summary.avg_verified_discount_pct === 'number'
                  ? `${summary.avg_verified_discount_pct}%`
                  : '—'}
              </b>
            </div>
            <div>
              <span>Traps flagged</span>
              <b>{summary ? summary.flagged_suspicious_count : '—'}</b>
            </div>
            <div>
              <span>Brands tracked</span>
              <b>{summary ? summary.brands_tracked : '—'}</b>
            </div>
          </div>
        </div>

        {activeView === 'deals' && (
          <div className="sr-hero-scope">
            <RadarScope
              offers={offers}
              isScanning={scanning}
              isMock={isMock}
              lastScanTime={summary?.latest_scan?.finished_at}
              onSelectOffer={(offer) => setSelectedOfferId(offer.offer_id)}
            />
          </div>
        )}
      </section>

      <div className="sr-view-bar">
        <nav className="sr-view-tabs" aria-label="Sale Radar views">
          {views.map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setActiveView(key)}
              className={activeView === key ? 'active' : ''}
            >
              {label}
            </button>
          ))}
        </nav>
        <span className="sr-view-note">
          {isMock ? 'Demonstration snapshot' : isDisabled ? 'Service disabled' : 'Official storefront links only'}
        </span>
      </div>

      {error && (
        <div className="sr-error-banner" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <div>
            <strong>Some Sale Radar data could not be refreshed.</strong>
            <p>{error}</p>
          </div>
          <button type="button" onClick={() => void loadData()} className="sr-button sr-button-ghost">
            Retry
          </button>
        </div>
      )}

      {activeView === 'deals' && (
        <section className="sr-deals-view" aria-label="Sale Radar offers">
          <div className="sr-toolbar">
            <div className="sr-status-tabs" role="group" aria-label="Filter by verification state">
              {(
                [
                  ['active_clean', isMock ? 'Active fixtures' : 'Verified Active'],
                  ['all', 'All Tracked'],
                  ['flagged', 'Flagged Traps'],
                  ['expired_other', 'Expired & Other'],
                ] as const
              ).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setStatusFilter(value)}
                  className={statusFilter === value ? 'active' : ''}
                >
                  {label}
                  <b>{statusCounts[value]}</b>
                </button>
              ))}
            </div>

            <div className="sr-filters">
              <div className="sr-search-field">
                <Search size={14} aria-hidden="true" />
                <label className="sr-sr-only" htmlFor="sr-offer-search">
                  Search tracked offers
                </label>
                <input
                  id="sr-offer-search"
                  type="search"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Search brand, product or code…"
                />
              </div>

              <label className="sr-select-field">
                <span className="sr-sr-only">Filter by category</span>
                <select
                  value={categoryFilter}
                  onChange={(event) => setCategoryFilter(event.target.value)}
                  aria-label="Filter by category"
                >
                  <option value="all">All Categories</option>
                  {categories.map((category) => (
                    <option key={category.name} value={category.name}>
                      {category.name} ({category.total_count})
                    </option>
                  ))}
                </select>
              </label>

              <label className="sr-select-field">
                <span className="sr-sr-only">Filter by brand</span>
                <select
                  value={brandFilter}
                  onChange={(event) => setBrandFilter(event.target.value)}
                  aria-label="Filter by brand"
                >
                  <option value="all">All Brands</option>
                  {brands.map((brand) => (
                    <option key={brand.brand_id} value={brand.brand_id}>
                      {brand.name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="sr-select-field">
                <span className="sr-sr-only">Sort offers</span>
                <select
                  value={sortBy}
                  onChange={(event) => setSortBy(event.target.value)}
                  aria-label="Sort offers"
                >
                  <option value="radar_score">Sort: Radar Rank</option>
                  <option value="discount">Sort: Highest Discount</option>
                  <option value="price_asc">Sort: Lowest Price</option>
                  <option value="recent">Sort: Recently Verified</option>
                </select>
              </label>
            </div>
          </div>

          <div className="section-heading sr-grid-heading">
            <span>{isMock ? 'Mock demonstration records' : 'Official-source offers'}</span>
            <span>
              {filteredOffers.length} of {offers.length} shown
            </span>
          </div>

          {loading && offers.length === 0 ? (
            <div className="sr-deal-grid" aria-busy="true">
              {[1, 2, 3, 4, 5, 6].map((item) => (
                <div key={item} className="sr-skeleton-card">
                  <div className="sr-skeleton-media" />
                  <div className="sr-skeleton-body">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              ))}
            </div>
          ) : offers.length === 0 ? (
            <div className="sr-panel sr-empty-panel">
              <span className="index-tag accent">{isMock ? 'DEMO DATA' : 'NO OFFERS'}</span>
              <p>{isMock ? 'No demonstration offers are available.' : 'No Sale Radar offers are being tracked yet.'}</p>
              <small>
                {isDisabled
                  ? 'Sale Radar is disabled on this backend, so public offer endpoints return empty data.'
                  : isMock
                    ? 'The bundled mock engine did not return any offer fixtures.'
                    : 'Once verified official-store offers are scanned, they will appear here. No synthetic offers are inserted.'}
              </small>
            </div>
          ) : filteredOffers.length === 0 ? (
            <div className="sr-panel sr-empty-panel">
              <span className="index-tag accent">NO MATCHES</span>
              <p>No offers match this view.</p>
              <small>
                {statusFilter === 'active_clean'
                  ? 'No clean active offers match the current filters. Flagged and inactive records are kept in the other tabs.'
                  : 'Try clearing the search, category or brand filter to see more tracked records.'}
              </small>
              {hasActiveFilters && (
                <button type="button" onClick={resetFilters} className="sr-button sr-button-ghost">
                  Reset filters
                </button>
              )}
            </div>
          ) : (
            <div className="sr-deal-grid">
              {filteredOffers.map((offer) => (
                <DealCard
                  key={offer.offer_id}
                  offer={offer}
                  isMock={isMock}
                  onInspect={(item) => setSelectedOfferId(item.offer_id)}
                />
              ))}
            </div>
          )}

          {loading && offers.length > 0 && (
            <p className="sr-refreshing-note" role="status">
              Refreshing tracked offers…
            </p>
          )}
        </section>
      )}

      {activeView === 'ledger' && (
        <PriceLedgerAndInspector
          offers={offers}
          onInspectOffer={(offer) => setSelectedOfferId(offer.offer_id)}
          isAdmin={isAdmin}
          isSignedIn={Boolean(user)}
          isMock={isMock}
          loading={loading}
          onSignIn={() => onNavigate('/auth')}
        />
      )}

      {activeView === 'map' && (
        <DealMapMatrix mapData={mapData} isMock={isMock} loading={loading} />
      )}

      {activeView === 'api' && <ApiDocsPanel isMock={isMock} isAdmin={isAdmin} />}

      <footer className="sr-footer-note">
        <span>UNFOUND Sale Radar</span>
        <span>Official-source discount verification · Zero checkout lock-in · Direct links to brand storefronts</span>
      </footer>

      {scanPlan && (
        <div className="modal-backdrop" onMouseDown={() => !scanning && setScanPlan(null)}>
          <div
            className="search-modal sr-scan-dialog"
            role="dialog"
            aria-modal="true"
            aria-label="Confirm verification scan scope"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <div className="modal-head">
              <span className="index-tag accent">CONFIRM SCAN SCOPE</span>
              <button type="button" onClick={() => setScanPlan(null)} aria-label="Close scan confirmation" disabled={scanning}>×</button>
            </div>
            <div className="sr-scan-dialog-body">
              <p>
                This scan will check <b>{scanPlan.scope.will_check}</b> published product{scanPlan.scope.will_check === 1 ? '' : 's'} selected from the catalogue.
                The scope matches <b>{scanPlan.scope.matched_products}</b> of <b>{scanPlan.scope.total_catalogue_products}</b> eligible products.
              </p>
              <p className="admin-note">
                Mode: {scanPlan.mode || 'manual'} · Limit {scanPlan.scope.limit} · Default {scanPlan.scope.default_limit} · Max {scanPlan.scope.max_limit}
              </p>
              {scanPlan.scope.requires_large_confirmation && (
                <p className="form-error">
                  This is larger than the conservative threshold of {scanPlan.scope.confirm_threshold} products. Confirming below acknowledges this larger scan.
                </p>
              )}
              {scanPlan.scope.is_full_catalogue && (
                <p className="form-error">This covers the full eligible catalogue. Full scans must always be confirmed explicitly.</p>
              )}
              {scanPlan.scope.sample.length > 0 && (
                <ul className="sr-scan-sample">
                  {scanPlan.scope.sample.map((item) => (
                    <li key={item.product_id}>{item.name} <small>— {item.brand_name}</small></li>
                  ))}
                </ul>
              )}
              {scanPlan.scope.sample.length < scanPlan.scope.will_check && (
                <p className="admin-note">Showing the first {scanPlan.scope.sample.length} of {scanPlan.scope.will_check}.</p>
              )}
              {scanError && <p className="form-error" role="alert">{scanError}</p>}
              <div className="detail-actions">
                <button type="button" className="solid-button" onClick={() => void handleConfirmVerification()} disabled={scanning || scanPlan.scope.will_check === 0}>
                  {scanning ? 'Verifying…' : `Confirm and verify ${scanPlan.scope.will_check} product${scanPlan.scope.will_check === 1 ? '' : 's'}`}
                </button>
                <button type="button" className="text-link" onClick={() => setScanPlan(null)} disabled={scanning}>Cancel</button>
              </div>
            </div>
          </div>
        </div>
      )}

      <OfferDetailDrawer offerId={selectedOfferId} onClose={() => setSelectedOfferId(null)} isAdmin={isAdmin} isMock={isMock} />
    </main>
  );
}

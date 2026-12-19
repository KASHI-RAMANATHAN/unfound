import { useCallback, useEffect, useMemo, useState } from 'react';
import { RefreshCw, Search } from 'lucide-react';
import { radarApi } from './api/client';
import { ApiDocsPanel } from './components/ApiDocsPanel';
import { DealCard } from './components/DealCard';
import { DealMapMatrix } from './components/DealMapMatrix';
import { OfferDetailDrawer } from './components/OfferDetailDrawer';
import { PriceLedgerAndInspector } from './components/PriceLedgerAndInspector';
import { RadarScope } from './components/RadarScope';
import type {
  BrandItem,
  CategoryItem,
  MapReadyResponse,
  OfferItem,
  RadarSummary,
} from './types/radar';

type ActiveView = 'deals' | 'ledger' | 'map' | 'api';
type StatusFilter = 'active_clean' | 'all' | 'flagged' | 'expired_other';

export default function App() {
  const [activeView, setActiveView] = useState<ActiveView>('deals');
  const [offers, setOffers] = useState<OfferItem[]>([]);
  const [brands, setBrands] = useState<BrandItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [summary, setSummary] = useState<RadarSummary | null>(null);
  const [mapData, setMapData] = useState<MapReadyResponse | null>(null);

  const [statusFilter, setStatusFilter] = useState<StatusFilter>('active_clean');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [brandFilter, setBrandFilter] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [sortBy, setSortBy] = useState<string>('radar_score');

  const [loading, setLoading] = useState<boolean>(true);
  const [scanning, setScanning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedOfferId, setSelectedOfferId] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [offersRes, brandsRes, catsRes, sumRes, mapRes] = await Promise.all([
        radarApi.listOffers({ sort: sortBy }),
        radarApi.listBrands(),
        radarApi.listCategories(),
        radarApi.getSummary(),
        radarApi.getMapReady(),
      ]);
      setOffers(offersRes.offers);
      setBrands(brandsRes.brands);
      setCategories(catsRes.categories);
      setSummary(sumRes);
      setMapData(mapRes);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to reach UNFOUND Sale Radar Python backend.'
      );
    } finally {
      setLoading(false);
    }
  }, [sortBy]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRunVerification = async () => {
    setScanning(true);
    setError(null);
    try {
      await radarApi.runScan(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification scan failed.');
    } finally {
      setScanning(false);
    }
  };

  const filteredOffers = useMemo(() => {
    return offers.filter((offer) => {
      if (statusFilter === 'active_clean') {
        if (offer.verification_status !== 'active' || offer.is_flagged) return false;
      } else if (statusFilter === 'flagged') {
        if (!offer.is_flagged) return false;
      } else if (statusFilter === 'expired_other') {
        if (offer.verification_status === 'active' && !offer.is_flagged) return false;
      }

      if (categoryFilter !== 'all' && offer.category !== categoryFilter) return false;
      if (brandFilter !== 'all' && offer.brand_id !== brandFilter) return false;

      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const hay = `${offer.product_title} ${offer.brand_name} ${offer.category} ${offer.promo_code || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }

      return true;
    });
  }, [offers, statusFilter, categoryFilter, brandFilter, searchQuery]);

  return (
    <div className="min-h-screen bg-[#090B10] text-[#F4F1EA]">
      {/* Top Bar Contract: strictly 3 zones separated by gap-8 */}
      <header className="sticky top-0 z-40 border-b border-white/10 bg-[#090B10]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1320px] items-center justify-between gap-8 px-6 py-4">
          {/* Zone 1: Single text element wordmark */}
          <button
            type="button"
            onClick={() => setActiveView('deals')}
            className="font-display text-xl tracking-tight text-[#F4F1EA] whitespace-nowrap shrink-0 text-left"
          >
            UNFOUND Sale Radar
          </button>

          {/* Zone 2: 4 concise single-line nav links */}
          <nav
            aria-label="Primary navigation"
            className="hidden md:flex items-center gap-6 text-sm font-medium text-[#A3A8B8]"
          >
            <button
              type="button"
              onClick={() => setActiveView('deals')}
              className={`transition-colors whitespace-nowrap shrink-0 ${
                activeView === 'deals'
                  ? 'text-[#F4F1EA] underline decoration-[#E24A2B] decoration-2 underline-offset-8'
                  : 'hover:text-[#F4F1EA]'
              }`}
            >
              Verified Deals
            </button>
            <button
              type="button"
              onClick={() => setActiveView('ledger')}
              className={`transition-colors whitespace-nowrap shrink-0 ${
                activeView === 'ledger'
                  ? 'text-[#F4F1EA] underline decoration-[#E24A2B] decoration-2 underline-offset-8'
                  : 'hover:text-[#F4F1EA]'
              }`}
            >
              Price Ledger
            </button>
            <button
              type="button"
              onClick={() => setActiveView('map')}
              className={`transition-colors whitespace-nowrap shrink-0 ${
                activeView === 'map'
                  ? 'text-[#F4F1EA] underline decoration-[#E24A2B] decoration-2 underline-offset-8'
                  : 'hover:text-[#F4F1EA]'
              }`}
            >
              Deal Map
            </button>
            <button
              type="button"
              onClick={() => setActiveView('api')}
              className={`transition-colors whitespace-nowrap shrink-0 ${
                activeView === 'api'
                  ? 'text-[#F4F1EA] underline decoration-[#E24A2B] decoration-2 underline-offset-8'
                  : 'hover:text-[#F4F1EA]'
              }`}
            >
              API &amp; Docs
            </button>
          </nav>

          {/* Zone 3: 1 primary CTA */}
          <div className="flex items-center shrink-0">
            <button
              type="button"
              onClick={() => void handleRunVerification()}
              disabled={scanning}
              className="inline-flex items-center gap-2 rounded-lg bg-[#E24A2B] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#C93E21] disabled:opacity-60 whitespace-nowrap shrink-0"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${scanning ? 'animate-spin' : ''}`} />
              <span>{scanning ? 'Verifying...' : 'Verify Offers'}</span>
            </button>
          </div>
        </div>

        {/* Mobile View Switcher (keeps top bar clean on desktop while accessible on small screens) */}
        <div className="flex items-center gap-4 overflow-x-auto border-t border-white/6 px-6 py-2 md:hidden">
          {(
            [
              ['deals', 'Verified Deals'],
              ['ledger', 'Price Ledger'],
              ['map', 'Deal Map'],
              ['api', 'API & Docs'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setActiveView(key)}
              className={`text-xs font-medium whitespace-nowrap shrink-0 ${
                activeView === key ? 'text-[#EFA026]' : 'text-[#A3A8B8]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      <main className="mx-auto max-w-[1320px] space-y-10 px-6 py-8">
        {error && (
          <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-5 py-4 text-sm text-red-200">
            {error}
          </div>
        )}

        {activeView === 'deals' && (
          <>
            {/* Hero Split: Editorial Thesis + Verified Radar Scope */}
            <section className="grid grid-cols-1 items-stretch gap-8 lg:grid-cols-12">
              <div className="flex flex-col justify-between rounded-xl border border-white/10 bg-[#101420] p-7 lg:col-span-6">
                <div>
                  <p className="text-xs font-medium tracking-wide text-[#EFA026]">
                    Indian Independent Brand Price Intelligence
                  </p>
                  <h1 className="mt-3 font-display text-4xl font-normal leading-[1.12] tracking-tight text-[#F4F1EA] sm:text-5xl text-balance">
                    Genuine discounts, verified against price history.
                  </h1>
                  <p className="mt-4 max-w-xl text-base leading-relaxed text-[#A3A8B8]">
                    Sale Radar tracks official storefronts of verified Indian ateliers from the UNFOUND catalog—separating authentic seasonal markdowns from inflated compare-at anchors and stale strikethroughs.
                  </p>
                </div>

                {/* 4-column tabular KPI strip */}
                <div className="mt-8 grid grid-cols-2 gap-4 border-t border-white/10 pt-6 sm:grid-cols-4">
                  <div>
                    <p className="text-xs text-[#7B8296]">Verified Active</p>
                    <p className="mt-1 font-mono text-2xl font-medium tabular-nums text-[#F4F1EA]">
                      {summary ? summary.active_verified_count : '—'}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-[#7B8296]">Avg. Savings</p>
                    <p className="mt-1 font-mono text-2xl font-medium tabular-nums text-[#EFA026]">
                      {summary ? `${summary.avg_verified_discount_pct}%` : '—'}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-[#7B8296]">Traps Flagged</p>
                    <p className="mt-1 font-mono text-2xl font-medium tabular-nums text-[#E24A2B]">
                      {summary ? summary.flagged_suspicious_count : '—'}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-[#7B8296]">Brands Tracked</p>
                    <p className="mt-1 font-mono text-2xl font-medium tabular-nums text-[#F4F1EA]">
                      {summary ? summary.brands_tracked : '—'}
                    </p>
                  </div>
                </div>
              </div>

              <div className="lg:col-span-6">
                <RadarScope
                  offers={offers}
                  isScanning={scanning}
                  lastScanTime={summary?.latest_scan?.finished_at}
                  onSelectOffer={(offer) => setSelectedOfferId(offer.offer_id)}
                />
              </div>
            </section>

            {/* Filter & Search Toolbar */}
            <section aria-label="Offer filters" className="space-y-4">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                {/* Segmented verification filter buttons */}
                <div className="inline-flex flex-wrap items-center gap-1 rounded-lg border border-white/10 bg-[#121621] p-1">
                  {(
                    [
                      ['active_clean', 'Verified Active'],
                      ['all', 'All Tracked'],
                      ['flagged', 'Flagged Traps'],
                      ['expired_other', 'Expired & Other'],
                    ] as const
                  ).map(([val, label]) => (
                    <button
                      key={val}
                      type="button"
                      onClick={() => setStatusFilter(val)}
                      className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                        statusFilter === val
                          ? 'bg-[#1D2436] text-[#F4F1EA]'
                          : 'text-[#A3A8B8] hover:text-[#F4F1EA]'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {/* Category, Brand, Search, Sort controls */}
                <div className="flex flex-wrap items-center gap-3">
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#7B8296]" />
                    <input
                      type="search"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search brand, product, code..."
                      aria-label="Search verified offers"
                      className="w-56 rounded-lg border border-white/10 bg-[#121621] py-2 pl-9 pr-3 text-xs text-[#F4F1EA] placeholder:text-[#7B8296] focus:border-[#4F6DF5] focus:outline-none"
                    />
                  </div>

                  <select
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                    aria-label="Filter by category"
                    className="rounded-lg border border-white/10 bg-[#121621] px-3 py-2 text-xs text-[#F4F1EA] focus:border-[#4F6DF5] focus:outline-none"
                  >
                    <option value="all">All Categories</option>
                    {categories.map((cat) => (
                      <option key={cat.name} value={cat.name}>
                        {cat.name} ({cat.total_count})
                      </option>
                    ))}
                  </select>

                  <select
                    value={brandFilter}
                    onChange={(e) => setBrandFilter(e.target.value)}
                    aria-label="Filter by brand"
                    className="rounded-lg border border-white/10 bg-[#121621] px-3 py-2 text-xs text-[#F4F1EA] focus:border-[#4F6DF5] focus:outline-none"
                  >
                    <option value="all">All Brands</option>
                    {brands.map((b) => (
                      <option key={b.brand_id} value={b.brand_id}>
                        {b.name}
                      </option>
                    ))}
                  </select>

                  <select
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value)}
                    aria-label="Sort offers"
                    className="rounded-lg border border-white/10 bg-[#121621] px-3 py-2 text-xs text-[#F4F1EA] focus:border-[#4F6DF5] focus:outline-none"
                  >
                    <option value="radar_score">Sort: Radar Rank</option>
                    <option value="discount">Sort: Highest Discount</option>
                    <option value="price_asc">Sort: Lowest Price</option>
                    <option value="recent">Sort: Recently Verified</option>
                  </select>
                </div>
              </div>

              {/* Deals Grid */}
              {loading ? (
                <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
                  {[1, 2, 3].map((n) => (
                    <div
                      key={n}
                      className="h-96 animate-pulse rounded-xl border border-white/8 bg-[#121621]"
                    />
                  ))}
                </div>
              ) : filteredOffers.length === 0 ? (
                <div className="rounded-xl border border-white/10 bg-[#121621] p-12 text-center">
                  <p className="font-display text-xl text-[#F4F1EA]">
                    No offers match your current filter.
                  </p>
                  <p className="mt-1 text-sm text-[#A3A8B8]">
                    Try switching to &ldquo;All Tracked&rdquo; or clearing the category and search filters.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setStatusFilter('all');
                      setCategoryFilter('all');
                      setBrandFilter('all');
                      setSearchQuery('');
                    }}
                    className="mt-4 rounded-lg border border-white/14 bg-[#171C29] px-4 py-2 text-xs font-medium text-[#F4F1EA] hover:border-white/25"
                  >
                    Reset Filters
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
                  {filteredOffers.map((offer) => (
                    <DealCard
                      key={offer.offer_id}
                      offer={offer}
                      onInspect={(item) => setSelectedOfferId(item.offer_id)}
                    />
                  ))}
                </div>
              )}
            </section>
          </>
        )}

        {activeView === 'ledger' && (
          <PriceLedgerAndInspector
            offers={offers}
            onInspectOffer={(offer) => setSelectedOfferId(offer.offer_id)}
          />
        )}

        {activeView === 'map' && <DealMapMatrix mapData={mapData} />}

        {activeView === 'api' && <ApiDocsPanel />}
      </main>

      <footer className="mt-14 border-t border-white/8 py-8">
        <div className="mx-auto flex max-w-[1320px] flex-col items-start justify-between gap-4 px-6 text-xs text-[#7B8296] sm:flex-row sm:items-center">
          <p>UNFOUND Sale Radar · Official-source discount verification for Indian independent brands</p>
          <p>Zero checkout lock-in · Direct links to verified brand storefronts</p>
        </div>
      </footer>

      <OfferDetailDrawer
        offerId={selectedOfferId}
        onClose={() => setSelectedOfferId(null)}
        onUpdated={() => void loadData()}
      />
    </div>
  );
}

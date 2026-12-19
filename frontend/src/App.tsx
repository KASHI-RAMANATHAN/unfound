import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from 'react';
import {
  ArrowRight,
  ArrowUpRight,
  Bookmark,
  Check,
  Command,
  Menu,
  Search,
  SlidersHorizontal,
  User as UserIcon,
  X,
} from 'lucide-react';
import { type ArchiveItem } from '@/data/fixtures';
import {
  KalamkariRule,
  KalamkariVine,
  LotusMark,
  MuralBloom,
  MuralCorner,
} from './components/HomeOrnaments';
import { ArchiveSearchBar } from './components/ArchiveSearchBar';
import {
  ART_STUDIO_SLUGS,
  DISCOVERY_CATEGORIES,
  EXCLUDED_DISCOVERY_CATEGORIES,
  getDiscoveryCategory,
  isExcludedFromDiscovery,
  itemsForCategory,
  localSearchMatches,
  SEARCH_SUGGESTIONS,
  synonymHint,
} from '@/data/categories';
import {
  AUTH_EXPIRED_EVENT,
  brandToItem,
  cityCode,
  createSubmission,
  eventToItem,
  getBrandById,
  getBrandBySlug,
  getBrandProducts,
  getBrands,
  getCategoryCounts,
  getEventBySlug,
  getEvents,
  getMe,
  getProductById,
  getProducts,
  getPublicCollections,
  getStoredToken,
  listSaves,
  login,
  logout,
  productToItem,
  register,
  safeExternalUrl,
  saveItem,
  searchCatalogue,
  searchHitToItem,
  unsaveItem,
  type BrandOut,
  type MeOut,
} from '@/lib/api';
import PhotoCheckAdminPage from '@/pages/PhotoCheckAdmin';
import ResearchAdminPage from '@/pages/ResearchAdmin';
import SaleRadarPage from '@/pages/SaleRadar';

const routeFor = (item: ArchiveItem) => `/${item.type}s/${item.id}`;

/** Catalogue prices are stored as major-unit numbers with a currency code. */
function formatPrice(item: ArchiveItem): string | null {
  if (item.price == null) return null;
  const amount = item.price.toLocaleString('en-IN');
  const currency = (item.currency || '').toUpperCase();
  if (currency === 'INR') return `₹${amount}`;
  // Never label USD or an unknown currency as INR.
  if (/^[A-Z]{3}$/.test(currency)) return `${currency} ${amount}`;
  return amount;
}

function hostLabel(url: string | undefined): string | null {
  const safe = safeExternalUrl(url);
  if (!safe) return null;
  try {
    return new URL(safe).hostname.replace(/^www\./, '');
  } catch {
    return null;
  }
}

/** Keyboard and screen-reader support for editorial cards that navigate. */
function clickableLink(path: string, onNavigate: (path: string) => void) {
  return {
    role: 'link' as const,
    tabIndex: 0,
    onClick: () => onNavigate(path),
    onKeyDown: (event: ReactKeyboardEvent<HTMLElement>) => {
      if (event.target !== event.currentTarget) return;
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        onNavigate(path);
      }
    },
  };
}

/**
 * Solid-colour typographic covers for collections/editorial pieces.
 * No stock or borrowed photography is used for article covers; the visual
 * graphics engine integrates separately later.
 */
const COLLECTION_COLOURS = ['#8c2b12', '#2c3a63', '#7a4a12', '#3d1f4e', '#14532d', '#6b2418'];

function collectionColour(seed: string): string {
  let hash = 0;
  for (let i = 0; i < seed.length; i++) hash = ((hash << 5) - hash + seed.charCodeAt(i)) | 0;
  return COLLECTION_COLOURS[Math.abs(hash) % COLLECTION_COLOURS.length];
}

function TypographicCover({
  title,
  kicker,
  className = '',
  seed,
}: {
  title: string;
  kicker?: string;
  className?: string;
  seed?: string;
}) {
  return (
    <figure className={`collection-cover ${className}`} style={{ background: collectionColour(seed ?? title) }}>
      <span className="collection-cover-kicker">{kicker ?? 'UNFOUND EDIT'}</span>
      <span className="collection-cover-title">{title}</span>
      <KalamkariRule className="collection-cover-rule" />
    </figure>
  );
}

function useSavedArchive(user: MeOut | null, allItems: ArchiveItem[], catalogueReady: boolean) {
  const [savedIds, setSavedIds] = useState<string[]>(() => {
    try {
      return JSON.parse(localStorage.getItem('unfound-saved') ?? '[]') as string[];
    } catch {
      return [];
    }
  });
  const syncedUserRef = useRef<string | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem('unfound-saved', JSON.stringify(savedIds));
    } catch {
      // ignore storage errors
    }
  }, [savedIds]);

  // Synchronise local saves with the account when signed in. Anonymous saves
  // stay local. Missing catalogue records are kept by id until they load.
  useEffect(() => {
    if (!user) {
      syncedUserRef.current = null;
      return;
    }
    if (!catalogueReady || syncedUserRef.current === user.id) return;
    syncedUserRef.current = user.id;
    let cancelled = false;
    const run = async () => {
      try {
        const localSnapshot = savedIds;
        const localItems = allItems.filter(
          (item) => localSnapshot.includes(item.id) && item.uuid && (item.type === 'brand' || item.type === 'product' || item.type === 'event')
        );
        const existing = await listSaves();
        const existingIds = new Set(existing.map((save) => save.entity_id));
        for (const item of localItems) {
          if (item.uuid && !existingIds.has(item.uuid)) {
            await saveItem(item.type as 'brand' | 'product' | 'event', item.uuid).catch(() => undefined);
          }
        }
        const serverSaves = await listSaves();
        const mapped = serverSaves.map((save) => {
          const match = allItems.find((item) => item.uuid === save.entity_id);
          return match ? match.id : save.entity_id;
        });
        const unresolvedLocal = localSnapshot.filter((id) => !allItems.some((item) => item.id === id));
        if (!cancelled) {
          setSavedIds((current) => Array.from(new Set([...current.filter((id) => unresolvedLocal.includes(id)), ...mapped])));
        }
      } catch {
        // Offline or server error: keep the local list.
      }
    };
    void run();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, catalogueReady, allItems]);

  const toggleSaved = (id: string, item?: ArchiveItem) => {
    const isCurrentlySaved = savedIds.includes(id) || (item?.uuid ? savedIds.includes(item.uuid) : false);
    setSavedIds((current) =>
      isCurrentlySaved ? current.filter((savedId) => savedId !== id && savedId !== item?.uuid) : [...current, id]
    );
    if (user && item?.uuid && (item.type === 'brand' || item.type === 'product' || item.type === 'event')) {
      if (isCurrentlySaved) {
        void unsaveItem(item.type, item.uuid).catch(() => undefined);
      } else {
        void saveItem(item.type, item.uuid).catch(() => undefined);
      }
    }
  };

  const isSaved = (item: Pick<ArchiveItem, 'id' | 'uuid'>) =>
    savedIds.includes(item.id) || (item.uuid ? savedIds.includes(item.uuid) : false);

  return { savedIds, toggleSaved, isSaved };
}

function IndexTag({ children, accent = false }: { children: ReactNode; accent?: boolean }) {
  return <span className={`index-tag${accent ? ' accent' : ''}`}>{children}</span>;
}

function ImageFrame({ src, alt, className = '', label }: { src: string; alt: string; className?: string; label?: string }) {
  const fallbackPrefix = '__FALLBACK__';

  if (!src) {
    return (
      <figure className={`image-frame ${className}`}>
        <div style={{ width: '100%', height: '100%', minHeight: 120, background: 'var(--panel)' }} aria-label={alt} />
        {label && <figcaption>{label}</figcaption>}
      </figure>
    );
  }

  if (src.startsWith(fallbackPrefix)) {
    const inner = src.substring(fallbackPrefix.length);
    const doubleUnderscoreIdx = inner.indexOf('__');
    if (doubleUnderscoreIdx >= 0) {
      const colour = inner.substring(0, doubleUnderscoreIdx);
      const fallbackId = inner.substring(doubleUnderscoreIdx + 2).replace(/__$/, '');
      return (
        <figure className={`image-frame ${className}`}>
          <div
            style={{
              width: '100%',
              height: '100%',
              minHeight: 120,
              background: colour,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 6,
              color: 'rgba(242, 240, 236, 0.42)',
              fontSize: 10,
              letterSpacing: '0.13em',
              textTransform: 'uppercase',
            }}
            aria-label={alt}
          >
            <span>{fallbackId}</span>
          </div>
          {label && <figcaption>{label}</figcaption>}
        </figure>
      );
    }
  }

  return (
    <figure className={`image-frame ${className}`}>
      <img src={src} alt={alt} loading="lazy" />
      {label && <figcaption>{label}</figcaption>}
    </figure>
  );
}

function SaveButton({ saved, onClick, label = 'Save to archive' }: { saved: boolean; onClick: () => void; label?: string }) {
  return (
    <button
      className={`save-button${saved ? ' is-saved' : ''}`}
      onClick={(event) => {
        event.stopPropagation();
        onClick();
      }}
      aria-label={saved ? 'Remove from archive' : label}
      title={saved ? 'Remove from archive' : label}
    >
      <Bookmark size={15} strokeWidth={1.5} fill={saved ? 'currentColor' : 'none'} />
      <span>{saved ? 'Saved' : 'Save'}</span>
    </button>
  );
}

function Masthead({
  path,
  savedCount,
  liveCount,
  user,
  onNavigate,
  onSearch,
  onSaved,
  searchTriggerRef,
  savedTriggerRef,
}: {
  path: string;
  savedCount: number;
  liveCount: number;
  user: MeOut | null;
  onNavigate: (path: string) => void;
  onSearch: () => void;
  onSaved: () => void;
    searchTriggerRef?: React.RefObject<HTMLButtonElement>;
  savedTriggerRef?: React.RefObject<HTMLButtonElement>;
}) {
  const isAdmin = user?.role === 'admin' || user?.role === 'moderator';
  const navItems = [
    { label: 'Home', path: '/' },
    { label: 'Discover', path: '/discover' },
    { label: 'Brands', path: '/brands' },
    { label: 'Products', path: '/products' },
    { label: 'What’s happening', path: '/events' },
    { label: 'Collections', path: '/collections' },
    { label: 'Categories', path: '/categories' },
    { label: 'Art', path: '/art' },
    { label: 'Sale Radar', path: '/sale-radar' },
    ...(isAdmin ? [
      { label: 'Research', path: '/admin/research' },
      { label: 'Photo Check', path: '/admin/photo-check' },
    ] : []),
  ];
  const activePath = path.startsWith('/admin/photo-check')
    ? '/admin/photo-check'
    : path.startsWith('/admin') ? '/admin/research' : `/${path.split('/')[1] ?? ''}`;

  return (
    <header className="masthead">
      <div className="masthead-top">
        <button className="wordmark" onClick={() => onNavigate('/')} aria-label="Go to home">UNFOUND</button>
        <div className="edition-note">VOL. 01 <span>/</span> INDIA INDEPENDENT ARCHIVE</div>
        <div className="masthead-actions">
          <button
            className="header-action"
            onClick={onSearch}
            ref={searchTriggerRef}
            aria-label="Search the archive"
          >
            <Search size={14} /> <span>Search</span> <kbd><Command size={10} />K</kbd>
          </button>
          <button
            className="header-action saved-link"
            onClick={onSaved}
            ref={savedTriggerRef}
            aria-label={`Saved${savedCount > 0 ? ` (${String(savedCount).padStart(2, '0')})` : ''}`}
          >
            <Bookmark size={14} /> <span>Saved ({String(savedCount).padStart(2, '0')})</span>
          </button>
          <button
            className="header-action"
            onClick={() => onNavigate('/auth')}
            aria-label={user ? `Account: ${user.display_name}` : 'Sign in to the archive'}
          >
            <UserIcon size={14} /> <span>{user ? user.display_name : 'Sign in'}</span>
          </button>
        </div>
      </div>
      <div className="masthead-bottom">
        <nav className="desktop-nav" aria-label="Main navigation">
          {navItems.map((item) => (
            <button
              key={item.path}
              className={activePath === item.path ? 'active' : ''}
              onClick={() => onNavigate(item.path)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <ArchiveSearchBar variant="nav" onNavigate={onNavigate} />
        <div className="live-marker">
          <span /> Now indexing <b>{String(liveCount).padStart(2, '0')}</b> archive records
        </div>
      </div>
    </header>
  );
}

function PageIntro({
  index,
  eyebrow,
  title,
  body,
  action,
  onAction,
}: {
  index: string;
  eyebrow: string;
  title: string;
  body?: string;
  action?: string;
  onAction?: () => void;
}) {
  return (
    <div className="page-intro">
      <div className="intro-index"><IndexTag accent>{index}</IndexTag></div>
      <div className="intro-copy">
        <IndexTag>{eyebrow}</IndexTag>
        <h1>{title}</h1>
        <KalamkariRule className="intro-rule" />
        {body && <p>{body}</p>}
      </div>
      {action && onAction && (
        <button className="text-link intro-action" onClick={onAction}>
          {action} <ArrowRight size={15} />
        </button>
      )}
    </div>
  );
}

function HomePage({
  brands,
  products,
  events,
  collections,
  onNavigate,
}: {
  brands: ArchiveItem[];
  products: ArchiveItem[];
  events: ArchiveItem[];
  collections: ArchiveItem[];
  onNavigate: (path: string) => void;
}) {
  // Track the element that opened a modal so focus can return on close.
  const modalTriggerRef = useRef<HTMLElement | null>(null);
  // Jewellery/Makeup houses never feature on the homepage.
  const featuredBrands = brands.filter((b) => !isExcludedFromDiscovery(b, brands));
  const featuredProducts = products.filter((p) => !isExcludedFromDiscovery(p, brands));
  // Editorial slots are picked by brand, not array order, so the homepage
  // always shows the intended photograph in each position.
  const bySlug = (slug: string) => featuredBrands.find((b) => b.id === slug);
  const leadBrand = bySlug('11-11-eleven-eleven-ind') ?? featuredBrands[0];
  const secondBrand = bySlug('almost-gods') ?? featuredBrands[1] ?? featuredBrands[0];
  // Cover collage: BluOrng takes the large hero; the Aathmakala painting takes
  // the small object slot (where the attar still life used to sit).
  const coverStory = bySlug('bluorng') ?? featuredBrands[2] ?? featuredBrands[0];
  const coverStudio = bySlug('almost-gods') ?? featuredBrands[3] ?? featuredBrands[1] ?? featuredBrands[0];
  const coverObject =
    bySlug('aathmakala-foundation') ?? featuredBrands[4] ?? featuredBrands[2] ?? featuredBrands[0];
  // The index profile card uses an official Almost Gods product photograph,
  // so the brand hero in the cover tall slot is not repeated.
  const secondBrandProduct = featuredProducts.find(
    (p) => p.brandSlug === 'almost-gods' && p.image && !p.image.startsWith('__FALLBACK__')
  );
  const coverFallback = coverStory?.image || featuredProducts.find((p) => p.image)?.image || '';

  return (
    <>
      <main className="home-art">
        <section className="cover-hero page-shell">
          <KalamkariVine className="hero-vine" />
          <MuralBloom className="hero-bloom" />
          <div className="cover-copy">
            <IndexTag>ISSUE 01 / DECEMBER 2026</IndexTag>
            <h1>Not everything <em>worth finding</em> is easy to find.</h1>
            <KalamkariRule className="hero-rule" />
            <p className="cover-dek">
              An independent index of Indian labels, objects, people, places, and the things that make a city feel like itself.
            </p>
            <button className="text-link" onClick={() => onNavigate('/discover')}>
              Start with the index <ArrowRight size={15} />
            </button>
            <div className="cover-footnote">
              <span>01</span>
              <span>INDEPENDENT<br />DISCOVERY PLATFORM</span>
              <span>INDIA / 2026</span>
            </div>
          </div>
          <div className="cover-collage">
            <ImageFrame src={coverStory?.image || coverFallback} alt={coverStory?.imageAlt || 'Product photograph from an indexed label'} className="collage-main" label={`FIG. 01 / ${(coverStory?.title || 'THE INDEX').toUpperCase()}`} />
            <ImageFrame src={coverStudio?.image || coverFallback} alt={coverStudio?.imageAlt || 'Product photograph from an indexed label'} className="collage-tall" label={coverStudio ? `${coverStudio.city} / ${coverStudio.title.toUpperCase()}` : 'INDIA / 014'} />
            <ImageFrame src={coverObject?.image || coverFallback} alt={coverObject?.imageAlt || 'Product photograph from an indexed label'} className="collage-small" label={coverObject ? `OBJECT / ${coverObject.title.toUpperCase()}` : 'OBJECT / 003'} />
            <div className="collage-stamp">FIND<br /><em>things</em><br />worth finding</div>
          </div>
        </section>

        <section className="home-search page-shell" aria-label="Search the archive">
          <div className="home-search-head">
            <IndexTag>SEARCH / THE ARCHIVE</IndexTag>
            <span>Products, labels, cities, categories, tags</span>
          </div>
          <ArchiveSearchBar
            variant="home"
            onNavigate={onNavigate}
            placeholder="Search for a shirt, a label, a material, a city"
          />
        </section>

        <section className="home-index page-shell section-block">
          <div className="section-heading">
            <div className="section-label">
              <LotusMark className="section-mark" />
              <IndexTag>01 / THE INDEX</IndexTag>
            </div>
            <span>Selected, not sorted</span>
          </div>
          <div className="index-feature-grid">
            <article
              className="feature-story"
              {...clickableLink(leadBrand ? routeFor(leadBrand) : '/brands', onNavigate)}
            >
              <ImageFrame
                src={leadBrand?.image || coverFallback}
                alt={leadBrand?.imageAlt || 'Independent Indian label'}
                label={leadBrand ? `${leadBrand.title.toUpperCase()} / ${leadBrand.city}` : 'THE ARCHIVE'}
              />
              <MuralCorner className="corner corner-tl" />
              <MuralCorner className="corner corner-br" />
              <div className="story-overlay">
                <IndexTag accent>FEATURED BRAND</IndexTag>
                <h2>{leadBrand ? leadBrand.subtitle || leadBrand.title : 'The city is not a backdrop. It is the brief.'}</h2>
                <span className="arrow-circle" aria-hidden="true">
                  <ArrowUpRight size={17} />
                </span>
              </div>
            </article>
            <article
              className="portrait-feature"
              {...clickableLink(secondBrand ? routeFor(secondBrand) : '/brands', onNavigate)}
            >
              <ImageFrame
                src={secondBrandProduct?.image || secondBrand?.image || coverFallback}
                alt={secondBrandProduct?.imageAlt || secondBrand?.imageAlt || 'Studio portrait'}
                label={secondBrand ? `FIG. 02 / ${secondBrand.title.toUpperCase()}` : 'FIG. 02'}
              />
              <MuralCorner className="corner corner-br portrait-corner" />
              <div className="portrait-copy">
                <IndexTag>STUDIO NOTE / {secondBrand?.city || 'INDIA'}</IndexTag>
                <h3>{secondBrand ? secondBrand.title : 'Objects that refuse to behave.'}</h3>
                <span>Read the profile <ArrowRight size={14} /></span>
              </div>
            </article>
            <div className="spec-list">
              <div className="spec-list-head">
                <div className="section-label">
                  <LotusMark className="spec-mark" />
                  <IndexTag>02 / OBJECTS IN THE WILD</IndexTag>
                </div>
                <span>01—0{Math.max(1, Math.min(4, products.length))}</span>
              </div>
              {featuredProducts.slice(0, 4).map((item, index) => (
                <button className="spec-row" key={item.id} onClick={() => onNavigate(routeFor(item))}>
                  <span className="spec-number">0{index + 1}</span>
                  <span>
                    <b>{item.title}</b>
                    <small>{item.subtitle || item.category}</small>
                  </span>
                  <span className="spec-price">
                    {formatPrice(item) ?? item.category}
                  </span>
                  <ArrowUpRight size={14} />
                </button>
              ))}
              <button className="text-link" onClick={() => onNavigate('/products')}>
                View all objects <ArrowRight size={15} />
              </button>
            </div>
          </div>
        </section>

        <section className="dispatch-strip page-shell section-block">
          <MuralBloom className="dispatch-bloom" />
          <div>
            <IndexTag accent>NOW / DECEMBER</IndexTag>
            <h2>What’s happening<br /><em>near you.</em></h2>
          </div>
          <div className="dispatch-events">
            {events.length > 0 ? (
              events.slice(0, 3).map((event, index) => (
                <button className="dispatch-row" key={event.id} onClick={() => onNavigate(routeFor(event))}>
                  <span>0{index + 1}</span>
                  <span>
                    <b>{event.title}</b>
                    <small>{event.subtitle}</small>
                  </span>
                  <span>{event.city}</span>
                  <ArrowUpRight size={14} />
                </button>
              ))
            ) : (
              <div className="dispatch-row" style={{ cursor: 'default' }}>
                <span>00</span>
                <span>
                  <b>No upcoming events published yet</b>
                  <small>Verified cultural listings appear here once published.</small>
                </span>
                <span>—</span>
                <span />
              </div>
            )}
          </div>
          <button className="text-link" onClick={() => onNavigate('/events')}>
            See the full calendar <ArrowRight size={15} />
          </button>
        </section>

        <section className="category-preview page-shell section-block">
          <div className="section-heading">
            <div className="section-label">
              <LotusMark className="section-mark" />
              <IndexTag>04 / BROWSE BY CATEGORY</IndexTag>
            </div>
            <span>Indian creativity, shelf by shelf</span>
          </div>
          <div className="category-row">
            {DISCOVERY_CATEGORIES.map((category, index) => {
              const counts = itemsForCategory(category, brands, products);
              const cover = counts.products.find((p) => p.image) || counts.brands.find((b) => b.image);
              return (
                <button
                  className={`category-tile${cover ? '' : ' is-empty'}`}
                  key={category.slug}
                  onClick={() => onNavigate(`/categories/${category.slug}`)}
                >
                  {cover?.image ? (
                    <ImageFrame src={cover.image} alt={cover.imageAlt} />
                  ) : (
                    <div className="category-tile-blank" aria-hidden="true">
                      <LotusMark className="category-tile-mark" />
                    </div>
                  )}
                  <div>
                    <IndexTag>{`0${index + 1} / ${category.kicker}`}</IndexTag>
                    <h3>{category.name}</h3>
                    <span>
                      {counts.products.length > 0 || counts.brands.length > 0
                        ? `${counts.brands.length} labels · ${counts.products.length} objects`
                        : 'Verified shelf coming soon'}{' '}
                      <ArrowUpRight size={13} />
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
          <button className="text-link category-all-link" onClick={() => onNavigate('/categories')}>
            See all categories <ArrowRight size={15} />
          </button>
        </section>

        <section className="collections-preview page-shell section-block">
          <div className="section-heading">
            <div className="section-label">
              <LotusMark className="section-mark" />
              <IndexTag>03 / EDITORIAL COLLECTIONS</IndexTag>
            </div>
            <span>Read between the lines</span>
          </div>
          <div className="collection-row">
            {collections.slice(0, 3).map((collection, index) => (
              <button
                className={`collection-tile tile-${index + 1}`}
                key={collection.id}
                onClick={() => onNavigate(routeFor(collection))}
              >
                <TypographicCover title={collection.title} kicker={collection.meta} seed={collection.id} />
                <div>
                  <IndexTag>{collection.meta}</IndexTag>
                  <h3>{collection.title}</h3>
                  <span>Open collection <ArrowUpRight size={13} /></span>
                </div>
              </button>
            ))}
          </div>
        </section>
      </main>
      <Footer onNavigate={onNavigate} />
    </>
  );
}

function DiscoverPage({
  brands,
  products,
  events,
  collections,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  brands: ArchiveItem[];
  products: ArchiveItem[];
  events: ArchiveItem[];
  collections: ArchiveItem[];
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const visibleBrands = brands.filter((b) => !isExcludedFromDiscovery(b, brands));
  const visibleProducts = products.filter((p) => !isExcludedFromDiscovery(p, brands));

  // Curated editorial mix, as before: labels lead, products and a place or
  // event sit alongside them in the asymmetric grid.
  const diversifiedProducts: ArchiveItem[] = [];
  const seenBrands = new Set<string>();
  for (const product of visibleProducts) {
    const key = product.brandName || product.subtitle || product.id;
    if (seenBrands.has(key)) continue;
    seenBrands.add(key);
    diversifiedProducts.push(product);
    if (diversifiedProducts.length >= 3) break;
  }
  const picks = Array.from(
    new Map(
      [
        visibleBrands[0],
        visibleBrands[1],
        diversifiedProducts[0],
        diversifiedProducts[1],
        events[0],
        diversifiedProducts[2],
        visibleBrands[2],
      ]
        .filter(Boolean)
        .map((item) => [`${item!.type}-${item!.id}`, item!])
    ).values()
  ).slice(0, 7);

  return (
    <main className="page-shell inner-page">
      <PageIntro
        index="01"
        eyebrow="THE INDEX / DISCOVER"
        title="A little of everything worth a second look."
        body="Labels, objects, places, and events from the independent edges of Indian culture."
        action="Submit a find"
        onAction={() => onNavigate('/submit')}
      />
      <div className="filter-line">
        <button className="filter-active" aria-current="page" onClick={() => onNavigate('/discover')}>All finds</button>
        <button onClick={() => onNavigate('/brands')}>Labels</button>
        <button onClick={() => onNavigate('/products')}>Objects</button>
        <button onClick={() => onNavigate('/events')}>Places &amp; events</button>
        <span className="result-count">{picks.length} records / live archive</span>
      </div>

      <nav className="discover-category-nav" aria-label="Discovery categories">
        {DISCOVERY_CATEGORIES.map((category) => {
          const counts = itemsForCategory(category, visibleBrands, visibleProducts);
          return (
            <button key={category.slug} onClick={() => onNavigate(`/categories/${category.slug}`)}>
              <span>{category.name}</span>
              <small>
                {counts.brands.length} labels · {counts.products.length} objects
              </small>
            </button>
          );
        })}
      </nav>

      <div className="discover-grid">
        {picks.map((item, index) => (
          <article
            className={`discover-card discover-${index + 1}`}
            key={`${item.type}-${item.id}`}
            {...clickableLink(routeFor(item), onNavigate)}
          >
            <ImageFrame src={item.image} alt={item.imageAlt} label={`${item.city} / ${item.meta || item.category}`} />
            <div className="card-meta">
              <IndexTag>{item.type.toUpperCase()}</IndexTag>
              <SaveButton saved={savedIds.includes(item.id)} onClick={() => toggleSaved(item.id, item)} />
              <h2>{item.title}</h2>
              <p>{item.subtitle || item.description}</p>
              {formatPrice(item) && <span className="discover-price">{formatPrice(item)}</span>}
            </div>
          </article>
        ))}
        {picks.length === 0 && (
          <div className="empty-state">
            <IndexTag>INDEX LOADING</IndexTag>
            <p>The archive is loading from the index.</p>
          </div>
        )}
      </div>

      <section className="discover-shelves section-block" aria-label="Browse by shelf">
        <div className="section-heading">
          <div className="section-label">
            <LotusMark className="section-mark" />
            <IndexTag>BROWSE THE SHELVES</IndexTag>
          </div>
          <span>Categories, without the noise</span>
        </div>
        <div className="discover-shelf-list">
          {DISCOVERY_CATEGORIES.map((category, index) => {
            const counts = itemsForCategory(category, visibleBrands, visibleProducts);
            return (
              <button
                className="discover-shelf-row"
                key={category.slug}
                onClick={() => onNavigate(`/categories/${category.slug}`)}
              >
                <span className="row-index">{String(index + 1).padStart(2, '0')}</span>
                <span>
                  <IndexTag>{category.kicker}</IndexTag>
                  <b>{category.name}</b>
                  <small>{category.blurb}</small>
                </span>
                <span className="row-meta">
                  {counts.brands.length} labels · {counts.products.length} objects
                </span>
                <ArrowUpRight className="row-arrow" size={17} />
              </button>
            );
          })}
        </div>
      </section>

      {collections.length > 0 && (
        <section className="discover-collections section-block" aria-label="Editorial collections">
          <div className="section-heading">
            <div className="section-label">
              <LotusMark className="section-mark" />
              <IndexTag>EDITORIAL COLLECTIONS</IndexTag>
            </div>
            <button className="text-link" onClick={() => onNavigate('/collections')}>
              All collections <ArrowRight size={14} />
            </button>
          </div>
          <div className="collection-row">
            {collections.slice(0, 3).map((collection, index) => (
              <button
                className={`collection-tile tile-${index + 1}`}
                key={collection.id}
                onClick={() => onNavigate(routeFor(collection))}
              >
                <TypographicCover title={collection.title} kicker={collection.meta} seed={collection.id} />
                <div>
                  <IndexTag>{collection.meta}</IndexTag>
                  <h3>{collection.title}</h3>
                  <span>Open collection <ArrowUpRight size={13} /></span>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}

function BrandsPage({
  brands,
  loading = false,
  error = null,
  onRetry,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  brands: ArchiveItem[];
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('All');
  const [city, setCity] = useState('All');

  const categories = useMemo(
    () =>
      [
        'All',
        ...Array.from(
          new Set(
            brands
              .map((b) => b.category)
              .filter(Boolean)
              .filter((c) => !EXCLUDED_DISCOVERY_CATEGORIES.includes(c))
          )
        ),
      ],
    [brands]
  );
  const cities = useMemo(
    () => ['All', ...Array.from(new Set(brands.map((b) => b.city).filter(Boolean)))],
    [brands]
  );

  const filteredBrands = brands.filter(
    (brand) =>
      !isExcludedFromDiscovery(brand, brands) &&
      (category === 'All' || brand.category === category) &&
      (city === 'All' || brand.city === city) &&
      `${brand.title} ${brand.subtitle} ${brand.description} ${brand.tags.join(' ')}`
        .toLowerCase()
        .includes(query.toLowerCase())
  );

  return (
    <main className="page-shell inner-page">
      <PageIntro
        index="02"
        eyebrow="THE DIRECTORY / LABELS"
        title="Independent, by design."
        body="The people making the good stuff. Start with a city, a material, or just a hunch."
      />
      <div className="directory-toolbar">
        <label className="search-field">
          <Search size={15} />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search labels" aria-label="Search labels" />
        </label>
        <select aria-label="Filter by category" value={category} onChange={(event) => setCategory(event.target.value)}>
          {categories.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select aria-label="Filter by city" value={city} onChange={(event) => setCity(event.target.value)}>
          {cities.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <span className="toolbar-count">{loading ? 'Loading…' : `${filteredBrands.length} labels`}</span>
      </div>
      {error && <DataError message={error} onRetry={onRetry ?? (() => undefined)} />}
      {loading && brands.length === 0 && !error ? (
        <div className="empty-state" role="status"><IndexTag>LOADING</IndexTag><p>Loading labels…</p></div>
      ) : (
      <div className="directory-list">
        {filteredBrands.map((brand, index) => (
          <article className="directory-row" key={brand.id} {...clickableLink(routeFor(brand), onNavigate)}>
            <span className="row-index">{String(index + 1).padStart(2, '0')}</span>
            <ImageFrame src={brand.image} alt={brand.imageAlt} />
            <div className="directory-copy">
              <IndexTag>{brand.city} / {brand.category}</IndexTag>
              <h2>{brand.title}</h2>
              <p>{brand.subtitle || brand.description}</p>
              <span className="row-meta">{brand.meta}</span>
            </div>
            <SaveButton saved={savedIds.includes(brand.id)} onClick={() => toggleSaved(brand.id, brand)} />
            <ArrowUpRight className="row-arrow" size={17} />
          </article>
        ))}
      </div>
      )}
      {!loading && !error && filteredBrands.length === 0 && (
        <EmptyState
          text="No labels match that search."
          onReset={() => {
            setQuery('');
            setCategory('All');
            setCity('All');
          }}
        />
      )}
    </main>
  );
}

const PRODUCT_BUDGETS: { label: string; min?: number; max?: number }[] = [
  { label: 'All' },
  { label: 'Under ₹2,000', max: 199999 },
  { label: '₹2,000–₹5,000', min: 200000, max: 500000 },
  { label: '₹5,000+', min: 500001 },
];

function DataError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="empty-state data-error" role="alert">
      <IndexTag accent>COULD NOT LOAD</IndexTag>
      <p>{message}</p>
      <button className="text-link" onClick={onRetry}>Try again <ArrowRight size={15} /></button>
    </div>
  );
}

function NotFoundPage({ onNavigate }: { onNavigate: (path: string) => void }) {
  return (
    <main className="page-shell inner-page">
      <PageIntro
        index="404"
        eyebrow="NOT IN THE INDEX"
        title="This page is not in the archive."
        body="The link may be old or the record may not be published. Try the index instead."
      />
      <div className="detail-actions">
        <button className="solid-button" onClick={() => onNavigate('/')}>Back to home <ArrowRight size={15} /></button>
        <button className="text-link" onClick={() => onNavigate('/products')}>Browse objects <ArrowRight size={15} /></button>
      </div>
    </main>
  );
}

function ProductsPage({
  brands,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  brands: ArchiveItem[];
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const [budget, setBudget] = useState('All');
  const [sort, setSort] = useState<'name' | 'newest' | 'price_asc' | 'price_desc'>('name');
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<ArchiveItem[]>([]);
  const [total, setTotal] = useState(0);
  const [pages, setPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const pageSize = 24;

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    const selectedBudget = PRODUCT_BUDGETS.find((b) => b.label === budget) ?? PRODUCT_BUDGETS[0];
    const hasBudget = selectedBudget.min !== undefined || selectedBudget.max !== undefined;
    getProducts({
      page,
      page_size: pageSize,
      sort,
      currency: hasBudget ? 'INR' : undefined,
      price_min_minor: selectedBudget.min,
      price_max_minor: selectedBudget.max,
    })
      .then((res) => {
        if (cancelled) return;
        const brandMap = new Map(brands.map((b) => [b.uuid, b]));
        setItems(
          res.items.map((p) => {
            const b = brandMap.get(p.brand_id);
            return productToItem(p, b?.title, b?.cityName, b?.title);
          })
        );
        setTotal(res.total);
        setPages(res.pages);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : 'Could not load objects from the index.');
        setItems([]);
        setTotal(0);
        setPages(0);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [budget, sort, page, reloadKey, brands]);

  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);

  return (
    <main className="page-shell inner-page">
      <PageIntro
        index="03"
        eyebrow="THE OBJECT INDEX / PRODUCTS"
        title="Good objects, no hard sell."
        body="Clothing, jewellery, and useful things selected for their point of view. Click through to the people who made them."
      />
      <div className="directory-toolbar">
        <div className="toolbar-label"><SlidersHorizontal size={15} /> Filter by price (INR)</div>
        <div className="filter-selects">
          {PRODUCT_BUDGETS.map((option) => (
            <button
              key={option.label}
              className={budget === option.label ? 'selected' : ''}
              aria-pressed={budget === option.label}
              onClick={() => {
                setBudget(option.label);
                setPage(1);
              }}
            >
              {option.label}
            </button>
          ))}
        </div>
        <select
          aria-label="Sort objects"
          value={sort}
          onChange={(event) => {
            setSort(event.target.value as typeof sort);
            setPage(1);
          }}
        >
          <option value="name">Name A–Z</option>
          <option value="newest">Newest</option>
          <option value="price_asc">Price: low to high</option>
          <option value="price_desc">Price: high to low</option>
        </select>
        <span className="toolbar-count">          {loading ? 'Loading…' : `${total} objects${budget !== 'All' ? ' in INR' : ''}`}</span>
      </div>
      {error ? (
        <DataError message={error} onRetry={() => setReloadKey((k) => k + 1)} />
      ) : loading && items.length === 0 ? (
        <div className="empty-state" role="status"><IndexTag>LOADING</IndexTag><p>Loading objects from the archive…</p></div>
      ) : items.length > 0 ? (
        <>
          <div className="product-grid">
            {items.map((product) => (
              <article className="product-card" key={product.id} {...clickableLink(routeFor(product), onNavigate)}>
                <div className="product-image">
                  <ImageFrame src={product.image} alt={product.imageAlt} />
                  <SaveButton saved={savedIds.includes(product.id)} onClick={() => toggleSaved(product.id, product)} />
                </div>
                <div className="product-info">
                  <div>
                    <IndexTag>{product.brandName || product.category} / {product.city}</IndexTag>
                    <h2>{product.title}</h2>
                    <p>{product.subtitle}</p>
                  </div>
                  <strong>{formatPrice(product) ?? 'Price not recorded'}</strong>
                </div>
              </article>
            ))}
          </div>
          <div className="load-more pagination">
            <span className="result-count">Showing {start}–{end} of {total}</span>
            <div className="detail-actions">
              <button className="text-link" disabled={page <= 1 || loading} onClick={() => setPage((p) => Math.max(1, p - 1))}>← Previous</button>
              <span className="toolbar-count">Page {page} of {Math.max(1, pages)}</span>
              <button className="text-link" disabled={page >= pages || loading} onClick={() => setPage((p) => p + 1)}>Next <ArrowRight size={15} /></button>
            </div>
          </div>
        </>
      ) : (
        <EmptyState
          text="No objects match that price filter. Unknown prices are kept out of budget filters."
          onReset={() => {
            setBudget('All');
            setSort('name');
            setPage(1);
          }}
        />
      )}
    </main>
  );
}

function EventsPage({
  events,
  loading = false,
  error = null,
  onRetry,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  events: ArchiveItem[];
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const [city, setCity] = useState('ALL');
  const cities = useMemo(
    () => ['ALL', ...Array.from(new Set(events.map((event) => event.city).filter((c) => c && c !== 'INDIA')))],
    [events]
  );
  const today = new Date().toISOString().slice(0, 10);
  const filteredEvents = events.filter((event) => {
    if (city !== 'ALL' && event.city !== city) return false;
    if (event.isCancelled) return true; // shown clearly as cancelled for transparency
    if (event.isExpired) return false;
    if (event.endsAt && event.endsAt.slice(0, 10) < today) return false;
    return true;
  });

  return (
    <main className="page-shell inner-page">
      <PageIntro
        index="04"
        eyebrow="CULTURAL DISPATCH / EVENTS"
        title="Plans worth leaving the house for."
        body="A running timetable of exhibitions, workshops, flea markets, and small reasons to change your route."
      />
      <div className="event-cities">
        <IndexTag>FILTER BY CITY</IndexTag>
        {cities.map((option) => (
          <button className={city === option ? 'selected' : ''} key={option} aria-pressed={city === option} onClick={() => setCity(option)}>
            {option === 'ALL' ? 'ALL CITIES' : option}
          </button>
        ))}
        <span>{loading ? 'Loading…' : `${filteredEvents.length} upcoming listings`}</span>
      </div>
      {error ? (
        <DataError message={error} onRetry={onRetry ?? (() => undefined)} />
      ) : loading && events.length === 0 ? (
        <div className="empty-state" role="status"><IndexTag>LOADING</IndexTag><p>Loading listings…</p></div>
      ) : filteredEvents.length === 0 ? (
        <EmptyState
          text="No events are currently listed for this filter."
          onReset={() => setCity('ALL')}
        />
      ) : (
        <div className="event-list">
          {filteredEvents.map((event) => {
            const dt = event.startsAt ? new Date(event.startsAt) : null;
            const month = dt ? dt.toLocaleString('en-IN', { month: 'short' }).toUpperCase() : null;
            const day = dt ? dt.getDate() : null;
            const year = dt ? dt.getFullYear() : null;
            return (
              <article className="event-row" key={event.id} {...clickableLink(routeFor(event), onNavigate)}>
                <div className="event-date">
                  {dt ? (
                    <>
                      <span>{month}</span>
                      <b>{day}</b>
                      <small>{year}</small>
                    </>
                  ) : (
                    <small>TBA</small>
                  )}
                </div>
                <ImageFrame src={event.image} alt={event.imageAlt} />
                <div className="event-copy">
                  <IndexTag accent>{event.category} / {event.city}</IndexTag>
                  {event.isCancelled && <IndexTag accent>CANCELLED</IndexTag>}
                  <h2>{event.title}</h2>
                  <p>{event.subtitle}</p>
                  <span>{event.meta || 'Date not announced'}</span>
                </div>
                <div className="event-save">
                  <SaveButton saved={savedIds.includes(event.id)} onClick={() => toggleSaved(event.id, event)} />
                  <ArrowUpRight size={17} />
                </div>
              </article>
            );
          })}
        </div>
      )}
    </main>
  );
}

function CollectionsPage({
  collections,
  onNavigate,
}: {
  collections: ArchiveItem[];
  onNavigate: (path: string) => void;
}) {
  return (
    <main className="page-shell inner-page">
      <PageIntro
        index="05"
        eyebrow="THE READING ROOM / COLLECTIONS"
        title="A few things, in conversation."
        body="Visual essays and useful edits for the days when a list is better than a feed."
      />
      <div className="essay-list">
        {collections.map((collection, index) => (
          <article className="essay-row" key={collection.id} {...clickableLink(routeFor(collection), onNavigate)}>
            <div className="essay-index">{String(index + 1).padStart(2, '0')}</div>
            <TypographicCover title={collection.title} kicker={collection.meta} seed={collection.id} className="essay-cover" />
            <div className="essay-copy">
              <IndexTag>{collection.meta}</IndexTag>
              <h2>{collection.title}</h2>
              <p>{collection.description}</p>
              <span className="text-link">Read the edit <ArrowRight size={15} /></span>
            </div>
            <ArrowUpRight className="essay-arrow" size={18} />
          </article>
        ))}
        {collections.length === 0 && (
          <div className="empty-state">
            <IndexTag>NO EDITS YET</IndexTag>
            <p>Curated edits are loading from the index.</p>
          </div>
        )}
      </div>
    </main>
  );
}

function CategoriesPage({
  brands,
  products,
  onNavigate,
}: {
  brands: ArchiveItem[];
  products: ArchiveItem[];
  onNavigate: (path: string) => void;
}) {
  const [counts, setCounts] = useState<Record<string, { slug: string; brands: number; products: number }>>({});
  const [countsLoading, setCountsLoading] = useState(true);
  const [countsError, setCountsError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setCountsLoading(true);
    setCountsError(null);
    getCategoryCounts()
      .then((res) => {
        if (cancelled) return;
        const map: Record<string, { slug: string; brands: number; products: number }> = {};
        for (const item of res.categories) map[item.slug] = item;
        setCounts(map);
      })
      .catch((err) => {
        if (!cancelled) setCountsError(err instanceof Error ? err.message : 'Could not load category counts.');
      })
      .finally(() => {
        if (!cancelled) setCountsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  return (
    <main className="page-shell inner-page category-page">
      <PageIntro
        index="09"
        eyebrow="THE SHELVES / CATEGORIES"
        title="Indian creativity, shelf by shelf."
        body="Each shelf shows only what the index can verify today — real labels and real objects, with official links."
      />
      {countsError && <DataError message={countsError} onRetry={() => setReloadKey((k) => k + 1)} />}
      <div className="category-index">
        {DISCOVERY_CATEGORIES.map((category, index) => {
          const loaded = itemsForCategory(category, brands, products);
          const cover = loaded.products.find((p) => p.image) || loaded.brands.find((b) => b.image);
          const serverCount = counts[category.slug];
          const countLabel = countsLoading
            ? 'Counting the full catalogue…'
            : countsError
              ? 'Counts unavailable — try again'
              : serverCount && (serverCount.brands > 0 || serverCount.products > 0)
                ? `${serverCount.brands} labels · ${serverCount.products} objects in the full catalogue`
                : 'No verified records yet';
          return (
            <button
              className={`category-index-row${cover ? '' : ' is-empty'}`}
              key={category.slug}
              onClick={() => onNavigate(`/categories/${category.slug}`)}
            >
              <span className="row-index">{String(index + 1).padStart(2, '0')}</span>
              {cover?.image ? (
                <ImageFrame src={cover.image} alt={cover.imageAlt} />
              ) : (
                <div className="category-tile-blank" aria-hidden="true">
                  <LotusMark className="category-tile-mark" />
                </div>
              )}
              <div>
                <IndexTag>{category.kicker}</IndexTag>
                <h2>{category.name}</h2>
                <p>{category.blurb}</p>
                <span className="row-meta">{countLabel}</span>
              </div>
              <ArrowUpRight className="row-arrow" size={17} />
            </button>
          );
        })}
      </div>
      <div className="category-note-strip">
        <IndexTag accent>HOW THIS INDEX WORKS</IndexTag>
        <p>
          Shelves fill only from verified catalogue records. A category can stay empty until a maker with an
          official site joins the index.{' '}
          <button className="text-link" onClick={() => onNavigate('/submit')}>
            Submit a find <ArrowRight size={14} />
          </button>
        </p>
      </div>
    </main>
  );
}

function CategoryPage({
  slug,
  brands,
  products,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  slug: string;
  brands: ArchiveItem[];
  products: ArchiveItem[];
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const category = getDiscoveryCategory(slug);
  const [extraProducts, setExtraProducts] = useState<ArchiveItem[]>([]);
  const [loadingExtra, setLoadingExtra] = useState(Boolean(category));
  const [shelfQuery, setShelfQuery] = useState('');

  useEffect(() => {
    setShelfQuery('');
    if (!category) return;
    let cancelled = false;
    setLoadingExtra(true);
    const brandFetches = category.brandSlugs.map((brandSlug) =>
      getBrandProducts(brandSlug, { page_size: 48 })
        .then((res) => {
          const brand = brands.find((b) => b.id === brandSlug);
          return res.items.map((p) => productToItem(p, brand?.title ?? brandSlug, brand?.cityName, brand?.title));
        })
        .catch(() => [] as ArchiveItem[])
    );
    const searchFetches = category.searchTerms.map((term) =>
      searchCatalogue({ q: term, entity_type: 'product', page_size: 40 })
        .then((res) => res.items.map(searchHitToItem))
        .catch(() => [] as ArchiveItem[])
    );
    Promise.all([...brandFetches, ...searchFetches])
      .then((groups) => {
        if (!cancelled) setExtraProducts(groups.flat());
      })
      .finally(() => {
        if (!cancelled) setLoadingExtra(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  if (!category) {
    return (
      <main className="page-shell inner-page category-page">
        <PageIntro index="09" eyebrow="THE SHELVES / CATEGORIES" title="That shelf is not in the index." body="Try one of the shelves below." />
        <button className="text-link" onClick={() => onNavigate('/categories')}>
          See all categories <ArrowRight size={15} />
        </button>
      </main>
    );
  }

  const merged = Array.from(new Map([...products, ...extraProducts].map((p) => [p.id, p])).values());
  const { brands: shelfBrands, products: shelfProducts } = itemsForCategory(category, brands, merged);
  const shelfHint = synonymHint(shelfQuery);
  const filteredShelfProducts = shelfQuery.trim()
    ? shelfProducts.filter((p) =>
        localSearchMatches(shelfQuery, p.title, p.brandName, p.subtitle, p.category, p.tags.join(' '), p.description)
      )
    : shelfProducts;
  const lead = filteredShelfProducts.slice(0, 24);

  return (
    <main className="page-shell inner-page category-page">
      <PageIntro index="09" eyebrow={`THE SHELVES / ${category.kicker}`} title={category.name} body={category.blurb} />
      <nav className="filter-line category-nav" aria-label="Discovery categories">
        {DISCOVERY_CATEGORIES.map((c) => (
          <button
            key={c.slug}
            className={c.slug === category.slug ? 'filter-active' : ''}
            onClick={() => onNavigate(`/categories/${c.slug}`)}
          >
            {c.name}
          </button>
        ))}
        <button onClick={() => onNavigate('/art')}>Art page</button>
        <span className="result-count">
          {shelfBrands.length} labels / {shelfProducts.length} objects{loadingExtra ? ' · checking the full index…' : ''}
        </span>
      </nav>
      <label className="search-field category-shelf-search">
        <Search size={15} />
        <input
          value={shelfQuery}
          onChange={(event) => setShelfQuery(event.target.value)}
          placeholder={`Search ${category.name} — try “pant”, “kurta” or a label name`}
          aria-label={`Search within ${category.name}`}
        />
        {shelfQuery && <span className="toolbar-count">{filteredShelfProducts.length} match{filteredShelfProducts.length === 1 ? '' : 'es'}</span>}
      </label>
      {shelfHint && <p className="category-verify-note shelf-search-hint">{shelfHint}</p>}
      {(category.verifiedNote || (category.emptyNote && filteredShelfProducts.length === 0)) && (
        <p className="category-verify-note">
          {category.verifiedNote || category.emptyNote}
        </p>
      )}
      {filteredShelfProducts.length > 0 ? (
        <div className="product-grid category-products">
          {lead.map((product) => (
            <article className="product-card" key={product.id} {...clickableLink(routeFor(product), onNavigate)}>
              <div className="product-image">
                <ImageFrame src={product.image} alt={product.imageAlt} />
                <SaveButton saved={savedIds.includes(product.id)} onClick={() => toggleSaved(product.id, product)} />
              </div>
              <div className="product-info">
                <div>
                  <IndexTag>{product.brandName || product.category} / {product.city}</IndexTag>
                  <h2>{product.title}</h2>
                  <p>{product.subtitle}</p>
                </div>
                <strong>{formatPrice(product) ?? ''}</strong>
              </div>
            </article>
          ))}
        </div>
      ) : (
        !loadingExtra && (
          <div className="empty-state category-empty">
            <IndexTag>NO MATCHES</IndexTag>
            <p>
              {shelfQuery.trim()
                ? `Nothing on this shelf matches “${shelfQuery.trim()}”. Try a label name or a related word.`
                : brands.length === 0
                  ? 'The index did not load just now. Reload the page to try again.'
                  : category.emptyNote || 'No verified objects are in the index for this shelf yet.'}
            </p>
            <button className="text-link" onClick={() => onNavigate('/submit')}>
              Submit a verified find <ArrowRight size={15} />
            </button>
          </div>
        )
      )}
      {shelfBrands.length > 0 && (
        <>
          <div className="section-heading category-section-head">
            <div className="section-label">
              <LotusMark className="section-mark" />
              <IndexTag>LABELS ON THIS SHELF</IndexTag>
            </div>
            <span>{shelfBrands.length} verified</span>
          </div>
          <div className="directory-list">
            {shelfBrands.map((brand, index) => (
              <article className="directory-row" key={brand.id} {...clickableLink(routeFor(brand), onNavigate)}>
                <span className="row-index">{String(index + 1).padStart(2, '0')}</span>
                <ImageFrame src={brand.image} alt={brand.imageAlt} />
                <div className="directory-copy">
                  <IndexTag>{brand.city} / {brand.category}</IndexTag>
                  <h2>{brand.title}</h2>
                  <p>{brand.subtitle || brand.description}</p>
                  <span className="row-meta">{brand.meta}</span>
                </div>
                <SaveButton saved={savedIds.includes(brand.id)} onClick={() => toggleSaved(brand.id, brand)} />
                <ArrowUpRight className="row-arrow" size={17} />
              </article>
            ))}
          </div>
        </>
      )}
      {filteredShelfProducts.length > 24 && (
        <div className="load-more">
          <span className="result-count">
            Showing 24 of {filteredShelfProducts.length} — narrow it with search above, or browse the full index.
          </span>
          <button className="text-link" onClick={() => onNavigate('/products')}>
            Browse all objects <ArrowRight size={15} />
          </button>
        </div>
      )}
    </main>
  );
}

function ArtPage({
  brands,
  products,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  brands: ArchiveItem[];
  products: ArchiveItem[];
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const studios = brands.filter((b) => ART_STUDIO_SLUGS.includes(b.id));
  const [fetchedWorks, setFetchedWorks] = useState<ArchiveItem[]>([]);
  const [worksLoading, setWorksLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    Promise.all(
      ART_STUDIO_SLUGS.map((slug) =>
        getBrandProducts(slug, { page_size: 24 })
          .then((res) => {
            const studio = brands.find((b) => b.id === slug);
            return res.items.map((p) => productToItem(p, studio?.title ?? slug, studio?.cityName, studio?.title));
          })
          .catch(() => [] as ArchiveItem[])
      )
    )
      .then((groups) => {
        if (!cancelled) setFetchedWorks(groups.flat());
      })
      .finally(() => {
        if (!cancelled) setWorksLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadedWorks = products.filter((p) => p.brandSlug && ART_STUDIO_SLUGS.includes(p.brandSlug));
  const artworks = Array.from(new Map([...fetchedWorks, ...loadedWorks].map((p) => [p.id, p])).values()).slice(0, 12);

  return (
    <main className="page-shell inner-page art-home-art">
      <PageIntro
        index="10"
        eyebrow="ART & DESIGN / VERIFIED STUDIOS"
        title="Art from India, verified first."
        body="Artists, studios and galleries already in the index — shown with their own words, their own work and their official links. Nothing here is invented."
      />
      <p className="category-verify-note">
        Every studio below was researched from its official website by the UNFOUND intelligence engine and published
        into this index. Miniature painters of Jodhpur, folk and tribal galleries, Kerala mural foundations and
        contemporary studios appear only after that verification.
      </p>
      <div className="art-studio-list">
        {studios.map((studio, index) => (
          <article className="art-studio-row" key={studio.id}>
            <span className="row-index">{String(index + 1).padStart(2, '0')}</span>
            <div className="art-studio-media" {...clickableLink(routeFor(studio), onNavigate)}>
              <ImageFrame src={studio.image} alt={studio.imageAlt} label={`${studio.city} / ${studio.title.toUpperCase()}`} />
              <MuralCorner className="corner corner-tl" />
            </div>
            <div className="art-studio-copy">
              <IndexTag>{studio.city} / {studio.category}</IndexTag>
              <h2>{studio.title}</h2>
              <p className="art-studio-desc">{studio.description || studio.subtitle}</p>
              {studio.tags.length > 0 && <p className="art-studio-tags">{studio.tags.join(' / ')}</p>}
              <div className="detail-actions art-studio-actions">
                <button className="text-link" onClick={() => onNavigate(routeFor(studio))}>
                  Open in the index <ArrowRight size={14} />
                </button>
                {safeExternalUrl(studio.officialUrl) && (
                  <a className="solid-button" href={safeExternalUrl(studio.officialUrl)!} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none' }}>
                    Official site / portfolio <ArrowUpRight size={14} />
                  </a>
                )}
              </div>
            </div>
          </article>
        ))}
        {studios.length === 0 && <p className="art-empty-note">Studio records are loading from the index…</p>}
      </div>

      <div className="section-heading category-section-head">
        <div className="section-label">
          <LotusMark className="section-mark" />
          <IndexTag>WORKS IN THE INDEX</IndexTag>
        </div>
        <span>{worksLoading ? 'loading…' : `${artworks.length} shown`}</span>
      </div>
      {artworks.length > 0 ? (
        <div className="product-grid art-works-grid">
          {artworks.map((work) => (
            <article className="product-card" key={work.id} {...clickableLink(routeFor(work), onNavigate)}>
              <div className="product-image">
                <ImageFrame src={work.image} alt={work.imageAlt} />
                <SaveButton saved={savedIds.includes(work.id)} onClick={() => toggleSaved(work.id, work)} />
              </div>
              <div className="product-info">
                <div>
                  <IndexTag>{work.brandName || work.category} / {work.city}</IndexTag>
                  <h2>{work.title}</h2>
                  <p>{work.description || work.subtitle}</p>
                </div>
                <strong>{formatPrice(work) ?? 'Price not recorded'}</strong>
              </div>
              {safeExternalUrl(work.officialUrl) && (
                <div className="art-work-link">
                  <a href={safeExternalUrl(work.officialUrl)!} target="_blank" rel="noopener noreferrer" onClick={(event) => event.stopPropagation()}>
                    View at the studio <ArrowUpRight size={13} />
                  </a>
                </div>
              )}
            </article>
          ))}
        </div>
      ) : (
        !worksLoading && <p className="art-empty-note">No published works are in the loaded index for these studios yet — their profiles above link to their official portfolios.</p>
      )}

      <div className="category-note-strip">
        <IndexTag accent>KNOW A VERIFIED ARTIST?</IndexTag>
        <p>
          Send the official portfolio link. We verify it with the research engine before it joins this page.{' '}
          <button className="text-link" onClick={() => onNavigate('/submit')}>
            Submit a find <ArrowRight size={14} />
          </button>
        </p>
      </div>
    </main>
  );
}

function SearchPage({
  allItems,
  onNavigate,
  initialQuery = '',
}: {
  allItems: ArchiveItem[];
  onNavigate: (path: string) => void;
  initialQuery?: string;
}) {
  const [query, setQuery] = useState(initialQuery);
  const [page, setPage] = useState(1);
  const [results, setResults] = useState<ArchiveItem[]>([]);
  const [total, setTotal] = useState(0);
  const [pages, setPages] = useState(0);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const pageSize = 20;

  useEffect(() => {
    setQuery(initialQuery);
    setPage(1);
  }, [initialQuery]);

  useEffect(() => {
    const trimmed = query.trim();
    const nextUrl = `/search${trimmed ? `?q=${encodeURIComponent(trimmed)}` : ''}`;
    if (`${window.location.pathname}${window.location.search}` !== nextUrl) {
      window.history.replaceState(window.history.state, '', nextUrl);
    }
    let cancelled = false;
    setSearching(true);
    setError(null);
    const timer = setTimeout(() => {
      searchCatalogue({ q: trimmed || undefined, page, page_size: pageSize })
        .then((res) => {
          if (cancelled) return;
          const items = res.items.map(searchHitToItem).filter((item) => !isExcludedFromDiscovery(item, allItems));
          setResults(items);
          setTotal(res.total);
          setPages(res.pages);
        })
        .catch((err) => {
          if (cancelled) return;
          setError(err instanceof Error ? err.message : 'Search could not be completed.');
          setResults([]);
          setTotal(0);
          setPages(0);
        })
        .finally(() => {
          if (!cancelled) setSearching(false);
        });
    }, 180);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, page, reloadKey, allItems]);

  return (
    <main className="page-shell inner-page search-page">
      <PageIntro
        index="06"
        eyebrow="THE SEARCH / FAST INDEX"
        title="Put a word in the box."
        body="Try a label, a city, a material, or a budget. The archive is small enough to be useful."
      />
      <label className="large-search">
        <Search size={19} />
        <input
          autoFocus
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setPage(1);
          }}
          placeholder="Indian streetwear under ₹2,000"
          aria-label="Search the archive"
        />
        <kbd><Command size={11} />K</kbd>
      </label>
      <div className="search-suggestions-chips" aria-label="Search suggestions">
        <IndexTag>TRY</IndexTag>
        {SEARCH_SUGGESTIONS.map((suggestion) => (
          <button key={suggestion} onClick={() => { setQuery(suggestion); setPage(1); }}>{suggestion}</button>
        ))}
      </div>
      {synonymHint(query) && <p className="category-verify-note shelf-search-hint">{synonymHint(query)}</p>}
      <div className="search-results-head">
        <IndexTag>{searching ? 'SEARCHING…' : query ? `${total} MATCHES` : `${total} RECORDS`}</IndexTag>
        <span>{query ? `Showing results for “${query}”` : 'Full archive index'}</span>
      </div>
      {error ? (
        <DataError message={error} onRetry={() => setReloadKey((k) => k + 1)} />
      ) : searching && results.length === 0 ? (
        <div className="empty-state" role="status"><IndexTag>SEARCHING</IndexTag><p>Looking through the archive…</p></div>
      ) : results.length === 0 ? (
        <div className="empty-state">
          <IndexTag>NO MATCHES</IndexTag>
          <p>Nothing in the verified archive matches “{query.trim()}”. Try a shorter word or a label name.</p>
          <button className="text-link" onClick={() => { setQuery(''); setPage(1); }}>Clear search <ArrowRight size={15} /></button>
        </div>
      ) : (
        <>
          <div className="search-results">
            {results.map((item) => (
              <button className="search-result" key={`${item.type}-${item.id}`} onClick={() => onNavigate(routeFor(item))}>
                <span className="result-leading">
                  {item.image && <ImageFrame src={item.image} alt={item.imageAlt} className="result-thumb" />}
                  <span className="result-type">{item.type}</span>
                </span>
                <span>
                  <b>{item.title}</b>
                  <small>{item.subtitle} / {item.city}</small>
                </span>
                <ArrowUpRight size={15} />
              </button>
            ))}
          </div>
          {pages > 1 && (
            <div className="load-more pagination">
              <span className="result-count">Showing {Math.min((page - 1) * pageSize + 1, total)}–{Math.min(page * pageSize, total)} of {total}</span>
              <div className="detail-actions">
                <button className="text-link" disabled={page <= 1 || searching} onClick={() => setPage((p) => Math.max(1, p - 1))}>← Previous</button>
                <span className="toolbar-count">Page {page} of {Math.max(1, pages)}</span>
                <button className="text-link" disabled={page >= pages || searching} onClick={() => setPage((p) => p + 1)}>Next <ArrowRight size={15} /></button>
              </div>
            </div>
          )}
        </>
      )}
    </main>
  );
}

function SubmitPage() {
  const [form, setForm] = useState({ name: '', email: '', type: 'Brand', link: '', note: '' });
  const [submitted, setSubmitted] = useState(false);
  const [touched, setTouched] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const valid = Boolean(form.name.trim() && form.email.includes('@') && form.link.trim() && form.note.trim());

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setTouched(true);
    setSubmitError(null);
    if (!valid) return;
    setSubmitting(true);
    try {
      const kind =
        form.type === 'Event / place'
          ? 'event'
          : form.type === 'Archive correction'
            ? 'correction'
            : form.type === 'Product'
              ? 'product'
              : 'brand';
      await createSubmission({
        kind,
        title: form.name.trim(),
        source_url: form.link.trim(),
        notes: form.note.trim(),
        payload: {
          name: form.name.trim(),
          email: form.email.trim(),
          submitted_type: form.type,
        },
      });
      setSubmitted(true);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Submission failed.');
    } finally {
      setSubmitting(false);
    }
  };

  if (submitted) {
    return (
      <main className="page-shell inner-page submit-page">
        <div className="success-note">
          <IndexTag accent>SUBMISSION RECEIVED</IndexTag>
          <Check size={28} />
          <h1>Good. We’ll take a look.</h1>
          <p>Your find is in the queue. If it fits the archive, we’ll be in touch at {form.email}.</p>
          <button
            className="text-link"
            onClick={() => {
              setSubmitted(false);
              setForm({ name: '', email: '', type: 'Brand', link: '', note: '' });
              setTouched(false);
            }}
          >
            Submit another <ArrowRight size={15} />
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="page-shell inner-page submit-page">
      <PageIntro
        index="07"
        eyebrow="THE OPEN CALL / SUBMIT"
        title="Know something worth finding?"
        body="Tell us about an independent label, a cultural event, or a correction to the archive. No press releases, please."
      />
      <form className="submission-form" onSubmit={handleSubmit}>
        <div className="form-row">
          <label>
            Name or studio *
            <input
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              placeholder="Who are we hearing from?"
            />
          </label>
          <label>
            Email *
            <input
              type="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
              placeholder="hello@example.com"
            />
          </label>
        </div>
        <div className="form-row">
          <label>
            What are you submitting?
            <select value={form.type} onChange={(event) => setForm({ ...form, type: event.target.value })}>
              <option>Brand</option>
              <option>Product</option>
              <option>Event / place</option>
              <option>Archive correction</option>
            </select>
          </label>
          <label>
            Official link *
            <input
              value={form.link}
              onChange={(event) => setForm({ ...form, link: event.target.value })}
              placeholder="https://"
            />
          </label>
        </div>
        <label>
          Make the case *
          <textarea
            value={form.note}
            onChange={(event) => setForm({ ...form, note: event.target.value })}
            placeholder="What is it, where is it, and why should someone make the trip?"
            rows={6}
          />
        </label>
        {touched && !valid && (
          <p className="form-error">Please fill the marked fields with a valid email and a clear note.</p>
        )}
        {submitError && <p className="form-error">{submitError}</p>}
        <div className="form-submit">
          <span>We read every submission. Replies are not guaranteed.</span>
          <button className="solid-button" type="submit" disabled={submitting}>
            {submitting ? 'Sending…' : 'Send to the desk'} <ArrowUpRight size={15} />
          </button>
        </div>
      </form>
    </main>
  );
}

function AuthPage({
  user,
  onAuthChange,
  onNavigate,
}: {
  user: MeOut | null;
  onAuthChange: (nextUser: MeOut | null) => void;
  onNavigate: (path: string) => void;
}) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res =
        mode === 'login'
          ? await login(email.trim(), password)
          : await register(email.trim(), password, displayName.trim());
      onAuthChange({
        id: res.user_id,
        email: res.email,
        display_name: res.display_name,
        role: res.role,
        email_verified: res.email_verified,
      });
      onNavigate(res.role === 'admin' || res.role === 'moderator' ? '/admin/research' : '/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  if (user) {
    return (
      <main className="page-shell inner-page submit-page">
        <PageIntro
          index="08"
          eyebrow="ARCHIVE ACCOUNT"
          title={user.display_name}
          body={`Signed in as ${user.email} (${user.role}).`}
        />
        <div className="detail-actions">
          {(user.role === 'admin' || user.role === 'moderator') && (
            <button className="solid-button" onClick={() => onNavigate('/admin/research')}>
              Open Research Console <ArrowUpRight size={14} />
            </button>
          )}
          <button
            className="text-link"
            onClick={() => {
              void logout().finally(() => onAuthChange(null));
            }}
          >
            Sign out <ArrowRight size={14} />
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="page-shell inner-page submit-page">
      <PageIntro
        index="08"
        eyebrow="ARCHIVE ACCOUNT"
        title={mode === 'login' ? 'Sign in to the archive.' : 'Create an archive account.'}
        body="Sign in to sync saved finds or access the editorial research console."
      />
      <div className="filter-line">
        <button className={mode === 'login' ? 'filter-active' : ''} onClick={() => setMode('login')}>
          Sign in
        </button>
        <button className={mode === 'register' ? 'filter-active' : ''} onClick={() => setMode('register')}>
          Register
        </button>
      </div>
      <form className="submission-form" onSubmit={handleSubmit}>
        {mode === 'register' && (
          <label>
            Display name *
            <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} required />
          </label>
        )}
        <div className="form-row">
          <label>
            Email *
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </label>
          <label>
            Password *
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </label>
        </div>
        {error && <p className="form-error">{error}</p>}
        <div className="form-submit">
          <span>Session token is stored locally in your browser.</span>
          <button className="solid-button" type="submit" disabled={busy}>
            {busy ? 'Working…' : mode === 'login' ? 'Sign in' : 'Register'} <ArrowUpRight size={15} />
          </button>
        </div>
      </form>
    </main>
  );
}

function DetailPage({
  item,
  allItems,
  brandProducts,
  brandItem,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  item: ArchiveItem;
  allItems: ArchiveItem[];
  brandProducts: ArchiveItem[];
  brandItem?: ArchiveItem | null;
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  if (item.type === 'product') {
    return (
      <ProductDetail
        item={item}
        allItems={allItems}
        brandProducts={brandProducts}
        brandItem={brandItem ?? null}
        onNavigate={onNavigate}
        savedIds={savedIds}
        toggleSaved={toggleSaved}
      />
    );
  }
  if (item.type === 'brand') {
    return (
      <BrandDetail
        item={item}
        brandProducts={brandProducts}
        onNavigate={onNavigate}
        savedIds={savedIds}
        toggleSaved={toggleSaved}
      />
    );
  }
  return (
    <EventDetail item={item} allItems={allItems} onNavigate={onNavigate} savedIds={savedIds} toggleSaved={toggleSaved} />
  );
}

function ProductCardLink({
  product,
  onNavigate,
  saved,
  onToggleSave,
}: {
  product: ArchiveItem;
  onNavigate: (path: string) => void;
  saved: boolean;
  onToggleSave: () => void;
}) {
  return (
    <article className="product-card" {...clickableLink(routeFor(product), onNavigate)}>
      <div className="product-image">
        <ImageFrame src={product.image} alt={product.imageAlt} />
        <SaveButton saved={saved} onClick={onToggleSave} />
      </div>
      <div className="product-info">
        <div>
          <IndexTag>{product.brandName || product.category} / {product.city}</IndexTag>
          <h2>{product.title}</h2>
          <p>{product.subtitle}</p>
        </div>
        <strong>{formatPrice(product) ?? ''}</strong>
      </div>
    </article>
  );
}

function ProductDetail({
  item,
  allItems,
  brandProducts,
  brandItem,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  item: ArchiveItem;
  allItems: ArchiveItem[];
  brandProducts: ArchiveItem[];
  brandItem: ArchiveItem | null;
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const brandName = brandItem?.title || item.brandName || item.subtitle || '';
  const brandPath = brandItem ? routeFor(brandItem) : item.brandSlug ? `/brands/${item.brandSlug}` : '/brands';
  const price = formatPrice(item);
  const host = hostLabel(item.officialUrl);
  const moreFromBrand = brandProducts.filter((p) => p.id !== item.id).slice(0, 6);
  const related =
    moreFromBrand.length > 0
      ? []
      : allItems
          .filter((c) => c.id !== item.id && c.type === 'product' && (c.category === item.category || c.city === item.city))
          .slice(0, 3);

  return (
    <main className="page-shell detail-page product-detail">
      <div className="detail-crumb">
        <button onClick={() => onNavigate('/products')}>← Back to products</button>
        <IndexTag>{item.category} / {item.city}</IndexTag>
      </div>
      <div className="detail-hero product-hero">
        <div className="detail-image">
          <ImageFrame src={item.image} alt={item.imageAlt} label={brandName ? `BY ${brandName.toUpperCase()}` : item.meta} />
        </div>
        <div className="detail-copy product-copy">
          <IndexTag accent>PRODUCT / {item.category}</IndexTag>
          <h1>{item.title}</h1>
          {brandName ? (
            <button className="product-brand-byline" onClick={() => onNavigate(brandPath)}>
              by <b>{brandName}</b> <ArrowUpRight size={14} />
            </button>
          ) : (
            <p className="product-brand-byline is-unavailable">Brand record not loaded</p>
          )}
          <p className="product-price">{price ?? 'Price not recorded in the archive'}</p>

          {item.description ? (
            <p className="detail-description">{item.description}</p>
          ) : (
            <p className="detail-unavailable">
              No description is recorded for this product in the UNFOUND archive yet. The details on the
              brand&rsquo;s own product page are the verified source.
            </p>
          )}

          <dl className="product-details">
            <div>
              <dt>Brand</dt>
              <dd>{brandName || '—'}</dd>
            </div>
            <div>
              <dt>Category</dt>
              <dd>{item.category}</dd>
            </div>
            <div>
              <dt>Availability</dt>
              <dd>{item.availability ? item.availability.replace(/_/g, ' ') : 'Not recorded — check on the brand website'}</dd>
            </div>
            <div>
              <dt>Sizes / colours / materials / care</dt>
              <dd>Not recorded in the archive. Choose options, if offered, on the brand&rsquo;s product page.</dd>
            </div>
            {item.tags.length > 0 && (
              <div>
                <dt>Tags</dt>
                <dd>{item.tags.join(' / ')}</dd>
              </div>
            )}
          </dl>

          <div className="detail-actions product-actions">
            {item.officialUrl ? (
              <a className="solid-button buy-button" href={item.officialUrl} target="_blank" rel="noreferrer" style={{ textDecoration: 'none' }}>
                BUY ON BRAND WEBSITE <ArrowUpRight size={15} />
              </a>
            ) : (
              <span className="buy-unavailable">No official product link recorded</span>
            )}
            <SaveButton saved={savedIds.includes(item.id)} onClick={() => toggleSaved(item.id, item)} />
          </div>
          {host && (
            <p className="product-source">
              Official product page: <a href={item.officialUrl} target="_blank" rel="noreferrer">{host}</a>
            </p>
          )}
          <p className="product-purchase-note">
            Purchasing happens on {brandName ? `${brandName}’s` : 'the brand’s'} own website. UNFOUND does not hold
            stock, offer sizes or run a checkout — saving here keeps the product in your archive list.
          </p>
        </div>
      </div>

      <div className="detail-lower product-lower">
        <div>
          <IndexTag>{moreFromBrand.length > 0 ? `MORE FROM ${brandName.toUpperCase()}` : 'MORE FROM THE INDEX'}</IndexTag>
          {moreFromBrand.length > 0 ? (
            <div className="product-grid detail-more-grid">
              {moreFromBrand.map((p) => (
                <ProductCardLink
                  key={p.id}
                  product={p}
                  onNavigate={onNavigate}
                  saved={savedIds.includes(p.id)}
                  onToggleSave={() => toggleSaved(p.id, p)}
                />
              ))}
            </div>
          ) : (
            <div className="related-list">
              {related.map((relatedItem) => (
                <button key={`${relatedItem.type}-${relatedItem.id}`} onClick={() => onNavigate(routeFor(relatedItem))}>
                  <span>{relatedItem.type}</span>
                  <b>{relatedItem.title}</b>
                  <ArrowUpRight size={14} />
                </button>
              ))}
              {related.length === 0 && <p className="detail-unavailable">No related products are loaded yet.</p>}
            </div>
          )}
        </div>
      </div>
    </main>
  );
}

function BrandDetail({
  item,
  brandProducts,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  item: ArchiveItem;
  brandProducts: ArchiveItem[];
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const host = hostLabel(item.officialUrl);
  const location = [item.cityName, item.region, item.country].filter(Boolean).join(' / ');
  return (
    <main className="page-shell detail-page brand-detail">
      <div className="detail-crumb">
        <button onClick={() => onNavigate('/brands')}>← Back to labels</button>
        <IndexTag>{item.city} / {item.category}</IndexTag>
      </div>
      <div className="detail-hero">
        <div className="detail-image">
          <ImageFrame src={item.image} alt={item.imageAlt} label={item.meta} />
        </div>
        <div className="detail-copy">
          <IndexTag accent>LABEL / {item.city}</IndexTag>
          <h1>{item.title}</h1>
          {item.subtitle && <p className="detail-subtitle">{item.subtitle}</p>}
          {item.description && item.description !== item.subtitle && <p className="detail-description">{item.description}</p>}
          <div className="detail-actions">
            <SaveButton saved={savedIds.includes(item.id)} onClick={() => toggleSaved(item.id, item)} />
            {item.officialUrl ? (
              <a className="solid-button" href={item.officialUrl} target="_blank" rel="noreferrer" style={{ textDecoration: 'none' }}>
                Visit official website <ArrowUpRight size={14} />
              </a>
            ) : (
              <span className="buy-unavailable">No official website recorded</span>
            )}
          </div>
          <div className="detail-facts">
            <div><span>LOCATION</span><b>{location || item.city}</b></div>
            <div><span>INDEXED AS</span><b>{item.category}</b></div>
            <div><span>ALSO TAGGED</span><b>{item.tags.join(' / ') || '—'}</b></div>
          </div>
          {host && (
            <p className="product-source">
              Official site: <a href={item.officialUrl} target="_blank" rel="noreferrer">{host}</a>
            </p>
          )}
        </div>
      </div>

      <div className="brand-catalogue">
        <div className="section-heading category-section-head">
          <div className="section-label">
            <LotusMark className="section-mark" />
            <IndexTag>OBJECTS BY {item.title.toUpperCase()}</IndexTag>
          </div>
          <span>{brandProducts.length} published objects</span>
        </div>
        {brandProducts.length > 0 ? (
          <div className="product-grid">
            {brandProducts.map((p) => (
              <ProductCardLink
                key={p.id}
                product={p}
                onNavigate={onNavigate}
                saved={savedIds.includes(p.id)}
                onToggleSave={() => toggleSaved(p.id, p)}
              />
            ))}
          </div>
        ) : (
          <p className="detail-unavailable">
            No published objects are loaded for this label yet. Its products appear here once the index loads them.
          </p>
        )}
        <button className="text-link" onClick={() => onNavigate('/products')}>
          Browse all objects <ArrowRight size={15} />
        </button>
      </div>
    </main>
  );
}

function EventDetail({
  item,
  allItems,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  item: ArchiveItem;
  allItems: ArchiveItem[];
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const externalHref = item.ticketUrl || item.sourceUrl;
  const related = allItems
    .filter((candidate) => candidate.id !== item.id && candidate.type === 'event' && candidate.city === item.city)
    .slice(0, 3);
  const when = item.startsAt
    ? new Date(item.startsAt).toLocaleString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
    : null;
  return (
    <main className="page-shell detail-page">
      <div className="detail-crumb">
        <button onClick={() => onNavigate('/events')}>← Back to events</button>
        <IndexTag>{item.city} / {item.category}</IndexTag>
      </div>
      <div className="detail-hero">
        <div className="detail-image">
          <ImageFrame src={item.image} alt={item.imageAlt} label={item.meta} />
        </div>
        <div className="detail-copy">
          <IndexTag accent>EVENT / {item.city}</IndexTag>
          <h1>{item.title}</h1>
          {item.subtitle && <p className="detail-subtitle">{item.subtitle}</p>}
          {item.description && <p className="detail-description">{item.description}</p>}
          <div className="detail-actions">
            <SaveButton saved={savedIds.includes(item.id)} onClick={() => toggleSaved(item.id, item)} />
            {externalHref ? (
              <a className="solid-button" href={externalHref} target="_blank" rel="noreferrer" style={{ textDecoration: 'none' }}>
                View ticket details <ArrowUpRight size={14} />
              </a>
            ) : (
              <span className="buy-unavailable">No ticket link recorded</span>
            )}
          </div>
          <div className="detail-facts">
            <div><span>WHEN</span><b>{when || item.meta || '—'}</b></div>
            <div><span>WHERE</span><b>{[item.venue, item.cityName].filter(Boolean).join(' / ') || item.city}</b></div>
            <div><span>ABOUT</span><b>{item.tags.join(' / ') || item.category}</b></div>
          </div>
          {item.sourceAttribution && <p className="product-source">Source: {item.sourceAttribution}</p>}
        </div>
      </div>
      {related.length > 0 && (
        <div className="detail-lower">
          <div>
            <IndexTag>MORE NEAR {item.city}</IndexTag>
            <div className="related-list">
              {related.map((relatedItem) => (
                <button key={`${relatedItem.type}-${relatedItem.id}`} onClick={() => onNavigate(routeFor(relatedItem))}>
                  <span>{relatedItem.type}</span>
                  <b>{relatedItem.title}</b>
                  <ArrowUpRight size={14} />
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

function CollectionDetailPage({
  collection,
  allItems,
  onNavigate,
  savedIds,
  toggleSaved,
}: {
  collection: ArchiveItem;
  allItems: ArchiveItem[];
  onNavigate: (path: string) => void;
  savedIds: string[];
  toggleSaved: (id: string, item?: ArchiveItem) => void;
}) {
  const members = collection.collectionItems ?? [];
  const [fetched, setFetched] = useState<Record<string, ArchiveItem>>({});

  useEffect(() => {
    let cancelled = false;
    const missing = members.filter(
      (m) => m.entityType === 'product' && !allItems.some((it) => it.uuid === m.uuid) && !fetched[m.uuid]
    );
    missing.forEach((m) => {
      getProductById(m.uuid)
        .then((p) => {
          if (!cancelled) setFetched((prev) => ({ ...prev, [m.uuid]: productToItem(p) }));
        })
        .catch(() => undefined);
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [collection.id]);

  const resolved = members
    .map((m) => ({
      note: m.note,
      item: allItems.find((it) => it.uuid === m.uuid) ?? fetched[m.uuid],
    }))
    .filter((r) => r.item && !isExcludedFromDiscovery(r.item!, allItems));
  const products = resolved.filter((r) => r.item?.type === 'product');
  const others = resolved.filter((r) => r.item && r.item.type !== 'product');

  return (
    <main className="page-shell detail-page collection-detail">
      <div className="detail-crumb">
        <button onClick={() => onNavigate('/collections')}>← Back to collections</button>
        <IndexTag>EDITORIAL COLLECTION</IndexTag>
      </div>
      <TypographicCover title={collection.title} kicker={collection.meta} seed={collection.id} className="collection-hero-cover" />
      <div className="collection-article-intro">
        <IndexTag accent>THE EDIT</IndexTag>
        <h1>{collection.title}</h1>
        {collection.description ? (
          <p>{collection.description}</p>
        ) : (
          <p className="detail-unavailable">No editorial introduction is recorded for this collection yet.</p>
        )}
        <span className="row-meta">{resolved.length} curated records · covers are typographic placeholders</span>
      </div>

      {products.length > 0 && (
        <div className="product-grid collection-products">
          {products.map(({ item, note }) => (
            <div key={item!.id}>
              <ProductCardLink
                product={item!}
                onNavigate={onNavigate}
                saved={savedIds.includes(item!.id)}
                onToggleSave={() => toggleSaved(item!.id, item!)}
              />
              {note && <p className="collection-item-note">{note}</p>}
            </div>
          ))}
        </div>
      )}
      {others.length > 0 && (
        <div className="related-list collection-others">
          {others.map(({ item, note }) => (
            <button key={item!.id} onClick={() => onNavigate(routeFor(item!))}>
              <span>{item!.type}</span>
              <b>{item!.title}{note ? ` — ${note}` : ''}</b>
              <ArrowUpRight size={14} />
            </button>
          ))}
        </div>
      )}
      {resolved.length === 0 && members.length > 0 && (
        <p className="detail-unavailable">Curated records are still loading from the index.</p>
      )}
      {members.length === 0 && (
        <p className="detail-unavailable">This collection has no curated records recorded yet.</p>
      )}
      <div className="category-note-strip">
        <IndexTag accent>HOW COVERS WORK HERE</IndexTag>
        <p>
          Collection covers are solid-colour typographic placeholders — no borrowed or random imagery is used for
          editorial covers. Product photographs inside belong to their brands and link to the official product pages.
        </p>
      </div>
    </main>
  );
}

function EmptyState({ text, onReset }: { text: string; onReset: () => void }) {
  return (
    <div className="empty-state">
      <IndexTag>NO MATCHES</IndexTag>
      <p>{text}</p>
      <button className="text-link" onClick={onReset}>Reset filters <ArrowRight size={15} /></button>
    </div>
  );
}

function SearchModal({
  allItems,
  onClose,
  onNavigate,
  triggerRef,
}: {
  allItems: ArchiveItem[];
  onClose: () => void;
  onNavigate: (path: string) => void;
  triggerRef?: React.RefObject<HTMLElement | null>;
}) {
  const modalRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<ArchiveItem[]>(allItems.slice(0, 5));

  // Focus the input when the dialog opens.
  useEffect(() => {
    if (!modalRef.current) return;
    const input = modalRef.current.querySelector<HTMLInputElement>('input');
    input?.focus();
  }, []);

  const handleClose = () => {
    // Return focus to the trigger when the dialog closes.
    triggerRef?.current?.focus();
    onClose();
  };

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setResults(allItems.slice(0, 5));
      return;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      searchCatalogue({ q: trimmed, page_size: 5 })
        .then((res) => {
          if (!cancelled) {
            setResults(res.items.map(searchHitToItem).filter((item) => !isExcludedFromDiscovery(item, allItems)));
          }
        })
        .catch(() => {
          if (!cancelled) {
            setResults(
              allItems
                .filter((item) =>
                  localSearchMatches(trimmed, item.title, item.brandName, item.subtitle, item.city, item.tags.join(' '))
                )
                .slice(0, 5)
            );
          }
        });
    }, 150);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, allItems]);

  const trimmedQuery = query.trim();

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape') {
      event.stopPropagation();
      handleClose();
      return;
    }
    // Trap Tab and Shift+Tab inside the dialog.
    if (event.key !== 'Tab') return;
    const focusable = modalRef.current?.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    );
    if (!focusable || focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && (document.activeElement === first || document.activeElement === modalRef.current)) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  return (
    <div className="modal-backdrop" onMouseDown={handleClose} onKeyDown={(event) => { if (event.key === 'Escape') handleClose(); }}>
      <div
        className="search-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Search the archive"
        ref={modalRef}
        onMouseDown={(event) => event.stopPropagation()}
        onKeyDown={handleKeyDown}
      >
        <div className="modal-head">
          <IndexTag>FAST SEARCH</IndexTag>
          <button onClick={handleClose} aria-label="Close search"><X size={18} /></button>
        </div>
        <div className="modal-input">
          <Search size={18} />
          <input
            autoFocus
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Try “silver jewellery” or “MUM”"
          />
          <kbd>ESC</kbd>
        </div>
        <div className="modal-results">
          {results.map((item) => (
                          <button
              key={`${item.type}-${item.id}`}
              onClick={() => {
                onNavigate(routeFor(item));
                handleClose();
              }}
            >
              <span>{item.type}</span>
              <b>{item.title}</b>
              <small>{item.subtitle} / {item.city}</small>
              <ArrowUpRight size={14} />
            </button>
          ))}
        </div>
        <div className="modal-foot">
          <button
            className="text-link"
            onClick={() => {
              onNavigate(trimmedQuery ? `/search?q=${encodeURIComponent(trimmedQuery)}` : '/search');
              handleClose();
            }}
          >
            {trimmedQuery ? `See all results for “${trimmedQuery}”` : 'Open full search'} <ArrowRight size={14} />
          </button>
          <span>⌘ K</span>
        </div>
        {/* Keep focus inside the dialog: Tab past the last element wraps to the input. */}
        {query.length === 0 && (
          <span style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>
            keep focus inside search
          </span>
        )}
      </div>
    </div>
  );
}

function SavedDrawer({
  savedItems,
  synced = false,
  onClose,
  onNavigate,
  onRemove,
  triggerRef,
}: {
  savedItems: ArchiveItem[];
  synced?: boolean;
  onClose: () => void;
  onNavigate: (path: string) => void;
  onRemove: (id: string, item?: ArchiveItem) => void;
  triggerRef?: React.RefObject<HTMLElement | null>;
}) {
  const drawerRef = useRef<HTMLDivElement | null>(null);
  const firstItemRef = useRef<HTMLDivElement | null>(null);

  // Focus the first saved item when the drawer opens.
  useEffect(() => {
    if (!drawerRef.current) return;
    const first = drawerRef.current.querySelector<HTMLDivElement>('.saved-item');
    first?.focus();
  }, []);

  const handleClose = () => {
    // Return focus to the trigger when the drawer closes.
    triggerRef?.current?.focus();
    onClose();
  };

  return (
    <div className="drawer-backdrop" onMouseDown={handleClose} onKeyDown={(event) => { if (event.key === 'Escape') handleClose(); }}>
      <aside
        className="saved-drawer"
        ref={drawerRef}
        role="dialog"
        aria-modal="true"
        aria-label="Saved archive"
        onMouseDown={(event) => event.stopPropagation()}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            event.stopPropagation();
            handleClose();
          }
        }}
      >
        <div className="drawer-head">
          <div>
            <IndexTag accent>SAVED ARCHIVE</IndexTag>
            <h2>{String(savedItems.length).padStart(2, '0')} things to return to.</h2>
          </div>
          <button onClick={handleClose} aria-label="Close saved archive"><X size={18} /></button>
        </div>
        {savedItems.length ? (
          <div className="saved-list">
            {savedItems.map((item) => (
              <div
                className="saved-item"
                role="button"
                tabIndex={0}
                key={`${item.type}-${item.id}`}
                onClick={() => {
                  onNavigate(routeFor(item));
                  onClose();
                }}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    onNavigate(routeFor(item));
                    onClose();
                  }
                }}
              >
                <ImageFrame src={item.image} alt={item.imageAlt} />
                <span>
                  <IndexTag>{item.type} / {item.city}</IndexTag>
                  <b>{item.title}</b>
                  <small>{item.subtitle}</small>
                </span>
                <button
                  className="remove-save"
                  onClick={(event) => {
                    event.stopPropagation();
                    onRemove(item.id, item);
                  }}
                  aria-label={`Remove ${item.title}`}
                >
                  <X size={14} />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <div className="drawer-empty">
            <Bookmark size={22} strokeWidth={1} />
            <p>Nothing saved yet.<br />The good things are still out there.</p>
          </div>
        )}
        <div className="drawer-foot">{synced ? 'Synced to your account and this device' : 'Saved locally on this device'}</div>
      </aside>
    </div>
  );
}

function Footer({ onNavigate }: { onNavigate: (path: string) => void }) {
  return (
    <footer className="site-footer page-shell">
      <div className="footer-wordmark">UNFOUND</div>
      <div className="footer-note">Find things worth finding.<br />An independent archive from India.</div>
      <div className="footer-links">
        <button onClick={() => onNavigate('/submit')}>Submit a find</button>
        <button onClick={() => onNavigate('/search')}>Search the archive</button>
        <span>© 2026 UNFOUND</span>
      </div>
    </footer>
  );
}

function App() {
  const [path, setPath] = useState(() => `${window.location.pathname}${window.location.search}`);
  const [brands, setBrands] = useState<ArchiveItem[]>([]);
  const [products, setProducts] = useState<ArchiveItem[]>([]);
  const [totalProducts, setTotalProducts] = useState(0);
  const [events, setEvents] = useState<ArchiveItem[]>([]);
  const [collections, setCollections] = useState<ArchiveItem[]>([]);
  const [brandsState, setBrandsState] = useState({ loading: true, error: null as string | null });
  const [productsState, setProductsState] = useState({ loading: true, error: null as string | null });
  const [eventsState, setEventsState] = useState({ loading: true, error: null as string | null });
  const [collectionsState, setCollectionsState] = useState({ loading: true, error: null as string | null });
  const [user, setUser] = useState<MeOut | null>(null);
  const [detailItem, setDetailItem] = useState<ArchiveItem | null>(null);
  const [detailBrandItem, setDetailBrandItem] = useState<ArchiveItem | null>(null);
  const [detailBrandProducts, setDetailBrandProducts] = useState<ArchiveItem[]>([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [savedExtras, setSavedExtras] = useState<ArchiveItem[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [savedOpen, setSavedOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const mobileNavRef = useRef<HTMLDivElement | null>(null);
  const menuToggleRef = useRef<HTMLButtonElement | null>(null);
  const searchTriggerRef = useRef<HTMLButtonElement | null>(null);
  const savedTriggerRef = useRef<HTMLButtonElement | null>(null);
  const brandsRequestRef = useRef<Promise<BrandOut[]> | null>(null);

  const fetchBrandsOnce = useCallback((force = false) => {
    if (force || !brandsRequestRef.current) {
      brandsRequestRef.current = getBrands({ page_size: 100 })
        .then((res) => res.items)
        .catch((err) => {
          brandsRequestRef.current = null;
          throw err;
        });
    }
    return brandsRequestRef.current;
  }, []);

  const allItems = useMemo(
    () => [...brands, ...products, ...events, ...collections],
    [brands, products, events, collections]
  );
  const catalogueReady = !brandsState.loading && !productsState.loading && !eventsState.loading;
  const { savedIds, toggleSaved } = useSavedArchive(user, allItems, catalogueReady);

  const loadBrands = useCallback(async (force = false) => {
    setBrandsState({ loading: true, error: null });
    try {
      const items = await fetchBrandsOnce(force);
      setBrands(items.map(brandToItem));
      setBrandsState({ loading: false, error: null });
    } catch (err) {
      setBrandsState({ loading: false, error: err instanceof Error ? err.message : 'Could not load labels.' });
    }
  }, [fetchBrandsOnce]);

  const loadProducts = useCallback(async () => {
    setProductsState({ loading: true, error: null });
    try {
      const res = await getProducts({ page: 1, page_size: 48 });
      // Reuse the in-flight brands request so the page does not double-fetch it.
      const brandItems = await fetchBrandsOnce().catch(() => [] as BrandOut[]);
      const brandMap = new Map(brandItems.map((b) => [b.id, b]));
      setProducts(
        res.items.map((p) => {
          const b = brandMap.get(p.brand_id);
          return productToItem(p, b?.name, b?.city, b?.name);
        })
      );
      setTotalProducts(res.total);
      setProductsState({ loading: false, error: null });
    } catch (err) {
      setProductsState({ loading: false, error: err instanceof Error ? err.message : 'Could not load objects.' });
    }
  }, [fetchBrandsOnce]);

  const loadEvents = useCallback(async () => {
    setEventsState({ loading: true, error: null });
    try {
      const res = await getEvents({ page_size: 100 });
      setEvents(res.items.map(eventToItem));
      setEventsState({ loading: false, error: null });
    } catch (err) {
      setEventsState({ loading: false, error: err instanceof Error ? err.message : 'Could not load events.' });
    }
  }, []);

  const loadCollections = useCallback(async () => {
    setCollectionsState({ loading: true, error: null });
    try {
      const publicCols = await getPublicCollections();
      setCollections(
        publicCols.map((col) => ({
          id: col.slug,
          uuid: col.id,
          type: 'collection' as const,
          title: col.title,
          subtitle: `${col.items.length} curated records`,
          description: col.description ?? '',
          category: 'Editorial Edit',
          city: 'INDIA',
          cityName: 'India',
          meta: `${String(col.items.length).padStart(2, '0')} ITEMS / CURATED EDIT`,
          collectionItems: [...col.items]
            .sort((a, b) => a.position - b.position)
            .map((ci) => ({ uuid: ci.entity_id, entityType: ci.entity_type, note: ci.note ?? null })),
          image: '',
          imageAlt: col.title,
          tags: ['Curated', 'India'],
        }))
      );
      setCollectionsState({ loading: false, error: null });
    } catch (err) {
      setCollectionsState({ loading: false, error: err instanceof Error ? err.message : 'Could not load collections.' });
    }
  }, []);

  // Each resource loads on its own so one failed request never empties the app.
  useEffect(() => {
    void loadBrands();
    void loadProducts();
    void loadEvents();
    void loadCollections();

    if (getStoredToken()) {
      getMe()
        .then(setUser)
        .catch(() => setUser(null));
    }
    const handleAuthExpired = () => setUser(null);
    window.addEventListener(AUTH_EXPIRED_EVENT, handleAuthExpired);
    const handlePopState = () => setPath(`${window.location.pathname}${window.location.search}`);
    window.addEventListener('popstate', handlePopState);
    return () => {
      window.removeEventListener('popstate', handlePopState);
      window.removeEventListener(AUTH_EXPIRED_EVENT, handleAuthExpired);
    };
  }, [loadBrands, loadProducts, loadEvents, loadCollections]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setSearchOpen(true);
      }
      if (event.key === 'Escape') {
        setSearchOpen(false);
        setSavedOpen(false);
        setMobileNavOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Mobile navigation: focus the first item on open and return focus to the toggle on close.
  useEffect(() => {
    if (mobileNavOpen) {
      const first = mobileNavRef.current?.querySelector<HTMLButtonElement>('button');
      first?.focus();
    } else {
      // Return focus to the menu toggle when the navigation closes.
      menuToggleRef.current?.focus();
    }
  }, [mobileNavOpen]);

  // Resolve saved records that are not in the loaded catalogue pages.
  useEffect(() => {
    if (!catalogueReady) return;
    const known = new Set(allItems.flatMap((item) => [item.id, item.uuid].filter(Boolean) as string[]));
    const missing = savedIds.filter((id) => !known.has(id));
    if (missing.length === 0) return;
    let cancelled = false;
    const resolve = async (id: string): Promise<ArchiveItem | null> => {
      try {
        return brandToItem(await getBrandById(id));
      } catch {
        // not a brand
      }
      try {
        return await getEventBySlug(id).then(eventToItem);
      } catch {
        // not an event slug
      }
      try {
        const product = await getProductById(id);
        const brand = await getBrandById(product.brand_id).catch(() => null);
        return productToItem(product, brand?.name, brand?.city, brand?.name);
      } catch {
        return null;
      }
    };
    void Promise.all(missing.map(resolve)).then((resolved) => {
      if (cancelled) return;
      const found = resolved.filter((item): item is ArchiveItem => item !== null);
      if (found.length) setSavedExtras((prev) => [...prev.filter((p) => !found.some((f) => f.id === p.id)), ...found]);
    });
    return () => {
      cancelled = true;
    };
  }, [savedIds, allItems, catalogueReady]);

  const pathname = path.split('?')[0];
  const segments = pathname.split('/').filter(Boolean);
  const route = segments[0] ?? '';
  const detailSlugOrId = segments[1] ?? '';
  const searchQuery = new URLSearchParams(path.split('?')[1] ?? '').get('q') ?? '';

  useEffect(() => {
    let cancelled = false;
    setDetailItem(null);
    setDetailBrandItem(null);
    setDetailBrandProducts([]);
    setDetailError(null);
    if (!detailSlugOrId || !['brands', 'products', 'events'].includes(route)) {
      setDetailLoading(false);
      return;
    }
    setDetailLoading(true);
    const run = async () => {
      try {
        if (route === 'brands') {
          const b = await getBrandBySlug(detailSlugOrId);
          if (cancelled) return;
          setDetailItem(brandToItem(b));
          const prods = await getBrandProducts(detailSlugOrId, { page_size: 24 }).catch(() => null);
          if (!cancelled && prods) {
            setDetailBrandProducts(prods.items.map((p) => productToItem(p, b.name, b.city, b.name)));
          }
        } else if (route === 'products') {
          const p = await getProductById(detailSlugOrId);
          if (cancelled) return;
          const known = brands.find((b) => b.uuid === p.brand_id);
          let brandItem: ArchiveItem | null = known ?? null;
          let brandSlug = known?.id;
          let brandTitle = known?.title;
          let brandCity = known?.cityName;
          if (!brandItem) {
            try {
              const b = await getBrandById(p.brand_id);
              if (cancelled) return;
              brandItem = brandToItem(b);
              brandSlug = b.slug;
              brandTitle = b.name;
              brandCity = b.city ?? undefined;
            } catch {
              // Brand record unavailable: page still renders with the product record.
            }
          }
          setDetailBrandItem(brandItem);
          setDetailItem(productToItem(p, brandTitle, brandCity, brandTitle));
          if (brandSlug) {
            const prods = await getBrandProducts(brandSlug, { page_size: 24 }).catch(() => null);
            if (!cancelled && prods) {
              setDetailBrandProducts(prods.items.map((prod) => productToItem(prod, brandTitle, brandCity, brandTitle)));
            }
          }
        } else if (route === 'events') {
          const e = await getEventBySlug(detailSlugOrId);
          if (!cancelled) setDetailItem(eventToItem(e));
        }
      } catch {
        if (!cancelled) setDetailError('not_found');
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    };
    void run();
    return () => {
      cancelled = true;
    };
  }, [route, detailSlugOrId, brands]);

  const navigate = (nextPath: string) => {
    window.history.pushState({}, '', nextPath);
    setPath(nextPath);
    setSearchOpen(false);
    setMobileNavOpen(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const itemFromPath = detailSlugOrId
    ? allItems.find((item) => (item.id === detailSlugOrId || item.uuid === detailSlugOrId) && `${item.type}s` === route) ?? detailItem
    : undefined;

  const savedItems = [...allItems, ...savedExtras].filter(
    (item, index, list) =>
      (savedIds.includes(item.id) || (item.uuid ? savedIds.includes(item.uuid) : false)) &&
      list.findIndex((other) => other.type === item.type && other.id === item.id) === index
  );

  const isDetailRoute = ['brands', 'products', 'events'].includes(route) && Boolean(detailSlugOrId);
  const publicLoadErrors: { label: string; retry: () => void }[] = [
    ...(brandsState.error ? [{ label: 'labels', retry: () => void loadBrands() }] : []),
    ...(productsState.error ? [{ label: 'objects', retry: () => void loadProducts() }] : []),
    ...(eventsState.error ? [{ label: 'events', retry: () => void loadEvents() }] : []),
    ...(collectionsState.error ? [{ label: 'collections', retry: () => void loadCollections() }] : []),
  ];

  const page =
    path.startsWith('/admin/photo-check') ? (
      <PhotoCheckAdminPage user={user} onNavigate={navigate} />
    ) : path.startsWith('/admin/research') ? (
      <ResearchAdminPage user={user} onNavigate={navigate} />
    ) : route === 'sale-radar' ? (
      <SaleRadarPage user={user} onNavigate={navigate} />
    ) : route === 'auth' ? (
      <AuthPage user={user} onAuthChange={setUser} onNavigate={navigate} />
    ) : itemFromPath?.type === 'collection' ? (
      <CollectionDetailPage
        collection={itemFromPath}
        allItems={allItems}
        onNavigate={navigate}
        savedIds={savedIds}
        toggleSaved={toggleSaved}
      />
    ) : isDetailRoute && detailLoading && !detailItem ? (
      <main className="page-shell inner-page">
        <div className="empty-state" role="status"><IndexTag>LOADING RECORD</IndexTag><p>Checking the archive…</p></div>
      </main>
    ) : itemFromPath ? (
      <DetailPage
        item={itemFromPath}
        allItems={allItems}
        brandProducts={detailBrandProducts.length ? detailBrandProducts : products.filter((p) => p.brandSlug === itemFromPath.brandSlug)}
        brandItem={
          detailBrandItem ??
          (itemFromPath.type === 'product' && itemFromPath.brandSlug
            ? brands.find((b) => b.id === itemFromPath.brandSlug) ?? null
            : null)
        }
        onNavigate={navigate}
        savedIds={savedIds}
        toggleSaved={toggleSaved}
      />
    ) : (route === 'collections' && detailSlugOrId) || (isDetailRoute && detailError) ? (
      <NotFoundPage onNavigate={navigate} />
    ) : route === 'discover' ? (
      <DiscoverPage brands={brands} products={products} events={events} collections={collections} onNavigate={navigate} savedIds={savedIds} toggleSaved={toggleSaved} />
    ) : route === 'brands' && !detailSlugOrId ? (
      <BrandsPage brands={brands} loading={brandsState.loading} error={brandsState.error} onRetry={() => void loadBrands()} onNavigate={navigate} savedIds={savedIds} toggleSaved={toggleSaved} />
    ) : route === 'products' && !detailSlugOrId ? (
      <ProductsPage brands={brands} onNavigate={navigate} savedIds={savedIds} toggleSaved={toggleSaved} />
    ) : route === 'events' && !detailSlugOrId ? (
      <EventsPage events={events} loading={eventsState.loading} error={eventsState.error} onRetry={() => void loadEvents()} onNavigate={navigate} savedIds={savedIds} toggleSaved={toggleSaved} />
    ) : route === 'collections' ? (
      collectionsState.error ? <DataError message={collectionsState.error} onRetry={() => void loadCollections()} /> : <CollectionsPage collections={collections} onNavigate={navigate} />
    ) : route === 'categories' && detailSlugOrId ? (
      <CategoryPage
        slug={detailSlugOrId}
        brands={brands}
        products={products}
        onNavigate={navigate}
        savedIds={savedIds}
        toggleSaved={toggleSaved}
      />
    ) : route === 'categories' ? (
      <CategoriesPage brands={brands} products={products} onNavigate={navigate} />
    ) : route === 'art' ? (
      <ArtPage brands={brands} products={products} onNavigate={navigate} savedIds={savedIds} toggleSaved={toggleSaved} />
    ) : route === 'search' ? (
      <SearchPage allItems={allItems} onNavigate={navigate} initialQuery={searchQuery} />
    ) : route === 'submit' ? (
      <SubmitPage />
    ) : route === '' ? (
      <>
        {publicLoadErrors.length > 0 && (
          <div className="page-shell">
            <div className="empty-state data-error" role="alert">
              <IndexTag accent>PARTIAL LOAD</IndexTag>
              <p>Some sections did not load: {publicLoadErrors.map((e) => e.label).join(', ')}. Other parts of the page still work.</p>
              <button className="text-link" onClick={() => publicLoadErrors.forEach((e) => e.retry())}>Try again <ArrowRight size={15} /></button>
            </div>
          </div>
        )}
        <HomePage brands={brands} products={products} events={events} collections={collections} onNavigate={navigate} />
      </>
    ) : (
      <NotFoundPage onNavigate={navigate} />
    );

  return (
    <div className="app-shell">
      <Masthead
        path={path}
        savedCount={savedIds.length}
        liveCount={brands.length + totalProducts + events.length}
        user={user}
        onNavigate={navigate}
        onSearch={() => { searchTriggerRef.current?.focus(); setSearchOpen(true); }}
        onSaved={() => { savedTriggerRef.current?.focus(); setSavedOpen(true); }}
        searchTriggerRef={searchTriggerRef}
        savedTriggerRef={savedTriggerRef}
      />
      <button
        ref={menuToggleRef}
        className="mobile-menu-toggle"
        onClick={() => setMobileNavOpen(!mobileNavOpen)}
        aria-label={mobileNavOpen ? 'Close navigation' : 'Open navigation'}
        aria-expanded={mobileNavOpen}
        aria-controls="mobile-navigation"
      >
        {mobileNavOpen ? <X size={20} /> : <Menu size={20} />}
      </button>
      {mobileNavOpen && (
        <>
          <div
            className="mobile-nav-backdrop"
            onMouseDown={() => setMobileNavOpen(false)}
            onKeyDown={(event) => { if (event.key === 'Escape') setMobileNavOpen(false); }}
          />
          <div
            className="mobile-nav"
            id="mobile-navigation"
            role="dialog"
            aria-modal="true"
            aria-label="Site navigation"
            ref={mobileNavRef}
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                event.stopPropagation();
                setMobileNavOpen(false);
                return;
              }
              if (event.key !== 'Tab') return;
              const focusable = mobileNavRef.current?.querySelectorAll<HTMLElement>(
                'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
              );
              if (!focusable || focusable.length === 0) return;
              const first = focusable[0];
              const last = focusable[focusable.length - 1];
              if (event.shiftKey && (document.activeElement === first || document.activeElement === mobileNavRef.current)) {
                event.preventDefault();
                last.focus();
              } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
              }
            }}
          >
            {[
              { label: 'Home', path: '/' },
              { label: 'Discover', path: '/discover' },
              { label: 'Brands', path: '/brands' },
              { label: 'Products', path: '/products' },
              { label: 'What’s happening', path: '/events' },
              { label: 'Collections', path: '/collections' },
              { label: 'Categories', path: '/categories' },
              { label: 'Art', path: '/art' },
              { label: 'Sale Radar', path: '/sale-radar' },
              ...(user?.role === 'admin' || user?.role === 'moderator'
                ? [
                    { label: 'Research', path: '/admin/research' },
                    { label: 'Photo Check', path: '/admin/photo-check' },
                  ]
                : []),
              { label: 'Search', path: '/search' },
              { label: 'Submit', path: '/submit' },
              { label: user ? `Account — ${user.display_name}` : 'Sign in', path: '/auth' },
            ].map((item) => (
              <button
                key={item.path}
                onClick={() => {
                  navigate(item.path);
                  menuToggleRef.current?.focus();
                }}
              >
                {item.label}
              </button>
            ))}
          </div>
        </>
      )}
      {page}
      {searchOpen && <SearchModal allItems={allItems} onClose={() => setSearchOpen(false)} onNavigate={navigate} triggerRef={searchTriggerRef} />}
      {savedOpen && (
        <SavedDrawer
          savedItems={savedItems}
          synced={Boolean(user)}
          onClose={() => setSavedOpen(false)}
          onNavigate={navigate}
          onRemove={toggleSaved}
          triggerRef={savedTriggerRef}
        />
      )}
    </div>
  );
}

export default App;

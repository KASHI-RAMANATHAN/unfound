import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { ArrowUpRight, Search, X } from 'lucide-react';
import { searchCatalogue, searchHitToItem, type SearchHit } from '@/lib/api';
import { isExcludedFromDiscovery } from '@/data/categories';

type Props = {
  onNavigate: (path: string) => void;
  variant?: 'nav' | 'home';
  placeholder?: string;
};

function hitPath(hit: SearchHit): string {
  if (hit.entity_type === 'brand') return `/brands/${hit.slug}`;
  if (hit.entity_type === 'event') return `/events/${hit.slug}`;
  return `/products/${hit.id}`;
}

function hitDetail(hit: SearchHit): string {
  const tags = hit.tags?.slice(0, 2) ?? [];
  return [hit.subtitle, hit.city, ...tags].filter(Boolean).join(' / ');
}

/**
 * Catalogue search with debounced suggestions. Results come from the live
 * /api/v1/search endpoint; nothing is mocked.
 */
export function ArchiveSearchBar({ onNavigate, variant = 'nav', placeholder }: Props) {
  const [query, setQuery] = useState('');
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState(-1);
  const wrapRef = useRef<HTMLDivElement>(null);

  const trimmed = query.trim();

  useEffect(() => {
    if (trimmed.length < 2) {
      setHits([]);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    const timer = setTimeout(() => {
      searchCatalogue({ q: trimmed, page_size: 6 })
        .then((res) => {
          if (!cancelled) {
            // The API can return the same title for different variants.
            const seen = new Set<string>();
            setHits(res.items.filter((hit) => {
              // Keep the removed labels, jewellery and makeup out of suggestions.
              if (isExcludedFromDiscovery(searchHitToItem(hit))) return false;
              const key = `${hit.entity_type}:${hit.title}`;
              if (seen.has(key)) return false;
              seen.add(key);
              return true;
            }));
            setActive(-1);
          }
        })
        .catch(() => {
          if (!cancelled) setHits([]);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 170);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [trimmed]);

  useEffect(() => {
    const onPointerDown = (event: MouseEvent) => {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    return () => document.removeEventListener('mousedown', onPointerDown);
  }, []);

  const choose = (hit: SearchHit) => {
    onNavigate(hitPath(hit));
    setOpen(false);
    setQuery('');
    setHits([]);
  };

  const allResults = () => {
    if (!trimmed) return;
    onNavigate(`/search?q=${encodeURIComponent(trimmed)}`);
    setOpen(false);
  };

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (active >= 0 && hits[active]) {
      choose(hits[active]);
      return;
    }
    allResults();
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setOpen(true);
      setActive((i) => Math.min(i + 1, hits.length - 1));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActive((i) => Math.max(i - 1, -1));
    } else if (event.key === 'Escape') {
      setOpen(false);
      setActive(-1);
    }
  };

  const showPanel = open && trimmed.length >= 2;

  return (
    <div className={`archive-search archive-search--${variant}`} ref={wrapRef}>
      <form className="archive-search-form" role="search" onSubmit={submit}>
        <Search size={variant === 'home' ? 21 : 15} aria-hidden="true" />
        <input
          type="search"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
          placeholder={placeholder ?? (variant === 'home' ? 'Search products, labels, categories, tags' : 'Search the archive')}
          aria-label="Search products, brands, categories and tags"
          aria-autocomplete="list"
          aria-expanded={showPanel}
          aria-controls="archive-search-suggestions"
          autoComplete="off"
          spellCheck={false}
        />
        {query ? (
          <button
            type="button"
            className="archive-search-clear"
            aria-label="Clear search"
            onClick={() => {
              setQuery('');
              setHits([]);
              setOpen(false);
            }}
          >
            <X size={14} />
          </button>
        ) : (
          <kbd className="archive-search-hint">ENTER</kbd>
        )}
      </form>

      {showPanel && (
        <div className="search-suggestions" id="archive-search-suggestions" role="listbox" aria-label="Search suggestions">
          <div className="suggestion-head">
            <span>{loading ? 'Searching the archive…' : `${hits.length} suggestion${hits.length === 1 ? '' : 's'}`}</span>
            <span>{trimmed}</span>
          </div>
          {!loading && hits.length === 0 && (
            <div className="suggestion-empty">
              No match for “{trimmed}”. Try a material, a city, or a label.
            </div>
          )}
          {hits.map((hit, index) => (
            <button
              type="button"
              role="option"
              aria-selected={index === active}
              key={`${hit.entity_type}-${hit.id}`}
              className={`suggestion-row${index === active ? ' is-active' : ''}`}
              onMouseEnter={() => setActive(index)}
              onClick={() => choose(hit)}
            >
              <span className="suggestion-type">{hit.entity_type}</span>
              <span className="suggestion-copy">
                <b>{hit.title}</b>
                <small>{hitDetail(hit)}</small>
              </span>
              <ArrowUpRight size={14} aria-hidden="true" />
            </button>
          ))}
          {hits.length > 0 && (
            <button type="button" className="suggestion-all" onClick={allResults}>
              See all results for “{trimmed}”
            </button>
          )}
        </div>
      )}
    </div>
  );
}

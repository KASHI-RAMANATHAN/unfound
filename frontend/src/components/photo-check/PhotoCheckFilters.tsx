import { RefreshCw } from 'lucide-react';
import { PHOTO_STATUS_OPTIONS, type PhotoStatusFilter, type PhotoView } from './types';

export function PhotoCheckFilters({
  brands,
  products,
  brandId,
  productId,
  status,
  view,
  pendingCount,
  missingCount,
  totalCount,
  loading,
  onBrandChange,
  onProductChange,
  onStatusChange,
  onViewChange,
  onRefresh,
}: {
  brands: Array<{ id: string; name: string }>;
  products: Array<{ id: string; name: string; brand_id: string }>;
  brandId: string;
  productId: string;
  status: PhotoStatusFilter;
  view: PhotoView;
  pendingCount: number;
  missingCount: number;
  totalCount: number;
  loading: boolean;
  onBrandChange: (value: string) => void;
  onProductChange: (value: string) => void;
  onStatusChange: (value: PhotoStatusFilter) => void;
  onViewChange: (value: PhotoView) => void;
  onRefresh: () => void;
}) {
  const scopedProducts = brandId ? products.filter((product) => product.brand_id === brandId) : products;
  const productLimit = brandId ? 500 : 250;
  const visibleProducts = scopedProducts.slice(0, productLimit);
  const selectedProduct = productId ? products.find((product) => product.id === productId) : undefined;
  const productOptions = selectedProduct && !visibleProducts.some((product) => product.id === selectedProduct.id)
    ? [selectedProduct, ...visibleProducts]
    : visibleProducts;

  return (
    <section className="photo-check-controls" aria-label="Photo Check filters">
      <div className="photo-check-view-tabs" role="tablist" aria-label="Photo Check view">
        <button
          type="button"
          role="tab"
          aria-selected={view === 'review'}
          className={view === 'review' ? 'active' : ''}
          onClick={() => onViewChange('review')}
        >
          Review queue <b>{totalCount}</b>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={view === 'missing'}
          className={view === 'missing' ? 'active' : ''}
          onClick={() => onViewChange('missing')}
        >
          Missing images <b>{missingCount}</b>
        </button>
        {pendingCount > 0 && <span className="photo-check-pending-note">{pendingCount} pending candidate{pendingCount === 1 ? '' : 's'}</span>}
      </div>

      <div className="photo-check-filters">
        <label>
          Brand
          <select value={brandId} onChange={(event) => onBrandChange(event.target.value)} disabled={loading}>
            <option value="">All brands</option>
            {brands.map((brand) => (
              <option key={brand.id} value={brand.id}>{brand.name}</option>
            ))}
          </select>
        </label>
        <label>
          Product
          <select value={productId} onChange={(event) => onProductChange(event.target.value)} disabled={loading}>
            <option value="">All products</option>
            {productOptions.map((product) => (
              <option key={product.id} value={product.id}>{product.name}</option>
            ))}
          </select>
        </label>
        <label>
          Status
          <select
            value={view === 'missing' ? 'missing' : status}
            onChange={(event) => onStatusChange(event.target.value as PhotoStatusFilter)}
            disabled={loading || view === 'missing'}
          >
            {PHOTO_STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </label>
        <button type="button" className="text-link photo-check-refresh" onClick={onRefresh} disabled={loading}>
          <RefreshCw size={14} /> {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>
      {!brandId && products.length > productLimit && (
        <p className="admin-note photo-check-filter-note">Showing the first {productLimit} products. Choose a brand to see all of its products.</p>
      )}
    </section>
  );
}

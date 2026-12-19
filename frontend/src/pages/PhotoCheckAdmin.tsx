import { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowRight } from 'lucide-react';
import {
  approveImageCandidate,
  getAdminEntityImages,
  getBrands,
  getPhotoCheck,
  keepCurrentImage,
  rejectImageCandidate,
  requestImageAlternatives,
  type EntityImagesOut,
  type ImageAssetOut,
  type MeOut,
} from '@/lib/api';
import { CandidateGrid } from '@/components/photo-check/CandidateGrid';
import { CurrentImageCard } from '@/components/photo-check/CurrentImageCard';
import { ImagePreviewDialog } from '@/components/photo-check/ImagePreviewDialog';
import { MissingImagesView } from '@/components/photo-check/MissingImagesView';
import { PhotoCheckFilters } from '@/components/photo-check/PhotoCheckFilters';
import { PhotoCheckQueue } from '@/components/photo-check/PhotoCheckQueue';
import {
  fallbackCurrentPreview,
  recordKey,
  toPreviewItem,
  type PhotoPreviewItem,
  type PhotoRecord,
  type PhotoStatusFilter,
  type PhotoView,
} from '@/components/photo-check/types';

const PAGE_SIZE = 25;
type Notice = { kind: 'ok' | 'error'; text: string } | null;

export default function PhotoCheckAdminPage({
  user,
  onNavigate,
}: {
  user: MeOut | null;
  onNavigate: (path: string) => void;
}) {
  const allowed = user?.role === 'admin' || user?.role === 'moderator';
  const [brands, setBrands] = useState<Array<{ id: string; name: string }>>([]);
  const [records, setRecords] = useState<PhotoRecord[]>([]);
  const [counts, setCounts] = useState<{ total?: number; missing?: number; brands?: number; products?: number; pending?: number }>({});
  const [total, setTotal] = useState(0);
  const [pages, setPages] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [view, setView] = useState<PhotoView>('review');
  const [brandId, setBrandId] = useState('');
  const [productId, setProductId] = useState('');
  const [status, setStatus] = useState<PhotoStatusFilter>('all');

  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [detail, setDetail] = useState<EntityImagesOut | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice>(null);
  const [preview, setPreview] = useState<PhotoPreviewItem | null>(null);

  const loadBrandOptions = useCallback(async () => {
    try {
      const res = await getBrands({ page_size: 100 });
      setBrands(res.items.map((brand) => ({ id: brand.id, name: brand.name })));
    } catch {
      // Brand options are optional; the server queue still works.
    }
  }, []);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const result = await getPhotoCheck({
        view,
        status: view === 'missing' ? 'all' : status,
        brand_id: brandId || undefined,
        product_id: productId || undefined,
        entity_type: productId ? 'product' : 'all',
        page,
        page_size: PAGE_SIZE,
      });
      const mapped: PhotoRecord[] = result.items.map((item) => ({
        key: recordKey(item.entity_type, item.entity_id),
        entityType: item.entity_type,
        entityId: item.entity_id,
        brandId: item.brand_id,
        brandName: item.brand_name,
        name: item.name,
        imageUrl: item.image_url ?? null,
        imageStatus: item.image_permission_status || 'unknown',
        pendingCandidates: item.pending_candidates ?? 0,
      }));
      setRecords(mapped);
      setCounts(result.counts ?? {});
      setTotal(result.total);
      setPages(result.pages);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Photo Check could not load the queue.');
      setRecords([]);
      setTotal(0);
      setPages(0);
    } finally {
      setLoading(false);
    }
  }, [view, status, brandId, productId, page]);

  useEffect(() => {
    if (!allowed) return;
    void loadBrandOptions();
  }, [allowed, loadBrandOptions]);

  useEffect(() => {
    if (!allowed) return;
    void loadQueue();
  }, [allowed, loadQueue, refreshTick]);

  useEffect(() => {
    if (records.length === 0) {
      setSelectedKey(null);
      return;
    }
    if (!selectedKey || !records.some((record) => record.key === selectedKey)) {
      const preferred = records.find((record) => record.pendingCandidates > 0) ?? records[0];
      setSelectedKey(preferred.key);
    }
  }, [records, selectedKey]);

  const selectedRecord = useMemo(
    () => records.find((record) => record.key === selectedKey) ?? null,
    [records, selectedKey]
  );

  useEffect(() => {
    if (!allowed || !selectedRecord) {
      setDetail(null);
      setDetailError(null);
      setDetailLoading(false);
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    setDetailError(null);
    void (async () => {
      try {
        const next = await getAdminEntityImages(selectedRecord.entityType, selectedRecord.entityId);
        if (!cancelled) setDetail(next);
      } catch (err) {
        if (!cancelled) {
          setDetail(null);
          setDetailError(err instanceof Error ? err.message : 'Could not load image record');
        }
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [allowed, selectedRecord?.key, refreshTick]);

  const refreshAfterChange = () => {
    setRefreshTick((value) => value + 1);
  };

  const handleRefresh = () => {
    setNotice(null);
    setRefreshTick((value) => value + 1);
  };

  const handleFindBetter = async () => {
    if (!selectedRecord) return;
    setBusy('alternatives');
    setNotice(null);
    try {
      const result = await requestImageAlternatives(selectedRecord.entityType, selectedRecord.entityId, { limit: 12 });
      setNotice({
        kind: 'ok',
        text: result.created > 0
          ? `Found ${result.created} new image candidate${result.created === 1 ? '' : 's'} for ${selectedRecord.name}. Review before approving a replacement.`
          : result.notice || 'No new image candidates were found. No unrelated image was added.',
      });
      refreshAfterChange();
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Could not request image alternatives' });
    } finally {
      setBusy(null);
    }
  };

  const handleApprove = async (assetId: string) => {
    if (!selectedRecord) return;
    setBusy(`approve:${assetId}`);
    setNotice(null);
    try {
      await approveImageCandidate(assetId, { notes: `Approved in Photo Check for ${selectedRecord.name}` });
      setPreview(null);
      setNotice({ kind: 'ok', text: `Replacement approved for ${selectedRecord.name}. The old image is kept in history.` });
      refreshAfterChange();
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Could not approve image replacement' });
    } finally {
      setBusy(null);
    }
  };

  const handleReject = async (assetId: string) => {
    setBusy(`reject:${assetId}`);
    setNotice(null);
    try {
      await rejectImageCandidate(assetId, { notes: 'Rejected in Photo Check' });
      setPreview(null);
      setNotice({ kind: 'ok', text: 'Candidate rejected. The current catalogue image was not changed.' });
      refreshAfterChange();
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Could not reject image candidate' });
    } finally {
      setBusy(null);
    }
  };

  const handleKeep = async () => {
    if (!selectedRecord) {
      setPreview(null);
      return;
    }
    setBusy('keep');
    setNotice(null);
    try {
      // Records a real Keep decision in the asset review fields and audit log.
      const result = await keepCurrentImage(
        selectedRecord.entityType,
        selectedRecord.entityId,
        `Kept in Photo Check for ${selectedRecord.name}`
      );
      setPreview(null);
      setNotice({
        kind: 'ok',
        text: `Current image kept for ${selectedRecord.name} and recorded by ${result.recorded_by}.`,
      });
      refreshAfterChange();
    } catch (err) {
      setNotice({ kind: 'error', text: err instanceof Error ? err.message : 'Could not record the Keep decision' });
    } finally {
      setBusy(null);
    }
  };

  const handlePreviewAsset = (asset: ImageAssetOut) => {
    if (!selectedRecord) return;
    setPreview(toPreviewItem(asset, selectedRecord, 'candidate'));
  };

  if (!allowed) {
    return (
      <main className="page-shell inner-page">
        <div className="empty-state">
          <span className="index-tag accent">ADMIN ONLY</span>
          <p>Photo Check is restricted to UNFOUND editors. Sign in with an admin or moderator account.</p>
          <button className="text-link" onClick={() => onNavigate('/auth')}>Go to sign in <ArrowRight size={15} /></button>
        </div>
      </main>
    );
  }

  return (
    <main className="page-shell inner-page admin-page photo-check-page">
      <div className="page-intro">
        <div className="intro-index"><span className="index-tag accent">10</span></div>
        <div className="intro-copy">
          <span className="index-tag">PHOTO CHECK / CATALOGUE IMAGES</span>
          <h1>Look closely before you publish.</h1>
          <p>Inspect current product and brand images, compare candidates from the Image Engine, and approve, reject or keep explicitly. Existing images stay in place until approval.</p>
        </div>
      </div>

      {notice && (
        <p className={notice.kind === 'ok' ? 'admin-notice' : 'form-error'} role={notice.kind === 'error' ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}

      {loadError && records.length === 0 && !loading ? (
        <div className="empty-state photo-check-load-error" role="alert">
          <span className="index-tag accent">QUEUE UNAVAILABLE</span>
          <p>Photo Check could not load the image review queue. No sample or substitute image is shown.</p>
          <small className="admin-note">{loadError}</small>
          <button type="button" className="solid-button" onClick={handleRefresh}>Retry</button>
        </div>
      ) : (
        <>
          <section className="admin-stats photo-check-stats" aria-label="Photo Check summary">
            <div><span>Catalogue records</span><b>{counts.total ?? 0}</b></div>
            <div><span>Missing images</span><b>{counts.missing ?? 0}</b></div>
            <div><span>Pending candidates</span><b>{counts.pending ?? 0}</b></div>
            <div><span>Brands</span><b>{counts.brands ?? 0}</b></div>
            <div><span>Products</span><b>{counts.products ?? 0}</b></div>
          </section>

          <PhotoCheckFilters
            brands={brands}
            products={[]}
            brandId={brandId}
            productId={productId}
            status={status}
            view={view}
            pendingCount={counts.pending ?? 0}
            missingCount={counts.missing ?? 0}
            totalCount={counts.total ?? 0}
            loading={loading}
            onBrandChange={(value) => { setBrandId(value); setPage(1); }}
            onProductChange={(value) => { setProductId(value); setPage(1); }}
            onStatusChange={(value) => { setStatus(value); setPage(1); }}
            onViewChange={(nextView) => {
              setView(nextView);
              setPage(1);
              setPreview(null);
              if (nextView === 'missing') setStatus('all');
            }}
            onRefresh={handleRefresh}
          />

          {loading && records.length === 0 && (
            <p className="admin-note photo-check-loading" role="status">Loading the review queue…</p>
          )}
          {loadError && records.length > 0 && (
            <p className="form-error" role="alert">Could not refresh the queue: {loadError}</p>
          )}

          {view === 'review' ? (
            <div className="admin-layout photo-check-layout">
              <PhotoCheckQueue
                records={records}
                selectedKey={selectedKey}
                totalFiltered={total}
                onSelect={(record) => {
                  setSelectedKey(record.key);
                  setPreview(null);
                }}
              />
              <div className="photo-check-detail-column">
                {detailError && (
                  <p className="admin-note photo-check-detail-warning">
                    Image record details could not be loaded ({detailError}). Showing catalogue data only.
                  </p>
                )}
                {selectedRecord ? (
                  <>
                    <CurrentImageCard
                      record={selectedRecord}
                      detail={detail}
                      loading={detailLoading}
                      busy={busy}
                      onKeep={() => void handleKeep()}
                      onFindBetter={() => void handleFindBetter()}
                      onPreview={(item) => setPreview(item)}
                    />
                    <CandidateGrid
                      candidates={detail?.candidates ?? []}
                      busy={busy}
                      onPreview={handlePreviewAsset}
                      onReject={(asset) => { if (asset.id) void handleReject(asset.id); }}
                      onApprove={(asset) => { if (asset.id) void handleApprove(asset.id); }}
                    />
                  </>
                ) : (
                  <p className="admin-empty">
                    {loading ? 'Loading records…' : 'No catalogue records match these filters. No substitute image is shown.'}
                  </p>
                )}
              </div>
            </div>
          ) : (
            <MissingImagesView
              records={records}
              selectedRecord={selectedRecord}
              selectedKey={selectedKey}
              detail={detail}
              loading={detailLoading}
              busy={busy}
              onSelect={(record) => {
                setSelectedKey(record.key);
                setPreview(null);
              }}
              onFindBetter={() => void handleFindBetter()}
              onPreview={(item) => setPreview(item)}
              onPreviewAsset={handlePreviewAsset}
              onApprove={(asset) => { if (asset.id) void handleApprove(asset.id); }}
              onReject={(asset) => { if (asset.id) void handleReject(asset.id); }}
              onKeep={() => void handleKeep()}
            />
          )}

          {pages > 1 && (
            <div className="load-more pagination">
              <span className="result-count">
                Showing {total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, total)} of {total}
              </span>
              <div className="detail-actions">
                <button className="text-link" disabled={page <= 1 || loading} onClick={() => setPage((p) => Math.max(1, p - 1))}>← Previous</button>
                <span className="toolbar-count">Page {page} of {Math.max(1, pages)}</span>
                <button className="text-link" disabled={page >= pages || loading} onClick={() => setPage((p) => p + 1)}>Next <ArrowRight size={15} /></button>
              </div>
            </div>
          )}
        </>
      )}

      {preview && (
        <ImagePreviewDialog
          item={preview}
          busy={busy}
          onClose={() => setPreview(null)}
          onKeep={() => void handleKeep()}
          onReject={(item) => { if (item.assetId) void handleReject(item.assetId); }}
          onApprove={(item) => { if (item.assetId) void handleApprove(item.assetId); }}
        />
      )}
    </main>
  );
}

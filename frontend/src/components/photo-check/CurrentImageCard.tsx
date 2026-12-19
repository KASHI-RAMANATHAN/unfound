import { ArrowUpRight, Eye, RefreshCw } from 'lucide-react';
import type { EntityImagesOut } from '@/lib/api';
import { ImageStatusBadge } from './ImageStatusBadge';
import { PhotoCheckFrame } from './PhotoCheckFrame';
import {
  fallbackCurrentPreview,
  permissionLabel,
  recordStatus,
  toPreviewItem,
  type BadgeTone,
  type PhotoPreviewItem,
  type PhotoRecord,
} from './types';

function permissionTone(value: string | null | undefined): BadgeTone {
  switch ((value ?? '').toLowerCase()) {
    case 'source_display':
    case 'allowed':
    case 'permitted':
    case 'attribution_required':
      return 'ok';
    case 'restricted':
    case 'denied':
      return 'bad';
    default:
      return 'warn';
  }
}

export function CurrentImageCard({
  record,
  detail,
  loading,
  busy,
  onKeep,
  onFindBetter,
  onPreview,
}: {
  record: PhotoRecord;
  detail: EntityImagesOut | null;
  loading: boolean;
  busy: string | null;
  onKeep: () => void;
  onFindBetter: () => void;
  onPreview: (item: PhotoPreviewItem) => void;
}) {
  const currentAsset = detail?.current ?? null;
  const preview = currentAsset ? toPreviewItem(currentAsset, record, 'current') : fallbackCurrentPreview(record);
  const status = recordStatus(record);
  const permission = currentAsset?.permission_status ?? record.imageStatus;
  const isSearching = busy === 'alternatives';
  const hasCandidates = (detail?.candidate_count ?? record.pendingCandidates) > 0;

  return (
    <section className="photo-check-detail" aria-label="Current image">
      <div className="photo-check-detail-head">
        <div>
          <span className="index-tag accent">{record.entityType.toUpperCase()} IMAGE / PHOTO CHECK</span>
          <h2>{record.name}</h2>
          <p className="photo-check-id-line">
            Catalogue ID <code>{record.entityId}</code>
            {record.entityType === 'product' && <> · Brand <b>{record.brandName}</b></>}
          </p>
        </div>
        <div className="photo-check-detail-status">
          <ImageStatusBadge tone={status.tone}>{status.label}</ImageStatusBadge>
          {hasCandidates && <ImageStatusBadge tone="warn">{detail?.candidate_count ?? record.pendingCandidates} candidate{(detail?.candidate_count ?? record.pendingCandidates) === 1 ? '' : 's'}</ImageStatusBadge>}
        </div>
      </div>

      <div className="photo-check-facts">
        <div><span>Catalogue ID</span><b><code>{record.entityId}</code></b></div>
        <div><span>Record</span><b>{record.entityType} / {record.name}</b></div>
        <div><span>Brand</span><b>{record.brandName || '—'}</b></div>
        <div><span>Current status</span><b>{preview ? permissionLabel(permission) : 'Missing image'}</b></div>
        <div><span>Candidates</span><b>{detail?.candidate_count ?? record.pendingCandidates}</b></div>
        <div><span>Provenance</span><b>{currentAsset?.provenance?.retrieval_method ? String(currentAsset.provenance.retrieval_method).replace(/_/g, ' ') : 'Catalogue record'}</b></div>
      </div>

      <div className="photo-check-current">
        <PhotoCheckFrame
          src={preview?.imageUrl ?? null}
          alt={preview?.alt ?? record.name}
          emptyLabel={loading ? 'Loading image record…' : 'No image available'}
        />
        <div className="photo-check-current-copy">
          <span className="index-tag">CURRENT IMAGE</span>
          {preview ? (
            <>
              <div className="photo-check-badges">
                <ImageStatusBadge tone={permissionTone(preview.permissionStatus)}>{permissionLabel(preview.permissionStatus)}</ImageStatusBadge>
                {currentAsset?.status === 'current' && <ImageStatusBadge tone="muted">persisted asset</ImageStatusBadge>}
                {detail && !detail.displayable && <ImageStatusBadge tone="warn">not displayable</ImageStatusBadge>}
              </div>
              <dl className="photo-check-provenance">
                <div>
                  <dt>Source page</dt>
                  <dd>
                    {preview.sourcePageUrl ? (
                      <a href={preview.sourcePageUrl} target="_blank" rel="noreferrer">
                        {preview.sourcePageUrl} <ArrowUpRight size={12} />
                      </a>
                    ) : 'Not recorded'}
                  </dd>
                </div>
                <div>
                  <dt>Source image</dt>
                  <dd>{preview.sourceUrl ? <code>{preview.sourceUrl}</code> : 'Not recorded'}</dd>
                </div>
                {currentAsset?.approved_by && (
                  <div><dt>Approved by</dt><dd>{currentAsset.approved_by}{currentAsset.approved_at ? ` · ${new Date(currentAsset.approved_at).toLocaleDateString('en-IN')}` : ''}</dd></div>
                )}
                {currentAsset?.width && currentAsset?.height && (
                  <div><dt>Dimensions</dt><dd>{currentAsset.width} × {currentAsset.height}{currentAsset.image_format ? ` · ${currentAsset.image_format}` : ''}</dd></div>
                )}
              </dl>
            </>
          ) : (
            <div className="photo-check-missing-note">
              <p>No image is recorded for this catalogue record.</p>
              <small>No stock photograph, generated photograph or unrelated substitute is shown. Use “Find Better Image” to ask the Image Engine for official candidates.</small>
            </div>
          )}

          {detail?.notice && <p className="admin-note">{detail.notice}</p>}
          {loading && <p className="admin-note">Loading image provenance and candidates…</p>}

          <div className="photo-check-actions">
            <button
              type="button"
              className="solid-button"
              onClick={onFindBetter}
              disabled={!!busy || loading}
            >
              <RefreshCw size={14} /> {isSearching ? 'Searching…' : 'Find Better Image'}
            </button>
            <button
              type="button"
              className="text-link"
              onClick={() => preview && onPreview(preview)}
              disabled={!preview || !!busy || loading}
            >
              <Eye size={14} /> Preview
            </button>
            <button
              type="button"
              className="text-link"
              onClick={onKeep}
              disabled={!preview || !!busy || loading}
            >
              Keep
            </button>
          </div>
          <p className="admin-note">Existing images stay in place until a replacement candidate is explicitly approved.</p>
        </div>
      </div>
    </section>
  );
}

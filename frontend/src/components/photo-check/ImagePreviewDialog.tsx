import { useEffect } from 'react';
import { ArrowUpRight, Check, X } from 'lucide-react';
import { ImageStatusBadge } from './ImageStatusBadge';
import { PhotoCheckFrame } from './PhotoCheckFrame';
import { permissionLabel, type PhotoPreviewItem } from './types';

export function ImagePreviewDialog({
  item,
  busy,
  onClose,
  onKeep,
  onReject,
  onApprove,
}: {
  item: PhotoPreviewItem;
  busy: string | null;
  onClose: () => void;
  onKeep: () => void;
  onReject?: (item: PhotoPreviewItem) => void;
  onApprove?: (item: PhotoPreviewItem) => void;
}) {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  const isCandidate = item.statusKind === 'candidate';
  const isBusy = !!busy;

  return (
    <div className="modal-backdrop" onClick={onClose} role="presentation">
      <div
        className="photo-check-dialog"
        role="dialog"
        aria-modal="true"
        aria-label={`Image preview: ${item.entityName}`}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-head photo-check-dialog-head">
          <div>
            <span className="index-tag accent">{isCandidate ? 'CANDIDATE PREVIEW' : 'CURRENT IMAGE PREVIEW'}</span>
            <h2>{item.entityName}</h2>
            <p className="photo-check-id-line">
              {item.entityType} · catalogue ID <code>{item.entityId}</code>
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close image preview"><X size={18} /></button>
        </div>

        <div className="photo-check-dialog-grid">
          <PhotoCheckFrame src={item.imageUrl} alt={item.alt} emptyLabel="Image preview unavailable" />
          <div className="photo-check-dialog-copy">
            <div className="photo-check-badges">
              <ImageStatusBadge tone={isCandidate ? 'warn' : 'ok'}>{isCandidate ? 'candidate' : 'current image'}</ImageStatusBadge>
              <ImageStatusBadge tone={item.permissionStatus === 'restricted' || item.permissionStatus === 'denied' ? 'bad' : item.permissionStatus === 'unknown' ? 'warn' : 'ok'}>
                {permissionLabel(item.permissionStatus)}
              </ImageStatusBadge>
            </div>
            <dl className="photo-check-provenance">
              <div><dt>Brand</dt><dd>{item.brandName || '—'}</dd></div>
              <div><dt>Entity</dt><dd>{item.entityType} / {item.entityName}</dd></div>
              <div><dt>Catalogue ID</dt><dd><code>{item.entityId}</code></dd></div>
              <div><dt>Source page</dt><dd>{item.sourcePageUrl ? <a href={item.sourcePageUrl} target="_blank" rel="noreferrer">Open source page <ArrowUpRight size={12} /></a> : 'Not recorded'}</dd></div>
              <div><dt>Source image</dt><dd>{item.sourceUrl ? <code>{item.sourceUrl}</code> : 'Not recorded'}</dd></div>
              {item.width && item.height && <div><dt>Dimensions</dt><dd>{item.width} × {item.height}</dd></div>}
              {item.engineImageId && <div><dt>Engine image</dt><dd><code>{item.engineImageId}</code></dd></div>}
              {typeof item.provenance.retrieval_method === 'string' && (
                <div><dt>Retrieval</dt><dd>{item.provenance.retrieval_method.replace(/_/g, ' ')}</dd></div>
              )}
            </dl>

            {isCandidate ? (
              <div className="photo-check-dialog-actions">
                <button type="button" className="solid-button" onClick={() => onApprove?.(item)} disabled={isBusy || !item.assetId}>
                  <Check size={14} /> {busy === `approve:${item.assetId}` ? 'Approving…' : 'Approve Replacement'}
                </button>
                <button type="button" className="text-link" onClick={() => onReject?.(item)} disabled={isBusy || !item.assetId}>
                  <X size={14} /> {busy === `reject:${item.assetId}` ? 'Rejecting…' : 'Reject'}
                </button>
                <button type="button" className="text-link" onClick={onKeep} disabled={isBusy}>Keep current</button>
              </div>
            ) : (
              <div className="photo-check-dialog-actions">
                <button type="button" className="text-link" onClick={onKeep}>Keep current</button>
              </div>
            )}
            <p className="admin-note">Existing images are never overwritten automatically. Only “Approve Replacement” changes the catalogue image.</p>
          </div>
        </div>
      </div>
    </div>
  );
}

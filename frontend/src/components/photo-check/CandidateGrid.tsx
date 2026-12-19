import { ArrowUpRight, Check, Eye, X } from 'lucide-react';
import type { ImageAssetOut } from '@/lib/api';
import { ImageStatusBadge } from './ImageStatusBadge';
import { PhotoCheckFrame } from './PhotoCheckFrame';
import { permissionLabel, shortCatalogueId, type BadgeTone } from './types';

function candidateTone(value: string | null | undefined): BadgeTone {
  switch ((value ?? '').toLowerCase()) {
    case 'allowed':
    case 'permitted':
      return 'ok';
    case 'restricted':
    case 'denied':
      return 'bad';
    default:
      return 'warn';
  }
}

function candidateReasons(asset: ImageAssetOut): string[] {
  const reasons = asset.provenance?.alternative_reasons;
  if (!Array.isArray(reasons)) return [];
  return reasons.filter((reason): reason is string => typeof reason === 'string');
}

export function CandidateGrid({
  candidates,
  busy,
  onPreview,
  onReject,
  onApprove,
}: {
  candidates: ImageAssetOut[];
  busy: string | null;
  onPreview: (asset: ImageAssetOut) => void;
  onReject: (asset: ImageAssetOut) => void;
  onApprove: (asset: ImageAssetOut) => void;
}) {
  return (
    <section className="photo-check-candidates" aria-label="Candidate images">
      <div className="section-heading">
        <span className="index-tag">CANDIDATE IMAGES / {candidates.length}</span>
        <span>Approval is explicit. Rejected and old images are kept in history.</span>
      </div>
      {candidates.length === 0 ? (
        <div className="photo-check-empty-panel">
          <span className="index-tag accent">NO CANDIDATES</span>
          <p>No alternative candidates are available for this record.</p>
          <small>Use “Find Better Image” to ask the Image Engine. No substitute or unrelated image is shown.</small>
        </div>
      ) : (
        <div className="photo-check-candidate-grid">
          {candidates.map((asset) => {
            const id = asset.id ?? '';
            const isBusy = !!busy;
            const reasonText = candidateReasons(asset).slice(0, 3).join(' · ').replace(/_/g, ' ');
            return (
              <article className="photo-check-candidate" key={id || asset.image_url}>
                <PhotoCheckFrame
                  src={asset.image_url}
                  alt={asset.alt_text || 'Candidate image'}
                  emptyLabel="Candidate preview unavailable"
                />
                <div className="photo-check-candidate-body">
                  <div className="photo-check-badges">
                    <ImageStatusBadge tone={candidateTone(asset.permission_status)}>
                      {permissionLabel(asset.permission_status)}
                    </ImageStatusBadge>
                    <ImageStatusBadge tone="muted">{asset.status}</ImageStatusBadge>
                  </div>
                  <p className="photo-check-candidate-meta">
                    {asset.width && asset.height ? `${asset.width} × ${asset.height}` : 'Dimensions not recorded'}
                    {asset.image_format ? ` · ${asset.image_format}` : ''}
                    {asset.engine_image_id ? ` · engine ${shortCatalogueId(asset.engine_image_id)}` : ''}
                  </p>
                  {asset.alt_text && <small className="photo-check-candidate-alt">{asset.alt_text}</small>}
                  {reasonText && <small className="photo-check-candidate-reason">Match: {reasonText}</small>}
                  {asset.source_page_url && (
                    <a className="photo-check-candidate-source" href={asset.source_page_url} target="_blank" rel="noreferrer">
                      Source page <ArrowUpRight size={11} />
                    </a>
                  )}
                  <div className="photo-check-candidate-actions">
                    <button type="button" className="text-link" onClick={() => onPreview(asset)} disabled={isBusy}>
                      <Eye size={13} /> Preview
                    </button>
                    <button type="button" className="text-link" onClick={() => onReject(asset)} disabled={isBusy || !id}>
                      <X size={13} /> {busy === `reject:${id}` ? 'Rejecting…' : 'Reject'}
                    </button>
                    <button type="button" className="solid-button photo-check-approve" onClick={() => onApprove(asset)} disabled={isBusy || !id}>
                      <Check size={13} /> {busy === `approve:${id}` ? 'Approving…' : 'Approve Replacement'}
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

import type { EntityImagesOut, ImageAssetOut } from '@/lib/api';
import { CandidateGrid } from './CandidateGrid';
import { CurrentImageCard } from './CurrentImageCard';
import { PhotoCheckQueue } from './PhotoCheckQueue';
import type { PhotoPreviewItem, PhotoRecord } from './types';

export function MissingImagesView({
  records,
  selectedRecord,
  selectedKey,
  detail,
  loading,
  busy,
  onSelect,
  onFindBetter,
  onPreview,
  onPreviewAsset,
  onApprove,
  onReject,
  onKeep,
}: {
  records: PhotoRecord[];
  selectedRecord: PhotoRecord | null;
  selectedKey: string | null;
  detail: EntityImagesOut | null;
  loading: boolean;
  busy: string | null;
  onSelect: (record: PhotoRecord) => void;
  onFindBetter: () => void;
  onPreview: (item: PhotoPreviewItem) => void;
  onPreviewAsset: (asset: ImageAssetOut) => void;
  onApprove: (asset: ImageAssetOut) => void;
  onReject: (asset: ImageAssetOut) => void;
  onKeep: () => void;
}) {
  if (records.length === 0) {
    return (
      <div className="empty-state photo-check-missing-empty">
        <span className="index-tag accent">MISSING IMAGES</span>
        <p>No missing images in the loaded catalogue for this view.</p>
        <small className="admin-note">No substitute image is shown. Change the brand or product filter to check another part of the catalogue.</small>
      </div>
    );
  }

  return (
    <div className="admin-layout photo-check-layout">
      <PhotoCheckQueue
        records={records}
        selectedKey={selectedKey}
        totalFiltered={records.length}
        title="Missing images"
        emptyText="No missing images match these filters."
        onSelect={onSelect}
      />
      <div className="photo-check-detail-column">
        {!selectedRecord && <p className="admin-empty">Select a missing record to inspect it. No substitute image is shown.</p>}
        {selectedRecord && (
          <>
            <CurrentImageCard
              record={selectedRecord}
              detail={detail}
              loading={loading}
              busy={busy}
              onKeep={onKeep}
              onFindBetter={onFindBetter}
              onPreview={onPreview}
            />
            <CandidateGrid
              candidates={detail?.candidates ?? []}
              busy={busy}
              onPreview={onPreviewAsset}
              onReject={onReject}
              onApprove={onApprove}
            />
          </>
        )}
      </div>
    </div>
  );
}

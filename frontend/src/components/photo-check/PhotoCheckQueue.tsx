import { useEffect, useState } from 'react';
import { ImageStatusBadge } from './ImageStatusBadge';
import { recordStatus, shortCatalogueId, type PhotoRecord } from './types';

function QueueThumb({ src, alt }: { src: string | null; alt: string }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [src]);
  if (!src || failed) {
    return <div className="photo-check-thumb empty" aria-label={`${alt}: no image`}><span>NO IMG</span></div>;
  }
  return (
    <div className="photo-check-thumb">
      <img src={src} alt={alt} loading="lazy" onError={() => setFailed(true)} />
    </div>
  );
}

export function PhotoCheckQueue({
  records,
  selectedKey,
  totalFiltered,
  title = 'Catalogue images',
  emptyText = 'No catalogue records match these filters.',
  onSelect,
}: {
  records: PhotoRecord[];
  selectedKey: string | null;
  totalFiltered: number;
  title?: string;
  emptyText?: string;
  onSelect: (record: PhotoRecord) => void;
}) {
  return (
    <section className="photo-check-queue" aria-label="Photo Check records">
      <div className="photo-check-queue-head">
        <span className="index-tag">{title}</span>
        <span>{totalFiltered} in view</span>
      </div>
      <div className="photo-check-record-list">
        {records.map((record) => {
          const status = recordStatus(record);
          return (
            <button
              key={record.key}
              type="button"
              className={`photo-check-record${selectedKey === record.key ? ' selected' : ''}`}
              onClick={() => onSelect(record)}
              aria-pressed={selectedKey === record.key}
            >
              <QueueThumb src={record.imageUrl} alt={record.name} />
              <span className="photo-check-record-copy">
                <b>{record.name}</b>
                <small>
                  {record.entityType === 'product' ? record.brandName : 'Brand'} · {record.entityType} · {shortCatalogueId(record.entityId)}
                </small>
              </span>
              <span className="photo-check-record-meta">
                <ImageStatusBadge tone={status.tone}>{status.label}</ImageStatusBadge>
              </span>
            </button>
          );
        })}
        {records.length === 0 && <p className="admin-empty photo-check-queue-empty">{emptyText}</p>}
        {totalFiltered > records.length && (
          <p className="admin-note photo-check-queue-note">
            Showing the first {records.length} of {totalFiltered} records. Use the filters to narrow the list.
          </p>
        )}
      </div>
    </section>
  );
}

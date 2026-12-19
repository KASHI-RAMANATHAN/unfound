import type { ImageAssetOut } from '@/lib/api';

export type PhotoEntityType = 'product' | 'brand';
export type PhotoStatusFilter = 'all' | 'missing' | 'pending' | 'unknown' | 'restricted';
export type PhotoView = 'review' | 'missing';
export type BadgeTone = 'ok' | 'warn' | 'bad' | 'muted';

export interface PhotoRecord {
  key: string;
  entityType: PhotoEntityType;
  entityId: string;
  brandId: string | null;
  brandName: string;
  name: string;
  imageUrl: string | null;
  imageStatus: string;
  pendingCandidates: number;
}

export interface PhotoPreviewItem {
  assetId: string | null;
  statusKind: 'current' | 'candidate';
  imageUrl: string;
  alt: string;
  permissionStatus: string;
  sourceUrl: string | null;
  sourcePageUrl: string | null;
  width: number | null;
  height: number | null;
  engineImageId: string | null;
  engineBrandId: string | null;
  engineProductId: string | null;
  provenance: Record<string, unknown>;
  entityType: PhotoEntityType;
  entityId: string;
  entityName: string;
  brandName: string;
}

export const PHOTO_STATUS_OPTIONS: Array<{ value: PhotoStatusFilter; label: string }> = [
  { value: 'all', label: 'All statuses' },
  { value: 'pending', label: 'Has candidates' },
  { value: 'missing', label: 'Missing image' },
  { value: 'unknown', label: 'Permission unknown' },
  { value: 'restricted', label: 'Restricted' },
];

export function recordKey(entityType: PhotoEntityType, entityId: string): string {
  return `${entityType}:${entityId}`;
}

export function shortCatalogueId(id: string): string {
  if (!id) return '—';
  return id.length > 10 ? `${id.slice(0, 8)}…` : id;
}

export function permissionLabel(value: string | null | undefined): string {
  switch ((value ?? '').toLowerCase()) {
    case 'source_display':
      return 'Official source display';
    case 'allowed':
    case 'permitted':
      return 'Approved for use';
    case 'attribution_required':
      return 'Attribution required';
    case 'unknown':
      return 'Permission unknown';
    case 'restricted':
      return 'Restricted';
    case 'denied':
      return 'Denied';
    default:
      return value ? value.replace(/_/g, ' ') : 'Unknown';
  }
}

export function recordStatus(record: PhotoRecord): { label: string; tone: BadgeTone } {
  if (!record.imageUrl) {
    return { label: 'Missing image', tone: 'bad' };
  }
  if (record.pendingCandidates > 0) {
    return {
      label: `${record.pendingCandidates} candidate${record.pendingCandidates === 1 ? '' : 's'}`,
      tone: 'warn',
    };
  }
  const permission = (record.imageStatus || '').toLowerCase();
  if (permission === 'restricted' || permission === 'denied') {
    return { label: permissionLabel(permission), tone: 'bad' };
  }
  if (permission === 'unknown') {
    return { label: permissionLabel(permission), tone: 'warn' };
  }
  if (permission === 'source_display' || permission === 'allowed' || permission === 'permitted' || permission === 'attribution_required') {
    return { label: permissionLabel(permission), tone: 'ok' };
  }
  return { label: permissionLabel(permission), tone: 'muted' };
}

export function toPreviewItem(
  asset: ImageAssetOut,
  record: PhotoRecord,
  statusKind: 'current' | 'candidate' = asset.status === 'candidate' ? 'candidate' : 'current'
): PhotoPreviewItem {
  return {
    assetId: asset.id,
    statusKind,
    imageUrl: asset.image_url,
    alt: asset.alt_text || record.name,
    permissionStatus: asset.permission_status,
    sourceUrl: asset.source_url,
    sourcePageUrl: asset.source_page_url,
    width: asset.width,
    height: asset.height,
    engineImageId: asset.engine_image_id,
    engineBrandId: asset.engine_brand_id,
    engineProductId: asset.engine_product_id,
    provenance: asset.provenance ?? {},
    entityType: record.entityType,
    entityId: record.entityId,
    entityName: record.name,
    brandName: record.brandName,
  };
}

export function fallbackCurrentPreview(record: PhotoRecord): PhotoPreviewItem | null {
  if (!record.imageUrl) return null;
  return {
    assetId: null,
    statusKind: 'current',
    imageUrl: record.imageUrl,
    alt: record.name,
    permissionStatus: record.imageStatus,
    sourceUrl: record.imageUrl.startsWith('http') ? record.imageUrl : null,
    sourcePageUrl: null,
    width: null,
    height: null,
    engineImageId: null,
    engineBrandId: null,
    engineProductId: null,
    provenance: { source: 'catalogue_field', retrieval_method: 'entity_image_field', persisted: false },
    entityType: record.entityType,
    entityId: record.entityId,
    entityName: record.name,
    brandName: record.brandName,
  };
}

import type { SaleRadarVerificationStatus } from '@/lib/api';

export type SaleRadarStatusTone = 'ok' | 'warn' | 'danger' | 'muted';

export interface SaleRadarStatusInput {
  is_flagged: boolean;
  verification_status: SaleRadarVerificationStatus;
  is_genuine_drop?: boolean;
  suspicious_flags?: string[] | null;
}

export interface SaleRadarStatusView {
  kind: 'active' | 'flagged' | 'expired' | 'unavailable' | 'unverified';
  tone: SaleRadarStatusTone;
  label: string;
}

export function formatInr(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || Number.isNaN(amount)) return '—';
  return `₹${amount.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatFlag(flag: string): string {
  return flag.replace(/_/g, ' ').toLowerCase();
}

export function formatFlags(flags: string[] | null | undefined): string {
  if (!flags || flags.length === 0) return 'unspecified pricing flag';
  return flags.map(formatFlag).join(', ');
}

export function formatLocation(city: string | null | undefined, state?: string | null): string {
  return [city, state].filter((part) => part && part.trim()).join(', ');
}

/**
 * One source of truth for how a verification state is described in the
 * interface. Mock fixtures are never described as verified live deals.
 */
export function offerStatusView(
  offer: SaleRadarStatusInput,
  isMock: boolean,
  compact = false
): SaleRadarStatusView {
  if (offer.is_flagged) {
    return {
      kind: 'flagged',
      tone: 'danger',
      label: `Flagged: ${formatFlags(offer.suspicious_flags)}`,
    };
  }

  switch (offer.verification_status) {
    case 'active':
      return {
        kind: 'active',
        tone: isMock ? 'warn' : 'ok',
        label: compact
          ? isMock
            ? 'Active · demo'
            : 'Verified Active'
          : isMock
            ? 'Active demo fixture — not a live sale'
            : offer.is_genuine_drop
              ? 'Verified genuine drop'
              : 'Verified active',
      };
    case 'expired':
      return {
        kind: 'expired',
        tone: 'muted',
        label: compact ? (isMock ? 'Expired · demo' : 'Expired') : isMock ? 'Expired demo fixture' : 'Expired offer',
      };
    case 'unavailable':
      return {
        kind: 'unavailable',
        tone: 'muted',
        label: isMock ? (compact ? 'Unavailable · demo' : 'Unavailable demo fixture') : 'Unavailable',
      };
    case 'unverified':
    default:
      return {
        kind: 'unverified',
        tone: 'muted',
        label: isMock ? (compact ? 'Unverified · demo' : 'Unverified demo fixture') : 'Unverified',
      };
  }
}

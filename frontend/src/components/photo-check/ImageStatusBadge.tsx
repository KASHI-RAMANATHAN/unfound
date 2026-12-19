import type { ReactNode } from 'react';
import type { BadgeTone } from './types';

export function ImageStatusBadge({
  children,
  tone = 'muted',
}: {
  children: ReactNode;
  tone?: BadgeTone;
}) {
  return <span className={`admin-badge${tone !== 'muted' ? ` tone-${tone}` : ''}`}>{children}</span>;
}

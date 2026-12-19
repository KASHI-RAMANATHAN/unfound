import React from 'react';

export function IndexTag({ children, accent }: { children: React.ReactNode; accent?: boolean }) {
  const className = `index-tag${accent ? ' accent' : ''}`;
  return <span className={className}>{children}</span>;
}
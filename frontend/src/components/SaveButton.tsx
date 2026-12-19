import React from 'react';

export function SaveButton({ saved, onClick, label = 'Save to archive' }: { saved: boolean; onClick: () => void; label?: string }) {
  return (
    <button className={`save-button${saved ? ' is-saved' : ''}`} onClick={onClick} aria-label={saved ? 'Remove from archive' : label}>
      {saved ? 'Saved' : 'Save'}
    </button>
  );
}
import React from 'react';

export function EmptyState({ text, onReset }: { text: string; onReset?: () => void }) {
  return (
    <div>
      <p>{text}</p>
      {onReset && <button onClick={onReset}>Reset</button>}
    </div>
  );
}
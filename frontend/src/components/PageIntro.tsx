import React from 'react';

export function PageIntro({ index, eyebrow, title, body }: { index: number; eyebrow: string; title: string; body: string }) {
  return (
    <div className="page-intro">
      <span className="eyebrow">{eyebrow}</span>
      <h1>{title}</h1>
      <p>{body}</p>
    </div>
  );
}
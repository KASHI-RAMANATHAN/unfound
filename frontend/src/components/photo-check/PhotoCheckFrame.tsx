import { useEffect, useState } from 'react';

export function PhotoCheckFrame({
  src,
  alt,
  emptyLabel = 'No image available',
  className = '',
}: {
  src: string | null | undefined;
  alt: string;
  emptyLabel?: string;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (!src || failed) {
    return (
      <div className={`photo-check-preview empty ${className}`.trim()} role="img" aria-label={`${alt}: ${failed ? 'image could not load' : emptyLabel}`}>
        <span className="index-tag">{failed ? 'Image could not load' : emptyLabel}</span>
        <small>{failed ? 'The source image is unavailable. No substitute was added.' : 'No substitute image was added.'}</small>
      </div>
    );
  }

  return (
    <div className={`photo-check-preview ${className}`.trim()}>
      <img src={src} alt={alt} loading="lazy" onError={() => setFailed(true)} />
    </div>
  );
}

import { useEffect, useState } from 'react';

interface ProductImageProps {
  src: string | null | undefined;
  alt: string;
  brandName: string;
  category?: string | null;
  isMock?: boolean;
  className?: string;
}

/**
 * Canonical UNFOUND product photography with an editorial fallback tile.
 * The caller only passes a URL when the backend marked the offer's image as
 * matched and displayable; bundled Sale Radar demo images never reach here.
 */
export function ProductImage({
  src,
  alt,
  brandName,
  category,
  isMock = false,
  className = '',
}: ProductImageProps) {
  const [errored, setErrored] = useState(false);

  useEffect(() => {
    setErrored(false);
  }, [src]);

  if (!src || errored) {
    const note = isMock
      ? 'Demo fixture · no catalogue image'
      : errored
        ? 'Image could not load'
        : 'No approved UNFOUND image';
    return (
      <div
        className={`sr-product-fallback ${className}`.trim()}
        role="img"
        aria-label={`${alt}: ${note}`}
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 120 120"
          className="sr-fallback-mark"
          fill="none"
          stroke="currentColor"
          strokeWidth="1"
        >
          <circle cx="60" cy="60" r="46" strokeDasharray="3 4" />
          <polygon points="60,18 96,60 60,102 24,60" />
          <circle cx="60" cy="60" r="16" />
          <circle cx="60" cy="60" r="3" fill="currentColor" stroke="none" />
        </svg>
        <span className="sr-fallback-category">{category || 'Uncategorised'}</span>
        <span className="sr-fallback-brand">{brandName}</span>
        <span className="sr-fallback-note">{note}</span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setErrored(true)}
      className={`sr-product-image ${className}`.trim()}
    />
  );
}

import { useState } from 'react';

interface ProductImageProps {
  src: string;
  alt: string;
  brandName: string;
  category: string;
  className?: string;
}

export function ProductImage({
  src,
  alt,
  brandName,
  category,
  className = '',
}: ProductImageProps) {
  const [errored, setErrored] = useState(false);

  if (!src || errored) {
    return (
      <div
        className={`relative flex flex-col items-center justify-center overflow-hidden bg-gradient-to-br from-[#161B28] via-[#111520] to-[#0B0E15] p-6 text-center ${className}`}
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 120 120"
          className="mb-3 h-16 w-16 text-[#EFA026]/45"
          fill="none"
          stroke="currentColor"
          strokeWidth="1"
        >
          <circle cx="60" cy="60" r="46" strokeDasharray="3 4" />
          <polygon points="60,18 96,60 60,102 24,60" />
          <circle cx="60" cy="60" r="16" />
        </svg>
        <span className="font-mono text-[11px] tracking-wider text-[#A3A8B8] uppercase">
          {category}
        </span>
        <span className="mt-1 font-display text-sm text-[#F4F1EA]/85 line-clamp-1">
          {brandName}
        </span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      referrerPolicy="no-referrer"
      onError={() => setErrored(true)}
      className={`h-full w-full object-cover transition-transform duration-300 ease-out group-hover:scale-[1.03] ${className}`}
    />
  );
}

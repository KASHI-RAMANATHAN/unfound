/**
 * Original decorative artwork for the UNFOUND homepage.
 *
 * Hand-drawn SVG geometry inspired by Kalamkari cloth painting and Kerala mural
 * line work: vines, lotus buds, seed dots and rosettes. These are editorial
 * ornaments only — they are never used as product photography and carry no
 * third-party assets.
 */

type OrnamentProps = { className?: string };

/** Tall Kalamkari vine that sits behind the hero copy. */
export function KalamkariVine({ className = '' }: OrnamentProps) {
  return (
    <svg
      className={className}
      viewBox="0 0 280 620"
      fill="none"
      aria-hidden="true"
      focusable="false"
      preserveAspectRatio="xMidYMax meet"
    >
      <g stroke="currentColor" strokeWidth="1.15" strokeLinecap="round" strokeLinejoin="round">
        {/* Main stem */}
        <path d="M152 620C128 548 190 500 146 424C104 350 176 296 140 214C116 160 146 112 132 54" />
        <path d="M146 424C176 438 196 428 208 408" opacity=".75" />
        <path d="M140 214C108 226 92 212 84 190" opacity=".75" />
        <path d="M132 54C120 38 122 22 134 8" opacity=".75" />

        {/* Alternating leaves */}
        <path d="M148 486C114 470 96 446 94 414C128 424 146 448 148 486Z" />
        <path d="M152 486C186 470 204 446 206 414C172 424 154 448 152 486Z" />
        <path d="M140 372C104 360 86 336 84 304C118 314 136 338 140 372Z" />
        <path d="M146 372C180 358 198 334 200 302C166 314 148 338 146 372Z" />
        <path d="M132 158C100 146 82 122 80 92C114 102 130 126 132 158Z" />
        <path d="M138 158C170 144 188 120 190 90C156 102 140 126 138 158Z" />

        {/* Stem hatching */}
        <path d="M150 560l-9 7M158 540l-10 8M142 512l10 8M160 466l-10 8M150 440l10 8M132 402l-9 7M148 356l9 8M128 320l10 8M152 280l-9 7M132 246l9 8M148 190l9 8M124 120l10 8M146 84l-8 7" opacity=".55" />

        {/* Lotus crown */}
        <path className="vine-petal" d="M132 54C118 44 112 30 116 18C128 22 136 34 132 54Z" />
        <path className="vine-petal" d="M132 54C146 42 152 28 148 16C136 20 128 34 132 54Z" />
        <path d="M132 54C112 54 98 46 92 34C108 30 126 38 132 54Z" opacity=".8" />
        <path d="M132 54C152 52 166 44 172 32C156 30 138 38 132 54Z" opacity=".8" />

        {/* Seed dots */}
        <g fill="currentColor" stroke="none" opacity=".7">
          <circle cx="116" cy="18" r="2.1" />
          <circle cx="148" cy="16" r="2.1" />
          <circle cx="92" cy="34" r="1.8" />
          <circle cx="172" cy="32" r="1.8" />
          <circle cx="132" cy="6" r="2.4" />
          <circle cx="208" cy="408" r="2" />
          <circle cx="84" cy="190" r="2" />
          <circle cx="94" cy="414" r="1.6" />
          <circle cx="206" cy="414" r="1.6" />
        </g>

        {/* Peacock-eye bud near the base */}
        <path d="M152 560c24-16 42-4 42 16" opacity=".7" />
        <ellipse cx="194" cy="578" rx="12" ry="17" opacity=".65" />
        <ellipse cx="194" cy="578" rx="6" ry="9" opacity=".8" />
        <circle cx="194" cy="578" r="2.2" fill="currentColor" stroke="none" />
      </g>
    </svg>
  );
}

/** Small lotus rosette for section headings and the hero footnote. */
export function LotusMark({ className = '' }: OrnamentProps) {
  return (
    <svg className={className} viewBox="0 0 28 28" fill="none" aria-hidden="true" focusable="false">
      <g stroke="currentColor" strokeWidth="1.05" strokeLinejoin="round">
        <path d="M14 4c2.6 3.4 2.6 6.6 0 10-2.6-3.4-2.6-6.6 0-10Z" />
        <path d="M14 14c3.9-2.2 7.1-1.8 9.6 1.1-3.4 1.9-7 1.5-9.6-1.1Z" />
        <path d="M14 14c-3.9-2.2-7.1-1.8-9.6 1.1 3.4 1.9 7 1.5 9.6-1.1Z" />
        <path d="M14 14c1.4 4.2.6 7.2-2.5 9.2-.9-3.8.1-7 2.5-9.2Z" />
        <path d="M14 14c1.4 4.2 3.9 6.5 7.6 6.2-1.4-3.6-4.2-5.8-7.6-6.2Z" />
        <path d="M14 14c-.6 4.4 1 7.4 4.2 8.8.1-3.9-1.5-6.8-4.2-8.8Z" />
      </g>
      <circle cx="14" cy="14" r="1.6" fill="currentColor" />
    </svg>
  );
}

/** Fine vine rule used under the hero title. */
export function KalamkariRule({ className = '' }: OrnamentProps) {
  return (
    <svg className={className} viewBox="0 0 240 18" fill="none" aria-hidden="true" focusable="false" preserveAspectRatio="none">
      <g stroke="currentColor" strokeWidth="1" strokeLinecap="round">
        <path d="M0 10h96" opacity=".45" />
        <path d="M144 10h96" opacity=".45" />
        <path d="M96 10c8 0 8-7 16-7s8 7 16 7 8 7 16 7 8-7 16-7" />
        <path d="M110 3c-2 4-5 5-9 4 1-3 4-5 9-4ZM164 17c2-4 5-5 9-4-1 3-4 5-9 4Z" />
      </g>
      <circle cx="120" cy="10" r="1.5" fill="currentColor" />
      <circle cx="152" cy="10" r="1.5" fill="currentColor" />
    </svg>
  );
}

/** Bracket ornament for image corners (Kerala mural style). */
export function MuralCorner({ className = '' }: OrnamentProps) {
  return (
    <svg className={className} viewBox="0 0 92 92" fill="none" aria-hidden="true" focusable="false">
      <g stroke="currentColor" strokeWidth="1.15" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 88V30C4 14 14 4 30 4h58" opacity=".85" />
        <path d="M14 88V34c0-11 8-20 20-20h54" opacity=".5" />
        <path d="M30 44c0-12 9-21 21-21" opacity=".75" />
        <path d="M30 44c8-1 14-6 17-14" opacity=".75" />
        <path d="M30 44c-.5 8 3 15 10 19" opacity=".6" />
        <path d="M55 8c-2 6-7 9-13 9 2-6 7-9 13-9Z" />
        <path d="M8 55c6-2 9-7 9-13-6 2-9 7-9 13Z" />
      </g>
      <g fill="currentColor" stroke="none" opacity=".8">
        <circle cx="30" cy="44" r="2" />
        <circle cx="62" cy="20" r="1.6" />
        <circle cx="20" cy="62" r="1.6" />
      </g>
    </svg>
  );
}

/** Small repeating floral band for the dispatch strip background. */
export function MuralBloom({ className = '' }: OrnamentProps) {
  return (
    <svg className={className} viewBox="0 0 420 420" fill="none" aria-hidden="true" focusable="false">
      <g stroke="currentColor" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="210" cy="210" r="54" opacity=".6" />
        <circle cx="210" cy="210" r="92" opacity=".35" />
        <circle cx="210" cy="210" r="130" opacity=".2" />
        <path d="M210 78c16 22 16 42 0 64-16-22-16-42 0-64Z" />
        <path d="M342 210c-22 16-42 16-64 0 22-16 42-16 64 0Z" />
        <path d="M210 342c-16-22-16-42 0-64 16 22 16 42 0 64Z" />
        <path d="M78 210c22-16 42-16 64 0-22 16-42 16-64 0Z" />
        <path d="M304 116c-27 7-45 5-56-9 26-8 46-5 56 9Z" />
        <path d="M304 304c-27-7-45-5-56 9 26 8 46 5 56-9Z" />
        <path d="M116 304c27-7 45-5 56 9-26 8-46 5-56-9Z" />
        <path d="M116 116c27 7 45 5 56-9-26-8-46-5-56 9Z" />
        <path d="M210 156c13 18 13 36 0 54-13-18-13-36 0-54Z" opacity=".8" />
        <path d="M264 210c-18 13-36 13-54 0 18-13 36-13 54 0Z" opacity=".8" />
        <path d="M210 264c-13-18-13-36 0-54 13 18 13 36 0 54Z" opacity=".8" />
        <path d="M156 210c18-13 36-13 54 0-18 13-36 13-54 0Z" opacity=".8" />
      </g>
      <circle cx="210" cy="210" r="4" fill="currentColor" />
    </svg>
  );
}

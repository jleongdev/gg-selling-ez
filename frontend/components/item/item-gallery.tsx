"use client";

import { useState } from "react";

interface ItemGalleryProps {
  images: string[];
  alt: string;
}

export default function ItemGallery({ images, alt }: ItemGalleryProps) {
  const [active, setActive] = useState(0);
  const safeIndex = active < images.length ? active : 0;
  const current = images[safeIndex];

  return (
    <div className="flex flex-col gap-3">
      <div className="relative aspect-square w-full overflow-hidden border border-tan bg-sand">
        {current ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={current}
            alt={alt}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-6xl text-coffee">
            No photo
          </div>
        )}
      </div>
      {images.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {images.map((src, index) => (
            <button
              key={`${src}-${index}`}
              type="button"
              onClick={() => setActive(index)}
              className={`h-20 w-20 overflow-hidden border ${
                index === safeIndex ? "border-coffee" : "border-tan"
              } bg-sand`}
              aria-label={`View photo ${index + 1}`}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={src}
                alt=""
                className="h-full w-full object-cover"
              />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

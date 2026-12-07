"use client";

import { useState } from "react";
import { Image as ImageIcon } from "lucide-react";
import { useI18n } from "@/lib/i18n";

interface ItemGalleryProps {
  images: string[];
  alt: string;
}

export default function ItemGallery({ images, alt }: ItemGalleryProps) {
  const [active, setActive] = useState(0);
  const { t } = useI18n();
  const safeIndex = active < images.length ? active : 0;
  const current = images[safeIndex];

  return (
    <div className="flex flex-col gap-3">
      <div className="relative aspect-square w-full overflow-hidden border border-tan bg-sand">
        {current ? (
          <img
            src={current}
            alt={alt}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-coffee">
            <ImageIcon size={48} aria-hidden="true" />
            <span className="text-sm">{t("card.noPhoto")}</span>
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
              aria-label={t("item.viewPhoto", { index: index + 1 })}
            >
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

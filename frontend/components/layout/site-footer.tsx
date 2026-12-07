"use client";

import Image from "next/image";
import { useI18n } from "@/lib/i18n";

export function SiteFooter() {
  const { t } = useI18n();
  return (
    <footer className="border-t border-tan bg-sand">
      <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-3 text-xs text-ink">
        <Image
          src="/gg-selling-ez.jpeg"
          alt="gg-selling-ez"
          width={1024}
          height={1024}
          className="h-6 w-auto shrink-0"
        />
        <span>{t("footer.tagline")}</span>
      </div>
    </footer>
  );
}

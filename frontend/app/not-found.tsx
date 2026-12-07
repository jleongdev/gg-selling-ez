"use client";

import Link from "next/link";
import { ArrowLeft, FileQuestion } from "lucide-react";
import { useI18n } from "@/lib/i18n";

export default function NotFound() {
  const { t } = useI18n();
  return (
    <div className="flex flex-col items-start gap-4 py-16">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <FileQuestion size={24} aria-hidden="true" />
        {t("notFound.title")}
      </h1>
      <p className="text-sm text-coffee">{t("notFound.body")}</p>
      <Link
        href="/browse"
        className="btn-primary inline-flex items-center gap-2 px-5 py-2 font-semibold"
      >
        <ArrowLeft size={16} aria-hidden="true" />
        {t("item.back")}
      </Link>
    </div>
  );
}

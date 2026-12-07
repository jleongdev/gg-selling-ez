"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import { useI18n } from "@/lib/i18n";

export default function Error({
  error: _error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const { t } = useI18n();
  return (
    <div className="flex flex-col items-start gap-4 py-16">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <AlertTriangle size={24} aria-hidden="true" />
        {t("error.title")}
      </h1>
      <p className="text-sm text-coffee">{t("error.body")}</p>
      <button
        type="button"
        onClick={reset}
        className="btn-primary inline-flex items-center gap-2 px-5 py-2 font-semibold"
      >
        <RefreshCw size={16} aria-hidden="true" />
        {t("error.retry")}
      </button>
    </div>
  );
}

"use client";

// Attached toggle group, after Nuxt UI's ToggleGroup (orientation horizontal,
// attached): one rounded outline, items joined by hairlines, the selected
// item filled. Arrow keys move the selection, as in a radio group.

import { useRef, type KeyboardEvent } from "react";
import { LOCALE_LABELS, LOCALES, useI18n, type Locale } from "@/lib/i18n";

export function LanguageToggle() {
  const { locale, setLocale, t } = useI18n();
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  function onKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const nextIndex = (index + step + LOCALES.length) % LOCALES.length;
    setLocale(LOCALES[nextIndex]);
    buttons.current[nextIndex]?.focus();
  }

  return (
    <div
      role="radiogroup"
      aria-label={t("nav.language")}
      className="inline-flex shrink-0 overflow-hidden rounded-md border border-coffee/40 bg-cream"
    >
      {LOCALES.map((code: Locale, index) => {
        const selected = code === locale;
        return (
          <button
            key={code}
            ref={(el) => {
              buttons.current[index] = el;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            aria-label={LOCALE_LABELS[code].name}
            title={LOCALE_LABELS[code].name}
            tabIndex={selected ? 0 : -1}
            onClick={() => setLocale(code)}
            onKeyDown={(event) => onKeyDown(event, index)}
            className={`min-w-9 px-2.5 py-1.5 text-xs font-semibold transition-colors focus-visible:relative focus-visible:z-10 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-bark ${
              index > 0 ? "border-l border-coffee/40" : ""
            } ${selected ? "bg-coffee text-cream" : "text-ink hover:bg-tan"}`}
          >
            {LOCALE_LABELS[code].short}
          </button>
        );
      })}
    </div>
  );
}

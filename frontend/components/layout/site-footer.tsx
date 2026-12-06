import { ShoppingBag } from "lucide-react";

export function SiteFooter() {
  return (
    <footer className="border-t border-tan bg-sand">
      <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-3 text-xs text-ink">
        <ShoppingBag size={16} aria-hidden="true" className="shrink-0" />
        <span>
          gg-selling-ez — second-hand items, negotiated by AI. Demo build for the
          ILMU Hackathon.
        </span>
      </div>
    </footer>
  );
}

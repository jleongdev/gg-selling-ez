import Image from "next/image";

export function SiteFooter() {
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
        <span>
          — second-hand items, negotiated by AI. Demo build for the ILMU
          Hackathon.
        </span>
      </div>
    </footer>
  );
}

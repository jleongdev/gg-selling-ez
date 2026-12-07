import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: {
    default: "Admin Console · gg-selling-ez",
    template: "%s · gg-selling-ez Admin",
  },
  description: "Moderation and operations console for the gg-selling-ez marketplace.",
  // Every admin page is private. Keep it out of search engines.
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

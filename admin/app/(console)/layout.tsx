import type { Metadata } from "next";
import { ConsoleGuard } from "@/components/console-guard";

export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default function ConsoleLayout({ children }: { children: React.ReactNode }) {
  return <ConsoleGuard>{children}</ConsoleGuard>;
}

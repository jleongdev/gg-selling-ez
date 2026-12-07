import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export type BadgeTone = "neutral" | "success" | "warning" | "danger" | "info" | "purple";

const TONES: Record<BadgeTone, string> = {
  neutral: "border-[#ddcfbf] bg-[#efe8dd] text-[#5c4a3a]",
  success: "border-[#c3d9ba] bg-[#e5efe1] text-[#3f6b3a]",
  warning: "border-[#edd9a3] bg-[#faf0d7] text-[#8a5f0a]",
  danger: "border-[#ecc3bb] bg-[#f8e3df] text-[#a23b2a]",
  info: "border-[#bcd0e5] bg-[#e3ecf5] text-[#345c8a]",
  purple: "border-[#d3c6e8] bg-[#ece6f5] text-[#5b3f8a]",
};

export function StatusBadge({
  tone = "neutral",
  children,
  dot = false,
  className,
}: {
  tone?: BadgeTone;
  children: ReactNode;
  dot?: boolean;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-semibold whitespace-nowrap",
        TONES[tone],
        className,
      )}
    >
      {dot && <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

export function orderStatusTone(status: string): BadgeTone {
  switch (status) {
    case "pending_info":
      return "warning";
    case "confirmed":
      return "info";
    case "shipped":
      return "purple";
    case "delivered":
      return "success";
    case "cancelled":
      return "neutral";
    case "refunded":
      return "danger";
    default:
      return "neutral";
  }
}

export function payoutTone(status: string): BadgeTone {
  return status === "paid" ? "success" : "warning";
}

export function banTone(isBanned: boolean): BadgeTone {
  return isBanned ? "danger" : "success";
}

export function aiTone(enabled: boolean): BadgeTone {
  return enabled ? "success" : "warning";
}

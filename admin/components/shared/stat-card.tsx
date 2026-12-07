import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/cn";

type StatTone = "neutral" | "success" | "warning" | "danger" | "info";

const ICON_TONES: Record<StatTone, string> = {
  neutral: "bg-sand text-coffee",
  success: "bg-[#e5efe1] text-[#3f6b3a]",
  warning: "bg-[#faf0d7] text-[#8a5f0a]",
  danger: "bg-[#f8e3df] text-[#a23b2a]",
  info: "bg-[#e3ecf5] text-[#345c8a]",
};

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "neutral",
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: LucideIcon;
  tone?: StatTone;
}) {
  return (
    <div className="card flex items-start justify-between gap-3 p-4">
      <div className="min-w-0">
        <p className="text-[0.7rem] font-bold tracking-wide text-coffee uppercase">{label}</p>
        <p className="mt-1 text-2xl font-bold text-ink">{value}</p>
        {hint && <p className="mt-0.5 text-xs text-mocha">{hint}</p>}
      </div>
      {Icon && (
        <span className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-md", ICON_TONES[tone])}>
          <Icon size={18} aria-hidden="true" />
        </span>
      )}
    </div>
  );
}

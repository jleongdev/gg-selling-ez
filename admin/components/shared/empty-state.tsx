import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="card flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
      <span className="flex h-11 w-11 items-center justify-center rounded-full bg-sand text-coffee">
        <Icon size={22} aria-hidden="true" />
      </span>
      <p className="font-semibold text-ink">{title}</p>
      {description && <p className="max-w-md text-sm text-coffee">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

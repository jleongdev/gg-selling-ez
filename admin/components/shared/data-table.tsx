import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export interface DataColumn {
  label: string;
  className?: string;
  align?: "left" | "right" | "center";
}

const ALIGN: Record<NonNullable<DataColumn["align"]>, string> = {
  left: "text-left",
  right: "text-right",
  center: "text-center",
};

export function DataTable({
  columns,
  loading = false,
  error = null,
  isEmpty = false,
  emptyMessage = "Nothing here yet.",
  children,
  footer,
}: {
  columns: DataColumn[];
  loading?: boolean;
  error?: string | null;
  isEmpty?: boolean;
  emptyMessage?: string;
  children?: ReactNode;
  footer?: ReactNode;
}) {
  const colSpan = Math.max(1, columns.length);

  return (
    <div className="overflow-x-auto rounded-lg border border-tan bg-[#fdfbf7]">
      <table className="table-base" aria-busy={loading}>
        <thead>
          <tr>
            {columns.map((column, index) => (
              <th key={index} className={cn(ALIGN[column.align ?? "left"], column.className)}>
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {loading ? (
            Array.from({ length: 6 }).map((_, row) => (
              <tr key={row}>
                {columns.map((_, col) => (
                  <td key={col}>
                    <div className="h-4 w-full max-w-[9rem] animate-pulse rounded bg-sand" />
                  </td>
                ))}
              </tr>
            ))
          ) : error ? (
            <tr>
              <td colSpan={colSpan}>
                <div className="py-10 text-center">
                  <p className="font-semibold text-[#a23b2a]">Could not load data</p>
                  <p className="mt-1 text-sm text-coffee">{error}</p>
                </div>
              </td>
            </tr>
          ) : isEmpty ? (
            <tr>
              <td colSpan={colSpan}>
                <div className="py-10 text-center text-sm text-coffee">{emptyMessage}</div>
              </td>
            </tr>
          ) : (
            children
          )}
        </tbody>
        {footer && <tfoot>{footer}</tfoot>}
      </table>
    </div>
  );
}

"use client";

import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Box,
  CheckCircle2,
  Clock,
  DollarSign,
  LayoutDashboard,
  MessagesSquare,
  Package,
  RefreshCw,
  ShoppingCart,
  Store,
  Truck,
  Users,
  Wallet,
} from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { formatMYR } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import type { AdminSummary } from "@/lib/types";
import { PageHeader } from "@/components/shared/page-header";
import { Skeleton } from "@/components/shared/skeleton";
import { StatCard } from "@/components/shared/stat-card";

function SummaryGrid({ summary }: { summary: AdminSummary }) {
  return (
    <div className="flex flex-col gap-6">
      <section>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
          <StatCard
            label="Sales"
            value={formatMYR(summary.sales_total)}
            hint={`${summary.orders_total} order${summary.orders_total === 1 ? "" : "s"}`}
            icon={DollarSign}
            tone="success"
          />
          <StatCard label="Buyers" value={summary.users} icon={Users} tone="info" />
          <StatCard label="Sellers" value={summary.sellers_total} icon={Store} />
          <StatCard label="Conversations" value={summary.conversations} icon={MessagesSquare} />
          <StatCard
            label="Items"
            value={summary.items_total}
            hint={`${summary.items_available} available · ${summary.items_sold} sold`}
            icon={Package}
            tone="info"
          />
          <StatCard
            label="Payouts pending"
            value={summary.payouts_pending}
            hint="Seller payouts not yet paid"
            icon={Wallet}
            tone="warning"
          />
          <StatCard
            label="Payouts paid"
            value={summary.payouts_paid}
            hint="Seller payouts settled"
            icon={CheckCircle2}
            tone="success"
          />
          <StatCard label="Sold items" value={summary.items_sold} icon={Box} />
        </div>
      </section>

      <section>
        <h2 className="mb-2 flex items-center gap-2 text-sm font-bold text-ink">
          <ShoppingCart size={16} aria-hidden="true" />
          Order pipeline
        </h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatCard label="Pending info" value={summary.orders_pending} icon={Clock} tone="warning" />
          <StatCard label="Confirmed" value={summary.orders_confirmed} icon={ShoppingCart} tone="info" />
          <StatCard label="Shipped" value={summary.orders_shipped} icon={Truck} />
          <StatCard label="Delivered" value={summary.orders_delivered} icon={CheckCircle2} tone="success" />
        </div>
      </section>

      <p className="text-xs text-mocha">
        Moving an order into Delivered notifies the buyer once and stamps the delivery time. Re-saving
        the same status sends nothing.
      </p>
    </div>
  );
}

export function OverviewDashboard() {
  const { data, isPending, isError, error, refetch, isFetching } = useQuery({
    queryKey: queryKeys.summary,
    queryFn: ({ signal }) => api<AdminSummary>("/admin/summary", { signal }),
  });

  return (
    <div>
      <PageHeader
        icon={LayoutDashboard}
        title="Overview"
        description="Marketplace counts, order pipeline, and seller payout status."
        actions={
          <button
            type="button"
            onClick={() => void refetch()}
            disabled={isFetching}
            className="btn-secondary btn-sm"
          >
            <RefreshCw size={14} className={isFetching ? "animate-spin" : ""} aria-hidden="true" />
            {isFetching ? "Refreshing…" : "Refresh"}
          </button>
        }
      />

      {isPending ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, index) => (
            <div key={index} className="card p-4">
              <Skeleton className="h-3 w-20" />
              <Skeleton className="mt-3 h-7 w-16" />
            </div>
          ))}
        </div>
      ) : isError ? (
        <div className="card p-6 text-center">
          <p className="flex items-center justify-center gap-2 font-semibold text-ink">
            <AlertCircle size={18} aria-hidden="true" className="text-[#a23b2a]" />
            Could not load the summary
          </p>
          <p className="mt-1 text-sm text-coffee">
            {errorMessage(error, "The server is unreachable.")}
          </p>
        </div>
      ) : data ? (
        <SummaryGrid summary={data} />
      ) : null}
    </div>
  );
}

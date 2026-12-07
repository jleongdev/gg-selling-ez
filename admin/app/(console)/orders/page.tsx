import type { Metadata } from "next";
import { ShoppingCart } from "lucide-react";
import { OrderTable } from "@/components/orders/order-table";
import { PageHeader } from "@/components/shared/page-header";

export const metadata: Metadata = { title: "Orders" };

export default function OrdersPage() {
  return (
    <div>
      <PageHeader
        icon={ShoppingCart}
        title="Orders and payouts"
        description="Update delivery status, refund items, and mark seller payouts."
      />
      <OrderTable />
    </div>
  );
}

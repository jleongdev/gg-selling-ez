import type { Metadata } from "next";
import { Store } from "lucide-react";
import { SellerTable } from "@/components/sellers/seller-table";
import { PageHeader } from "@/components/shared/page-header";

export const metadata: Metadata = { title: "Sellers" };

export default function SellersPage() {
  return (
    <div>
      <PageHeader
        icon={Store}
        title="Telegram sellers"
        description="Consignment sellers who list items through the Telegram bot."
      />
      <SellerTable />
    </div>
  );
}

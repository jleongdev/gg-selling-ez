import type { Metadata } from "next";
import { Package } from "lucide-react";
import { ItemTable } from "@/components/items/item-table";
import { PageHeader } from "@/components/shared/page-header";

export const metadata: Metadata = { title: "Items" };

export default function ItemsPage() {
  return (
    <div>
      <PageHeader
        icon={Package}
        title="Item moderation"
        description="Live and sold listings. Soft-delete a listing to hide it from the storefront."
      />
      <ItemTable />
    </div>
  );
}

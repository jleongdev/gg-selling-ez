import type { Metadata } from "next";
import { Users } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import { UserTable } from "@/components/users/user-table";

export const metadata: Metadata = {
  title: "Users",
};

export default function UsersPage() {
  return (
    <section className="flex flex-col gap-6">
      <PageHeader
        icon={Users}
        title="Buyers"
        description="Ban or remove buyer accounts. Banned buyers cannot sign in or negotiate; the AI agent stops replying to them."
      />
      <UserTable />
    </section>
  );
}

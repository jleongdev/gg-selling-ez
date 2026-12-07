"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  LogOut,
  Menu,
  MessagesSquare,
  Package,
  ShieldCheck,
  ShoppingCart,
  Store,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import { useAdminAuth } from "@/lib/auth";
import { cn } from "@/lib/cn";
import { useToast } from "@/lib/toast";

const NAV: Array<{ href: string; label: string; icon: LucideIcon }> = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/orders", label: "Orders", icon: ShoppingCart },
  { href: "/sellers", label: "Sellers", icon: Store },
  { href: "/items", label: "Items", icon: Package },
  { href: "/chats", label: "Chats", icon: MessagesSquare },
  { href: "/users", label: "Users", icon: Users },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function SidebarContent({
  pathname,
  email,
  signingOut,
  onSignOut,
  onNavigate,
}: {
  pathname: string;
  email: string;
  signingOut: boolean;
  onSignOut: () => void;
  onNavigate?: () => void;
}) {
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2.5 border-b border-white/10 px-4 py-4">
        <span className="flex h-9 w-9 items-center justify-center rounded-md bg-cream text-ink">
          <ShieldCheck size={20} aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-bold text-cream">gg-selling-ez</p>
          <p className="text-[0.7rem] font-semibold tracking-wide text-tan uppercase">Admin Console</p>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3" aria-label="Console sections">
        <ul className="flex flex-col gap-0.5">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = isActive(pathname, href);
            return (
              <li key={href}>
                <Link
                  href={href}
                  onClick={onNavigate}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-semibold transition-colors",
                    active
                      ? "bg-cream text-ink"
                      : "text-cream/80 hover:bg-white/10 hover:text-cream",
                  )}
                >
                  <Icon size={17} aria-hidden="true" className="shrink-0" />
                  {label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="border-t border-white/10 p-3">
        <p className="truncate px-1 text-xs text-tan" title={email}>
          {email}
        </p>
        <button
          type="button"
          onClick={onSignOut}
          disabled={signingOut}
          className="mt-2 flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm font-semibold text-cream/80 transition-colors hover:bg-white/10 hover:text-cream disabled:opacity-50"
        >
          <LogOut size={16} aria-hidden="true" />
          {signingOut ? "Signing out…" : "Sign out"}
        </button>
      </div>
    </div>
  );
}

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { admin, signOut } = useAdminAuth();
  const toast = useToast();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const active = NAV.find((item) => isActive(pathname, item.href));
  const email = admin?.email ?? "";

  async function handleSignOut() {
    setSigningOut(true);
    try {
      await signOut();
      toast.add({ title: "Signed out", description: "Your admin session has ended.", color: "success" });
      router.replace("/login");
    } catch {
      toast.add({
        title: "Signed out on this browser",
        description: "The server could not be reached. Sign in again to end other sessions.",
        color: "error",
      });
      router.replace("/login");
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <div className="min-h-screen bg-cream">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 bg-ink lg:block">
        <SidebarContent
          pathname={pathname}
          email={email}
          signingOut={signingOut}
          onSignOut={handleSignOut}
        />
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-ink/50"
            aria-hidden="true"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="animate-fade-in relative h-full w-64 bg-ink shadow-xl">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close menu"
              className="absolute top-3 right-3 rounded p-1 text-cream/70 hover:bg-white/10 hover:text-cream"
            >
              <X size={18} aria-hidden="true" />
            </button>
            <SidebarContent
              pathname={pathname}
              email={email}
              signingOut={signingOut}
              onSignOut={handleSignOut}
              onNavigate={() => setMobileOpen(false)}
            />
          </aside>
        </div>
      )}

      <div className="flex min-h-screen flex-col lg:pl-60">
        <header className="sticky top-0 z-30 border-b border-tan bg-cream/95 backdrop-blur">
          <div className="flex items-center gap-3 px-4 py-3 sm:px-6 lg:px-8">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="rounded-md border border-tan bg-[#fdfbf7] p-1.5 text-coffee hover:bg-sand lg:hidden"
            >
              <Menu size={18} aria-hidden="true" />
            </button>
            <div className="min-w-0 flex-1">
              <p className="text-[0.7rem] font-semibold tracking-wide text-mocha uppercase">Admin Console</p>
              <p className="truncate font-bold text-ink">{active?.label ?? "Console"}</p>
            </div>
            <span className="hidden truncate text-sm text-coffee sm:block" title={email}>
              {email}
            </span>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto w-full max-w-7xl">{children}</div>
        </main>
      </div>
    </div>
  );
}

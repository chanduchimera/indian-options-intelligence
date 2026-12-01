"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useState } from "react";
import { api, User } from "@/lib/api";

const NAV = [
  { href: "/dashboard", label: "Overview", ready: true },
  { href: "/dashboard/regime", label: "Market Regime", ready: true },
  { href: "/dashboard/trends", label: "Trends", ready: true },
  { href: "/dashboard/global-news", label: "Global & News", ready: true },
  { href: "/dashboard/oi-vix", label: "OI & India VIX", ready: true },
  { href: "/dashboard/zones", label: "Demand / Supply", ready: true },
  { href: "/dashboard/calls", label: "Live Calls", ready: true },
  { href: "/dashboard/monitoring", label: "Call Monitoring", ready: true },
  { href: "/dashboard/analysis", label: "Call Analysis", ready: true },
  { href: "/dashboard/history", label: "Call History", ready: true },
  { href: "/dashboard/tradingview", label: "TradingView Check", ready: true },
  { href: "/dashboard/data-health", label: "Data Health", ready: true },
  { href: "/dashboard/strategy", label: "Strategy Config", ready: true },
];

export function AppShell({ user, children }: { user: User; children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onLogout() {
    setBusy(true);
    setError(null);
    try {
      await api.logout();
      router.replace("/login");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Logout failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[250px_1fr]">
      <aside className="border-b border-line bg-elevated/90 lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-3 px-5 py-5">
          <div className="h-9 w-9 rounded-md bg-accent/20 ring-1 ring-accent/40 grid place-items-center text-accent font-semibold">
            IO
          </div>
          <div>
            <p className="text-sm font-semibold tracking-wide">IndianOptions</p>
            <p className="text-[11px] uppercase tracking-[0.18em] text-mute">Setup 1 · Regime</p>
          </div>
        </div>
        <nav className="px-3 pb-6 space-y-1">
          {NAV.map((item) => {
            const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(item.href));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center justify-between rounded-md px-3 py-2 text-sm transition ${
                  active ? "bg-panel text-ink" : "text-mute hover:bg-panel/60 hover:text-ink"
                }`}
              >
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </aside>

      <div className="min-w-0">
        <header className="sticky top-0 z-10 border-b border-line bg-canvas/80 backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
            <div>
              <p className="text-xs uppercase tracking-[0.2em] text-mute">Paper trading only</p>
              <h1 className="text-lg font-semibold">Market Regime Intelligence</h1>
            </div>
            <div className="flex items-center gap-3">
              <div className="text-right">
                <p className="text-sm font-medium">{user.full_name || user.email}</p>
                <p className="text-xs text-mute capitalize">{user.role.name}</p>
              </div>
              <button
                type="button"
                onClick={onLogout}
                disabled={busy}
                className="rounded-md border border-line bg-panel px-3 py-2 text-sm hover:border-accent/50 disabled:opacity-50"
              >
                {busy ? "Signing out…" : "Logout"}
              </button>
            </div>
          </div>
          {error && <p className="px-5 pb-3 text-sm text-danger">{error}</p>}
        </header>
        <main className="p-5 md:p-8">{children}</main>
      </div>
    </div>
  );
}

"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useState } from "react";
import { api, User } from "@/lib/api";

const NAV = [
  { href: "/dashboard", label: "Dashboard", ready: true },
  { href: "/dashboard#watchlist", label: "Watchlist", ready: false },
  { href: "/dashboard#option-chain", label: "Option Chain", ready: false },
  { href: "/dashboard#signals", label: "Signals", ready: false },
  { href: "/dashboard#paper", label: "Paper Trading", ready: false },
  { href: "/dashboard#strategies", label: "Strategies", ready: false },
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
    <div className="min-h-screen lg:grid lg:grid-cols-[240px_1fr]">
      <aside className="border-b border-line bg-elevated/90 lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-3 px-5 py-5">
          <div className="h-9 w-9 rounded-md bg-accent/20 ring-1 ring-accent/40 grid place-items-center text-accent font-semibold">
            IO
          </div>
          <div>
            <p className="text-sm font-semibold tracking-wide">IndianOptions</p>
            <p className="text-[11px] uppercase tracking-[0.18em] text-mute">Intelligence</p>
          </div>
        </div>
        <nav className="px-3 pb-6 space-y-1">
          {NAV.map((item) => {
            const active = pathname.startsWith(item.href.split("#")[0]) && item.ready;
            return (
              <Link
                key={item.label}
                href={item.ready ? item.href : "#"}
                onClick={(e) => {
                  if (!item.ready) e.preventDefault();
                }}
                className={`flex items-center justify-between rounded-md px-3 py-2 text-sm transition ${
                  active ? "bg-panel text-ink" : "text-mute hover:bg-panel/60 hover:text-ink"
                } ${!item.ready ? "opacity-60 cursor-not-allowed" : ""}`}
                title={item.ready ? item.label : "Milestone 1 placeholder — not implemented yet"}
              >
                <span>{item.label}</span>
                {!item.ready && (
                  <span className="text-[10px] uppercase tracking-wider text-warn">Soon</span>
                )}
              </Link>
            );
          })}
        </nav>
      </aside>

      <div className="min-w-0">
        <header className="sticky top-0 z-10 border-b border-line bg-canvas/80 backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
            <div>
              <p className="text-xs uppercase tracking-[0.2em] text-mute">Milestone 1</p>
              <h1 className="text-lg font-semibold">Trading workspace shell</h1>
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

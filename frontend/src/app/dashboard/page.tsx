"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { api, User } from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const me = await api.me();
        if (!cancelled) setUser(me);
      } catch {
        if (!cancelled) {
          setError("Session expired or not authenticated.");
          router.replace("/login");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [router]);

  if (loading) {
    return (
      <div className="min-h-screen grid place-items-center text-mute">
        <div className="rounded-lg border border-line bg-elevated px-6 py-4">Loading workspace…</div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen grid place-items-center">
        <div className="rounded-lg border border-danger/40 bg-danger/10 px-6 py-4 text-danger">
          {error || "Unable to load session."}
        </div>
      </div>
    );
  }

  return (
    <AppShell user={user}>
      <section className="max-w-5xl">
        <h2 className="text-2xl font-semibold">Welcome back</h2>
        <p className="mt-2 text-mute">
          Authenticated shell for NIFTY / BANK NIFTY / SENSEX intelligence. Market modules are
          deferred past Milestone 1.
        </p>

        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {[
            { title: "Indices focus", body: "NIFTY 50 · BANK NIFTY · SENSEX" },
            { title: "Trading mode", body: "Paper trading only (engine not built yet)" },
            { title: "Broker APIs", body: "Provider interfaces stubbed — no live connection" },
          ].map((card) => (
            <div key={card.title} className="rounded-lg border border-line bg-panel/80 p-4">
              <p className="text-xs uppercase tracking-[0.16em] text-mute">{card.title}</p>
              <p className="mt-2 text-sm">{card.body}</p>
            </div>
          ))}
        </div>

        <div className="mt-8 rounded-lg border border-warn/30 bg-warn/5 p-4 text-sm">
          <p className="font-medium text-warn">Milestone 1 placeholders</p>
          <p className="mt-1 text-mute">
            Sidebar items marked <span className="text-warn">Soon</span> are intentionally
            non-functional until later milestones (option chain, signals, paper trading, strategies).
          </p>
        </div>
      </section>
    </AppShell>
  );
}

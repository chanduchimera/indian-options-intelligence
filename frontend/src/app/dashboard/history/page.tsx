"use client";

import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { PaperBanner, StatCard } from "@/components/StatCard";
import { setup1Api } from "@/lib/setup1";

function View() {
  const [calls, setCalls] = useState<Record<string, unknown>[]>([]);
  const [noTrades, setNoTrades] = useState<Record<string, unknown>[]>([]);
  const [bt, setBt] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        setCalls(await setup1Api.calls());
        setNoTrades(await setup1Api.noTrades());
        setBt(await setup1Api.backtestReport());
      } catch (e) {
        setError(e instanceof Error ? e.message : "Load failed");
      }
    })();
  }, []);

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Call History & No-Trade Log</h2>
        <p className="mt-1 text-sm text-mute">Immutable call reasons plus NO TRADE evaluation reasons.</p>
      </div>
      <PaperBanner text="History is kept in-memory for this paper demo session." />
      {error && <p className="text-sm text-danger">{error}</p>}

      <div className="grid gap-4 md:grid-cols-3">
        <StatCard label="Calls" value={String(calls.length)} />
        <StatCard label="NO TRADE logs" value={String(noTrades.length)} />
        <StatCard label="Backtest" value={String(bt?.status || "—")} />
      </div>

      <div>
        <h3 className="mb-3 font-semibold">Calls</h3>
        {!calls.length ? (
          <p className="text-sm text-mute">No calls yet.</p>
        ) : (
          <div className="grid gap-3">
            {calls.map((c) => {
              const ts = (c.timestamps || {}) as Record<string, unknown>;
              return (
                <div key={String(c.call_id)} className="rounded-lg border border-line bg-panel/80 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold">
                      {String(c.instrument)} · {String(c.side).replaceAll("_", " ").toUpperCase()} ·{" "}
                      {c.option_type ? `${c.option_type} ${c.strike}` : "structure"}
                    </p>
                    <span className="text-xs uppercase tracking-wider text-mute">{String(c.status)}</span>
                  </div>
                  <p className="mt-1 text-xs text-mute">{String(c.call_id)} · {String(ts.signal_generated_at || "")}</p>
                  <p className="mt-2 text-sm">{String(c.reason_summary)}</p>
                  <p className="mt-1 text-sm text-mute">
                    Entry {String(c.entry_price)} · SL {String(c.stop_loss)} · Target {String(c.target)}
                  </p>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div>
        <h3 className="mb-3 font-semibold">NO TRADE evaluations</h3>
        {!noTrades.length ? (
          <p className="text-sm text-mute">No NO TRADE logs yet.</p>
        ) : (
          <div className="grid gap-3">
            {noTrades.map((n, i) => (
              <div key={i} className="rounded-lg border border-line bg-panel/80 p-4 text-sm">
                <p className="font-medium">{String(n.instrument || "—")} · {String(n.decision || "NO_TRADE")}</p>
                <p className="mt-1 text-mute">
                  {String(
                    n.reason ||
                      (n.audit as Record<string, unknown> | undefined)?.reason ||
                      ""
                  )}
                </p>
                <p className="mt-1 text-xs text-mute">{String(n.at || "")}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {bt && (
        <div className="rounded-lg border border-line bg-panel/80 p-4 text-sm text-mute">
          Fixture backtest: {String(bt.status)} — {String(bt.note || "report available on local FastAPI harness")}
        </div>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireAuth>
      <View />
    </RequireAuth>
  );
}

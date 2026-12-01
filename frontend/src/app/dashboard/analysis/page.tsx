"use client";

import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { PaperBanner, StatCard } from "@/components/StatCard";
import { setup1Api } from "@/lib/setup1";

function View() {
  const [calls, setCalls] = useState<Record<string, unknown>[]>([]);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    setError(null);
    setCalls(await setup1Api.completedCalls());
  }

  useEffect(() => {
    refresh().catch((e) => setError(e instanceof Error ? e.message : "Load failed"));
  }, []);

  const wins = calls.filter((c) => c.status === "target_hit").length;
  const losses = calls.filter((c) => c.status === "stop_hit").length;
  const manuals = calls.filter((c) => c.status === "closed").length;
  const pnl = calls.reduce((sum, c) => {
    const a = (c.analysis || {}) as Record<string, unknown>;
    return sum + Number(a.pnl_total || 0);
  }, 0);

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Call Analysis</h2>
        <p className="mt-1 text-sm text-mute">
          Post-trade review after SL, target, or manual exit — P&amp;L, R-multiple, hold time, and original reason.
        </p>
      </div>
      <PaperBanner text="Outcomes come from Call Monitoring marks. Original call reason stays immutable." />
      {error && <p className="text-sm text-danger">{error}</p>}

      <div className="grid gap-4 md:grid-cols-4">
        <StatCard label="Completed" value={String(calls.length)} />
        <StatCard label="Targets hit" value={String(wins)} />
        <StatCard label="Stops hit" value={String(losses)} />
        <StatCard label="Paper P&L" value={pnl.toFixed(2)} hint={`Manual exits ${manuals}`} />
      </div>

      {!calls.length ? (
        <p className="text-mute">
          No completed calls yet. Generate a call, then on Monitoring apply a mark at/above target or at/below SL.
        </p>
      ) : (
        <div className="grid gap-3">
          {calls.map((c) => {
            const analysis = (c.analysis || {}) as Record<string, unknown>;
            const ts = (c.timestamps || {}) as Record<string, unknown>;
            return (
              <button
                key={String(c.call_id)}
                type="button"
                onClick={() => setSelected(c)}
                className="rounded-lg border border-line bg-panel/80 p-4 text-left hover:border-accent/40"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold">
                    {String(c.instrument)} · {String(c.option_type)} {String(c.strike)} ·{" "}
                    {String(c.status).replaceAll("_", " ").toUpperCase()}
                  </p>
                  <span
                    className={`text-sm font-medium ${
                      Number(analysis.pnl_total || 0) >= 0 ? "text-ok" : "text-danger"
                    }`}
                  >
                    P&L {String(analysis.pnl_total ?? "—")}
                  </span>
                </div>
                <p className="mt-1 text-xs text-mute">
                  Generated {String(ts.signal_generated_at_ist || ts.signal_generated_at || "—")} · Completed{" "}
                  {String(analysis.completed_at_ist || "—")}
                </p>
                <p className="mt-2 text-sm">{String(analysis.summary || c.reason_summary)}</p>
                <p className="mt-1 text-sm text-mute">
                  Entry {String(c.entry_price)} → Exit {String(c.exit_price ?? analysis.exit_premium)} · R{" "}
                  {String(analysis.r_multiple ?? "—")} · Hold {String(analysis.hold_minutes ?? "—")} min
                </p>
              </button>
            );
          })}
        </div>
      )}

      {selected && (
        <div className="rounded-lg border border-line bg-elevated p-4 space-y-4">
          <h3 className="font-semibold">Detail · {String(selected.call_id)}</h3>
          <div className="grid gap-3 md:grid-cols-3">
            <StatCard label="Outcome" value={String(selected.status)} />
            <StatCard
              label="P&L total"
              value={String(((selected.analysis as Record<string, unknown>) || {}).pnl_total ?? "—")}
            />
            <StatCard
              label="R multiple"
              value={String(((selected.analysis as Record<string, unknown>) || {}).r_multiple ?? "—")}
            />
          </div>
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Original reason (immutable)</p>
            <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded-md border border-line bg-panel/80 p-3 text-xs text-mute">
              {String(selected.reason_detail)}
            </pre>
          </div>
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Events</p>
            <div className="mt-2 grid gap-2">
              {(((selected.events as Record<string, unknown>[]) || [])).map((ev, i) => (
                <div key={i} className="rounded-md border border-line bg-panel/80 px-3 py-2 text-sm">
                  <p className="font-medium capitalize">{String(ev.event_type).replaceAll("_", " ")}</p>
                  <p className="text-xs text-mute">{String(ev.at_ist || ev.at)}</p>
                  <p className="mt-1 text-mute">{String(ev.note || "")}</p>
                </div>
              ))}
            </div>
          </div>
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

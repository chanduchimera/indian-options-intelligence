"use client";

import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { ConditionTable, InstrumentTabs, PaperBanner, StatCard } from "@/components/StatCard";
import { setup1Api } from "@/lib/setup1";

function View() {
  const [instrument, setInstrument] = useState("NIFTY");
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setData(null);
    setup1Api
      .overview(instrument, "live", "bullish_trend")
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Load failed"));
  }, [instrument]);

  const strategies = (data?.eligible_strategies as string[]) || [];
  const conditions = (data?.conditions as Record<string, unknown>[]) || [];

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Market Regime</h2>
        <p className="mt-1 text-sm text-mute">Current regime classification and which Setup 1 strategies are eligible.</p>
      </div>
      <InstrumentTabs value={instrument} onChange={setInstrument} />
      <PaperBanner text="Paper market pack — not a licensed live exchange feed." />
      {error && <p className="text-sm text-danger">{error}</p>}
      {!data ? (
        <p className="text-mute">Loading regime…</p>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <StatCard label="Regime" value={String(data.regime)} />
            <StatCard label="Overall trend" value={String(data.overall_trend)} />
            <StatCard label="Intraday trend" value={String(data.intraday_trend)} />
            <StatCard label="Data source" value={String(data.data_source)} />
            <StatCard label="Last price" value={String((data.quote as Record<string, unknown>)?.last_price ?? "—")} />
            <StatCard
              label="Eligible strategies"
              value={strategies.length ? strategies.join(", ") : "NO TRADE"}
            />
          </div>
          <div className="rounded-lg border border-line bg-panel/80 p-4">
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Explanation</p>
            <p className="mt-2 text-sm">{String(data.explanation)}</p>
          </div>
          <div>
            <h3 className="mb-2 font-semibold">Condition board</h3>
            <ConditionTable rows={conditions} />
          </div>
        </>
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

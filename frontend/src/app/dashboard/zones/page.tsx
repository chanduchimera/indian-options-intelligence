"use client";

import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { InstrumentTabs, PaperBanner, StatCard } from "@/components/StatCard";
import { setup1Api } from "@/lib/setup1";

function View() {
  const [instrument, setInstrument] = useState("NIFTY");
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setData(null);
    setup1Api
      .overview(instrument)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Load failed"));
  }, [instrument]);

  const zones = (data?.zones as Record<string, unknown>[]) || [];
  const quote = (data?.quote || {}) as Record<string, unknown>;

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Demand & Supply Zones</h2>
        <p className="mt-1 text-sm text-mute">Active zone confluence used by Setup 1 directional confirmation.</p>
      </div>
      <InstrumentTabs value={instrument} onChange={setInstrument} />
      <PaperBanner text="Zones are synthesized for paper call-ready context around the pack last price." />
      {error && <p className="text-sm text-danger">{error}</p>}
      {!data ? (
        <p className="text-mute">Loading zones…</p>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <StatCard label="Zones detected" value={String(data.zones_detected ?? zones.length)} />
            <StatCard label="Last price" value={String(quote.last_price ?? "—")} />
            <StatCard label="Regime" value={String(data.regime)} />
          </div>
          <div className="grid gap-3">
            {zones.map((z, i) => (
              <div key={i} className="rounded-lg border border-line bg-panel/80 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold capitalize">
                    {String(z.zone_type)} · {String(z.timeframe)}
                  </p>
                  <span className="text-xs uppercase tracking-wider text-mute">{String(z.status)}</span>
                </div>
                <p className="mt-2 text-sm">
                  Range {String(z.low)} – {String(z.high)}
                </p>
                <p className="mt-1 text-sm text-mute">
                  Strength {String(z.strength)} · Retests {String(z.retest_count)}
                </p>
              </div>
            ))}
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

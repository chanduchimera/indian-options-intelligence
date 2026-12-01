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

  const trends = (data?.trends || {}) as {
    overall?: { label?: string; timeframes?: string[]; aligned?: boolean };
    intraday?: { label?: string; timeframes?: string[]; aligned?: boolean };
  };

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Overall & Intraday Trend</h2>
        <p className="mt-1 text-sm text-mute">Higher-timeframe vs intraday labels used by Setup 1 alignment rules.</p>
      </div>
      <InstrumentTabs value={instrument} onChange={setInstrument} />
      <PaperBanner text="Trend labels are derived from the paper market pack path for this instrument." />
      {error && <p className="text-sm text-danger">{error}</p>}
      {!data ? (
        <p className="text-mute">Loading trends…</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-line bg-panel/80 p-5">
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Overall (HTF)</p>
            <p className="mt-3 text-2xl font-semibold capitalize">
              {String(trends.overall?.label || data.overall_trend).replaceAll("_", " ")}
            </p>
            <p className="mt-2 text-sm text-mute">
              Timeframes: {(trends.overall?.timeframes || ["1D", "60m"]).join(" · ")}
            </p>
            <p className="mt-1 text-sm text-mute">
              Alignment: {trends.overall?.aligned === false ? "Disagreement" : "Aligned"}
            </p>
          </div>
          <div className="rounded-lg border border-line bg-panel/80 p-5">
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Intraday (ITF)</p>
            <p className="mt-3 text-2xl font-semibold capitalize">
              {String(trends.intraday?.label || data.intraday_trend).replaceAll("_", " ")}
            </p>
            <p className="mt-2 text-sm text-mute">
              Timeframes: {(trends.intraday?.timeframes || ["15m", "5m"]).join(" · ")}
            </p>
            <p className="mt-1 text-sm text-mute">
              Alignment: {trends.intraday?.aligned === false ? "Disagreement" : "Aligned"}
            </p>
          </div>
          <StatCard label="Regime" value={String(data.regime)} />
          <StatCard
            label="Eligible"
            value={((data.eligible_strategies as string[]) || []).join(", ") || "NO TRADE"}
          />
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

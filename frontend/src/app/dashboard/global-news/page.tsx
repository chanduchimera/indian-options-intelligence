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

  const news = (data?.news as Record<string, unknown>[]) || [];

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Global Market & News</h2>
        <p className="mt-1 text-sm text-mute">
          Contextual sentiment only — never generates calls by itself.
        </p>
      </div>
      <InstrumentTabs value={instrument} onChange={setInstrument} />
      <PaperBanner text="Sample/paper headlines for Setup 1 context. Not a live news wire." />
      {error && <p className="text-sm text-danger">{error}</p>}
      {!data ? (
        <p className="text-mute">Loading…</p>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <StatCard label="Global sentiment" value={String(data.global_sentiment)} />
            <StatCard label="Regime" value={String(data.regime)} />
            <StatCard label="News items" value={String(news.length)} />
          </div>
          <div className="grid gap-3">
            {news.map((n, i) => (
              <div key={i} className="rounded-lg border border-line bg-panel/80 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium">{String(n.title)}</p>
                  {n.risk_flag ? (
                    <span className="text-xs uppercase tracking-wider text-warn">Risk flag</span>
                  ) : (
                    <span className="text-xs uppercase tracking-wider text-mute">Context</span>
                  )}
                </div>
                <p className="mt-2 text-xs text-mute">
                  {String(n.source)} · {n.published_at ? new Date(String(n.published_at)).toLocaleString() : "—"}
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

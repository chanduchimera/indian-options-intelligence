"use client";

import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { PaperBanner, StatCard } from "@/components/StatCard";
import { setup1Api } from "@/lib/setup1";

function View() {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setup1Api
      .dataHealth()
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Load failed"));
  }, []);

  const providers = (data?.providers as Record<string, unknown>[]) || [];
  const policy = (data?.policy || {}) as Record<string, unknown>;

  return (
    <div className="max-w-5xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Data Source Health</h2>
        <p className="mt-1 text-sm text-mute">Provider status and data policy for Setup 1.</p>
      </div>
      <PaperBanner text="NSE / TradingView scraping is forbidden. Paper pack is the temporary source." />
      {error && <p className="text-sm text-danger">{error}</p>}
      {!data ? (
        <p className="text-mute">Loading health…</p>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            {providers.map((p) => (
              <StatCard
                key={String(p.provider)}
                label={String(p.provider)}
                value={String(p.status).toUpperCase()}
                hint={p.last_ok_at ? `Last OK ${new Date(String(p.last_ok_at)).toLocaleString()}` : undefined}
              />
            ))}
          </div>
          <div className="rounded-lg border border-line bg-panel/80 p-4">
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Policy</p>
            <ul className="mt-3 space-y-2 text-sm">
              {Object.entries(policy).map(([k, v]) => (
                <li key={k} className="flex flex-wrap gap-2">
                  <span className="capitalize text-mute">{k.replaceAll("_", " ")}:</span>
                  <span>{String(v)}</span>
                </li>
              ))}
            </ul>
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

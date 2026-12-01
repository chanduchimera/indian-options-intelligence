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
      .strategy()
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Load failed"));
  }, []);

  return (
    <div className="max-w-5xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Strategy Configuration</h2>
        <p className="mt-1 text-sm text-mute">Active Setup 1 regime options engine.</p>
      </div>
      <PaperBanner text="Parameters are versioned. Quality score remains uncalibrated." />
      {error && <p className="text-sm text-danger">{error}</p>}
      {!data ? (
        <p className="text-mute">Loading strategy…</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          <StatCard label="Strategy ID" value={String(data.strategy_id)} />
          <StatCard label="Version" value={String(data.version)} />
          <StatCard label="Name" value={String(data.name)} />
          <StatCard label="Active" value={data.is_active ? "Yes" : "No"} />
          <div className="md:col-span-2 rounded-lg border border-line bg-panel/80 p-4 text-sm text-mute">
            Setup 1 requires aligned HTF/ITF trend, OI confirmation, India VIX filter, price-action confirmation,
            and demand/supply confluence before a CE/PE call is generated. Paper trading only.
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

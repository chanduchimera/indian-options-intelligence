"use client";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { setup1Api } from "@/lib/setup1";
function View() {
  const [calls, setCalls] = useState<Record<string, unknown>[]>([]);
  const [noTrades, setNoTrades] = useState<Record<string, unknown>[]>([]);
  const [bt, setBt] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { (async () => {
    try { setCalls(await setup1Api.calls()); setNoTrades(await setup1Api.noTrades()); setBt(await setup1Api.backtestReport()); }
    catch(e){ setError(e instanceof Error?e.message:"fail"); }
  })(); }, []);
  return (
    <div className="max-w-5xl space-y-4">
      <h2 className="text-2xl font-semibold">Call History & No-Trade Log</h2>
      <p className="text-sm text-mute">Immutable call reasons plus NO TRADE evaluation reasons.</p>
      {error && <p className="text-danger text-sm">{error}</p>}
      <h3 className="font-semibold">Calls</h3>
      <pre className="overflow-auto rounded-lg border border-line bg-panel/80 p-4 text-xs text-mute">{JSON.stringify(calls, null, 2)}</pre>
      <h3 className="font-semibold">Fixture backtest report</h3>
      <pre className="overflow-auto rounded-lg border border-line bg-panel/80 p-4 text-xs text-mute">{JSON.stringify(bt, null, 2)}</pre>
      <h3 className="font-semibold">NO TRADE evaluations</h3>
      <pre className="overflow-auto rounded-lg border border-line bg-panel/80 p-4 text-xs text-mute">{JSON.stringify(noTrades, null, 2)}</pre>
    </div>
  );
}
export default function Page() { return <RequireAuth><View /></RequireAuth>; }

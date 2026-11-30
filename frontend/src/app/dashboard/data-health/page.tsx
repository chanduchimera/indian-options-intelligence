"use client";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { setup1Api } from "@/lib/setup1";
function View() {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { (async () => { try { setData(await setup1Api.dataHealth()); } catch(e){ setError(e instanceof Error?e.message:"fail"); } })(); }, []);
  return (
    <div className="max-w-5xl space-y-4">
      <h2 className="text-2xl font-semibold">Data Source Health</h2>
      <p className="text-sm text-mute">Provider status. NSE scraping is forbidden. Kite is preferred live source when configured.</p>
      {error && <p className="text-danger text-sm">{error}</p>}
      <pre className="overflow-auto rounded-lg border border-line bg-panel/80 p-4 text-xs text-mute">{JSON.stringify(data, null, 2)}</pre>
    </div>
  );
}
export default function Page() { return <RequireAuth><View /></RequireAuth>; }

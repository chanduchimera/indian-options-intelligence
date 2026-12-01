"use client";

import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { setup1Api } from "@/lib/setup1";

function MonitoringView() {
  const [calls, setCalls] = useState<Record<string, unknown>[]>([]);
  const [alerts, setAlerts] = useState<Record<string, unknown>[]>([]);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [premium, setPremium] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    setError(null);
    try {
      const [active, allAlerts] = await Promise.all([setup1Api.activeCalls(), setup1Api.alerts()]);
      setCalls(active);
      setAlerts(allAlerts);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Load failed");
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function onMonitor(callId: string) {
    if (!premium) {
      setError("Enter a paper mark premium first");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await setup1Api.monitor(callId, premium);
      setSelected(res.call as Record<string, unknown>);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Monitor failed");
    } finally {
      setBusy(false);
    }
  }

  async function onExit(callId: string) {
    if (!premium) {
      setError("Enter a paper mark premium first");
      return;
    }
    setBusy(true);
    try {
      const res = await setup1Api.exit(callId, premium);
      setSelected(res.call as Record<string, unknown>);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Exit failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Active Call Monitoring</h2>
        <p className="mt-1 text-sm text-mute">
          Paper marks only. Original call reasons stay immutable; SL/target/exit changes append as events.
        </p>
      </div>

      {error && <div className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">{error}</div>}

      <label className="block max-w-xs text-sm">
        <span className="text-mute">Paper mark premium</span>
        <input
          value={premium}
          onChange={(e) => setPremium(e.target.value)}
          className="mt-1 w-full rounded-md border border-line bg-panel px-3 py-2"
          placeholder="e.g. 120"
        />
      </label>

      {!calls.length && <p className="text-mute">No active/generated calls. Run evaluation from Overview first.</p>}

      <div className="grid gap-4">
        {calls.map((c) => (
          <div key={String(c.call_id)} className="rounded-lg border border-line bg-panel/80 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">
                {String(c.instrument)} · {String(c.side)} · {String(c.status)}
              </p>
              <p className="text-xs text-mute">{String(c.call_id)}</p>
            </div>
            <p className="mt-2 text-sm">{String(c.reason_summary)}</p>
            <p className="mt-1 text-sm text-mute">
              Entry {String(c.entry_price)} · SL {String(c.stop_loss)} · Target {String(c.target)} · Trail{" "}
              {String(c.trailing_stop)}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => onMonitor(String(c.call_id))}
                className="rounded-md bg-accent px-3 py-2 text-sm font-semibold text-canvas disabled:opacity-60"
              >
                Apply mark
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => onExit(String(c.call_id))}
                className="rounded-md border border-line px-3 py-2 text-sm disabled:opacity-60"
              >
                Manual exit
              </button>
            </div>
          </div>
        ))}
      </div>

      {selected && (
        <div className="rounded-lg border border-line bg-elevated p-4">
          <h3 className="font-semibold">Event audit · {String(selected.call_id)}</h3>
          <p className="mt-1 text-xs text-ok">reason_immutable: {String(selected.reason_immutable)}</p>
          <pre className="mt-3 max-h-64 overflow-auto whitespace-pre-wrap text-xs text-mute">
            {JSON.stringify(selected.events || [], null, 2)}
          </pre>
        </div>
      )}

      <div>
        <h3 className="mb-3 font-semibold">Recent alerts</h3>
        {!alerts.length ? (
          <p className="text-sm text-mute">No alerts yet.</p>
        ) : (
          <div className="grid gap-3">
            {alerts.slice(0, 20).map((a, i) => (
              <div key={i} className="rounded-lg border border-line bg-panel/80 p-3 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium capitalize">{String(a.alert_type || "alert").replaceAll("_", " ")}</p>
                  <span className="text-xs text-mute">{String(a.created_at || "")}</span>
                </div>
                <p className="mt-1 text-mute">
                  {String(a.instrument || "")} {a.call_id ? `· ${String(a.call_id)}` : ""}
                </p>
                <p className="mt-1">{String(a.message || "")}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <RequireAuth>
      <MonitoringView />
    </RequireAuth>
  );
}

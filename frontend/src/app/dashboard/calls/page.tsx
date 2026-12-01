"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { RequireAuth } from "@/components/RequireAuth";
import { INSTRUMENTS, SCENARIOS, setup1Api } from "@/lib/setup1";

function CallsView() {
  const [calls, setCalls] = useState<Record<string, unknown>[]>([]);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [instrument, setInstrument] = useState("NIFTY");
  const [scenario, setScenario] = useState("bullish_trend");
  const [flash, setFlash] = useState<string | null>(null);

  async function refresh() {
    setCalls(await setup1Api.calls());
  }

  useEffect(() => {
    refresh().catch((e) => setError(e instanceof Error ? e.message : "Failed to load calls"));
  }, []);

  async function openDetail(id: string) {
    try {
      setSelected(await setup1Api.call(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load call");
    }
  }

  async function onGenerate() {
    setBusy(true);
    setError(null);
    setFlash(null);
    try {
      const res = await setup1Api.evaluate(instrument, "live", scenario);
      if (res.decision === "CALL") {
        const call = (res.call || {}) as Record<string, unknown>;
        setFlash(`Generated ${String(call.call_id)} · ${String(call.side)}`);
        await refresh();
        if (call.call_id) await openDetail(String(call.call_id));
      } else {
        setFlash(String((res.audit as Record<string, unknown>)?.reason || "NO TRADE"));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generate failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold">Live Trading Calls</h2>
          <p className="text-sm text-mute">
            Setup 1 regime engine · immutable reason + condition audit · paper trading only
          </p>
        </div>
        <button
          type="button"
          onClick={onGenerate}
          disabled={busy}
          className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-canvas disabled:opacity-60"
        >
          {busy ? "Generating…" : "Generate call"}
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {INSTRUMENTS.map((sym) => (
          <button
            key={sym}
            type="button"
            onClick={() => setInstrument(sym)}
            className={`rounded-md px-3 py-2 text-sm ${
              instrument === sym ? "bg-accent text-canvas font-semibold" : "border border-line bg-panel"
            }`}
          >
            {sym}
          </button>
        ))}
        {SCENARIOS.map((s) => (
          <button
            key={s.id}
            type="button"
            onClick={() => setScenario(s.id)}
            className={`rounded-md px-3 py-2 text-sm ${
              scenario === s.id ? "border border-accent text-accent" : "border border-line bg-panel text-mute"
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>

      {error && <div className="text-sm text-danger">{error}</div>}
      {flash && <div className="rounded-md border border-line bg-elevated px-3 py-2 text-sm">{flash}</div>}
      {!calls.length && (
        <p className="text-mute">
          No calls yet — generate one here or from{" "}
          <Link href="/dashboard" className="text-accent underline">
            Overview
          </Link>
          .
        </p>
      )}
      <div className="grid gap-4">
        {calls.map((c) => {
          const ts = (c.timestamps || {}) as Record<string, unknown>;
          return (
            <button
              key={String(c.call_id)}
              type="button"
              onClick={() => openDetail(String(c.call_id))}
              className="rounded-lg border border-line bg-panel/80 p-4 text-left hover:border-accent/40"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold">
                  {String(c.instrument)} · {String(c.side).replaceAll("_", " ").toUpperCase()} ·{" "}
                  {c.option_type ? `${c.option_type} ${c.strike}` : "multi-leg"}
                </p>
                <span className="text-xs uppercase tracking-wider text-mute">{String(c.status)}</span>
              </div>
              <p className="mt-1 text-xs text-mute">
                Generated: {String(ts.signal_generated_at_ist || ts.signal_generated_at || "—")}
                {c.underlying_spot != null ? ` · Spot ${String(c.underlying_spot)}` : ""}
              </p>
              <p className="mt-2 text-sm">{String(c.reason_summary)}</p>
              <p className="mt-2 text-sm text-mute">
                Entry {String(c.entry_price)} · SL {String(c.stop_loss)} · Target {String(c.target)} · Regime{" "}
                {String(c.regime)}
              </p>
              {c.quality_calibrated === false && (
                <p className="mt-1 text-xs text-warn">Quality score uncalibrated — not a statistical guarantee.</p>
              )}
            </button>
          );
        })}
      </div>

      {selected && (
        <div className="rounded-lg border border-line bg-elevated p-4">
          <h3 className="font-semibold">Call detail · {String(selected.call_id)}</h3>
          <pre className="mt-3 max-h-80 overflow-auto whitespace-pre-wrap text-xs text-mute">
            {String(selected.reason_detail)}
          </pre>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-mute">
                <tr>
                  <th className="py-1">Condition</th>
                  <th>Result</th>
                  <th>Evidence</th>
                </tr>
              </thead>
              <tbody>
                {((selected.conditions as Record<string, unknown>[]) || []).map((row) => (
                  <tr key={String(row.condition)} className="border-t border-line">
                    <td className="py-2">{String(row.condition)}</td>
                    <td>{String(row.result)}</td>
                    <td className="text-mute">{String(row.evidence)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireAuth>
      <CallsView />
    </RequireAuth>
  );
}

"use client";

import { FormEvent, useEffect, useState } from "react";
import { RequireAuth } from "@/components/RequireAuth";
import { TradingViewChart } from "@/components/TradingViewChart";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8847";

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

function TradingViewPage() {
  const [instrument, setInstrument] = useState("NIFTY");
  const [price, setPrice] = useState("");
  const [snapshots, setSnapshots] = useState<Record<string, unknown>[]>([]);
  const [evalResult, setEvalResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const data = await api<{ snapshots: Record<string, unknown>[] }>("/api/v1/tradingview/snapshots");
    setSnapshots(data.snapshots || []);
  }

  useEffect(() => {
    refresh().catch((e) => setError(e instanceof Error ? e.message : "Failed to load snapshots"));
  }, []);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/api/v1/tradingview/snapshots", {
        method: "POST",
        body: JSON.stringify({
          instrument,
          symbol: instrument === "SENSEX" ? "BSE:SENSEX" : `NSE:${instrument}`,
          last_price: Number(price),
          exchange_ts: new Date().toISOString(),
          note: "manual_from_tradingview_chart",
        }),
      });
      setPrice("");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Snapshot failed");
    } finally {
      setBusy(false);
    }
  }

  async function onEvaluate() {
    setBusy(true);
    setError(null);
    try {
      const res = await api<Record<string, unknown>>(
        `/api/v1/setup1/evaluate?instrument=${instrument}&mode=live&scenario=bullish_trend`
      , { method: "POST" });
      setEvalResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluate failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">TradingView temporary check</h2>
        <p className="mt-1 text-sm text-mute">
          Official chart widget for visual confirmation. Paste the last price from TradingView into a snapshot, then
          run Setup 1 evaluation. No scraping. OI/VIX will stay UNAVAILABLE unless you supply them separately — so
          many strategies correctly choose NO TRADE.
        </p>
      </div>

      {error && <div className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">{error}</div>}

      <div className="flex flex-wrap gap-2">
        {["NIFTY", "BANKNIFTY", "SENSEX"].map((sym) => (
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
      </div>

      <TradingViewChart instrument={instrument} />

      <form onSubmit={onSubmit} className="grid gap-3 rounded-lg border border-line bg-panel/80 p-4 md:grid-cols-[1fr_160px_auto]">
        <label className="text-sm">
          <span className="text-mute">Last price from TradingView chart</span>
          <input
            required
            type="number"
            step="0.05"
            value={price}
            onChange={(e) => setPrice(e.target.value)}
            className="mt-1 w-full rounded-md border border-line bg-elevated px-3 py-2"
            placeholder="e.g. 24150.25"
          />
        </label>
        <div className="flex items-end">
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-md border border-line px-3 py-2 text-sm disabled:opacity-60"
          >
            Save snapshot
          </button>
        </div>
        <div className="flex items-end">
          <button
            type="button"
            disabled={busy}
            onClick={onEvaluate}
            className="w-full rounded-md bg-accent px-3 py-2 text-sm font-semibold text-canvas disabled:opacity-60"
          >
            Evaluate Setup 1
          </button>
        </div>
      </form>

      <div className="rounded-lg border border-line bg-elevated p-4 text-sm text-mute">
        <p className="font-medium text-ink">Webhook (optional)</p>
        <p className="mt-1">
          TradingView alert URL (public HTTPS only — ports 80/443):{" "}
          <code className="text-accent">{API_BASE}/api/v1/tradingview/webhook</code>
        </p>
        <pre className="mt-2 overflow-auto rounded bg-canvas/60 p-2 text-xs">{`{
  "instrument": "NIFTY",
  "symbol": "NSE:NIFTY",
  "last_price": 24150.25,
  "exchange_ts": "2026-11-30T10:35:00+05:30"
}`}</pre>
      </div>

      <div>
        <h3 className="font-semibold">Stored snapshots</h3>
        <pre className="mt-2 overflow-auto rounded-lg border border-line bg-panel/80 p-4 text-xs text-mute">
          {JSON.stringify(snapshots, null, 2)}
        </pre>
      </div>

      {evalResult && (
        <div>
          <h3 className="font-semibold">Last evaluation</h3>
          <pre className="mt-2 overflow-auto rounded-lg border border-line bg-panel/80 p-4 text-xs text-mute">
            {JSON.stringify(evalResult, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireAuth>
      <TradingViewPage />
    </RequireAuth>
  );
}

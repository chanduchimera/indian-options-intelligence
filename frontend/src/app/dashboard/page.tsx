"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { RequireAuth } from "@/components/RequireAuth";
import { setup1Api } from "@/lib/setup1";

function DashboardHome() {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [evalResult, setEvalResult] = useState<Record<string, unknown> | null>(null);

  async function load() {
    setError(null);
    try {
      setData(await setup1Api.overview("NIFTY", "tradingview", "bullish_trend"));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load overview");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function onEvaluate() {
    setBusy(true);
    setError(null);
    try {
      const res = await setup1Api.evaluate("NIFTY", "tradingview", "bullish_trend");
      setEvalResult(res);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Evaluate failed");
    } finally {
      setBusy(false);
    }
  }

  const quote = (data?.quote || {}) as Record<string, unknown>;
  const oi = (data?.oi || {}) as Record<string, unknown>;
  const vix = (data?.vix || {}) as Record<string, unknown>;

  return (
    <div className="max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold">Market Overview</h2>
          <p className="mt-1 text-sm text-mute">
            Setup 1 regime intelligence · data mode shown on cards · paper trading only
          </p>
        </div>
        <button
          type="button"
          onClick={onEvaluate}
          disabled={busy}
          className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-canvas disabled:opacity-60"
        >
          {busy ? "Evaluating…" : "Run Setup 1 evaluation"}
        </button>
      </div>

      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">{error}</div>
      )}

      {!data ? (
        <div className="text-mute">Loading regime overview…</div>
      ) : (
        <>
          <div className="rounded-lg border border-warn/40 bg-warn/5 px-4 py-3 text-sm">
            Data source: <span className="font-semibold text-warn">{String(data.data_source).toUpperCase()}</span>
            {data.data_source !== "kite" && " — not a live exchange feed. Configure Kite for live quotes."}
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            {[
              { label: "Regime", value: String(data.regime) },
              { label: "Overall trend", value: String(data.overall_trend) },
              { label: "Intraday trend", value: String(data.intraday_trend) },
              { label: "Global sentiment", value: String(data.global_sentiment) },
              { label: "OI", value: oi.available ? `PCR ${oi.pcr ?? "n/a"}` : "UNAVAILABLE" },
              { label: "India VIX", value: vix.available ? String(vix.value) : "UNAVAILABLE" },
            ].map((c) => (
              <div key={c.label} className="rounded-lg border border-line bg-panel/80 p-4">
                <p className="text-xs uppercase tracking-[0.16em] text-mute">{c.label}</p>
                <p className="mt-2 text-lg font-semibold capitalize">{c.value.replaceAll("_", " ")}</p>
              </div>
            ))}
          </div>

          <div className="rounded-lg border border-line bg-panel/80 p-4">
            <p className="text-xs uppercase tracking-[0.16em] text-mute">Eligible strategy</p>
            <p className="mt-2 text-sm">
              {(data.eligible_strategies as string[])?.length
                ? (data.eligible_strategies as string[]).join(", ")
                : "NO TRADE — no eligible strategy"}
            </p>
            <p className="mt-2 text-sm text-mute">{String(data.explanation)}</p>
            <p className="mt-2 text-sm">
              Last price: {quote.last_price != null ? String(quote.last_price) : "DATA UNAVAILABLE"} · exchange_ts:{" "}
              {quote.exchange_ts ? String(quote.exchange_ts) : "n/a"}
            </p>
          </div>

          {evalResult && (
            <div className="rounded-lg border border-line bg-elevated p-4">
              <p className="text-sm font-semibold">Last evaluation: {String(evalResult.decision)}</p>
              {evalResult.decision === "NO_TRADE" && (
                <p className="mt-2 text-sm text-warn">
                  {String((evalResult.audit as Record<string, unknown>)?.reason || "")}
                </p>
              )}
              {evalResult.decision === "CALL" && (
                <p className="mt-2 text-sm text-ok">
                  Call generated — see{" "}
                  <Link href="/dashboard/calls" className="text-accent underline">
                    Live Calls
                  </Link>
                </p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireAuth>
      <DashboardHome />
    </RequireAuth>
  );
}
